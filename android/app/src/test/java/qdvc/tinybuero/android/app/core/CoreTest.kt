package qdvc.tinybuero.android.app.core

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

/**
 * The format core: parsing, and above all the promise that edits leave
 * everything they don't touch byte for byte as it was (COMMON §6).
 */
class CoreTest {

    private val longpage = "---\ntinybuero: \"longpage/1\"\ntitle: \"Trip\"\nfont: serif\n---\n\n" +
        "# Trip notes\n\nA *week* in **Tasmania**,\nmostly outdoors.\n\n" +
        "- [x] Rain jacket\n- [ ] Boots\n\n> [!TIP]\n> Pack layers.\n\n" +
        "| Day | Plan |\n| --- | --: |\n| Mon | Hike |\n\n```kotlin\nval x = 1\n```\n"

    @Test fun sourceTextKeepsLineEndings() {
        val s = SourceText("a\r\nb\r\n\r\nc")
        assertEquals(listOf("a", "b", "", "c"), s.lines)
        assertEquals("\r\n", s.lineEnding)
        assertEquals("b\r\n\r\n", s.slice(1, 3))
        assertFalse(s.endsWithNewline)
    }

    @Test fun bomIsDropped() {
        assertEquals("x", TextCodec.decode(byteArrayOf(0xEF.toByte(), 0xBB.toByte(), 0xBF.toByte(), 'x'.code.toByte())))
    }

    @Test fun frontMatterUsesTheCoreSchema() {
        val fm = FrontMatter.parse(SourceText("---\na: no\nb: \"q\\\"x\"\nc: 1.10\nd: true\n---\n"))
        assertEquals("no", fm.string("a"))
        assertEquals("q\"x", fm.string("b"))
        assertEquals("1.10", fm.string("c"))
        assertEquals(YamlValue.Bool(true), fm.entry("d")!!.value)
    }

    @Test fun frontMatterEditTouchesOneLine() {
        val src = SourceText(longpage)
        val out = FrontMatter.withString(src, "font", "mono", listOf("tinybuero", "title", "lang", "theme", "font"))
        assertEquals(longpage.replace("font: serif", "font: \"mono\""), out)
        val added = FrontMatter.withString(SourceText(out), "lang", "en-AU", listOf("tinybuero", "title", "lang", "theme", "font"))
        assertTrue(added.contains("title: \"Trip\"\nlang: \"en-AU\"\nfont: \"mono\""))
    }

    @Test fun blocksAreRecognised() {
        val doc = ParsedDoc.parse(longpage)
        val kinds = doc.blocks.map { it.block::class.simpleName }
        assertEquals(listOf("Heading", "Paragraph", "ListBlock", "Quote", "Table", "Code"), kinds)
        val list = doc.blocks[2].block as MdBlock.ListBlock
        assertEquals(listOf(true, false), list.items.map { it.task })
        val quote = doc.blocks[3].block as MdBlock.Quote
        assertEquals("TIP", quote.alert)
        val table = doc.blocks[4].block as MdBlock.Table
        assertEquals(listOf(Align.NONE, Align.RIGHT), table.aligns)
        assertEquals(listOf(listOf("Mon", "Hike")), table.rows)
        assertEquals("serif", doc.font())
        assertEquals("Trip", doc.title())
    }

    @Test fun nestedListsAndOrderedStart() {
        val doc = ParsedDoc.parse("3. one\n4. two\n   - inner\n")
        val list = doc.blocks.single().block as MdBlock.ListBlock
        assertTrue(list.ordered)
        assertEquals(3, list.start)
        assertEquals(2, list.items.size)
        assertTrue(list.items[1].children.any { it is MdBlock.ListBlock })
    }

    @Test fun setextAndThematicBreak() {
        val doc = ParsedDoc.parse("Title\n=====\n\n---\n\nPara\n---\n")
        assertEquals(MdBlock.Heading(1, "Title"), doc.blocks[0].block)
        assertEquals(MdBlock.ThematicBreak, doc.blocks[1].block)
        assertEquals(MdBlock.Heading(2, "Para"), doc.blocks[2].block)
    }

