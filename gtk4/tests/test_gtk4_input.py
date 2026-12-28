"""The window driven with real input: clicks and keys sent by xdotool to the
app under X11 (xvfb-run is enough). Ticking a checklist box doesn't open its
block; a click opens a block's editor; Ctrl+Z inside an editor stays there
and outside it undoes the document; Ctrl+E is Done; a value typed on a
record's card is committed when you click another record, and that click
isn't lost; Alt+Page Down, F5, Right, Space and Escape drive a deck.

Skipped without a display, X11 or xdotool."""

import os
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EXAMPLES = os.path.join(os.path.dirname(ROOT), "examples")

DRIVER = r'''
import os, sys, time, subprocess
sys.path.insert(0, ROOT)
os.environ["GSK_RENDERER"] = "cairo"
import gi
gi.require_version("Gtk", "4.0"); gi.require_version("Adw", "1"); gi.require_version("Graphene", "1.0")
from gi.repository import GLib, Gtk, Graphene
from qdvc.gtk4 import gtk4_app
from qdvc.gtk4.gtk4_presenter import Presenter
from qdvc import blocks as B, flipfile as F
app = gtk4_app.App()
tmp = DOCS
failed = []

def check(what, ok):
    print(("ok   " if ok else "FAIL ") + what)
    if not ok:
        failed.append(what)

def spin(n):
    c = GLib.MainContext.default()
    for _ in range(n):
        while c.pending():
            c.iteration(False)
        time.sleep(0.01)

def xdo(*a):
    subprocess.run(["xdotool", *a], check=True)

def xy(w, widget, dx=0, dy=0):
    ok, p = widget.compute_point(w, Graphene.Point().init(dx, dy))
    return str(int(p.x)), str(int(p.y))

def screen_xy(w, widget, dx=0, dy=0):
    a, b = xy(w, widget, dx, dy)
    return int(a), int(b)

def find(widget, cls, pred=lambda x: True):
    if isinstance(widget, cls) and pred(widget):
        return widget
    c = widget.get_first_child()
    while c is not None:
        h = find(c, cls, pred)
        if h is not None:
            return h
        c = c.get_next_sibling()

def find_all(widget, cls, out=None):
    out = [] if out is None else out
    if isinstance(widget, cls):
        out.append(widget)
    c = widget.get_first_child()
    while c is not None:
        find_all(c, cls, out)
        c = c.get_next_sibling()
    return out

def longpage():
    w = app.open_path(tmp + "/welcome.longpage"); spin(40)
    xdo("search", "--sync", "--name", "welcome.longpage", "windowmove", "0", "0"); spin(20)
    s = w.session
    w.activate_action("win.edit", None); spin(30)
    lv = w.view
    idx = next(i for i, b in enumerate(s.doc.blocks) if isinstance(b.block, B.ListBlock) and b.block.items[0].task is not None)
    lv.scroll_to_block(idx); spin(40)
    cb = find(lv._rows[idx], Gtk.CheckButton)
    x, y = screen_xy(w, cb, 8, 8)
    xdo("mousemove", str(x), str(y), "click", "1"); spin(40)
    check("ticking a box ticks it and doesn't open the block", "- [ ] Read this page" in s.text and s.active_block is None)
    para = lv._rows[1]
    lv.scroll_to_block(1); spin(40)
    x, y = screen_xy(w, para, 40, 10)
    xdo("mousemove", str(x), str(y), "click", "1"); spin(40)
    check("a click opens the block's editor", s.active_block == 1 and lv._editor is not None)
    xdo("type", "--delay", "20", "XYZ"); spin(20)
    xdo("key", "ctrl+z"); spin(20)
    check("Ctrl+Z in the editor undoes typing there only", "XYZ" not in lv._editor.get_text()
          and "- [ ] Read this page" in s.text)
    xdo("key", "Escape"); spin(30)
    check("Escape closes the editor", s.active_block is None)
    w.set_focus(None); spin(5)
    xdo("key", "ctrl+z"); spin(30)
    check("Ctrl+Z outside a text field undoes the tick", "- [x] Read this page" in s.text)
    xdo("key", "ctrl+e"); spin(30)
    check("Ctrl+E is Done", not s.editing)

def flipfile_and_deck():
    f = app.open_path(tmp + "/club-members.flipfile"); spin(40)
    xdo("search", "--sync", "--name", "club-members", "windowmove", "0", "0"); spin(20)
    f.activate_action("win.edit", None); spin(30)
    entries = find_all(f.view.detail, Gtk.Entry)
    phone = entries[1]  # Name, Phone, Email, Joined: the Plot is a drop-down
    xdo("mousemove", *xy(f, phone, 30, 10), "click", "--repeat", "3", "1"); spin(10)
    xdo("type", "--delay", "15", "+61 499 999 999"); spin(10)
    rows = find_all(f.view.list, Gtk.ListBoxRow)
    grace = next(r for r in rows if r.key == F.record_key(f.session.flipfile, 1))
    xdo("mousemove", *xy(f, grace, 30, 10), "click", "1"); spin(60)
    ff = f.session.flipfile
    check("leaving a field commits it", ff.records[0].value(2) == "+61 499 999 999")
    check("the click on another record isn't lost", f.session.selected_record == ff.records[1].id
          and any(lb.get_text() == "Grace Hopper" for lb in find_all(f.view.detail, Gtk.Label)))
    xdo("key", "ctrl+e"); spin(30)
    with open(tmp + "/club-members.flipfile") as fh: saved = fh.read()
    check("Done writes it", "+61 499 999 999" in saved)
    f.close(); spin(10)
    d = app.open_path(tmp + "/quarterly-review.glidedeck"); spin(40)
    xdo("search", "--sync", "--name", "quarterly-review", "windowmove", "0", "0"); spin(20)
    xdo("key", "alt+Next"); spin(20)
    check("Alt+Page Down shows the next card", d.session.current_card_index == 1)
    xdo("key", "F5"); spin(40)
    p = Presenter.current
    check("F5 plays from the first card", p is not None and p.index == 0)
    xdo("key", "Right"); spin(30); xdo("key", "space"); spin(30)
    check("Right and Space go on", p.index == 2)
    xdo("key", "Escape"); spin(30)
    check("Escape stops on that card", Presenter.current is None and d.session.current_card_index == 2)

def run():
    try:
        longpage()
        flipfile_and_deck()
    except Exception:
        import traceback; traceback.print_exc(); failed.append("exception")
    app.quit()
    return False

app.connect("activate", lambda *_: GLib.timeout_add(300, run))
app.run([sys.argv[0]])
sys.exit(1 if failed else 0)
'''


