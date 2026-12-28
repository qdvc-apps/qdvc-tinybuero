"""The whole document as Markdown (Ctrl+U): read-only while viewing,
editable while editing, for anything the visual editors don't cover."""

from __future__ import annotations

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gtk  # noqa: E402

from ..session import DocSession  # noqa: E402
from ..sourcetext import SourceText  # noqa: E402
from .gtk4_editor import MarkdownEditor  # noqa: E402


class SourceView(Gtk.ScrolledWindow):
    def __init__(self, session: DocSession):
        super().__init__(hscrollbar_policy=Gtk.PolicyType.NEVER, vexpand=True, hexpand=True)
        self.session = session
        self.add_css_class("doc-page")
        self.editor = MarkdownEditor("", "Monospace", 13, on_change=self._typed, debounce_ms=600)
        self.editor.set_left_margin(24)
        self.editor.set_right_margin(24)
        self.editor.set_top_margin(16)
        self.editor.set_bottom_margin(16)
        self.editor.set_monospace(True)
        self.set_child(self.editor)

    def rebuild(self) -> None:
        s = self.session
        self.editor.set_editable(s.editing)
        self.editor.set_cursor_visible(s.editing)
        self.editor.set_font("Monospace", 13 * s.zoom)
        if not self.editor.has_pending:
            self.editor.set_text(SourceText.to_lf(s.text))
        if s.editing:
            s.pending_commit = self.editor.flush

    def _typed(self, text: str) -> None:
        s = self.session
        s.set_text(SourceText.with_ending(text, s.doc.source.line_ending), "Edit Source")
        s.pending_commit = self.editor.flush

    def close(self) -> None:
        self.editor.flush()
        self.editor.cancel()
