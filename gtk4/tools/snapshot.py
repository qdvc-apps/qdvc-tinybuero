#!/usr/bin/env python3
"""Render the app to PNG files without a desktop, for checking the UI.

    xvfb-run -a python3 tools/snapshot.py OUTDIR [--dark] [--width W --height H]

Copies the shared examples to a temporary folder, opens them with a
throwaway config, visits the views, edit mode, the inspector and the
dialogs, and saves a screenshot after each step (OUTDIR/NN-name.png). Exits
non-zero if any step raised.
"""

import argparse
import os
import shutil
import sys
import tempfile
import time
import traceback

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.environ.setdefault("GSK_RENDERER", "cairo")
os.environ.setdefault("GTK_A11Y", "none")

parser = argparse.ArgumentParser()
parser.add_argument("outdir")
parser.add_argument("--dark", action="store_true")
parser.add_argument("--width", type=int, default=1200)
parser.add_argument("--height", type=int, default=800)
args = parser.parse_args()

tmp = tempfile.mkdtemp(prefix="tinybuero-snap-")
os.environ["XDG_CONFIG_HOME"] = os.path.join(tmp, "config")
os.environ["XDG_STATE_HOME"] = os.path.join(tmp, "state")
docs = os.path.join(tmp, "docs")
shutil.copytree(os.path.join(os.path.dirname(ROOT), "examples"), docs)
os.makedirs(args.outdir, exist_ok=True)

import gi  # noqa: E402

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, GLib, Gtk  # noqa: E402

from qdvc.config import Config  # noqa: E402
from qdvc.gtk4 import gtk4_app  # noqa: E402

cfg = Config()
cfg.data["window"] = {"width": args.width, "height": args.height}
cfg.save()
app = gtk4_app.App()
counter = [0]
failures = []


def spin(n=30):
    ctx = GLib.MainContext.default()
    for _ in range(n):
        while ctx.pending():
            ctx.iteration(False)
        time.sleep(0.01)


def shoot(win, name):
    spin(40)
    w, h = win.get_width(), win.get_height()
    paintable = Gtk.WidgetPaintable.new(win)
    snap = Gtk.Snapshot()
    paintable.snapshot(snap, w, h)
    node = snap.to_node()
    if node is None:
        print("nothing to render for", name)
        return
    texture = win.get_native().get_renderer().render_texture(node, None)
    counter[0] += 1
    path = os.path.join(args.outdir, f"{counter[0]:02d}-{name}.png")
    texture.save_to_png(path)
    print("saved", path)


def close_dialogs(win):
    d = win.get_visible_dialog() if hasattr(win, "get_visible_dialog") else None
    while d is not None:
        d.force_close()
        spin(10)
        d = win.get_visible_dialog()


def step(name, fn):
    try:
        fn()
    except Exception:  # noqa: BLE001
        traceback.print_exc()
        failures.append(name)


def run():
    if args.dark:
        Adw.StyleManager.get_default().set_color_scheme(Adw.ColorScheme.FORCE_DARK)
    app.show_welcome()
    spin(20)
    step("welcome", lambda: shoot(app.welcome, "welcome"))

    w = app.open_path(os.path.join(docs, "welcome.longpage"))
    step("longpage", lambda: shoot(w, "longpage-view"))

    def lp_scroll():
        adj = w.view.scroller.get_vadjustment()
        adj.set_value(adj.get_upper() * 0.42)
        shoot(w, "longpage-tables-and-figure")
        adj.set_value(adj.get_upper())
        shoot(w, "longpage-end")
        adj.set_value(0)
    step("longpage scroll", lp_scroll)

    def lp_edit():
        w.activate_action("win.edit", None)
        spin(10)
        w.session.begin_block_edit(1)
        spin(20)
        shoot(w, "longpage-editing")
        w.session.finish_block_edit()
        w.activate_action("win.inspector", None)
        spin(10)
        shoot(w, "longpage-inspector")
        w.activate_action("win.inspector", None)
        w.activate_action("win.source", None)
        spin(10)
        shoot(w, "longpage-source")
        w.activate_action("win.source", None)
        w.session.discard_changes()
    step("longpage edit", lp_edit)
    w.close()

    d = app.open_path(os.path.join(docs, "quarterly-review.glidedeck"))
    step("deck", lambda: shoot(d, "glidedeck-view"))

    def deck_edit():
        d.session.select_card(3)
        d.activate_action("win.notes", None)
        spin(10)
        shoot(d, "glidedeck-notes")
        d.activate_action("win.notes", None)
        d.activate_action("win.edit", None)
        spin(20)
        shoot(d, "glidedeck-editing")
        d.activate_action("win.inspector", None)
        spin(10)
        shoot(d, "glidedeck-inspector")
        d.activate_action("win.inspector", None)
        d.session.discard_changes()
    step("deck edit", deck_edit)
    d.close()

    f = app.open_path(os.path.join(docs, "club-members.flipfile"))
    step("flipfile", lambda: shoot(f, "flipfile-cards"))

    def flip_more():
        f.activate_action("win.view-table", None)
        spin(10)
        shoot(f, "flipfile-table")
        f.activate_action("win.view-cards", None)
        f.activate_action("win.edit", None)
        spin(10)
        shoot(f, "flipfile-editing")
        f.activate_action("win.inspector", None)
        spin(10)
        shoot(f, "flipfile-inspector")
        f.session.discard_changes()
    step("flipfile more", flip_more)
    f.close()

    n = app.new_document("glidedeck")
    step("new deck", lambda: shoot(n, "new-glidedeck"))
    n.session.discard_changes()
    n.close()
    spin(10)
    app.quit()
    return False


app.connect("activate", lambda *_a: GLib.timeout_add(300, run))
app.run([sys.argv[0]])
shutil.rmtree(tmp, ignore_errors=True)
if failures:
    print("FAILED:", ", ".join(failures))
sys.exit(1 if failures else 0)
