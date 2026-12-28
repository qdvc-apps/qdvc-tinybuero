"""The session (edit mode, undo, actions), drafts, config, links and file IO:
the behaviour CONCEPT §3.3 asks for, without GTK."""

import os
import shutil
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from qdvc import blocks as B  # noqa: E402
from qdvc import flipfile as F  # noqa: E402
from qdvc import glidedeck as G  # noqa: E402
from qdvc import links as L  # noqa: E402
from qdvc import sidecar as S  # noqa: E402
from qdvc.config import Config  # noqa: E402
from qdvc.document import ParsedDoc  # noqa: E402
from qdvc.drafts import Draft, DraftStore, key_for  # noqa: E402
from qdvc.fileio import is_portal_path, read_document, write_document  # noqa: E402
from qdvc.session import BLOCK_TEMPLATES, DocSession, template  # noqa: E402

EXAMPLES = os.path.join(os.path.dirname(ROOT), "examples")


def _bytes(path: str) -> bytes:
    with open(path, "rb") as f:
        return f.read()


class Temp(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="tinybuero-test-")
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def copy_example(self, name: str) -> str:
        dst = os.path.join(self.tmp, name)
        shutil.copy(os.path.join(EXAMPLES, name), dst)
        side = os.path.join(EXAMPLES, name + "-images")
        if os.path.exists(side):
            shutil.copy(side, dst + "-images")
        return dst


class ReadOnlyByDefaultTests(Temp):

    def test_opening_and_viewing_never_writes(self):
        path = self.copy_example("welcome.longpage")
        before = _bytes(path)
        mtime = os.stat(path).st_mtime_ns
        s = DocSession.open(path)
        self.assertFalse(s.editing)
        s.set_text("changed", "Typing")  # refused: not editing
        s.insert_block("x")
        self.assertEqual(s.text, before.decode())
        s.start_editing()
        s.end_editing()  # Done without changes
        self.assertFalse(s.save())
        self.assertEqual(_bytes(path), before)
        self.assertEqual(os.stat(path).st_mtime_ns, mtime)

    def test_done_writes_once_with_the_files_line_endings(self):
        path = os.path.join(self.tmp, "crlf.longpage")
        with open(path, "wb") as f:
            f.write(b'---\r\ntinybuero: "longpage/1"\r\n---\r\n\r\n# A\r\n\r\nB\r\n')
        s = DocSession.open(path)
        s.start_editing()
        s.insert_block("C")
        s.replace_block(2, "C, changed")
        self.assertTrue(s.save())
        s.end_editing()
        self.assertEqual(_bytes(path),
                         b'---\r\ntinybuero: "longpage/1"\r\n---\r\n\r\n# A\r\n\r\nB\r\n\r\nC, changed\r\n')

    def test_discard_restores_and_leaves_the_file_alone(self):
        path = self.copy_example("quarterly-review.glidedeck")
        before = read_document(path)
        s = DocSession.open(path)
        s.start_editing()
        s.add_card("statement")
        s.delete_card()
        s.discard_changes()
        self.assertFalse(s.editing)
        self.assertEqual(s.text, before)
        self.assertEqual(read_document(path), before)

    def test_csv_and_newer_versions_are_read_only(self):
        csv = os.path.join(self.tmp, "people.csv")
        with open(csv, "w") as f:
            f.write("Name,Phone\nAda,1\n")
        s = DocSession.open(csv)
        self.assertFalse(s.can_edit)
        self.assertIn("CSV", s.read_only_reason)
        self.assertFalse(s.start_editing())
        newer = os.path.join(self.tmp, "future.longpage")
        with open(newer, "w") as f:
            f.write('---\ntinybuero: "longpage/2"\n---\n\n# Hi\n')
        s2 = DocSession.open(newer)
        self.assertFalse(s2.can_edit)
        self.assertIn("longpage/2", s2.read_only_reason)

    def test_unwritable_files_say_so(self):
        path = self.copy_example("welcome.longpage")
        s = DocSession(
            "longpage", read_document(path), path, writable=False)
        self.assertFalse(s.can_edit)
        self.assertIn("permission", s.read_only_reason)


