"""A document's window (the macOS DocumentWindow and the menu bar's
document commands): the viewer for its type, the header bar with Edit and
Done, the inspector, and the banners that say when it is being edited or
can't be. The app becomes Longpages, Glidedecks or Flipfiles depending on
the document (D31).

Read first, edit on purpose (CONCEPT §3.3): a document opens for reading.
Edit turns on editing, which the header bar shows in the type's colour;
Done writes the file and goes back to reading. While editing, the text is
kept as a crash-recovery draft; the file itself is written on Done, when the
window closes and when the app quits.
"""

from __future__ import annotations

import os

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gdk, Gio, GLib, Gtk  # noqa: E402

from .. import APP_ID  # noqa: E402
from .. import document as Doc  # noqa: E402
from .. import flipfile as F  # noqa: E402
from .. import glidedeck as G  # noqa: E402
from .. import links as L  # noqa: E402
from .. import outline as O  # noqa: E402
from ..drafts import Draft, key_for  # noqa: E402
from ..fileio import read_document, write_document  # noqa: E402
from ..session import BLOCK_TEMPLATES, DocSession, layout_name, template, type_name  # noqa: E402
from .gtk4_flipfile import FlipfileView  # noqa: E402
from .gtk4_glidedeck import GlidedeckView  # noqa: E402
from .gtk4_images import ImageError, prepare  # noqa: E402
from .gtk4_inspector import Inspector  # noqa: E402
from .gtk4_longpage import LongpageView, insert_menu_items  # noqa: E402
from .gtk4_presenter import Presenter  # noqa: E402
from .gtk4_source import SourceView  # noqa: E402
from .gtk4_widgets import (ImageCache, alert, choose_files, choose_save_path, image_filters, open_file,  # noqa: E402
                           open_uri, show_in_folder, timeout, unselect_initial_focus)

DRAFT_DELAY_MS = 800
TYPE_ICONS = {"longpage": "longpages", "glidedeck": "glidedecks", "flipfile": "flipfiles"}


