"""The format core: parsing, and above all the promise that edits leave
everything they don't touch exactly as it was (COMMON §6).

Ports of the macOS core's CoreTests.swift (which are the Android core's
CoreTest cases), so the three cores agree, plus a few cases of this edition's.
"""

import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from qdvc import blocks as B  # noqa: E402
from qdvc import directives as D  # noqa: E402
from qdvc import document as Doc  # noqa: E402
from qdvc import flipfile as F  # noqa: E402
from qdvc import glidedeck as G  # noqa: E402
from qdvc import inline as I  # noqa: E402
from qdvc import markup as M  # noqa: E402
from qdvc import mdedit as E  # noqa: E402
from qdvc import outline as O  # noqa: E402
from qdvc import sidecar as S  # noqa: E402
from qdvc.document import ParsedDoc  # noqa: E402
from qdvc.frontmatter import FrontMatter, YamlValue  # noqa: E402
from qdvc.sourcetext import SourceText, decode  # noqa: E402

EXAMPLES = os.path.join(os.path.dirname(ROOT), "examples")

LONGPAGE = ('---\ntinybuero: "longpage/1"\ntitle: "Trip"\nfont: serif\n---\n\n'
            "# Trip notes\n\nA *week* in **Tasmania**,\nmostly outdoors.\n\n"
            "- [x] Rain jacket\n- [ ] Boots\n\n> [!TIP]\n> Pack layers.\n\n"
            "| Day | Plan |\n| --- | --: |\n| Mon | Hike |\n\n```kotlin\nval x = 1\n```\n")

DECK = ('---\ntinybuero: "glidedeck/1"\ncard-numbers: "number"\n---\n\n'
        "::card{layout=title background=accent}\n\n# Hello\n\nSub\n\n:::notes\nSay hi\n:::\n\n"
        "::card{layout=content}\n\n## Two\n\n:::box{x=24 y=440 w=312 h=150 anchor=bottom style=card}\n**42%**\n:::\n")

FLIP = ('---\ntinybuero: "flipfile/1"\nsort: "Name"\n---\n\n:::fields\nName type=text role=title\n'
        '"Key holder" type=boolean\nNotes type=longtext\n:::\n\n:::records\n_id,Name,Key holder,Notes\n'
        '11111111-1111-4111-8111-111111111111,Ada,true,"Line one\nLine two"\n'
        "22222222-2222-4222-8222-222222222222,Grace,false,\n:::\n")


