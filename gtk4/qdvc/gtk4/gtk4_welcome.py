"""The window shown at launch (as GNOME Builder's and LibreOffice's Start
Center are), a port of the macOS WelcomeView: start a new longpage,
glidedeck or flipfile (or press 1, 2 or 3), open a document, or pick a
recent one. It is also New Document… (Ctrl+N)."""

from __future__ import annotations

import os

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gdk, Gtk  # noqa: E402

from .. import APP_ID, APP_NAME, __version__  # noqa: E402
from .. import document as Doc  # noqa: E402
from .. import ui_prefs as U  # noqa: E402
from .gtk4_widgets import escape, hbox, label, vbox  # noqa: E402

TILES = [
    ("longpage", "New Longpage", "A page that grows downwards, like a well-made web page"),
    ("glidedeck", "New Glidedeck", "Full-screen cards you glide through"),
    ("flipfile", "New Flipfile", "A card file of records, with the table underneath"),
]


class WelcomeWindow(Adw.ApplicationWindow):
    def __init__(self, app):
        super().__init__(application=app, title=f"Welcome to {APP_NAME}", resizable=False)
        self.app = app
        self.set_default_size(760, 480)
        left = vbox(spacing=0, margin_top=28, margin_bottom=16, margin_start=28, margin_end=28)
        left.set_size_request(400, -1)
        icon = Gtk.Image(icon_name=app.icon_name, pixel_size=104)
        left.append(icon)
        left.append(label(APP_NAME, "title-1", xalign=0.5, margin_top=4))
        left.append(label(f"Version {__version__}", "dim-label", xalign=0.5, margin_bottom=18))
        tiles = vbox(spacing=2)
        for n, (kind, title, detail) in enumerate(TILES, start=1):
            tiles.append(self._tile(f"{APP_ID}-{kind}", title, detail, f"{n}",
                                    lambda k=kind: self._new(k)))
        tiles.append(Gtk.Separator(margin_top=6, margin_bottom=6))
        tiles.append(self._tile("document-open-symbolic", "Open…", "Open a document on this computer", "Ctrl+O",
                                lambda: app.activate_action("open", None), symbolic=True))
        left.append(tiles)
        left.append(Gtk.Box(vexpand=True))
        check = Gtk.CheckButton(label="Show this window when TinyBüro opens",
                                active=bool(app.config.get("show_welcome")), halign=Gtk.Align.CENTER)
        check.add_css_class("caption")
        check.connect("toggled", lambda c: app.config.set("show_welcome", c.get_active()))
        left.append(check)

        self.recent = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE)
        self.recent.add_css_class("navigation-sidebar")
        self.recent.connect("row-activated", lambda _l, row: self._open(row.path))
        self.recent_stack = Gtk.Stack()
        self.recent_stack.add_named(Gtk.ScrolledWindow(child=self.recent, vexpand=True,
                                                       hscrollbar_policy=Gtk.PolicyType.NEVER), "list")
        empty = Adw.StatusPage(icon_name="document-open-recent-symbolic", title="No Recent Documents",
                               description="Documents you open appear here.")
        empty.add_css_class("compact")
        self.recent_stack.add_named(empty, "empty")
        right = vbox(label("Recent", "heading", margin_start=14, margin_top=16, margin_bottom=4), self.recent_stack,
                     spacing=0)
        right.set_size_request(320, -1)
        right.add_css_class("view")

        body = hbox(left, Gtk.Separator(orientation=Gtk.Orientation.VERTICAL), right, spacing=0)
        view = Adw.ToolbarView(content=body)
        header = Adw.HeaderBar(show_title=False)
        view.add_top_bar(header)
        self.set_content(view)
        keys = Gtk.EventControllerKey()
        keys.connect("key-pressed", self._key)
        self.add_controller(keys)
        self.fill()

    def _tile(self, icon: str, title: str, detail: str, key: str, fn, symbolic: bool = False) -> Gtk.Button:
        img = Gtk.Image(icon_name=icon, pixel_size=24 if symbolic else 40)
        img.set_size_request(40, 40)
        text = vbox(label(title, "heading"), label(detail, "dim-label", "caption", wrap=True), spacing=1,
                    valign=Gtk.Align.CENTER, hexpand=True)
        b = Gtk.Button(child=hbox(img, text, label(key, "dim-label", "caption", valign=Gtk.Align.CENTER),
                                  spacing=12))
        b.add_css_class("flat")
        b.add_css_class("welcome-tile")
        b.connect("clicked", lambda *_a: fn())
        return b

    def fill(self) -> None:
        child = self.recent.get_first_child()
        while child is not None:
            nxt = child.get_next_sibling()
            self.recent.remove(child)
            child = nxt
        paths = [p for p in self.app.config.recent() if os.path.exists(p)]
        for p in paths:
            kind = Doc.kind_from_name(p) or "longpage"
            icon = Gtk.Image(icon_name=f"{APP_ID}-{Doc.shown_as(kind)}", pixel_size=32)
            folder = U.display_folder(p)
            text = vbox(label(os.path.basename(p), ellipsize=True),
                        label(folder or "", "dim-label", "caption", ellipsize=True), spacing=1, hexpand=True)
            row = Gtk.ListBoxRow(child=hbox(icon, text, spacing=10, margin_top=4, margin_bottom=4))
            row.path = p
            row.set_tooltip_text(p)
            self.recent.append(row)
        self.recent_stack.set_visible_child_name("list" if paths else "empty")

    def _new(self, kind: str) -> None:
        self.app.new_document(kind)
        self.close()

    def _open(self, path: str) -> None:
        if self.app.open_path(path):
            self.close()

    def _key(self, _c, keyval, _code, state) -> bool:
        if state & Gtk.accelerator_get_default_mod_mask():
            return False
        kinds = {Gdk.KEY_1: "longpage", Gdk.KEY_2: "glidedeck", Gdk.KEY_3: "flipfile",
                 Gdk.KEY_KP_1: "longpage", Gdk.KEY_KP_2: "glidedeck", Gdk.KEY_KP_3: "flipfile"}
        if keyval in kinds:
            self._new(kinds[keyval])
            return True
        if keyval == Gdk.KEY_Escape:
            self.close()
            return True
        return False


__all__ = ["WelcomeWindow", "escape"]
