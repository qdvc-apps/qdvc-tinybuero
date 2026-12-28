"""The Adw.Application: one app that becomes Longpages, Glidedecks or
Flipfiles depending on the document (D31), with a window per document and
the Welcome window. Accelerators come from ui_prefs.SHORTCUTS; app.* actions
are new, open, preferences, shortcuts, about and quit."""

from __future__ import annotations

import os
import sys

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gdk, Gio, GLib, Gtk  # noqa: E402

from .. import APP_ID, APP_NAME, PRGNAME, __version__  # noqa: E402
from .. import document as Doc  # noqa: E402
from .. import ui_prefs as U  # noqa: E402
from ..config import Config  # noqa: E402
from ..drafts import DraftStore  # noqa: E402
from ..fileio import read_document  # noqa: E402
from ..session import DocSession  # noqa: E402
from .gtk4_preferences import preferences_dialog, shortcuts_dialog  # noqa: E402
from .gtk4_welcome import WelcomeWindow  # noqa: E402
from .gtk4_widgets import alert, choose_files, document_filters, install_css  # noqa: E402
from .gtk4_window import DocumentWindow  # noqa: E402

# Before any window exists, so the window class matches the .desktop file
# (Cursed Knowledge: the MATE panel and GNOME on Wayland).
GLib.set_prgname(PRGNAME)
GLib.set_application_name(APP_NAME)
FALLBACK_ICON = "x-office-document"


