"""Preferences (the macOS Settings window) and Keyboard Shortcuts."""

from __future__ import annotations

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gtk  # noqa: E402

from .. import ui_prefs as U  # noqa: E402
from .gtk4_widgets import escape, label  # noqa: E402

ZOOMS = [0.8, 0.9, 1.0, 1.15, 1.3, 1.5, 1.75, 2.0]


def preferences_dialog(parent, config) -> None:
    d = Adw.PreferencesDialog(title="Preferences")
    page = Adw.PreferencesPage(title="General", icon_name="preferences-system-symbolic")
    start = Adw.PreferencesGroup(title="Opening")
    welcome = Adw.SwitchRow(title="Show the Welcome window when TinyBüro opens",
                            subtitle="Otherwise the most recent document opens")
    welcome.set_active(bool(config.get("show_welcome")))
    welcome.connect("notify::active", lambda r, _p: config.set("show_welcome", r.get_active()))
    start.add(welcome)
    zoom = Adw.ComboRow(title="Text size of new windows",
                        model=Gtk.StringList.new([f"{round(z * 100)}%" for z in ZOOMS]))
    current = float(config.get("default_zoom") or 1.0)
    zoom.set_selected(min(range(len(ZOOMS)), key=lambda i: abs(ZOOMS[i] - current)))
    zoom.connect("notify::selected", lambda r, _p: config.set("default_zoom", ZOOMS[r.get_selected()]))
    start.add(zoom)
    page.add(start)
    present = Adw.PreferencesGroup(title="Presenting")
    pw = Adw.SwitchRow(title="Use a presenter window when a second display is connected",
                       subtitle="The deck goes to the other display; the next card, notes and a clock stay here")
    pw.set_active(bool(config.get("presenter_window")))
    pw.connect("notify::active", lambda r, _p: config.set("presenter_window", r.get_active()))
    present.add(pw)
    page.add(present)
    d.add(page)
    d.present(parent)


def shortcuts_dialog(parent) -> None:
    """Keyboard shortcuts, from ui_prefs.SHORTCUTS."""
    d = Adw.Dialog(title="Keyboard Shortcuts", content_width=480, content_height=640)
    page = Adw.PreferencesPage()
    groups: dict[str, Adw.PreferencesGroup] = {}
    for section, title, _action, accels in U.SHORTCUTS:
        if section not in groups:
            groups[section] = Adw.PreferencesGroup(title=section)
            page.add(groups[section])
        row = Adw.ActionRow(title=escape(title))
        shown = []
        for accel in accels[:1]:
            ok, key, mods = Gtk.accelerator_parse(accel)
            shown.append(Gtk.accelerator_get_label(key, mods) if ok else accel)
        row.add_suffix(label(" / ".join(shown), "dim-label"))
        groups[section].add(row)
    view = Adw.ToolbarView(content=page)
    view.add_top_bar(Adw.HeaderBar())
    d.set_child(view)
    d.present(parent)
