"""A glidedeck, laid out like a slide editor (a port of the macOS
GlidedeckView): card thumbnails down the sidebar (drag to reorder while
editing), the current card on a grey stage, presenter notes under it, and,
while editing, the card's Markdown beside it with a live preview."""

from __future__ import annotations

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gdk, Gio, GObject, Gtk  # noqa: E402

from .. import glidedeck as G  # noqa: E402
from .. import ui_prefs as U  # noqa: E402
from ..session import DocSession, background_name, layout_name  # noqa: E402
from .gtk4_cards import CardArea  # noqa: E402
from .gtk4_editor import MarkdownEditor  # noqa: E402
from .gtk4_render import RenderCtx, blocks_box  # noqa: E402
from .gtk4_widgets import button, clear, hbox, idle, is_dark, label, page_scroller, vbox  # noqa: E402

DRAG_PREFIX = "tinybuero-card:"


class GlidedeckView(Gtk.Box):
    def __init__(self, window, session: DocSession):
        super().__init__(orientation=Gtk.Orientation.VERTICAL)
        self.window = window
        self.session = session
        cache = window.image_cache

        self.nav = Gtk.ListBox(selection_mode=Gtk.SelectionMode.SINGLE)
        self.nav.add_css_class("navigation-sidebar")
        self._filling = False
        self.nav.connect("row-selected", self._row_selected)
        side = Gtk.ScrolledWindow(child=self.nav, hscrollbar_policy=Gtk.PolicyType.NEVER, vexpand=True)

        self.card = CardArea(session.images, cache, margin=28, radius=10, shadow=True, bottom=40)
        self.card.set_hexpand(True)
        self.card.set_vexpand(True)
        self.counter = label("", "numeric")
        self.prev_btn = button("", lambda: session.show_card(-1), "flat", "circular", icon_name="go-previous-symbolic",
                               tooltip="Previous card")
        self.next_btn = button("", lambda: session.show_card(1), "flat", "circular", icon_name="go-next-symbolic",
                               tooltip="Next card")
        navbar = hbox(self.prev_btn, self.counter, self.next_btn, spacing=10, halign=Gtk.Align.CENTER,
                      valign=Gtk.Align.END, margin_bottom=12)
        navbar.add_css_class("card-nav")
        self.empty = vbox(label("This deck has no cards yet.", "dim-label", xalign=0.5), spacing=12,
                          halign=Gtk.Align.CENTER, valign=Gtk.Align.CENTER)
        overlay = Gtk.Overlay(child=self.card)
        overlay.add_overlay(navbar)
        overlay.add_overlay(self.empty)
        self.navbar = navbar
        stage = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, vexpand=True, hexpand=True)
        stage.add_css_class("stage")
        stage.append(overlay)
        stage.set_focusable(True)
        keys = Gtk.EventControllerKey()
        keys.connect("key-pressed", self._stage_key)
        stage.add_controller(keys)
        click = Gtk.GestureClick()
        click.connect("pressed", lambda *_a: stage.grab_focus())
        stage.add_controller(click)
        self.stage = stage

        self.notes_box = vbox(spacing=8, margin_start=14, margin_end=14, margin_top=10, margin_bottom=14)
        self.notes = page_scroller(self.notes_box)
        self.notes.set_size_request(-1, 150)
        self.notes.add_css_class("notes-panel")
        center = vbox(stage, self.notes, spacing=0)

        self.panel_slot = Gtk.Box()
        self._panel: CardEditorPanel | None = None
        main = hbox(center, self.panel_slot, spacing=0)
        self.split = Adw.OverlaySplitView(sidebar=side, content=main, min_sidebar_width=140,
                                          max_sidebar_width=240, sidebar_width_fraction=0.16)
        self.append(self.split)

    # --- building ----------------------------------------------------------------------------------

    def rebuild(self) -> None:
        s = self.session
        doc = s.doc
        cards = G.cards(doc)
        index = s.current_card_index
        dark = is_dark()
        self._fill_nav(doc, cards, index, dark)
        self.card.show(doc, cards, index, dark)
        has = bool(cards)
        self.card.set_visible(has)
        self.navbar.set_visible(has)
        self.empty.set_visible(not has)
        clear(self.empty)
        self.empty.append(label("This deck has no cards yet.", "dim-label", xalign=0.5))
        if s.editing:
            self.empty.append(button("Add a Card", lambda: s.add_card("title"), "pill"))
        elif s.can_edit:
            self.empty.append(button("Edit", lambda: self.window.activate_action("win.edit", None), "pill"))
        self.counter.set_text(f"Card {index + 1} of {len(cards)}")
        self.prev_btn.set_sensitive(index > 0)
        self.next_btn.set_sensitive(index < len(cards) - 1)
        self._fill_notes(cards, index)
        self._update_panel(cards, index)

    def _fill_nav(self, doc, cards, index, dark) -> None:
        self._filling = True
        clear(self.nav)
        cache = self.window.image_cache
        for i in range(len(cards)):
            thumb = CardArea(self.session.images, cache, margin=0, radius=8)
            thumb.set_size_request(84, 150)
            thumb.show(doc, cards, i, dark)
            thumb.set_can_target(False)
            num = label(str(i + 1), "dim-label", "caption", "numeric", xalign=1.0, valign=Gtk.Align.START)
            num.set_size_request(18, -1)
            box = hbox(num, thumb, spacing=6, margin_top=4, margin_bottom=4, margin_end=6)
            row = Gtk.ListBoxRow(child=box)
            row.index = i
            title = G.card_title(doc, cards[i])
            row.set_tooltip_text(title or f"Card {i + 1}")
            menu = Gtk.GestureClick(button=Gdk.BUTTON_SECONDARY)
            menu.connect("pressed", lambda g, n, x, y, i=i, r=row: self._context_menu(r, i, x, y))
            row.add_controller(menu)
            if self.session.editing:
                drag = Gtk.DragSource(actions=Gdk.DragAction.MOVE)
                drag.connect("prepare", lambda *_a, i=i: Gdk.ContentProvider.new_for_value(f"{DRAG_PREFIX}{i}"))
                row.add_controller(drag)
                drop = Gtk.DropTarget.new(GObject.TYPE_STRING, Gdk.DragAction.MOVE)
                drop.connect("drop", lambda _t, value, x, y, i=i: self._dropped(value, i))
                row.add_controller(drop)
            self.nav.append(row)
            if i == index:
                self.nav.select_row(row)
        self._filling = False

    def _row_selected(self, _lb, row) -> None:
        if self._filling or row is None:
            return
        if row.index != self.session.current_card_index:
            idle(self.session.select_card, row.index)

    def _dropped(self, value, index: int) -> bool:
        if not isinstance(value, str) or not value.startswith(DRAG_PREFIX):
            return False
        start = int(value[len(DRAG_PREFIX):])
        if start == index:
            return False
        idle(self.session.move_card_to, start, index)
        return True

    def _context_menu(self, row, index: int, x: float, y: float) -> None:
        self.session.selected_card = index
        menu = Gio.Menu()
        if self.session.editing:
            a = Gio.Menu()
            a.append("New Card After", "win.insert-new")
            a.append("Duplicate", "win.duplicate-card")
            menu.append_section(None, a)
            b = Gio.Menu()
            b.append("Move Up", "win.item-up")
            b.append("Move Down", "win.item-down")
            menu.append_section(None, b)
            c = Gio.Menu()
            c.append("Delete Card", "win.item-delete")
            menu.append_section(None, c)
        else:
            menu.append("Play from This Card", "win.play-current")
        pop = Gtk.PopoverMenu.new_from_model(menu)
        pop.set_parent(row)
        pop.set_has_arrow(False)
        r = Gdk.Rectangle()
        r.x, r.y, r.width, r.height = int(x), int(y), 1, 1
        pop.set_pointing_to(r)
        pop.connect("closed", lambda p: idle(p.unparent))
        self.window.refresh_actions()
        pop.popup()

    def _fill_notes(self, cards, index) -> None:
        s = self.session
        self.notes.set_visible(s.show_notes and bool(cards))
        if not self.notes.get_visible():
            return
        clear(self.notes_box)
        self.notes_box.append(label("Presenter Notes", "caption-heading", "dim-label"))
        notes = cards[index].notes
        if notes:
            ctx = RenderCtx(family=U.FONT_FAMILIES.get(s.doc.font(), "Sans"), zoom=0.9, images=s.images,
                            cache=self.window.image_cache, on_link=self.window.follow_link)
            self.notes_box.append(blocks_box(notes, ctx, 8))
        else:
            self.notes_box.append(label("Add a :::notes block to this card’s Markdown." if s.editing
                                        else "This card has no notes.", "dim-label"))

    def _stage_key(self, _ctl, keyval, _code, state) -> bool:
        if state & Gtk.accelerator_get_default_mod_mask():
            return False
        if keyval in (Gdk.KEY_Left, Gdk.KEY_Up, Gdk.KEY_Page_Up):
            self.session.show_card(-1)
            return True
        if keyval in (Gdk.KEY_Right, Gdk.KEY_Down, Gdk.KEY_Page_Down, Gdk.KEY_space):
            self.session.show_card(1)
            return True
        if keyval == Gdk.KEY_Home:
            self.session.select_card(0)
            return True
        if keyval == Gdk.KEY_End:
            self.session.select_card(len(self.session.cards) - 1)
            return True
        return False

    # --- the editor panel ----------------------------------------------------------------------------

    def _update_panel(self, cards, index) -> None:
        s = self.session
        if not s.editing or not cards:
            if self._panel is not None:
                self._panel.close()
                self.panel_slot.remove(self._panel)
                self._panel = None
            return
        if self._panel is not None and self._panel.index != index:
            self._panel.close()
            self.panel_slot.remove(self._panel)
            self._panel = None
        if self._panel is None:
            self._panel = CardEditorPanel(self.window, s, index)
            self.panel_slot.append(self._panel)
        self._panel.refresh(cards[index])