class App(Adw.Application):
    def __init__(self):
        super().__init__(application_id=APP_ID, flags=Gio.ApplicationFlags.HANDLES_OPEN)
        self.config = Config()
        self.drafts = DraftStore()
        self.icon_name = APP_ID
        self.welcome: WelcomeWindow | None = None
        self._started = False

    # --- start-up ----------------------------------------------------------------------------------

    def do_startup(self):
        Adw.Application.do_startup(self)
        install_css()
        theme = Gtk.IconTheme.get_for_display(Gdk.Display.get_default())
        # Run from a checkout, the icons are in data/icons; in the Flatpak, in /app/share/icons.
        here = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "data",
                            "icons")
        if os.path.isdir(here):
            theme.add_search_path(here)
        if not theme.has_icon(APP_ID):
            self.icon_name = FALLBACK_ICON
        Gtk.Window.set_default_icon_name(self.icon_name)
        actions = {
            "new": self.show_welcome, "open": self.choose_open, "preferences": self._preferences,
            "shortcuts": lambda: shortcuts_dialog(self._parent()), "about": self._about, "quit": self.quit_all,
            "new-longpage": lambda: self.new_document("longpage"),
            "new-glidedeck": lambda: self.new_document("glidedeck"),
            "new-flipfile": lambda: self.new_document("flipfile"),
        }
        for name, fn in actions.items():
            a = Gio.SimpleAction.new(name, None)
            a.connect("activate", lambda _a, _p, fn=fn: fn())
            self.add_action(a)
        for _section, _title, action, accels in U.SHORTCUTS:
            if action:
                self.set_accels_for_action(action, accels)

    def _first_run(self) -> bool:
        """Brings back documents whose editing was interrupted (crash-recovery drafts)."""
        if self._started:
            return False
        self._started = True
        restored = False
        for d in self.drafts.load_all():
            if d.path:
                if os.path.exists(d.path):
                    restored = bool(self.open_path(d.path)) or restored
                else:
                    self.drafts.remove(d.key)
            else:
                s = DocSession(d.kind, d.text, None, True, saved_text="")
                s.start_editing()
                win = DocumentWindow(self, s)
                win.draft_key = d.key
                win.present()
                win.toast("Recovered a new document that wasn’t saved.")
                restored = True
        return restored

    def do_activate(self):
        if self._first_run():
            return
        if self.get_windows():
            self.get_windows()[0].present()
            return
        if not self.config.get("show_welcome"):
            for p in self.config.recent():
                if os.path.exists(p) and self.open_path(p):
                    return
        self.show_welcome()

    def do_open(self, files, n, hint):
        self._first_run()
        opened = False
        for f in files:
            path = f.get_path()
            if path:
                opened = bool(self.open_path(path)) or opened
        if not opened and not self.get_windows():
            self.show_welcome()

    # --- documents ---------------------------------------------------------------------------------

    def document_windows(self) -> list[DocumentWindow]:
        return [w for w in self.get_windows() if isinstance(w, DocumentWindow)]

    def _parent(self) -> Gtk.Window | None:
        return self.get_active_window() or (self.get_windows() or [None])[0]

    def show_welcome(self) -> None:
        if self.welcome is None:
            self.welcome = WelcomeWindow(self)
            self.welcome.connect("close-request", lambda *_a: setattr(self, "welcome", None) or False)
        else:
            self.welcome.fill()
        self.welcome.present()

    def choose_open(self) -> None:
        parent = self._parent()
        choose_files(parent, "Open", document_filters(), lambda paths: [self.open_path(p) for p in paths])

    def new_document(self, kind: str) -> DocumentWindow:
        s = DocSession.new(kind)
        s.start_editing()  # new documents open ready to edit (CONCEPT §3.3)
        win = DocumentWindow(self, s)
        win.present()
        self._close_welcome()
        return win

    def open_path(self, path: str, anchor: str | None = None) -> DocumentWindow | None:
        path = os.path.abspath(path)
        for w in self.document_windows():
            if w.session.path and os.path.abspath(w.session.path) == path:
                w.present()
                if anchor:
                    w.go_to_anchor(anchor)
                return w
        kind = Doc.kind_from_name(path)
        if kind is None:
            alert(self._parent(), f"“{os.path.basename(path)}” isn’t a document TinyBüro opens",
                  "TinyBüro opens longpages, glidedecks and flipfiles, Markdown (.md) and CSV files.")
            return None
        try:
            session = DocSession.open(path)
        except OSError as e:
            self.config.remove_recent(path)
            alert(self._parent(), f"“{os.path.basename(path)}” couldn’t be opened", str(e))
            return None
        win = DocumentWindow(self, session)
        self._recover(win)
        win.present()
        if anchor:
            win.go_to_anchor(anchor)
        self.config.add_recent(path)
        self._close_welcome()
        return win

    def _recover(self, win: DocumentWindow) -> None:
        """A draft left by an editing session that never finished (CONCEPT §3.3, item 5)."""
        s = win.session
        draft = next((d for d in self.drafts.load_all() if d.key == win.draft_key), None)
        if draft is None or not s.can_edit:
            return
        if draft.text == s.text:
            self.drafts.remove(draft.key)
            return
        if draft.base_text == s.text:
            s.start_editing()
            s.set_text(draft.text, "Recover")
            win.toast("Recovered changes that weren’t saved. Choose Done to keep them.")
            return

        def answer(rid):
            if rid == "recover":
                s.start_editing()
                s.set_text(draft.text, "Recover")
            else:
                self.drafts.remove(draft.key)
        alert(win, "Recover changes that weren’t saved?",
              "TinyBüro closed while this document was being edited, and the file has changed since. Recovering "
              "shows your unsaved version, to keep with Done or throw away with Discard Changes.",
              [("discard", "Discard Them", "destructive"), ("recover", "Recover", "suggested")], answer,
              default="recover", close="recover")

    def _close_welcome(self) -> None:
        if self.welcome is not None:
            w, self.welcome = self.welcome, None
            w.close()

    # --- app actions -------------------------------------------------------------------------------

    def _preferences(self) -> None:
        preferences_dialog(self._parent(), self.config)

    def _about(self) -> None:
        d = Adw.AboutDialog(application_name=APP_NAME, application_icon=self.icon_name, developer_name="QDVC",
                            version=__version__, website="https://github.com/qdvc-apps/qdvc-tinybuero",
                            license_type=Gtk.License.UNKNOWN,
                            comments="An office suite reimagined for the phone: longpages, glidedecks and "
                                     "flipfiles. Every document opens read-only; editing is something you switch "
                                     "on.")
        d.present(self._parent())

    def quit_all(self) -> None:
        """Quit (also the build script's restart through D-Bus): never asks. Documents
        being edited are saved; a new one keeps its draft for the next launch."""
        for w in self.document_windows():
            w.quit_quietly()
        self.quit()


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv if argv is None else argv)
    return App().run(argv)


__all__ = ["App", "main", "read_document"]
