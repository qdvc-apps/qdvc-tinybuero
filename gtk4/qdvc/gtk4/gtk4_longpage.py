"""A longpage (or a Markdown file): the outline of headings in a sidebar and
the page in one readable column, like a well-made web page (a port of the
macOS LongpageView). While editing, clicking a block opens its Markdown in
place; blocks can be dragged onto one another to move them, and have a
context menu."""

from __future__ import annotations

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
gi.require_version("Graphene", "1.0")
from gi.repository import Adw, Gdk, GObject, Graphene, Gtk  # noqa: E402

from .. import outline as O  # noqa: E402
from .. import ui_prefs as U  # noqa: E402
from ..session import BLOCK_TEMPLATES, TEMPLATE_TEXTS, DocSession  # noqa: E402
from .gtk4_editor import MarkdownEditor  # noqa: E402
from .gtk4_render import RenderCtx, block_widget  # noqa: E402
from .gtk4_widgets import (attrs, button, clear, grow_with_text, hbox, idle, label, page_scroller,  # noqa: E402
                           timeout, vbox)

DRAG_PREFIX = "tinybuero-block:"


class LongpageView(Gtk.Box):
    def __init__(self, window, session: DocSession):
        super().__init__(orientation=Gtk.Orientation.VERTICAL)
        self.window = window
        self.session = session
        self._editor: MarkdownEditor | None = None
        self._editor_box: Gtk.Widget | None = None
        self._editor_index: int | None = None
        self._rows: list[Gtk.Widget] = []

        self.outline = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE)
        self.outline.add_css_class("navigation-sidebar")
        self.outline.connect("row-activated", self._outline_activated)
        side = Gtk.ScrolledWindow(child=self.outline, hscrollbar_policy=Gtk.PolicyType.NEVER, vexpand=True)
        side_page = vbox(label("Outline", "heading", margin_start=12, margin_top=12, margin_bottom=6), side,
                         spacing=0)

        self.page = vbox(spacing=14, margin_top=40, margin_bottom=56, margin_start=48, margin_end=48)
        self.clamp = Adw.Clamp(child=self.page, maximum_size=720, tightening_threshold=600)
        self.scroller = page_scroller(self.clamp, vexpand=True, hexpand=True)
        self.scroller.add_css_class("doc-page")
        self.split = Adw.OverlaySplitView(sidebar=side_page, content=self.scroller, min_sidebar_width=170,
                                          max_sidebar_width=300, sidebar_width_fraction=0.22)
        self.append(self.split)

    # --- building ----------------------------------------------------------------------------------

    def ctx(self, editing: bool) -> RenderCtx:
        s = self.session
        return RenderCtx(family=U.FONT_FAMILIES.get(s.doc.font(), "Sans"), zoom=s.zoom, images=s.images,
                         cache=self.window.image_cache, on_link=self.window.follow_link,
                         selectable=not editing, clickable_links=not editing)

    def rebuild(self) -> None:
        s = self.session
        doc = s.doc
        adj = self.scroller.get_vadjustment()
        keep = adj.get_value()
        self._fill_outline(doc)
        self.clamp.set_maximum_size(int(720 * s.zoom))
        self.page.set_spacing(int(14 * s.zoom))
        # An open editor survives a rebuild (its typing hasn't been applied yet).
        editor_box = self._editor_box if (s.editing and s.active_block is not None
                                          and s.active_block == self._editor_index) else None
        clear(self.page)
        self._rows = []
        if editor_box is None:
            self._drop_editor()
        if not doc.blocks:
            self.page.append(self._empty())
        for i, b in enumerate(doc.blocks):
            if s.editing and s.active_block == i:
                row = editor_box or self._open_editor(i)
            elif s.editing:
                row = self._editable_row(i, b.block)
            else:
                row = block_widget(b.block, self.ctx(False))
            self._rows.append(row)
            self.page.append(row)
        if s.editing and doc.blocks:
            add = Gtk.MenuButton(label="Add", icon_name="list-add-symbolic", halign=Gtk.Align.START,
                                 menu_model=self.window.insert_menu(), tooltip_text="Add a block")
            add.add_css_class("flat")
            add.set_margin_top(8)
            self.page.append(add)
        target = s.scroll_target
        s.scroll_target = None
        if target is not None:
            self.scroll_to_block(target)
        else:
            idle(adj.set_value, keep)

    def _fill_outline(self, doc) -> None:
        clear(self.outline)
        entries = O.longpage(doc)
        if not entries:
            row = Gtk.ListBoxRow(activatable=False, selectable=False)
            row.set_child(label("Headings appear here.", "dim-label", margin_start=12, margin_top=6))
            self.outline.append(row)
        for e in entries:
            lab = label(e.title, ellipsize=True, margin_start=6 + (e.level - 1) * 14, margin_top=3, margin_bottom=3)
            if e.level == 1:
                lab.add_css_class("heading")
            row = Gtk.ListBoxRow(child=lab)
            row.target = e.target
            self.outline.append(row)

    def _outline_activated(self, _lb, row) -> None:
        target = getattr(row, "target", None)
        if target is not None:
            self.session.selected_block = target
            self.scroll_to_block(target)
            if self.session.editing:
                self.rebuild()

    def _empty(self) -> Gtk.Widget:
        box = vbox(label("This page is empty.", "dim-label", xalign=0.5), spacing=12, margin_top=60)
        if self.session.editing:
            add = Gtk.MenuButton(label="Add a Block", menu_model=self.window.insert_menu(), halign=Gtk.Align.CENTER)
            box.append(add)
        elif self.session.can_edit:
            box.append(button("Edit", lambda: self.window.activate_action("win.edit", None), "pill",
                              halign=Gtk.Align.CENTER))
        return box

    # --- edit mode ---------------------------------------------------------------------------------

    def _editable_row(self, index: int, block) -> Gtk.Widget:
        s = self.session
        ctx = self.ctx(True)
        ctx.on_task = lambda item, i=index: s.toggle_task(i, item)
        content = block_widget(block, ctx)
        content.set_can_target(True)
        row = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        row.add_css_class("block")
        row.add_css_class("editable")
        if s.selected_block == index:
            row.add_css_class("selected")
        row.append(content)
        row.set_tooltip_text("Click to edit; drag to move")

        click = Gtk.GestureClick(button=Gdk.BUTTON_PRIMARY)
        click.connect("released", lambda g, n, x, y, i=index, r=row: self._clicked(g, i, r, x, y))
        row.add_controller(click)

        menu = Gtk.GestureClick(button=Gdk.BUTTON_SECONDARY)
        menu.connect("pressed", lambda g, n, x, y, i=index, r=row: self._context_menu(r, i, x, y))
        row.add_controller(menu)

        drag = Gtk.DragSource(actions=Gdk.DragAction.MOVE)
        drag.connect("prepare", lambda *_a, i=index: Gdk.ContentProvider.new_for_value(f"{DRAG_PREFIX}{i}"))
        row.add_controller(drag)
        drop = Gtk.DropTarget.new(GObject.TYPE_STRING, Gdk.DragAction.MOVE)
        drop.connect("drop", lambda _t, value, x, y, i=index: self._dropped(value, i))
        drop.connect("enter", lambda *_a, r=row: (r.add_css_class("drop-target"), Gdk.DragAction.MOVE)[1])
        drop.connect("leave", lambda *_a, r=row: r.remove_css_class("drop-target"))
        row.add_controller(drop)
        return row

    def _clicked(self, gesture, index: int, row, x: float, y: float) -> None:
        # A click on a checklist box ticks it; it doesn't also open the block.
        hit = row.pick(x, y, Gtk.PickFlags.DEFAULT)
        while hit is not None and hit is not row:
            if isinstance(hit, Gtk.CheckButton):
                return
            hit = hit.get_parent()
        gesture.set_state(Gtk.EventSequenceState.CLAIMED)
        # Rebuilding destroys the row; not from inside its own gesture's handler.
        idle(self.session.begin_block_edit, index)

    def _dropped(self, value, index: int) -> bool:
        if not isinstance(value, str) or not value.startswith(DRAG_PREFIX):
            return False
        try:
            start = int(value[len(DRAG_PREFIX):])
        except ValueError:
            return False
        if start == index:
            return False
        idle(self.session.move_block_to, start, index)
        return True

    def _context_menu(self, row: Gtk.Widget, index: int, x: float, y: float) -> None:
        s = self.session
        s.selected_block = index
        menu = self.window.block_menu(index, len(s.doc.blocks))
        pop = Gtk.PopoverMenu.new_from_model(menu)
        pop.set_parent(row)
        pop.set_has_arrow(False)
        rect = Gdk.Rectangle()
        rect.x, rect.y, rect.width, rect.height = int(x), int(y), 1, 1
        pop.set_pointing_to(rect)
        pop.connect("closed", lambda p: idle(p.unparent))
        pop.popup()

    def _open_editor(self, index: int) -> Gtk.Widget:
        s = self.session
        doc = s.doc
        initial = doc.block_edit_text(index)
        family = U.FONT_FAMILIES.get(doc.font(), "Sans")
        editor = MarkdownEditor(initial, family, 15 * s.zoom, on_finish=self.finish_editor)
        done = Gtk.LinkButton(label="Done")
        done.connect("activate-link", lambda *_a: (self.finish_editor(), True)[1])
        hint = label("Markdown · Esc or Ctrl+Return to finish", "dim-label", "caption", hexpand=True)
        frame = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        frame.add_css_class("block-editor")
        frame.append(grow_with_text(editor))
        box = vbox(frame, hbox(hint, done), spacing=2)
        self._editor = editor
        self._editor_box = box
        self._editor_index = index
        s.pending_commit = lambda e=editor, i=index: self.session.replace_block(i, e.get_text())
        if initial in TEMPLATE_TEXTS:
            editor.select_all_text()
            idle(editor.grab_focus)
        else:
            editor.focus_end()
        return box

    def _drop_editor(self) -> None:
        self._editor = None
        self._editor_box = None
        self._editor_index = None

    def finish_editor(self) -> None:
        self.session.finish_block_edit()

    # --- scrolling -----------------------------------------------------------------------------------

    def scroll_to_block(self, index: int, attempt: int = 0) -> None:
        def go():
            if not 0 <= index < len(self._rows):
                return
            row = self._rows[index]
            if row.get_height() == 0 and attempt < 10:
                self.scroll_to_block(index, attempt + 1)
                return
            ok, pt = row.compute_point(self.clamp, Graphene.Point().init(0, 0))
            if ok:
                self.scroller.get_vadjustment().set_value(max(0, pt.y - 16))
        timeout(30, go)


def insert_menu_items(menu, action: str = "win.insert-template") -> None:
    """The longpage Insert menu (templates, separators where the macOS menu has them)."""
    from gi.repository import Gio
    from ..session import TEMPLATE_BREAKS
    section = Gio.Menu()
    for t in BLOCK_TEMPLATES:
        item = Gio.MenuItem.new(t.title, f"{action}::{t.key}")
        section.append_item(item)
        if t.key in TEMPLATE_BREAKS:
            menu.append_section(None, section)
            section = Gio.Menu()
    menu.append_section(None, section)


__all__ = ["LongpageView", "insert_menu_items", "attrs"]