class CardEditorPanel(Gtk.Box):
    """The current card's settings and Markdown, beside the stage while
    editing. Typing updates the card after a short pause, as one undoable change."""

    def __init__(self, window, session: DocSession, index: int):
        super().__init__(orientation=Gtk.Orientation.VERTICAL)
        self.window = window
        self.session = session
        self.index = index
        self.set_size_request(380, -1)
        self.set_hexpand(False)
        self.add_css_class("view")
        self._quiet = False
        self.title = label(f"Card {index + 1}", "heading", hexpand=True)
        self.layout = Gtk.DropDown.new_from_strings([layout_name(x) for x in G.LAYOUTS])
        self.layout.set_tooltip_text("Layout")
        self.layout.connect("notify::selected", self._layout_changed)
        self.background = Gtk.MenuButton(icon_name="applications-graphics-symbolic", tooltip_text="Background")
        self.background.set_always_show_arrow(True)
        head = hbox(self.title, self.layout, self.background, spacing=8, margin_start=12, margin_end=12,
                    margin_top=8, margin_bottom=8)
        doc = session.doc
        family = U.FONT_FAMILIES.get(doc.font(), "Sans")
        card = G.cards(doc)[index]
        self.editor = MarkdownEditor(G.body_edit_text(doc, card), family, 14, on_change=self._typed,
                                     debounce_ms=450)
        self.editor.set_vexpand(True)
        scroller = Gtk.ScrolledWindow(child=self.editor, hscrollbar_policy=Gtk.PolicyType.NEVER, vexpand=True)
        hint = label("Markdown. A :::box{x=… y=… w=… h=…} block places text freely on the 360 × 640 card; "
                     "a :::notes block holds presenter notes.", "dim-label", "caption", wrap=True,
                     margin_start=10, margin_end=10, margin_top=8, margin_bottom=10)
        # A wrapping label asks for its whole text on one line as its natural width; cap it.
        hint.set_max_width_chars(48)
        for w in (head, Gtk.Separator(), scroller, Gtk.Separator(), hint):
            self.append(w)
        session.pending_commit = self.editor.flush
        self.refresh(card)

    def _typed(self, text: str) -> None:
        self.session.replace_card_body(self.index, text)
        self.session.pending_commit = self.editor.flush

    def _layout_changed(self, *_a) -> None:
        if self._quiet:
            return
        layout = G.LAYOUTS[self.layout.get_selected()]
        idle(self.session.set_card_attribute, "layout", layout)

    def refresh(self, card: G.Card) -> None:
        self._quiet = True
        self.title.set_text(f"Card {self.index + 1}")
        if card.layout in G.LAYOUTS:
            self.layout.set_selected(G.LAYOUTS.index(card.layout))
        menu = Gio.Menu()
        colours = Gio.Menu()
        for token in G.BACKGROUNDS:
            mark = "✓ " if card.background == token else ""
            colours.append(mark + background_name(token), f"win.card-background::{token}")
        menu.append_section(None, colours)
        img = Gio.Menu()
        img.append(("✓ " if card.background.startswith("image:") else "") + "Image…", "win.card-background-image")
        menu.append_section(None, img)
        self.background.set_menu_model(menu)
        self.background.set_label(background_name(card.background))
        body = G.body_edit_text(self.session.doc, card)
        # Only when the card changed elsewhere (undo, the inspector): not to take
        # away a blank line just typed, which the card's text doesn't keep.
        if not self.editor.has_pending and self.editor.get_text().strip("\n") != body:
            self.editor.set_text(body)
        self.session.pending_commit = self.editor.flush
        self._quiet = False

    def close(self) -> None:
        """Session actions commit the editor (pending_commit) before they change
        cards, so anything left is discarded with the panel."""
        self.editor.cancel()
