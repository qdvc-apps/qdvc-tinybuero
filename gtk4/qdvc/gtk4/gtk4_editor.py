"""A Markdown text editor: a Gtk.TextView in the document's font family, with
formatting shortcuts that write the Markdown for you, lists that continue
on Return, and a Format section in its context menu (the macOS
MarkdownEditor)."""

from __future__ import annotations

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gdk, Gio, GLib, Gtk, Pango  # noqa: E402

from ..mdedit import continue_list, set_heading, toggle_prefix  # noqa: E402
from .gtk4_widgets import idle  # noqa: E402

class MarkdownEditor(Gtk.TextView):
    """on_change(text) runs after each change (after `debounce_ms` without
    typing, if given, so one burst of typing is one undoable change);
    on_finish() on Escape or Ctrl+Return."""

    def __init__(self, text: str = "", family: str = "Sans", size_px: float = 15, on_change=None,
                 on_finish=None, debounce_ms: int | None = None, editable: bool = True):
        super().__init__(wrap_mode=Gtk.WrapMode.WORD_CHAR, editable=editable, cursor_visible=editable,
                         top_margin=6, bottom_margin=6, left_margin=6, right_margin=6, accepts_tab=False)
        self.add_css_class("md-editor")
        self.on_change = on_change
        self.on_finish = on_finish
        self.debounce_ms = debounce_ms
        self._timer = 0
        self._quiet = False
        buf = self.get_buffer()
        self._font = buf.create_tag("font", family=family, size_points=max(6.0, size_px * 0.75))
        buf.set_text(text)
        self._apply_font()
        buf.set_enable_undo(True)
        buf.connect("changed", self._changed)
        keys = Gtk.EventControllerKey()
        keys.set_propagation_phase(Gtk.PropagationPhase.CAPTURE)
        keys.connect("key-pressed", self._key)
        self.add_controller(keys)
        if editable:
            self._install_menu()

    # --- text ---------------------------------------------------------------------------------------

    def get_text(self) -> str:
        buf = self.get_buffer()
        return buf.get_text(buf.get_start_iter(), buf.get_end_iter(), True)

    def set_text(self, text: str) -> None:
        """Replaces the text without reporting a change (the document changed elsewhere)."""
        if text == self.get_text():
            return
        self._quiet = True
        buf = self.get_buffer()
        buf.begin_irreversible_action()
        buf.set_text(text)
        buf.end_irreversible_action()
        self._apply_font()
        self._quiet = False

    def set_font(self, family: str, size_px: float) -> None:
        self._font.set_property("family", family)
        self._font.set_property("size-points", max(6.0, size_px * 0.75))
        self.queue_resize()

    def select_all_text(self) -> None:
        buf = self.get_buffer()
        buf.select_range(buf.get_start_iter(), buf.get_end_iter())

    def focus_end(self) -> None:
        buf = self.get_buffer()
        buf.place_cursor(buf.get_end_iter())
        idle(self.grab_focus)

    def _apply_font(self) -> None:
        buf = self.get_buffer()
        buf.apply_tag(self._font, buf.get_start_iter(), buf.get_end_iter())

    def _changed(self, _buf) -> None:
        self._apply_font()
        if self._quiet or self.on_change is None:
            return
        if self.debounce_ms is None:
            self.on_change(self.get_text())
            return
        if self._timer:
            GLib.source_remove(self._timer)
        self._timer = GLib.timeout_add(self.debounce_ms, self._fire)

    def _fire(self) -> bool:
        self._timer = 0
        if self.on_change is not None:
            self.on_change(self.get_text())
        return False

    @property
    def has_pending(self) -> bool:
        return bool(self._timer)

    def flush(self) -> None:
        """Applies a change that is waiting for a pause in typing."""
        if self._timer:
            GLib.source_remove(self._timer)
            self._timer = 0
            if self.on_change is not None:
                self.on_change(self.get_text())

    def cancel(self) -> None:
        if self._timer:
            GLib.source_remove(self._timer)
            self._timer = 0
        self.on_change = None

    # --- keys ---------------------------------------------------------------------------------------

    def _key(self, _ctl, keyval, _code, state) -> bool:
        mods = state & Gtk.accelerator_get_default_mod_mask()
        ctrl = bool(mods & Gdk.ModifierType.CONTROL_MASK)
        shift = bool(mods & Gdk.ModifierType.SHIFT_MASK)
        alt = bool(mods & Gdk.ModifierType.ALT_MASK)
        if keyval == Gdk.KEY_Escape and self.on_finish is not None:
            self.on_finish()
            return True
        if keyval in (Gdk.KEY_Return, Gdk.KEY_KP_Enter):
            if ctrl and self.on_finish is not None:
                self.on_finish()
                return True
            if not mods and self.get_editable():
                return self._return()
            return False
        if not self.get_editable() or not ctrl:
            return False
        lower = Gdk.keyval_to_lower(keyval)
        if alt and lower in (Gdk.KEY_0, Gdk.KEY_1, Gdk.KEY_2, Gdk.KEY_3):
            self.heading(int(chr(lower)))
            return True
        if alt:
            return False
        if lower == Gdk.KEY_b and not shift:
            self.wrap("**")
        elif lower == Gdk.KEY_i and not shift:
            self.wrap("*")
        elif lower == Gdk.KEY_x and shift:
            self.wrap("~~")
        elif lower == Gdk.KEY_k and not shift:
            self.link()
        else:
            return False
        return True

    def _return(self) -> bool:
        buf = self.get_buffer()
        if buf.get_has_selection():
            return False
        it = buf.get_iter_at_mark(buf.get_insert())
        start = it.copy()
        start.set_line_offset(0)
        before = buf.get_text(start, it, True)
        res = continue_list(before)
        if res is None:
            return False
        insert, clear = res
        buf.begin_user_action()
        if clear:
            end = it.copy()
            if not end.ends_line():
                end.forward_to_line_end()
            buf.delete(start, end)
        else:
            buf.insert_at_cursor(insert)
        buf.end_user_action()
        self.scroll_mark_onscreen(buf.get_insert())
        return True

    # --- formatting ---------------------------------------------------------------------------------

    def wrap(self, marker: str) -> None:
        """Bold, italic, strikethrough, code: wraps the selection (or unwraps it), or inserts a pair."""
        buf = self.get_buffer()
        buf.begin_user_action()
        if buf.get_has_selection():
            a, b = buf.get_selection_bounds()
            text = buf.get_text(a, b, True)
            n = len(marker)
            if len(text) >= 2 * n and text.startswith(marker) and text.endswith(marker):
                new = text[n:-n]
            else:
                new = marker + text + marker
            off = a.get_offset()
            buf.delete(a, b)
            buf.insert(buf.get_iter_at_offset(off), new)
            buf.select_range(buf.get_iter_at_offset(off), buf.get_iter_at_offset(off + len(new)))
        else:
            it = buf.get_iter_at_mark(buf.get_insert())
            off = it.get_offset()
            buf.insert(it, marker + marker)
            buf.place_cursor(buf.get_iter_at_offset(off + len(marker)))
        buf.end_user_action()

    def link(self) -> None:
        buf = self.get_buffer()
        buf.begin_user_action()
        if buf.get_has_selection():
            a, b = buf.get_selection_bounds()
            text = buf.get_text(a, b, True)
            off = a.get_offset()
            buf.delete(a, b)
        else:
            text = "link"
            off = buf.get_iter_at_mark(buf.get_insert()).get_offset()
        new = f"[{text}](https://)"
        buf.insert(buf.get_iter_at_offset(off), new)
        url_start = off + len(text) + 3
        buf.select_range(buf.get_iter_at_offset(url_start), buf.get_iter_at_offset(url_start + 8))
        buf.end_user_action()

    def _selected_lines(self):
        buf = self.get_buffer()
        if buf.get_has_selection():
            a, b = buf.get_selection_bounds()
        else:
            a = b = buf.get_iter_at_mark(buf.get_insert())
        a = a.copy()
        b = b.copy()
        a.set_line_offset(0)
        if not b.ends_line():
            b.forward_to_line_end()
        return a, b

    def _replace_lines(self, fn) -> None:
        buf = self.get_buffer()
        a, b = self._selected_lines()
        lines = buf.get_text(a, b, True).split("\n")
        new = "\n".join(fn(lines))
        off = a.get_offset()
        buf.begin_user_action()
        buf.delete(a, b)
        buf.insert(buf.get_iter_at_offset(off), new)
        buf.end_user_action()
        buf.place_cursor(buf.get_iter_at_offset(off + len(new)))

    def heading(self, level: int) -> None:
        self._replace_lines(lambda lines: [set_heading(x, level) for x in lines])

    def prefix(self, prefix: str) -> None:
        self._replace_lines(lambda lines: toggle_prefix(lines, prefix))

    def _install_menu(self) -> None:
        group = Gio.SimpleActionGroup()
        actions = {
            "bold": lambda: self.wrap("**"), "italic": lambda: self.wrap("*"),
            "strike": lambda: self.wrap("~~"), "code": lambda: self.wrap("`"), "link": self.link,
            "h1": lambda: self.heading(1), "h2": lambda: self.heading(2), "h3": lambda: self.heading(3),
            "body": lambda: self.heading(0), "bullets": lambda: self.prefix("- "),
            "numbers": lambda: self.prefix("1. "), "checklist": lambda: self.prefix("- [ ] "),
            "quote": lambda: self.prefix("> "),
        }
        for name, fn in actions.items():
            a = Gio.SimpleAction.new(name, None)
            a.connect("activate", lambda _a, _p, fn=fn: fn())
            group.add_action(a)
        self.insert_action_group("md", group)
        menu = Gio.Menu()
        inline = Gio.Menu()
        for title, name in (("Bold", "bold"), ("Italic", "italic"), ("Strikethrough", "strike"), ("Code", "code"),
                            ("Link…", "link")):
            inline.append(title, f"md.{name}")
        lines = Gio.Menu()
        for title, name in (("Heading 1", "h1"), ("Heading 2", "h2"), ("Heading 3", "h3"), ("Body Text", "body")):
            lines.append(title, f"md.{name}")
        lists = Gio.Menu()
        for title, name in (("Bulleted List", "bullets"), ("Numbered List", "numbers"), ("Checklist", "checklist"),
                            ("Quote", "quote")):
            lists.append(title, f"md.{name}")
        fmt = Gio.Menu()
        fmt.append_section(None, inline)
        fmt.append_section(None, lines)
        fmt.append_section(None, lists)
        menu.append_submenu("Format", fmt)
        self.set_extra_menu(menu)


def wrap_in_scroller(editor: Gtk.TextView, min_height: int = 0) -> Gtk.ScrolledWindow:
    sw = Gtk.ScrolledWindow(child=editor, hscrollbar_policy=Gtk.PolicyType.NEVER, vexpand=True)
    if min_height:
        sw.set_min_content_height(min_height)
    return sw


__all__ = ["MarkdownEditor", "continue_list", "toggle_prefix", "set_heading", "wrap_in_scroller", "Pango"]
