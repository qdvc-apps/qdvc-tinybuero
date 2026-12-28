"""Tests of the GTK 4 front-end.

* With a stub ``gi`` (tests/stubs), every qdvc.gtk4 module must import: this
  runs anywhere, with or without GTK.
* With GTK 4, libadwaita and a display (xvfb-run is enough), a driver opens
  copies of the shared examples and goes through the app's own actions:
  viewing never writes; Edit, inserting and changing blocks, cards and
  records, and Done write exactly once; a file changed on disk reloads while
  viewing; a deck plays and stops; a new document left unsaved keeps a draft.
"""

import os
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EXAMPLES = os.path.join(os.path.dirname(ROOT), "examples")
MODULES = sorted(f"qdvc.gtk4.{n[:-3]}" for n in os.listdir(os.path.join(ROOT, "qdvc", "gtk4"))
                 if n.startswith("gtk4_") and n.endswith(".py"))

DRIVER = r'''
import os, sys, time
sys.path.insert(0, ROOT)
os.environ["GSK_RENDERER"] = "cairo"
import gi
gi.require_version("Gtk", "4.0"); gi.require_version("Adw", "1")
from gi.repository import GLib
from qdvc.gtk4 import gtk4_app
from qdvc.gtk4.gtk4_presenter import Presenter
from qdvc import glidedeck as G, flipfile as F
from qdvc.document import ParsedDoc
app = gtk4_app.App()
errors = []

def spin(n=30):
    ctx = GLib.MainContext.default()
    for _ in range(n):
        while ctx.pending():
            ctx.iteration(False)
        time.sleep(0.01)

def read(p):
    with open(p, "rb") as f:
        return f.read()

def drive():
    try:
        lp = os.path.join(DOCS, "welcome.longpage")
        before, mtime = read(lp), os.stat(lp).st_mtime_ns
        w = app.open_path(lp); spin(30)
        w.activate_action("win.inspector", None); w.activate_action("win.source", None); spin(10)
        w.activate_action("win.source", None); w.activate_action("win.zoom-in", None); spin(10)
        assert read(lp) == before and os.stat(lp).st_mtime_ns == mtime, "viewing wrote the file"
        w.activate_action("win.edit", None); spin(5)
        assert w.session.editing and w.has_css_class("editing")
        w.session.selected_block = 0
        w.activate_action("win.insert-template", GLib.Variant("s", "heading2")); spin(20)
        ed = w.view._editor
        assert ed is not None and ed.get_text() == "## Heading", "the new block opens in its editor"
        ed.get_buffer().set_text("## Added from the test")
        w.view.finish_editor(); spin(10)
        w.activate_action("win.item-down", None); spin(10)
        assert read(lp) == before, "editing wrote before Done"
        w.activate_action("win.edit", None); spin(10)
        after = read(lp).decode()
        assert not w.session.editing and "## Added from the test" in after
        assert after.index("## Added from the test") > after.index("This is a **longpage**")
        assert not [d for d in app.drafts.load_all() if d.path == lp], "draft left after Done"
        # Changed on disk while viewing: reloads.
        with open(lp, "a", encoding="utf-8") as f:
            f.write("\nAppended elsewhere.\n")
        spin(120)
        assert "Appended elsewhere." in w.session.text, "no reload after an outside change"
        w.close(); spin(10)

        dk = os.path.join(DOCS, "quarterly-review.glidedeck")
        d = app.open_path(dk); spin(30)
        n = len(G.cards(d.session.doc))
        d.activate_action("win.edit", None); d.session.select_card(1); spin(10)
        d.activate_action("win.insert-new", None); spin(20)
        panel = d.view._panel
        assert panel is not None and panel.index == 2
        panel.editor.get_buffer().set_text("## Typed on the new card")
        d.activate_action("win.edit", None); spin(10)
        cards = G.cards(ParsedDoc.parse(read(dk).decode()))
        assert len(cards) == n + 1, len(cards)
        assert G.card_title(ParsedDoc.parse(read(dk).decode()), cards[2]) == "Typed on the new card"
        d.activate_action("win.play-current", None); spin(30)
        p = Presenter.current
        assert p is not None and p.index == 2
        p.go(1); spin(40)
        assert p.index == 3
        p.stop(); spin(10)
        assert Presenter.current is None and d.session.current_card_index == 3
        d.close(); spin(10)

        fp = os.path.join(DOCS, "club-members.flipfile")
        f = app.open_path(fp); spin(30)
        f.activate_action("win.view-table", None); spin(10)
        assert f.view.stack.get_visible_child_name() == "table"
        f.activate_action("win.view-cards", None)
        f.activate_action("win.edit", None); spin(5)
        f.activate_action("win.insert-new", None); spin(10)
        key = f.session.selected_record
        f.session.set_value(key, 0, "Rosalind Franklin"); spin(10)
        f.activate_action("win.edit", None); spin(10)
        ff = F.parse(ParsedDoc.parse(read(fp).decode()))
        assert ff.records[-1].value(0) == "Rosalind Franklin" and ff.records[-1].id == key
        f.close(); spin(10)

        csv = os.path.join(DOCS, "people.csv")
        with open(csv, "w") as fh:
            fh.write("Name,Phone\nAda,1\n")
        c = app.open_path(csv); spin(20)
        assert not c.session.can_edit and c.readonly_banner.get_revealed()
        assert not c.lookup_action("edit").get_enabled()
        c.close(); spin(10)

        n = app.new_document("longpage"); spin(20)
        assert n.session.editing and n.session.path is None
        n.session.replace_block(1, "Unsaved words."); spin(10)
        n.quit_quietly(); spin(10)
        assert any(dr.path is None and "Unsaved words." in dr.text for dr in app.drafts.load_all())
    except Exception as e:
        import traceback; traceback.print_exc(); errors.append(e)
    app.quit()
    return False

app.connect("activate", lambda *_: GLib.timeout_add(300, drive))
app.run([sys.argv[0]])
sys.exit(1 if errors else 0)
'''