def usable() -> bool:
    if not os.environ.get("DISPLAY") or shutil.which("xdotool") is None:
        return False
    try:
        import gi
        gi.require_version("Gtk", "4.0")
        gi.require_version("Adw", "1")
        return True
    except (ImportError, ValueError):
        return False


@unittest.skipUnless(usable(), "needs GTK 4, libadwaita, an X11 display and xdotool (try xvfb-run -a)")
class InputTests(unittest.TestCase):
    def test_clicks_and_keys(self):
        tmp = tempfile.mkdtemp(prefix="tinybuero-input-")
        self.addCleanup(shutil.rmtree, tmp, True)
        for name in ("welcome.longpage", "club-members.flipfile", "quarterly-review.glidedeck"):
            shutil.copy(os.path.join(EXAMPLES, name), tmp)
        env = dict(os.environ, XDG_CONFIG_HOME=os.path.join(tmp, "config"),
                   XDG_STATE_HOME=os.path.join(tmp, "state"), GTK_A11Y="none", GDK_BACKEND="x11")
        code = f"ROOT = {ROOT!r}\nDOCS = {tmp!r}\n" + DRIVER
        r = subprocess.run([sys.executable, "-c", code], env=env, capture_output=True, text=True, timeout=180)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)


if __name__ == "__main__":
    unittest.main()