class CoreTests(unittest.TestCase):

    def test_source_text_keeps_line_endings(self):
        s = SourceText("a\r\nb\r\n\r\nc")
        self.assertEqual(s.lines, ["a", "b", "", "c"])
        self.assertEqual(s.line_ending, "\r\n")
        self.assertEqual(s.slice(1, 3), "b\r\n\r\n")
        self.assertFalse(s.ends_with_newline)

    def test_bom_is_dropped(self):
        self.assertEqual(decode(b"\xef\xbb\xbfx"), "x")

    def test_front_matter_uses_the_core_schema(self):
        fm = FrontMatter.parse(SourceText('---\na: no\nb: "q\\"x"\nc: 1.10\nd: true\n---\n'))
        self.assertEqual(fm.string("a"), "no")
        self.assertEqual(fm.string("b"), 'q"x')
        self.assertEqual(fm.string("c"), "1.10")
        self.assertEqual(fm.entry("d").value, YamlValue("bool", True))

    def test_front_matter_edit_touches_one_line(self):
        order = ["tinybuero", "title", "lang", "theme", "font"]
        out = FrontMatter.with_string(SourceText(LONGPAGE), "font", "mono", order)
        self.assertEqual(out, LONGPAGE.replace("font: serif", 'font: "mono"'))
        added = FrontMatter.with_string(SourceText(out), "lang", "en-AU", order)
        self.assertIn('title: "Trip"\nlang: "en-AU"\nfont: "mono"', added)

    def test_blocks_are_recognised(self):
        doc = ParsedDoc.parse(LONGPAGE)
        kinds = [type(b.block) for b in doc.blocks]
        self.assertEqual(kinds, [B.Heading, B.Paragraph, B.ListBlock, B.Quote, B.Table, B.Code])
        self.assertEqual([i.task for i in doc.blocks[2].block.items], [True, False])
        self.assertEqual(doc.blocks[3].block.alert, "TIP")
        self.assertEqual(doc.blocks[4].block.aligns, [B.ALIGN_NONE, B.ALIGN_RIGHT])
        self.assertEqual(doc.blocks[4].block.rows, [["Mon", "Hike"]])
        self.assertEqual(doc.font(), "serif")
        self.assertEqual(doc.title(), "Trip")

    def test_nested_lists_and_ordered_start(self):
        doc = ParsedDoc.parse("3. one\n4. two\n   - inner\n")
        self.assertEqual(len(doc.blocks), 1)
        lst = doc.blocks[0].block
        self.assertTrue(lst.ordered)
        self.assertEqual(lst.start, 3)
        self.assertEqual(len(lst.items), 2)
        self.assertTrue(any(isinstance(c, B.ListBlock) for c in lst.items[1].children))

    def test_setext_and_thematic_break(self):
        doc = ParsedDoc.parse("Title\n=====\n\n---\n\nPara\n---\n")
        self.assertEqual(doc.blocks[0].block, B.Heading(1, "Title"))
        self.assertEqual(doc.blocks[1].block, B.ThematicBreak())
        self.assertEqual(doc.blocks[2].block, B.Heading(2, "Para"))

    def test_directives_only_at_top_level(self):
        doc = ParsedDoc.parse("::card{layout=title}\n\n```\n:::box\n```\n\n:::box{x=1 y=2 w=3 h=4}\nHi\n:::\n")
        self.assertIsInstance(doc.blocks[0].block, B.Leaf)
        self.assertIsInstance(doc.blocks[1].block, B.Code)
        c = doc.blocks[2].block
        self.assertIsInstance(c, B.Container)
        self.assertEqual(c.content, ["Hi"])
        self.assertEqual(c.directive.int_attr("w"), 3)

    def test_attributes_quote_exactly_when_needed(self):
        attrs = D.parse_attrs('type=bar data="Costs!A2:B6" x=24 name="a \\"b\\"" flag')
        self.assertEqual(attrs[1].value, "Costs!A2:B6")
        self.assertEqual(attrs[3].value, 'a "b"')
        self.assertEqual(attrs[4].value, "true")
        self.assertEqual(D.format_value("image/png"), "image/png")
        self.assertEqual(D.format_value("two words"), '"two words"')

    def test_inline_emphasis_links_and_code(self):
        inl = I.parse('A *b* **c** ~~d~~ `e` [f](https://x.org "T") ![g](image:1.png)')
        self.assertIn(I.Emph([I.Text("b")]), inl)
        self.assertIn(I.Strong([I.Text("c")]), inl)
        self.assertIn(I.Strike([I.Text("d")]), inl)
        self.assertIn(I.CodeSpan("e"), inl)
        self.assertIn(I.Link("https://x.org", "T", [I.Text("f")]), inl)
        self.assertIn(I.Image("image:1.png", "g", None), inl)

    def test_inline_edge_cases(self):
        # Intraword underscores don't emphasise; nested emphasis does.
        self.assertEqual(I.parse("snake_case_name"), [I.Text("snake_case_name")])
        nested = I.parse("***both***")
        self.assertEqual(len(nested), 1)
        self.assertEqual(I.plain_text(nested), "both")
        self.assertEqual(I.parse("a   \nb"), [I.Text("a"), I.HardBreak(), I.Text("b")])
        self.assertEqual(I.plain_text(I.parse("2 * 3 * 4")), "2 * 3 * 4")
        bare = I.parse("see https://example.org/a.")
        self.assertIn(I.Link("https://example.org/a", None, [I.Text("https://example.org/a")]), bare)
        self.assertEqual(I.plain_text(I.parse("not [a link]")), "not [a link]")

    def test_replacing_one_block_leaves_the_rest_untouched(self):
        crlf = LONGPAGE.replace("\n", "\r\n")
        doc = ParsedDoc.parse(crlf)
        out = Doc.replace_block(doc, 1, "New paragraph.")
        self.assertEqual(out, crlf.replace("A *week* in **Tasmania**,\r\nmostly outdoors.", "New paragraph."))

    def test_insert_delete_and_move_round_trip(self):
        doc = ParsedDoc.parse(LONGPAGE)
        d2 = ParsedDoc.parse(Doc.insert_after(doc, 0, "## Added"))
        self.assertEqual(d2.blocks[1].block, B.Heading(2, "Added"))
        self.assertEqual(Doc.delete_block(d2, 1), LONGPAGE)
        d3 = ParsedDoc.parse(Doc.move_block(doc, 1, -1))
        self.assertIsInstance(d3.blocks[0].block, B.Paragraph)
        self.assertEqual(Doc.move_block(d3, 0, 1), LONGPAGE)
        moved = ParsedDoc.parse(Doc.move_block_to(doc, 0, 3))
        self.assertEqual(Doc.move_block_to(moved, 3, 0), LONGPAGE)

    def test_insert_into_an_empty_body(self):
        doc = ParsedDoc.parse('---\ntinybuero: "longpage/1"\n---\n')
        self.assertEqual(Doc.insert_after(doc, -1, "# Hi"), '---\ntinybuero: "longpage/1"\n---\n\n# Hi\n')

    def test_cards_and_boxes(self):
        doc = ParsedDoc.parse(DECK)
        cards = G.cards(doc)
        self.assertEqual(len(cards), 2)
        self.assertEqual(cards[0].layout, "title")
        self.assertFalse(cards[0].shows_number)
        self.assertEqual(len(cards[0].notes), 1)
        self.assertEqual(len(cards[1].boxes), 1)
        self.assertEqual(cards[1].boxes[0].anchor, "bottom")
        self.assertEqual(G.card_title(doc, cards[1]), "Two")
        self.assertEqual(G.card_numbers(doc), "number")

    def test_card_edits_round_trip(self):
        doc = ParsedDoc.parse(DECK)
        cards = G.cards(doc)
        self.assertEqual(G.replace_body(doc, cards[1], G.body_edit_text(doc, cards[1])), DECK)
        d2 = ParsedDoc.parse(G.move(doc, cards, 0, 1))
        c2 = G.cards(d2)
        self.assertEqual(c2[0].layout, "content")
        self.assertEqual(G.move(d2, c2, 0, 1), DECK)
        added = ParsedDoc.parse(G.insert_after(doc, cards, 1, "statement", "**Big**"))
        self.assertEqual(len(G.cards(added)), 3)
        self.assertEqual(G.delete(added, G.cards(added), 2), DECK)
        relaid = G.replace_directive(doc, cards[1], [D.Attr("layout", "hero"), D.Attr("background", "image:a.jpg")])
        self.assertIn("::card{layout=hero background=image:a.jpg}\n\n## Two", relaid)
        self.assertEqual(G.move_to(ParsedDoc.parse(G.move_to(doc, 1, 0)), 0, 1), DECK)

    def test_csv_quotes_and_line_breaks(self):
        rows = F.csv_parse('a,"b,c","say ""hi"""\r\nx,"two\nlines",\n')
        self.assertEqual(rows[0].cells, ["a", "b,c", 'say "hi"'])
        self.assertEqual(rows[1].cells, ["x", "two\nlines", ""])
        self.assertEqual(rows[1].raw, 'x,"two\nlines",\n')
        self.assertEqual(F.csv_format_cell(":::"), '":::"')

    def test_flipfile_parses(self):
        ff = F.parse(ParsedDoc.parse(FLIP))
        self.assertEqual([f.name for f in ff.fields], ["Name", "Key holder", "Notes"])
        self.assertEqual(ff.fields[1].type, "boolean")
        self.assertEqual(len(ff.records), 2)
        self.assertEqual(ff.records[0].value(2), "Line one\nLine two")
        self.assertEqual(ff.title_column, 0)
        self.assertEqual(ff.sort_column, 0)

    def test_flipfile_edits_keep_other_rows(self):
        ff = F.parse(ParsedDoc.parse(FLIP))
        edited = list(ff.records)
        edited[1] = F.FlipRecord(edited[1].id, ["Grace Hopper", "true", ""])
        edited.append(F.FlipRecord(None, ["Mary", "false", "Bees"]))
        out = F.with_records(ff, edited, make_id=lambda: "33333333-3333-4333-8333-333333333333")
        expected = FLIP.replace(
            "22222222-2222-4222-8222-222222222222,Grace,false,\n",
            "22222222-2222-4222-8222-222222222222,Grace Hopper,true,\n"
            "33333333-3333-4333-8333-333333333333,Mary,false,Bees\n")
        self.assertEqual(out, expected)
        # Unchanged records round-trip exactly.
        self.assertEqual(F.with_records(ff, ff.records), FLIP)

    def test_duplicate_and_missing_ids_are_replaced_on_save(self):
        text = FLIP.replace("22222222-2222-4222-8222-222222222222", "11111111-1111-4111-8111-111111111111")
        ff = F.parse(ParsedDoc.parse(text))
        counter = iter(range(10))
        out = F.with_records(ff, ff.records, make_id=lambda: f"new-{next(counter)}") or ""
        self.assertIn("new-0,Grace,false,", out)

    def test_schema_changes(self):
        ff = F.parse(ParsedDoc.parse(FLIP))
        # Only a type changes: the records keep their text.
        plan = [F.ColumnPlan(F.Field(f.name, f.type, f.role, list(f.options), f.currency), i)
                for i, f in enumerate(ff.fields)]
        plan[2].field.type = "text"
        retyped = F.with_schema(ff, plan) or ""
        self.assertEqual(retyped, FLIP.replace("Notes type=longtext", "Notes type=text"))
        # A new column: every row gains an empty value.
        plan.append(F.ColumnPlan(F.Field("Phone", "phone"), None))
        widened = F.parse(ParsedDoc.parse(F.with_schema(ff, plan) or ""))
        self.assertEqual([f.name for f in widened.fields], ["Name", "Key holder", "Notes", "Phone"])
        self.assertEqual(widened.records[1].values, ["Grace", "false", "", ""])
        self.assertEqual(widened.records[0].id, "11111111-1111-4111-8111-111111111111")

    def test_plain_csv_is_read_only(self):
        ff = F.parse_csv("Name,Phone\nAda,1\n")
        self.assertTrue(ff.read_only)
        self.assertEqual(ff.fields[0].role, "title")
        self.assertEqual(ff.records[0].value(0), "Ada")
        self.assertIsNone(F.with_records(ff, ff.records))

    def test_slugs_like_github(self):
        s = O.Slugger()
        self.assertEqual(s.slug("Cost summary!"), "cost-summary")
        self.assertEqual(s.slug("Cost summary"), "cost-summary-1")

    def test_kinds_and_sidecar_names(self):
        self.assertEqual(Doc.kind_from_name("Pitch.GLIDEDECK"), Doc.GLIDEDECK)
        self.assertEqual(Doc.shown_as(Doc.MARKDOWN), Doc.LONGPAGE)
        self.assertIsNone(Doc.kind_from_name("x.txt"))
        self.assertEqual(Doc.sidecar_name("trip.longpage"), "trip.longpage-images")
        self.assertTrue(S.is_entry_name("0b9a7c64-2f4e-4d1a-9c3b-5e8f1a2d6c70.jpg"))

    def test_templates_parse(self):
        self.assertEqual(len(G.cards(ParsedDoc.parse(O.template_glidedeck("Deck")))), 2)
        ff = F.parse(ParsedDoc.parse(O.template_flipfile("People")))
        self.assertEqual(len(ff.records), 0)
        self.assertEqual(len(ff.fields), 2)
        self.assertEqual(ParsedDoc.parse(O.template_glidedeck("Deck")).title(), "Deck")

    def test_sidecar_round_trip_is_reproducible(self):
        a = "0b9a7c64-2f4e-4d1a-9c3b-5e8f1a2d6c70.jpg"
        b = "1b9a7c64-2f4e-4d1a-9c3b-5e8f1a2d6c70.png"
        entries = {b: bytes([1, 2, 3]), a: bytes([7] * 100)}
        z = S.write(entries)
        self.assertEqual(z, S.write(entries))
        self.assertEqual(S.read(z), entries)
        self.assertEqual(S.crc32(b"123456789"), 0xCBF43926)
        text = f"![x](image:{a}) and ![y](image:{b})"
        self.assertEqual(S.references(text), {a, b})
        self.assertEqual(S.entries_to_remove({a}, {b}, set(), {a, b}), {a, b})
        self.assertEqual(S.entries_to_remove(set(), set(), set(), {a}), set())

    def test_example_documents_survive_no_op_edits(self):
        """The repository's example documents: every block survives a no-op edit exactly."""
        found = 0
        for name in sorted(os.listdir(EXAMPLES)):
            kind = Doc.kind_from_name(name)
            if kind is None:
                continue
            found += 1
            with open(os.path.join(EXAMPLES, name), "rb") as f:
                text = decode(f.read())
            doc = ParsedDoc.parse(text)
            for i in range(len(doc.blocks)):
                self.assertEqual(Doc.replace_block(doc, i, doc.block_edit_text(i)), text, f"{name} block {i}")
            if kind == Doc.GLIDEDECK:
                cs = G.cards(doc)
                self.assertTrue(cs)
                for c in cs:
                    self.assertEqual(G.replace_body(doc, c, G.body_edit_text(doc, c)), text, f"{name} card {c.index}")
            elif kind == Doc.FLIPFILE:
                ff = F.parse(doc)
                self.assertTrue(ff.records)
                self.assertEqual(F.with_records(ff, ff.records), text)
        self.assertGreaterEqual(found, 3)
        # The example sidecar opens.
        self.assertTrue(S.read_file(os.path.join(EXAMPLES, "welcome.longpage-images")))