    @Test fun directivesOnlyAtTopLevel() {
        val doc = ParsedDoc.parse("::card{layout=title}\n\n```\n:::box\n```\n\n:::box{x=1 y=2 w=3 h=4}\nHi\n:::\n")
        assertTrue(doc.blocks[0].block is MdBlock.Leaf)
        assertTrue(doc.blocks[1].block is MdBlock.Code)
        val box = doc.blocks[2].block as MdBlock.Container
        assertEquals(listOf("Hi"), box.content)
        assertEquals(3, box.directive.intAttr("w"))
    }

    @Test fun attributesQuoteExactlyWhenNeeded() {
        val attrs = Directives.parseAttrs("type=bar data=\"Costs!A2:B6\" x=24 name=\"a \\\"b\\\"\" flag")
        assertEquals("Costs!A2:B6", attrs[1].value)
        assertEquals("a \"b\"", attrs[3].value)
        assertEquals("true", attrs[4].value)
        assertEquals("image/png", Directives.formatValue("image/png"))
        assertEquals("\"two words\"", Directives.formatValue("two words"))
    }

    @Test fun inlineEmphasisLinksAndCode() {
        val inl = MarkdownInline.parse("A *b* **c** ~~d~~ `e` [f](https://x.org \"T\") ![g](image:1.png)")
        assertTrue(inl.contains(Inline.Emph(listOf(Inline.Text("b")))))
        assertTrue(inl.contains(Inline.Strong(listOf(Inline.Text("c")))))
        assertTrue(inl.contains(Inline.Strike(listOf(Inline.Text("d")))))
        assertTrue(inl.contains(Inline.Code("e")))
        assertTrue(inl.contains(Inline.Link("https://x.org", "T", listOf(Inline.Text("f")))))
        assertTrue(inl.contains(Inline.Image("image:1.png", "g", null)))
    }

    @Test fun inlineEdgeCases() {
        // Intraword underscores don't emphasise; nested emphasis does.
        assertEquals(listOf(Inline.Text("snake_case_name")), MarkdownInline.parse("snake_case_name"))
        val nested = MarkdownInline.parse("***both***")
        assertEquals(1, nested.size)
        assertEquals("both", MarkdownInline.plainText(nested))
        assertEquals(listOf(Inline.Text("a "), Inline.HardBreak, Inline.Text("b")).size, MarkdownInline.parse("a   \nb").size)
        assertEquals("2 * 3 * 4", MarkdownInline.plainText(MarkdownInline.parse("2 * 3 * 4")))
        val bare = MarkdownInline.parse("see https://example.org/a.")
        assertTrue(bare.contains(Inline.Link("https://example.org/a", null, listOf(Inline.Text("https://example.org/a")))))
        assertEquals("not [a link]", MarkdownInline.plainText(MarkdownInline.parse("not [a link]")))
    }

    @Test fun replacingOneBlockLeavesTheRestUntouched() {
        val crlf = longpage.replace("\n", "\r\n")
        val doc = ParsedDoc.parse(crlf)
        val out = BlockEdits.replace(doc, 1, "New paragraph.")
        assertEquals(crlf.replace("A *week* in **Tasmania**,\r\nmostly outdoors.", "New paragraph."), out)
    }

    @Test fun insertDeleteAndMoveRoundTrip() {
        val doc = ParsedDoc.parse(longpage)
        val inserted = BlockEdits.insertAfter(doc, 0, "## Added")
        val d2 = ParsedDoc.parse(inserted)
        assertEquals(MdBlock.Heading(2, "Added"), d2.blocks[1].block)
        assertEquals(longpage, BlockEdits.delete(d2, 1))
        val moved = BlockEdits.move(doc, 1, -1)
        val d3 = ParsedDoc.parse(moved)
        assertTrue(d3.blocks[0].block is MdBlock.Paragraph)
        assertEquals(longpage, BlockEdits.move(d3, 0, 1))
    }