class UndoAndActionTests(Temp):

    def session(self, name):
        s = DocSession.open(self.copy_example(name))
        s.start_editing()
        return s

    def test_undo_and_redo(self):
        s = self.session("welcome.longpage")
        original = s.text
        s.insert_block(template("heading2").markdown)
        s.move_block(-1)
        self.assertEqual(s.undo_action(), "Move Up")
        self.assertTrue(s.undo())
        self.assertTrue(s.undo())
        self.assertEqual(s.text, original)
        self.assertTrue(s.redo())
        self.assertIn("## Heading", s.text)
        self.assertFalse(s.redo() and s.redo())

    def test_block_insertion_point_and_delete(self):
        s = self.session("welcome.longpage")
        s.selected_block = 0
        i = s.insert_block("Hello", select=True)
        self.assertEqual(i, 1)
        self.assertEqual(s.active_block, 1)
        self.assertEqual(s.doc.blocks[1].block, B.Paragraph("Hello"))
        s.delete_block()
        self.assertNotIn("\nHello\n", s.text)

    def test_open_editor_is_committed_before_another_action(self):
        s = self.session("welcome.longpage")
        s.begin_block_edit(1)
        s.pending_commit = lambda: s.replace_block(1, "Edited paragraph.")
        s.begin_block_edit(3)
        self.assertEqual(s.doc.blocks[1].block, B.Paragraph("Edited paragraph."))
        self.assertEqual(s.active_block, 3)

    def test_ticking_a_checklist_item(self):
        s = self.session("welcome.longpage")
        idx = next(i for i, b in enumerate(s.doc.blocks)
                   if isinstance(b.block, B.ListBlock) and b.block.items[0].task is not None)
        s.toggle_task(idx, 1)
        self.assertIn("- [x] Make your first longpage", s.text)
        s.toggle_task(idx, 0)
        self.assertIn("- [ ] Read this page", s.text)

    def test_card_actions(self):
        s = self.session("quarterly-review.glidedeck")
        n = len(s.cards)
        s.select_card(2)
        s.duplicate_card()
        self.assertEqual(len(s.cards), n + 1)
        self.assertEqual(s.current_card_index, 3)
        self.assertIsNone(s.cards[3].id)  # a duplicate doesn't repeat the id
        self.assertEqual(s.cards[2].id, "members")
        s.set_card_attribute("layout", "hero")
        self.assertEqual(s.cards[3].layout, "hero")
        s.move_card(-1)
        self.assertEqual(s.cards[2].layout, "hero")
        s.replace_card_body(2, "# New body")
        self.assertEqual(G.card_title(s.doc, s.cards[2]), "New body")
        s.delete_card()
        self.assertEqual(len(s.cards), n)

    def test_record_actions_and_schema(self):
        s = self.session("club-members.flipfile")
        rid = s.add_record()
        self.assertEqual(s.selected_record, rid)
        s.set_value(rid, 0, "Rosalind Franklin")
        ff = s.flipfile
        self.assertEqual(ff.records[-1].value(0), "Rosalind Franklin")
        self.assertEqual(ff.records[-1].id, rid)
        plan = [F.ColumnPlan(f, i) for i, f in enumerate(ff.fields)] + [F.ColumnPlan(F.Field("Bed", "number"), None)]
        s.set_schema(plan, "Add Field")
        self.assertEqual(s.flipfile.fields[-1].name, "Bed")
        s.delete_record(rid)
        self.assertNotIn("Rosalind", s.text)
        # Every untouched record kept its exact row.
        original = read_document(os.path.join(EXAMPLES, "club-members.flipfile"))
        for line in original.splitlines():
            if line.startswith("7d6ccd08"):
                self.assertIn(line + ",", s.text)  # the new empty Bed column was appended

    def test_front_matter_settings(self):
        s = self.session("quarterly-review.glidedeck")
        s.set_front_matter("transition", "fade")
        self.assertEqual(G.transition(s.doc), "fade")
        s.set_front_matter("font", "serif")
        self.assertIn('theme: "default"\nfont: "serif"\nglide:', s.text)


class ImageTests(Temp):

    def test_session_images_are_removed_on_done_others_kept(self):
        path = self.copy_example("welcome.longpage")
        s = DocSession.open(path)
        self.assertEqual(s.images.state, "loaded")
        kept_unused = "11111111-1111-4111-8111-111111111111.png"
        s.images.add(kept_unused, b"\x89PNG unused", path)  # already unreferenced before editing
        s.start_editing()
        name = s.add_image(b"\x89PNG new", "png")
        s.insert_image_refs([name])
        self.assertIn(f"image:{name}", s.text)
        figure = next(i for i, b in enumerate(s.doc.blocks) if "image:e2a47841" in s.doc.block_source(i))
        s.delete_block(figure)
        s.save()
        s.end_editing()
        entries = S.read_file(path + "-images")
        self.assertIn(name, entries)
        self.assertIn(kept_unused, entries)
        self.assertNotIn("e2a47841-1f74-4810-a63f-5a50b77674b6.jpg", entries)
        self.assertEqual(s.unused_images(), {kept_unused})

    def test_inserted_then_removed_image_goes_and_last_image_deletes_the_sidecar(self):
        path = os.path.join(self.tmp, "p.longpage")
        write_document(path, '---\ntinybuero: "longpage/1"\n---\n\n# P\n')
        s = DocSession.open(path)
        self.assertEqual(s.images.state, "missing")
        s.start_editing()
        name = s.add_image(b"GIF89a", "gif")
        s.insert_image_refs([name])
        s.undo()
        s.save()
        s.end_editing()
        self.assertFalse(os.path.exists(path + "-images"))

    def test_save_as_copies_the_sidecar(self):
        path = self.copy_example("welcome.longpage")
        s = DocSession.open(path)
        new = os.path.join(self.tmp, "copy.longpage")
        s.save_as(new)
        self.assertTrue(os.path.exists(new + "-images"))
        self.assertEqual(s.path, new)
        self.assertEqual(s.images.state, "loaded")

    def test_portal_paths(self):
        self.assertTrue(is_portal_path("/run/user/1000/doc/abcd1234/trip.longpage"))
        self.assertFalse(is_portal_path("/home/me/trip.longpage"))
        s = DocSession("longpage", "# A\n", "/run/user/1000/doc/abcd/missing.longpage")
        self.assertEqual(s.images.state, "unreachable")