def have_display() -> bool:
    if not (os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")):
        return False
    try:
        import gi
        gi.require_version("Gtk", "4.0")
        gi.require_version("Adw", "1")
        return True
    except (ImportError, ValueError):
        return False


class StubImportTests(unittest.TestCase):
    def test_every_gtk4_module_imports_with_a_stub_gi(self):
        code = "import importlib\n" + "".join(f"importlib.import_module({m!r})\n" for m in MODULES)
        env = dict(os.environ, PYTHONPATH=os.pathsep.join([os.path.join(ROOT, "tests", "stubs"), ROOT]))
        r = subprocess.run([sys.executable, "-c", code], env=env, cwd=ROOT, capture_output=True, text=True,
                           timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_entry_point_compiles(self):
        import py_compile
        py_compile.compile(os.path.join(ROOT, "qdvc_tinybuero.py"), doraise=True)


@unittest.skipUnless(have_display(), "needs GTK 4, libadwaita and a display (try xvfb-run)")
class WindowTests(unittest.TestCase):
    def test_view_edit_done_present_and_drafts(self):
        tmp = tempfile.mkdtemp(prefix="tinybuero-smoke-")
        self.addCleanup(shutil.rmtree, tmp, True)
        docs = os.path.join(tmp, "docs")
        shutil.copytree(EXAMPLES, docs)
        env = dict(os.environ, XDG_CONFIG_HOME=os.path.join(tmp, "config"),
                   XDG_STATE_HOME=os.path.join(tmp, "state"), GTK_A11Y="none")
        code = f"ROOT = {ROOT!r}\nDOCS = {docs!r}\n" + DRIVER
        r = subprocess.run([sys.executable, "-c", code], env=env, capture_output=True, text=True, timeout=180)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)


if __name__ == "__main__":
    unittest.main()