    @Test fun insertIntoAnEmptyBody() {
        val doc = ParsedDoc.parse("---\ntinybuero: \"longpage/1\"\n---\n")
        assertEquals("---\ntinybuero: \"longpage/1\"\n---\n\n# Hi\n", BlockEdits.insertAfter(doc, -1, "# Hi"))
    }

    private val deck = "---\ntinybuero: \"glidedeck/1\"\ncard-numbers: \"number\"\n---\n\n" +
        "::card{layout=title background=accent}\n\n# Hello\n\nSub\n\n:::notes\nSay hi\n:::\n\n" +
        "::card{layout=content}\n\n## Two\n\n:::box{x=24 y=440 w=312 h=150 anchor=bottom style=card}\n**42%**\n:::\n"

    @Test fun cardsAndBoxes() {
        val doc = ParsedDoc.parse(deck)
        val cards = Glidedeck.cards(doc)
        assertEquals(2, cards.size)
        assertEquals("title", cards[0].layout)
        assertFalse(cards[0].showsNumber)
        assertEquals(1, cards[0].notes!!.size)
        assertEquals(1, cards[1].boxes.size)
        assertEquals("bottom", cards[1].boxes[0].anchor)
        assertEquals("Two", Glidedeck.cardTitle(doc, cards[1]))
        assertEquals("number", Glidedeck.cardNumbers(doc))
    }

    @Test fun cardEditsRoundTrip() {
        val doc = ParsedDoc.parse(deck)
        val cards = Glidedeck.cards(doc)
        val body = Glidedeck.bodyEditText(doc, cards[1])
        assertEquals(deck, Glidedeck.replaceBody(doc, cards[1], body))
        val moved = Glidedeck.move(doc, cards, 0, 1)
        val d2 = ParsedDoc.parse(moved)
        val c2 = Glidedeck.cards(d2)
        assertEquals("content", c2[0].layout)
        assertEquals(deck, Glidedeck.move(d2, c2, 0, 1))
        val added = Glidedeck.insertAfter(doc, cards, 1, "statement", "**Big**")
        assertEquals(3, Glidedeck.cards(ParsedDoc.parse(added)).size)
        assertEquals(deck, Glidedeck.delete(ParsedDoc.parse(added), Glidedeck.cards(ParsedDoc.parse(added)), 2))
        val relaid = Glidedeck.replaceDirective(doc, cards[1], listOf(Attr("layout", "hero"), Attr("background", "image:a.jpg")))
        assertTrue(relaid.contains("::card{layout=hero background=image:a.jpg}\n\n## Two"))
    }

    @Test fun csvQuotesAndLineBreaks() {
        val rows = Csv.parse("a,\"b,c\",\"say \"\"hi\"\"\"\r\nx,\"two\nlines\",\n")
        assertEquals(listOf("a", "b,c", "say \"hi\""), rows[0].cells)
        assertEquals(listOf("x", "two\nlines", ""), rows[1].cells)
        assertEquals("x,\"two\nlines\",\n", rows[1].raw)
        assertEquals("\":::\"", Csv.formatCell(":::"))
    }

    private val flip = "---\ntinybuero: \"flipfile/1\"\nsort: \"Name\"\n---\n\n:::fields\nName type=text role=title\n" +
        "\"Key holder\" type=boolean\nNotes type=longtext\n:::\n\n:::records\n_id,Name,Key holder,Notes\n" +
        "11111111-1111-4111-8111-111111111111,Ada,true,\"Line one\nLine two\"\n" +
        "22222222-2222-4222-8222-222222222222,Grace,false,\n:::\n"

    @Test fun flipfileParses() {
        val ff = Flipfile.parse(ParsedDoc.parse(flip))
        assertEquals(listOf("Name", "Key holder", "Notes"), ff.fields.map { it.name })
        assertEquals("boolean", ff.fields[1].type)
        assertEquals(2, ff.records.size)
        assertEquals("Line one\nLine two", ff.records[0].value(2))
        assertEquals(0, ff.titleColumn)
        assertEquals(0, ff.sortColumn)
    }