class EditionTests(unittest.TestCase):
    """Cases of this edition's own."""

    def test_example_sidecar_rewrites_like_the_mac_writer(self):
        """Rewriting the example sidecar keeps every image byte for byte and is
        stable. The bytes differ from the example only in the central directory's
        "version made by" and external attributes: tools/make_image_sidecar.py
        writes Unix (3) and mode 0644 there, and the macOS writer, which this one
        matches, writes MS-DOS (0) and 0. COMMON §9.4 doesn't pin these fields
        (docs/MAINTENANCE.md §3)."""
        path = os.path.join(EXAMPLES, "welcome.longpage-images")
        with open(path, "rb") as f:
            original = f.read()
        entries = S.read(original)
        rewritten = S.write(entries)
        self.assertEqual(S.read(rewritten), entries)
        self.assertEqual(S.write(S.read(rewritten)), rewritten)
        self.assertEqual(len(rewritten), len(original))
        diff = [i for i in range(len(original)) if original[i] != rewritten[i]]
        cd = rewritten.rfind(b"PK\x01\x02")
        # Byte cd+5 is the high byte of "version made by"; cd+38..41 the external attributes.
        self.assertTrue(set(diff) <= {cd + 5} | set(range(cd + 38, cd + 42)), diff)

    def test_svg_entries_are_deflated_and_read_back(self):
        svg = b"<svg xmlns='http://www.w3.org/2000/svg'>" + b"<g/>" * 200 + b"</svg>"
        name = "2b9a7c64-2f4e-4d1a-9c3b-5e8f1a2d6c70.svg"
        z = S.write({name: svg})
        self.assertLess(len(z), len(svg))
        self.assertEqual(S.read(z), {name: svg})

    def test_card_links_by_number_and_id(self):
        with open(os.path.join(EXAMPLES, "quarterly-review.glidedeck"), encoding="utf-8") as f:
            doc = ParsedDoc.parse(f.read())
        self.assertEqual(G.card_index(doc, "members"), 2)
        self.assertEqual(G.card_index(doc, "card-4"), 3)
        self.assertEqual(G.card_index(doc, "next-quarter"), 3)
        self.assertIsNone(G.card_index(doc, "card-99"))

    def test_lone_cr_files_and_missing_final_newline(self):
        text = "---\rtinybuero: \"longpage/1\"\r---\r\r# A\r\rB"
        doc = ParsedDoc.parse(text)
        self.assertEqual(doc.source.line_ending, "\r")
        self.assertEqual(len(doc.blocks), 2)
        out = Doc.insert_after(doc, 1, "C")
        self.assertEqual(out, text + "\r\rC\r")

    def test_yaml_1_1_traps_stay_strings(self):
        fm = FrontMatter.parse(SourceText("---\nx: on\ny: off\nz: y\nv: 1.10\n---\n"))
        self.assertEqual([fm.string(k) for k in "xyzv"], ["on", "off", "y", "1.10"])
        self.assertEqual(fm.entry("x").value.kind, "str")

    def test_unknown_directives_and_html_survive(self):
        text = "# A\n\n::chart{type=bar}\n\n<div>\nraw\n</div>\n\n:::future\nstuff\n:::\n"
        doc = ParsedDoc.parse(text)
        self.assertEqual([type(b.block) for b in doc.blocks], [B.Heading, B.Leaf, B.Html, B.Container])
        self.assertEqual(Doc.replace_block(doc, 0, "# B"), text.replace("# A", "# B"))

    def test_unclosed_container_runs_to_the_end(self):
        doc = ParsedDoc.parse(":::notes\nhello\n\nworld\n")
        self.assertEqual(len(doc.blocks), 1)
        self.assertFalse(doc.blocks[0].block.closed)

    def test_record_groups_sort_group_and_search(self):
        with open(os.path.join(EXAMPLES, "club-members.flipfile"), encoding="utf-8") as f:
            ex = f.read()
        ff = F.parse(ParsedDoc.parse(ex))
        groups = F.record_groups(ff)
        self.assertEqual([g.title for g in groups], ["North", "Orchard", "South"])
        self.assertEqual([ff.records[i].value(0) for i in F.flat(groups)],
                         ["Ada Lovelace", "Grace Hopper", "Mary Somerville", "Sam Okafor"])
        found = F.record_groups(ff, search="pump")
        self.assertEqual([ff.records[i].value(0) for i in F.flat(found)], ["Mary Somerville"])
        desc = F.record_groups(ff, sort_column=0, ascending=False)
        self.assertEqual([ff.records[i].value(0) for i in F.flat(desc)],
                         ["Sam Okafor", "Mary Somerville", "Grace Hopper", "Ada Lovelace"])

    def test_natural_sort(self):
        names = ["item 10", "Item 2", "item 1"]
        self.assertEqual(sorted(names, key=F.natural_key), ["item 1", "Item 2", "item 10"])

    def test_markup_escapes_and_links(self):
        m = M.markdown_markup('a <b> & [x](https://e.org/?a=1&b="2") `c`')
        self.assertIn("a &lt;b&gt; &amp; ", m)
        self.assertIn('<a href="https://e.org/?a=1&amp;b=&quot;2&quot;">x</a>', m)
        self.assertIn('font_family="monospace"', m)
        plain = M.markdown_markup("[x](y)", clickable=False, link_colour="#ff0000")
        self.assertEqual(plain, '<span underline="single" foreground="#ff0000">x</span>')

    def test_word_count_and_outline(self):
        doc = ParsedDoc.parse(LONGPAGE)
        self.assertEqual([e.title for e in O.longpage(doc)], ["Trip notes"])
        self.assertGreater(O.word_count(doc), 10)


class EditorHelperTests(unittest.TestCase):
    def test_return_continues_lists_and_quotes(self):
        self.assertEqual(E.continue_list("- one"), ("\n- ", False))
        self.assertEqual(E.continue_list("  3. three"), ("\n  4. ", False))
        self.assertEqual(E.continue_list("- [x] done"), ("\n- [ ] ", False))
        self.assertEqual(E.continue_list("> said"), ("\n> ", False))
        self.assertEqual(E.continue_list("- "), ("", True))
        self.assertIsNone(E.continue_list("plain text"))

    def test_prefixes_and_headings(self):
        self.assertEqual(E.toggle_prefix(["a", "b"], "1. "), ["1. a", "2. b"])
        self.assertEqual(E.toggle_prefix(["1. a", "2. b"], "1. "), ["a", "b"])
        self.assertEqual(E.toggle_prefix(["- a"], "- [ ] "), ["- [ ] a"])
        self.assertEqual(E.toggle_prefix(["> a", ""], "> "), ["a", ""])
        self.assertEqual(E.set_heading("## Old", 1), "# Old")
        self.assertEqual(E.set_heading("# Old", 0), "Old")


if __name__ == "__main__":
    unittest.main()