class NewDocumentTests(Temp):

    def test_new_documents_are_untitled_and_modified(self):
        for kind in ("longpage", "glidedeck", "flipfile"):
            s = DocSession.new(kind)
            self.assertIsNone(s.path)
            self.assertTrue(s.modified)
            self.assertTrue(s.suggested_name().endswith("." + kind))
            path = os.path.join(self.tmp, s.suggested_name())
            s.save_as(path)
            self.assertFalse(s.modified)
            self.assertEqual(read_document(path), s.text)

    def test_csv_to_flipfile(self):
        text = F.csv_to_flipfile('Name,Notes\nAda,"a, b"\n', "People")
        ff = F.parse(ParsedDoc.parse(text))
        self.assertEqual([f.name for f in ff.fields], ["Name", "Notes"])
        self.assertEqual(ff.records[0].value(1), "a, b")
        self.assertTrue(S.is_entry_name(ff.records[0].id + ".png"))


class StoreTests(Temp):

    def test_drafts(self):
        store = DraftStore(os.path.join(self.tmp, "drafts"))
        k = key_for("/home/me/a.longpage")
        self.assertEqual(k, key_for("/home/me/a.longpage"))
        store.save(Draft(k, "/home/me/a.longpage", "longpage", "text ü", "base"))
        u = key_for(None)
        store.save(Draft(u, None, "glidedeck", "deck", ""))
        drafts = {d.key: d for d in store.load_all()}
        self.assertEqual(drafts[k].text, "text ü")
        self.assertIsNone(drafts[u].path)
        store.remove(k)
        self.assertEqual([d.key for d in store.load_all()], [u])

    def test_config_recent_and_views(self):
        c = Config(os.path.join(self.tmp, "cfg"))
        for i in range(20):
            c.add_recent(f"/tmp/{i}.longpage")
        self.assertEqual(len(c.recent()), 12)
        self.assertEqual(c.recent()[0], "/tmp/19.longpage")
        c.set_view("/tmp/a.glidedeck", card=3)
        c.set_view("/tmp/a.glidedeck", mode="table")
        again = Config(os.path.join(self.tmp, "cfg"))
        self.assertEqual(again.view("/tmp/a.glidedeck"), {"card": 3, "mode": "table"})

    def test_links(self):
        doc = os.path.join(EXAMPLES, "welcome.longpage")
        self.assertEqual(L.resolve("https://example.org", doc).kind, "uri")
        self.assertEqual(L.resolve("mailto:a@b.c", doc).kind, "uri")
        self.assertEqual(L.resolve("#tables", doc), L.Target("anchor", "tables"))
        t = L.resolve("quarterly-review.glidedeck#members", doc)
        self.assertEqual((t.kind, os.path.basename(t.value), t.anchor), ("document", "quarterly-review.glidedeck",
                                                                         "members"))
        self.assertEqual(L.resolve("nope.longpage", doc).kind, "missing")
        self.assertEqual(L.resolve("x.longpage", None).kind, "unknown")
        self.assertEqual(L.resolve("../README.md", doc).kind, "document")

    def test_atomic_write_keeps_the_mode(self):
        path = os.path.join(self.tmp, "m.longpage")
        write_document(path, "a")
        os.chmod(path, 0o640)
        write_document(path, "b")
        self.assertEqual(os.stat(path).st_mode & 0o777, 0o640)
        self.assertEqual(read_document(path), "b")
        leftovers = [n for n in os.listdir(self.tmp) if n.endswith(".tmp")]
        self.assertEqual(leftovers, [])

    def test_templates_are_listed_once(self):
        keys = [t.key for t in BLOCK_TEMPLATES]
        self.assertEqual(len(keys), len(set(keys)))


if __name__ == "__main__":
    unittest.main()