    @Test fun flipfileEditsKeepOtherRows() {
        val ff = Flipfile.parse(ParsedDoc.parse(flip))
        val edited = ff.records.toMutableList()
        edited[1] = FlipRecord(edited[1].id, listOf("Grace Hopper", "true", ""), null)
        edited += FlipRecord(null, listOf("Mary", "false", "Bees"), null)
        val out = Flipfile.withRecords(ff, edited) { "33333333-3333-4333-8333-333333333333" }
        val expected = flip.replace("22222222-2222-4222-8222-222222222222,Grace,false,\n",
            "22222222-2222-4222-8222-222222222222,Grace Hopper,true,\n33333333-3333-4333-8333-333333333333,Mary,false,Bees\n")
        assertEquals(expected, out)
        // Unchanged records round-trip exactly.
        assertEquals(flip, Flipfile.withRecords(ff, ff.records))
    }

    @Test fun duplicateAndMissingIdsAreReplacedOnSave() {
        val text = flip.replace("22222222-2222-4222-8222-222222222222", "11111111-1111-4111-8111-111111111111")
        val ff = Flipfile.parse(ParsedDoc.parse(text))
        var k = 0
        val out = Flipfile.withRecords(ff, ff.records) { "new-${k++}" }
        assertTrue(out.contains("new-0,Grace,false,"))
    }

    @Test fun plainCsvIsReadOnly() {
        val ff = Flipfile.parseCsv("Name,Phone\nAda,1\n")
        assertTrue(ff.readOnly)
        assertEquals("title", ff.fields[0].role)
        assertEquals("Ada", ff.records[0].value(0))
    }

    @Test fun slugsLikeGitHub() {
        val s = Slugger()
        assertEquals("cost-summary", s.slug("Cost summary!"))
        assertEquals("cost-summary-1", s.slug("Cost summary"))
    }

    @Test fun kindsAndSidecarNames() {
        assertEquals(DocKind.GLIDEDECK, DocKind.fromName("Pitch.GLIDEDECK"))
        assertEquals(DocKind.LONGPAGE, DocKind.MARKDOWN.shownAs)
        assertNull(DocKind.fromName("x.txt"))
        assertEquals("trip.longpage-images", DocKind.sidecarName("trip.longpage"))
        assertTrue(Sidecar.isEntryName("0b9a7c64-2f4e-4d1a-9c3b-5e8f1a2d6c70.jpg"))
    }

    @Test fun templatesParse() {
        assertEquals(2, Glidedeck.cards(ParsedDoc.parse(Templates.glidedeck("Deck"))).size)
        val ff = Flipfile.parse(ParsedDoc.parse(Templates.flipfile("People")))
        assertEquals(0, ff.records.size)
        assertEquals(2, ff.fields.size)
        assertEquals("Deck", ParsedDoc.parse(Templates.glidedeck("Deck")).title())
    }

    /**
     * The repository's example documents: every block survives a no-op edit
     * byte for byte. Gradle runs unit tests from the module folder (android/app),
     * so the examples are two levels up; the test is skipped if they aren't there.
     */
    @Test fun exampleDocumentsSurviveNoOpEdits() {
        val dir = java.io.File("../../examples")
        val files = dir.listFiles()?.filter { DocKind.fromName(it.name) != null } ?: return
        for (f in files) {
            val text = TextCodec.decode(f.readBytes())
            val doc = ParsedDoc.parse(text)
            for (i in doc.blocks.indices) {
                val again = BlockEdits.replace(doc, i, doc.blockEditText(i))
                assertEquals("${f.name} block $i", text, again)
            }
            when (DocKind.fromName(f.name)) {
                DocKind.GLIDEDECK -> {
                    val cards = Glidedeck.cards(doc)
                    assertTrue(cards.isNotEmpty())
                    for (c in cards) assertEquals("${f.name} card ${c.index}", text, Glidedeck.replaceBody(doc, c, Glidedeck.bodyEditText(doc, c)))
                }
                DocKind.FLIPFILE -> {
                    val ff = Flipfile.parse(doc)
                    assertTrue(ff.records.isNotEmpty())
                    assertEquals(text, Flipfile.withRecords(ff, ff.records))
                }
                else -> Unit
            }
        }
    }
}