class DocumentWindow(Adw.ApplicationWindow):
    def __init__(self, app, session: DocSession):
        super().__init__(application=app)
        self.app = app
        self.config = app.config
        self.session = session
        self.image_cache = ImageCache()
        self._rebuild_queued = False
        self._draft_timer = 0
        self._monitor = None
        self._closing = False
        self.draft_key = key_for(session.path)
        w = self.config.get("window") or {}
        self.set_default_size(int(w.get("width", 1100)), int(w.get("height", 760)))
        self.add_css_class(f"type-{session.shown_as}")
        self._restore_view()

        # --- header bar ------------------------------------------------------------------------------
        self.header = Adw.HeaderBar()
        self.header.add_css_class("doc-header")
        self.title_widget = Adw.WindowTitle()
        self.header.set_title_widget(self.title_widget)
        icon = Gtk.Image(icon_name=f"{APP_ID}-{TYPE_ICONS.get(session.shown_as, 'longpages')}", pixel_size=22)
        icon.set_tooltip_text(type_name(session.shown_as))
        self.header.pack_start(icon)
        if session.shown_as == Doc.GLIDEDECK:
            play = Gtk.Button(icon_name="media-playback-start-symbolic", tooltip_text="Play from this card (Shift+F5)",
                              action_name="win.play-current")
            self.header.pack_start(play)
        elif session.shown_as == Doc.FLIPFILE:
            cards = Gtk.ToggleButton(icon_name="contact-new-symbolic", tooltip_text="Records as cards (Ctrl+1)")
            table = Gtk.ToggleButton(icon_name="view-grid-symbolic", tooltip_text="Records as a table (Ctrl+2)",
                                     group=cards)
            cards.connect("toggled", lambda b: b.get_active() and self.set_record_mode("cards"))
            table.connect("toggled", lambda b: b.get_active() and self.set_record_mode("table"))
            self.mode_buttons = {"cards": cards, "table": table}
            box = Gtk.Box()
            box.add_css_class("linked")
            box.append(cards)
            box.append(table)
            self.header.pack_start(box)

        menu = Gtk.MenuButton(icon_name="open-menu-symbolic", menu_model=self._main_menu(), tooltip_text="Main Menu",
                              primary=True)
        self.header.pack_end(menu)
        self.inspector_button = Gtk.ToggleButton(icon_name="sidebar-show-right-symbolic",
                                                 tooltip_text="Inspector (F9)", action_name="win.inspector")
        self.header.pack_end(self.inspector_button)
        self.edit_button = Gtk.Button(child=Adw.ButtonContent(label="Edit", icon_name="document-edit-symbolic"),
                                      action_name="win.edit")
        self.header.pack_end(self.edit_button)
        self.insert_button = Gtk.MenuButton(icon_name="list-add-symbolic", tooltip_text="Insert",
                                            menu_model=self.insert_menu())
        self.header.pack_end(self.insert_button)

        # --- banners ---------------------------------------------------------------------------------
        self.editing_banner = Adw.Banner(title="Editing. The file is written when you choose Done.",
                                         button_label="Discard Changes…", action_name="win.discard")
        self.editing_banner.add_css_class("editing-banner")
        self.readonly_banner = Adw.Banner()
        self.readonly_banner.connect("button-clicked", lambda *_a: self.activate_action("win.save-copy", None))
        self.images_banner = Adw.Banner()
        self.disk_banner = Adw.Banner(title="This file was changed by another program while you were editing.",
                                      button_label="Choose…")
        self.disk_banner.connect("button-clicked", lambda *_a: self._ask_disk_change())

        # --- content ---------------------------------------------------------------------------------
        if session.shown_as == Doc.GLIDEDECK:
            self.view = GlidedeckView(self, session)
        elif session.shown_as == Doc.FLIPFILE:
            self.view = FlipfileView(self, session)
        else:
            self.view = LongpageView(self, session)
        self.source = SourceView(session)
        self.stack = Gtk.Stack(transition_type=Gtk.StackTransitionType.CROSSFADE)
        self.stack.add_named(self.view, "view")
        self.stack.add_named(self.source, "source")
        self.inspector = Inspector(self, session)
        self.split = Adw.OverlaySplitView(content=self.stack, sidebar=self.inspector,
                                          sidebar_position=Gtk.PackType.END, show_sidebar=session.show_inspector,
                                          min_sidebar_width=280, max_sidebar_width=380)
        self.split.connect("notify::show-sidebar", self._sidebar_toggled)
        toolbar = Adw.ToolbarView(content=self.split)
        toolbar.add_top_bar(self.header)
        for b in (self.editing_banner, self.readonly_banner, self.images_banner, self.disk_banner):
            toolbar.add_top_bar(b)
        self.toasts = Adw.ToastOverlay(child=toolbar)
        self.set_content(self.toasts)

        self._install_actions()
        keys = Gtk.EventControllerKey()
        keys.connect("key-pressed", self._key)  # bubble phase: text views handle their own undo first
        self.add_controller(keys)
        drop = Gtk.DropTarget.new(Gdk.FileList, Gdk.DragAction.COPY)
        drop.connect("drop", self._files_dropped)
        self.add_controller(drop)
        self.connect("close-request", self._close_request)
        self._dark_handler = Adw.StyleManager.get_default().connect("notify::dark",
                                                                    lambda *_a: self.queue_rebuild())

        session.connect(self._changed)
        self.connect("map", lambda *_a: unselect_initial_focus(self))
        self._watch()
        self._refresh_chrome()
        self.rebuild()

    # --- state ---------------------------------------------------------------------------------------

    def _restore_view(self) -> None:
        s = self.session
        v = self.config.view(s.path)
        s.zoom = float(self.config.get("default_zoom") or 1.0)
        if isinstance(v.get("card"), int):
            s.selected_card = v["card"]
        if v.get("mode") in ("cards", "table"):
            s.record_mode = v["mode"]
        if isinstance(v.get("record"), str):
            s.selected_record = v["record"]
        s.show_notes = bool(v.get("notes", False))

    def _save_view(self) -> None:
        s = self.session
        if not s.path:
            return
        self.config.set_view(s.path, card=s.current_card_index, mode=s.record_mode, notes=s.show_notes,
                             record=s.selected_record)

    def _changed(self, what: str) -> None:
        if what == "text" and self.session.editing:
            self._schedule_draft()
        if what in ("mode", "text", "view"):
            self._refresh_chrome()
        self.queue_rebuild()

    def queue_rebuild(self) -> None:
        if self._rebuild_queued:
            return
        self._rebuild_queued = True

        def run():
            self._rebuild_queued = False
            self.rebuild()
            return False
        GLib.idle_add(run)

    def rebuild(self) -> None:
        s = self.session
        self.image_cache.sync(s.images)
        self.stack.set_visible_child_name("source" if s.show_source else "view")
        if s.show_source:
            self.source.rebuild()
        else:
            self.view.rebuild()
        if self.split.get_show_sidebar():
            self.inspector.rebuild()
        self.refresh_actions()

    def _refresh_chrome(self) -> None:
        s = self.session
        if s.editing:
            self.add_css_class("editing")
        else:
            self.remove_css_class("editing")
        self.title_widget.set_title(s.title)
        if s.editing:
            sub = "Editing"
        elif not s.can_write:
            sub = "Read-Only"
        else:
            sub = type_name(s.kind)
        self.title_widget.set_subtitle(sub)
        self.set_title(f"{s.title} – TinyBüro")
        content = self.edit_button.get_child()
        if s.editing:
            content.set_label("Done")
            content.set_icon_name("object-select-symbolic")
            self.edit_button.add_css_class("done")
            self.edit_button.set_tooltip_text("Save and stop editing (Ctrl+E)")
        else:
            content.set_label("Edit")
            content.set_icon_name("document-edit-symbolic")
            self.edit_button.remove_css_class("done")
            self.edit_button.set_tooltip_text("Edit this document (Ctrl+E)" if s.can_edit
                                              else (s.read_only_reason or "This document is read-only"))
        self.insert_button.set_visible(s.editing and s.kind != Doc.CSV)
        self.editing_banner.set_revealed(s.editing)
        if s.read_only_reason and not s.editing:
            self.readonly_banner.set_title(s.read_only_reason)
            self.readonly_banner.set_button_label("Save as Flipfile…" if s.kind == Doc.CSV else "Save a Copy…")
            self.readonly_banner.set_revealed(True)
        else:
            self.readonly_banner.set_revealed(False)
        state = s.images.state
        refs = "image:" in s.text
        if state == "unreadable":
            self.images_banner.set_title("This document’s images file couldn’t be read, so its images show as "
                                         "placeholders.")
            self.images_banner.set_revealed(True)
        elif state == "unreachable" and refs:
            self.images_banner.set_title("This document was opened without access to its folder, so its images "
                                         "can’t be shown. Allow TinyBüro to read your home folder in Flatseal, or "
                                         "open a copy that is in your home folder.")
            self.images_banner.set_revealed(True)
        else:
            self.images_banner.set_revealed(False)
        if hasattr(self, "mode_buttons"):
            self.mode_buttons[s.record_mode].set_active(True)

    # --- actions -----------------------------------------------------------------------------------

    def _install_actions(self) -> None:
        simple = {
            "edit": self.toggle_editing, "discard": self.discard, "save-copy": self.save_copy,
            "close": self.close, "inspector": self.toggle_inspector, "source": self.toggle_source,
            "notes": self.toggle_notes, "view-cards": lambda: self.set_record_mode("cards"),
            "view-table": lambda: self.set_record_mode("table"), "find": self.find,
            "zoom-in": lambda: self.zoom(1.15), "zoom-out": lambda: self.zoom(1 / 1.15),
            "zoom-reset": lambda: self.zoom(None), "insert-new": self.insert_new,
            "item-up": lambda: self.move_item(-1), "item-down": lambda: self.move_item(1),
            "item-delete": self.delete_item, "previous-card": lambda: self.session.show_card(-1),
            "next-card": lambda: self.session.show_card(1), "play": lambda: self.play(0),
            "play-current": lambda: self.play(self.session.current_card_index),
            "insert-image": self.insert_images, "duplicate-card": self.session.duplicate_card,
            "card-background-image": self.card_background_image, "clean-up-images": self.clean_up_images,
            "show-in-folder": lambda: self.session.path and show_in_folder(self, self.session.path),
            "undo": self.session.undo, "redo": self.session.redo,
            "edit-block": lambda: self._edit_selected_block(),
        }
        for name, fn in simple.items():
            a = Gio.SimpleAction.new(name, None)
            a.connect("activate", lambda _a, _p, fn=fn: fn())
            self.add_action(a)
        param = {
            "insert-template": self._insert_template, "new-card": lambda layout: self.session.add_card(layout),
            "card-background": lambda token: self.session.set_card_attribute(
                "background", None if token == "surface" else token),
            "insert-after": self._insert_after,
        }
        for name, fn in param.items():
            a = Gio.SimpleAction.new(name, GLib.VariantType.new("s"))
            a.connect("activate", lambda _a, p, fn=fn: fn(p.get_string()))
            self.add_action(a)

    def refresh_actions(self) -> None:
        s = self.session
        kind = s.shown_as
        ed = s.editing
        enabled = {
            "edit": s.can_edit, "discard": ed, "save-copy": True, "inspector": True, "source": True,
            "notes": kind == Doc.GLIDEDECK, "view-cards": kind == Doc.FLIPFILE, "view-table": kind == Doc.FLIPFILE,
            "find": kind == Doc.FLIPFILE, "insert-new": ed and s.kind != Doc.CSV,
            "item-up": ed and kind != Doc.FLIPFILE, "item-down": ed and kind != Doc.FLIPFILE,
            "item-delete": ed, "previous-card": kind == Doc.GLIDEDECK, "next-card": kind == Doc.GLIDEDECK,
            "play": kind == Doc.GLIDEDECK and bool(s.cards), "play-current": kind == Doc.GLIDEDECK and bool(s.cards),
            "insert-image": ed and kind != Doc.FLIPFILE, "duplicate-card": ed and kind == Doc.GLIDEDECK,
            "card-background-image": ed and kind == Doc.GLIDEDECK, "clean-up-images": ed and bool(s.path),
            "show-in-folder": bool(s.path), "undo": s.can_undo(), "redo": s.can_redo(),
            "insert-template": ed and kind == Doc.LONGPAGE, "new-card": ed and kind == Doc.GLIDEDECK,
            "card-background": ed and kind == Doc.GLIDEDECK, "insert-after": ed and kind == Doc.LONGPAGE,
            "edit-block": ed and kind == Doc.LONGPAGE,
        }
        for name, on in enabled.items():
            a = self.lookup_action(name)
            if a is not None:
                a.set_enabled(bool(on))
        self.inspector_button.set_active(self.split.get_show_sidebar())

    def _key(self, _ctl, keyval, _code, state) -> bool:
        mods = state & Gtk.accelerator_get_default_mod_mask()
        ctrl = Gdk.ModifierType.CONTROL_MASK
        shift = Gdk.ModifierType.SHIFT_MASK
        k = Gdk.keyval_to_lower(keyval)
        if mods == ctrl and k == Gdk.KEY_z:
            return self.session.undo()
        if (mods == ctrl | shift and k == Gdk.KEY_z) or (mods == ctrl and k == Gdk.KEY_y):
            return self.session.redo()
        return False

    # --- menus ---------------------------------------------------------------------------------------

    def _main_menu(self) -> Gio.Menu:
        m = Gio.Menu()
        new = Gio.Menu()
        new.append("New Document…", "app.new")
        new.append("Open…", "app.open")
        m.append_section(None, new)
        doc = Gio.Menu()
        doc.append("Save a Copy…", "win.save-copy")
        doc.append("Show in Files", "win.show-in-folder")
        doc.append("Clean Up Images…", "win.clean-up-images")
        m.append_section(None, doc)
        view = Gio.Menu()
        view.append("Markdown Source", "win.source")
        if self.session.shown_as == Doc.GLIDEDECK:
            view.append("Presenter Notes", "win.notes")
            view.append("Play from the First Card", "win.play")
        zoom = Gio.Menu()
        zoom.append("Zoom Out", "win.zoom-out")
        zoom.append("Actual Size", "win.zoom-reset")
        zoom.append("Zoom In", "win.zoom-in")
        view.append_section(None, zoom)
        m.append_section(None, view)
        app = Gio.Menu()
        app.append("Preferences", "app.preferences")
        app.append("Keyboard Shortcuts", "app.shortcuts")
        app.append("About TinyBüro", "app.about")
        m.append_section(None, app)
        return m

    def insert_menu(self) -> Gio.Menu:
        m = Gio.Menu()
        kind = self.session.shown_as
        if kind == Doc.GLIDEDECK:
            a = Gio.Menu()
            a.append("New Card", "win.insert-new")
            layouts = Gio.Menu()
            for layout in G.LAYOUTS:
                layouts.append(layout_name(layout), f"win.new-card::{layout}")
            a.append_submenu("New Card with Layout", layouts)
            a.append("Duplicate Card", "win.duplicate-card")
            m.append_section(None, a)
            b = Gio.Menu()
            b.append("Image…", "win.insert-image")
            m.append_section(None, b)
        elif kind == Doc.FLIPFILE:
            m.append("New Record", "win.insert-new")
        else:
            insert_menu_items(m)
            b = Gio.Menu()
            b.append("Image…", "win.insert-image")
            m.append_section(None, b)
        return m

    def block_menu(self, index: int, count: int) -> Gio.Menu:
        m = Gio.Menu()
        m.append("Edit", "win.edit-block")
        after = Gio.Menu()
        for t in BLOCK_TEMPLATES:
            after.append(t.title, f"win.insert-after::{index}|{t.key}")
        m.append_submenu("Insert After", after)
        mv = Gio.Menu()
        if index > 0:
            mv.append("Move Up", "win.item-up")
        if index < count - 1:
            mv.append("Move Down", "win.item-down")
        m.append_section(None, mv)
        d = Gio.Menu()
        d.append("Delete", "win.item-delete")
        m.append_section(None, d)
        return m

    # --- edit mode (CONCEPT §3.3) ------------------------------------------------------------------------

    def toggle_editing(self) -> None:
        if self.session.editing:
            self.done()
        elif self.session.start_editing():
            self._schedule_draft()

    def done(self, then=None) -> None:
        """Done: saves (asking where, for a new document), tidies the sidecar, back to reading."""
        s = self.session
        s.commit_open_editor()
        if not s.path:
            def chosen(path):
                if self._save_as(path):
                    s.end_editing()
                    self._drop_draft()
                    if then:
                        then()
            choose_save_path(self, "Save", s.suggested_name(), chosen)
            return
        try:
            s.save()
        except OSError as e:
            alert(self, "The document couldn’t be saved", str(e))
            return
        s.end_editing()
        self._drop_draft()
        if then:
            then()

    def _save_as(self, path: str) -> bool:
        s = self.session
        if Doc.kind_from_name(path) is None:
            path += "." + Doc.extension(s.kind)
        old_key = self.draft_key
        try:
            s.save_as(path)
        except OSError as e:
            alert(self, "The document couldn’t be saved", str(e))
            return False
        self.app.drafts.remove(old_key)
        self.draft_key = key_for(path)
        self.app.config.add_recent(path)
        self._watch()
        self._refresh_chrome()
        return True

    def discard(self) -> None:
        def answer(rid):
            if rid == "discard":
                self.session.discard_changes()
                self._drop_draft()
        alert(self, "Discard the changes made since you chose Edit?",
              "The document goes back to how it was when you chose Edit.",
              [("cancel", "Cancel", None), ("discard", "Discard Changes", "destructive")], answer, default="cancel")

    def _schedule_draft(self) -> None:
        if self._draft_timer:
            GLib.source_remove(self._draft_timer)

        def write():
            self._draft_timer = 0
            self.write_draft()
            return False
        self._draft_timer = GLib.timeout_add(DRAFT_DELAY_MS, write)

    def write_draft(self) -> None:
        s = self.session
        if s.editing and not s.untouched_new and (s.modified or not s.path):
            self.app.drafts.save(Draft(self.draft_key, s.path, s.kind, s.text, s.saved_text))

    def _drop_draft(self) -> None:
        if self._draft_timer:
            GLib.source_remove(self._draft_timer)
            self._draft_timer = 0
        self.app.drafts.remove(self.draft_key)

    # --- closing and quitting --------------------------------------------------------------------------

    def _close_request(self, *_a) -> bool:
        if self._closing:
            return False
        s = self.session
        if Presenter.current is not None and Presenter.current.window is self:
            Presenter.current.stop()
        if s.editing:
            s.commit_open_editor()
            if s.path:
                # Leaving the document saves it, as Done does (CONCEPT §3.3).
                try:
                    s.save()
                except OSError as e:
                    alert(self, "The document couldn’t be saved", f"{e}\n\nIt is still open, with your changes.")
                    return True
                s.end_editing()
                self._drop_draft()
            elif s.untouched_new:
                s.discard_changes()
                self._drop_draft()
            else:
                self._ask_save_new()
                return True
        self._finish_close()
        return False

    def _ask_save_new(self) -> None:
        def answer(rid):
            if rid == "save":
                self.done(then=self._really_close)
            elif rid == "discard":
                self.session.discard_changes()
                self._drop_draft()
                self._really_close()
        alert(self, f"Save “{self.session.title}”?", "This new document hasn’t been saved yet.",
              [("cancel", "Cancel", None), ("discard", "Discard", "destructive"), ("save", "Save…", "suggested")],
              answer, default="save")

    def _really_close(self) -> None:
        self._finish_close()
        self._closing = True
        self.close()

    def _finish_close(self) -> None:
        self._save_view()
        if self._dark_handler:
            Adw.StyleManager.get_default().disconnect(self._dark_handler)
            self._dark_handler = 0
        if self._monitor is not None:
            self._monitor.cancel()
            self._monitor = None
        if not self.is_maximized():
            self.config.data["window"] = {"width": self.get_width(), "height": self.get_height()}
            self.config.save()

    def quit_quietly(self) -> None:
        """App › Quit (also the build script's restart): never asks. Saved
        documents being edited are saved; a new one keeps its draft and comes
        back at the next launch."""
        s = self.session
        s.commit_open_editor()
        if s.editing and s.path:
            try:
                s.save()
                s.end_editing()
                self._drop_draft()
            except OSError:
                self.write_draft()
        elif s.editing and not s.untouched_new:
            self.write_draft()
        self._finish_close()
        self._closing = True
        self.close()

    # --- the file on disk ----------------------------------------------------------------------------------

    def _watch(self) -> None:
        if self._monitor is not None:
            self._monitor.cancel()
            self._monitor = None
        if not self.session.path:
            return
        try:
            self._monitor = Gio.File.new_for_path(self.session.path).monitor_file(Gio.FileMonitorFlags.WATCH_MOVES,
                                                                                  None)
            self._monitor.set_rate_limit(500)
            self._monitor.connect("changed", self._file_changed)
        except GLib.Error:
            self._monitor = None

    def _file_changed(self, _m, _f, _other, event) -> None:
        if event not in (Gio.FileMonitorEvent.CHANGES_DONE_HINT, Gio.FileMonitorEvent.CREATED,
                         Gio.FileMonitorEvent.RENAMED, Gio.FileMonitorEvent.MOVED_IN,
                         Gio.FileMonitorEvent.CHANGED):
            return
        timeout(150, self._check_disk)

    def _check_disk(self) -> None:
        s = self.session
        try:
            text = read_document(s.path)
        except OSError:
            return
        if text == s.saved_text:
            return  # our own save, or nothing new
        if not s.editing:
            s.reload(text)
            s.images.load(s.path)
            self.toast("Reloaded: the file was changed by another program.")
        else:
            self._disk_text = text
            self.disk_banner.set_revealed(True)

    def _ask_disk_change(self) -> None:
        def answer(rid):
            self.disk_banner.set_revealed(False)
            text = getattr(self, "_disk_text", None)
            if rid == "disk" and text is not None:
                self.session.replace_with_disk(text)
                self.session.images.load(self.session.path)
            elif rid == "mine" and text is not None:
                self.session.saved_text = text  # Done will overwrite it with these changes
        alert(self, "Which version do you want to keep?",
              "The file was changed by another program (a sync service, or git pull, say) while you were "
              "editing it here.",
              [("mine", "Keep Editing Mine", None), ("disk", "Use the Version on Disk", "destructive")], answer,
              default="mine", close="mine")

    # --- view --------------------------------------------------------------------------------------------

    def toggle_inspector(self) -> None:
        self.split.set_show_sidebar(not self.split.get_show_sidebar())

    def _sidebar_toggled(self, *_a) -> None:
        self.session.show_inspector = self.split.get_show_sidebar()
        if self.session.show_inspector:
            self.inspector.rebuild()
        self.inspector_button.set_active(self.session.show_inspector)

    def toggle_source(self) -> None:
        s = self.session
        s.commit_open_editor()
        if s.show_source:
            self.source.editor.flush()
        s.active_block = None
        s.show_source = not s.show_source
        s.pending_commit = None
        self.queue_rebuild()

    def toggle_notes(self) -> None:
        self.session.show_notes = not self.session.show_notes
        self.queue_rebuild()

    def set_record_mode(self, mode: str) -> None:
        s = self.session
        if s.shown_as != Doc.FLIPFILE or s.record_mode == mode:
            return
        s.commit_open_editor()
        s.record_mode = mode
        self._refresh_chrome()
        self.queue_rebuild()

    def find(self) -> None:
        if isinstance(self.view, FlipfileView):
            self.view.focus_search()

    def zoom(self, factor: float | None) -> None:
        s = self.session
        s.commit_open_editor()
        s.zoom = 1.0 if factor is None else min(3.0, max(0.5, s.zoom * factor))
        self.queue_rebuild()

    def toast(self, text: str) -> None:
        self.toasts.add_toast(Adw.Toast(title=text, timeout=4))

    def confirm(self, heading: str, body: str, label: str, fn) -> None:
        alert(self, heading, body, [("cancel", "Cancel", None), ("ok", label, "destructive")],
              lambda rid: rid == "ok" and fn(), default="cancel")

    # --- inserting and arranging ------------------------------------------------------------------------

    def insert_new(self) -> None:
        s = self.session
        if s.shown_as == Doc.GLIDEDECK:
            s.add_card()
        elif s.shown_as == Doc.FLIPFILE:
            s.add_record()
        else:
            s.insert_block(template("paragraph").markdown)

    def _insert_template(self, key: str) -> None:
        t = template(key)
        self.session.insert_block(t.markdown, select=t.opens_editor)

    def _insert_after(self, arg: str) -> None:
        index, _, key = arg.partition("|")
        s = self.session
        s.commit_open_editor()
        s.active_block = None
        s.selected_block = int(index)
        self._insert_template(key)

    def _edit_selected_block(self) -> None:
        s = self.session
        if s.selected_block is not None:
            s.begin_block_edit(s.selected_block)

    def move_item(self, delta: int) -> None:
        s = self.session
        if s.shown_as == Doc.GLIDEDECK:
            s.move_card(delta)
        elif s.shown_as == Doc.LONGPAGE:
            s.move_block(delta)

    def delete_item(self) -> None:
        s = self.session
        if s.shown_as == Doc.GLIDEDECK:
            if s.cards:
                self.confirm(f"Delete card {s.current_card_index + 1}?", "Undo brings it back.", "Delete",
                             s.delete_card)
        elif s.shown_as == Doc.FLIPFILE:
            s.delete_record()
        else:
            s.delete_block()

    def play(self, index: int) -> None:
        s = self.session
        s.commit_open_editor()
        Presenter.start(self, s, index)

    # --- images ------------------------------------------------------------------------------------------

    def choose_images(self, callback) -> None:
        """Picks images, adds them to the sidecar and calls back with their entry names."""
        s = self.session
        if not s.editing:
            return
        if not s.path:
            alert(self, "Save the document before adding images",
                  "A document’s images are kept in a file next to it, so the document needs a place first.",
                  [("cancel", "Cancel", None), ("save", "Save…", "suggested")],
                  lambda rid: rid == "save" and choose_save_path(self, "Save", s.suggested_name(),
                                                                 lambda p: self._save_as(p)))
            return

        def chosen(paths):
            names = []
            for p in paths:
                try:
                    data, ext = prepare(p)
                    names.append(s.add_image(data, ext))
                except (ImageError, OSError) as e:
                    alert(self, f"“{os.path.basename(p)}” couldn’t be added", str(e))
            if names:
                self.image_cache.sync(s.images)
                callback(names)
        choose_files(self, "Insert Images", image_filters(), chosen)

    def insert_images(self) -> None:
        self.choose_images(self.session.insert_image_refs)

    def card_background_image(self) -> None:
        self.choose_images(lambda names: self.session.set_card_attribute("background", "image:" + names[0]))

    def clean_up_images(self) -> None:
        s = self.session
        unused = s.unused_images()
        if not unused:
            alert(self, "Every image in this document’s images file is in use.")
            return
        n = len(unused)
        self.confirm(f"Remove {n} image{'s' if n != 1 else ''} that this document doesn’t use?",
                     f"They are deleted from {Doc.sidecar_name(os.path.basename(s.path))}. This can’t be undone.",
                     "Remove", lambda: s.remove_images(unused))

    def _files_dropped(self, _t, value, _x, _y) -> bool:
        files = value.get_files() if hasattr(value, "get_files") else []
        paths = [f.get_path() for f in files if f.get_path()]
        docs = [p for p in paths if Doc.kind_from_name(p)]
        for p in docs:
            self.app.open_path(p)
        return bool(docs)

    # --- links ---------------------------------------------------------------------------------------------

    def follow_link(self, href: str) -> bool:
        """Web and mail addresses open in their apps; `#anchor` goes to a heading
        or card; a relative path opens that document beside this one (COMMON §4.6)."""
        s = self.session
        t = L.resolve(href, s.path)
        if t.kind == "uri":
            open_uri(self, t.value)
        elif t.kind == "anchor":
            self.go_to_anchor(t.value)
        elif t.kind == "document":
            self.app.open_path(t.value, anchor=t.anchor)
        elif t.kind == "file":
            open_file(self, t.value)
        elif t.kind == "missing":
            self.toast(f"“{os.path.basename(t.value)}” wasn’t found next to this document.")
        else:
            self.toast("Save the document first, so its links have a folder to start from.")
        return True

    def go_to_anchor(self, anchor: str) -> None:
        s = self.session
        if s.shown_as == Doc.GLIDEDECK:
            i = G.card_index(s.doc, anchor)
            if i is not None:
                s.select_card(i)
                return
        elif s.shown_as == Doc.LONGPAGE:
            b = O.heading_block(s.doc, anchor)
            if b is not None and isinstance(self.view, LongpageView):
                s.selected_block = b
                self.view.scroll_to_block(b)
                return
        self.toast(f"“#{anchor}” isn’t in this document.")

    # --- copies --------------------------------------------------------------------------------------------

    def save_copy(self) -> None:
        """Save a Copy…: a new file beside this one (with the images), opened in its
        own window. For a CSV file, the copy is a flipfile (FLIPFILE §5)."""
        s = self.session
        s.commit_open_editor()
        if s.kind == Doc.CSV:
            base = os.path.splitext(os.path.basename(s.path or "records.csv"))[0]
            name = base + ".flipfile"
        else:
            name = s.suggested_name()
            stem, ext = os.path.splitext(name)
            name = f"{stem} (copy){ext}" if s.path else name
        folder = os.path.dirname(s.path) if s.path else None

        def chosen(path):
            if s.kind == Doc.CSV:
                if not path.lower().endswith(".flipfile"):
                    path += ".flipfile"
                text = F.csv_to_flipfile(s.text, os.path.splitext(os.path.basename(path))[0])
            else:
                if Doc.kind_from_name(path) is None:
                    path += "." + Doc.extension(s.kind)
                text = s.text
            try:
                write_document(path, text)
                if s.path and s.kind != Doc.CSV:
                    from ..fileio import copy_sidecar
                    copy_sidecar(s.path, path)
            except OSError as e:
                alert(self, "The copy couldn’t be saved", str(e))
                return
            self.app.open_path(path)
        choose_save_path(self, "Save a Copy", name, chosen, folder)
