import Foundation
import XCTest
@testable import TinyBueroCore

/// The format core: parsing, and above all the promise that edits leave
/// everything they don't touch exactly as it was (COMMON §6). The same cases
/// as the Android core's CoreTest, so both cores agree.
final class CoreTests: XCTestCase {

    let longpage = "---\ntinybuero: \"longpage/1\"\ntitle: \"Trip\"\nfont: serif\n---\n\n"
        + "# Trip notes\n\nA *week* in **Tasmania**,\nmostly outdoors.\n\n"
        + "- [x] Rain jacket\n- [ ] Boots\n\n> [!TIP]\n> Pack layers.\n\n"
        + "| Day | Plan |\n| --- | --: |\n| Mon | Hike |\n\n```kotlin\nval x = 1\n```\n"

    func testSourceTextKeepsLineEndings() {
        let s = SourceText("a\r\nb\r\n\r\nc")
        XCTAssertEqual(s.lines, ["a", "b", "", "c"])
        XCTAssertEqual(s.lineEnding, "\r\n")
        XCTAssertEqual(s.slice(1, 3), "b\r\n\r\n")
        XCTAssertFalse(s.endsWithNewline)
    }

    func testBomIsDropped() {
        XCTAssertEqual(TextCodec.decode(Data([0xEF, 0xBB, 0xBF, 0x78])), "x")
    }

    func testFrontMatterUsesTheCoreSchema() {
        let fm = FrontMatter.parse(SourceText("---\na: no\nb: \"q\\\"x\"\nc: 1.10\nd: true\n---\n"))
        XCTAssertEqual(fm.string("a"), "no")
        XCTAssertEqual(fm.string("b"), "q\"x")
        XCTAssertEqual(fm.string("c"), "1.10")
        XCTAssertEqual(fm.entry("d")?.value, .bool(true))
    }

    func testFrontMatterEditTouchesOneLine() {
        let order = ["tinybuero", "title", "lang", "theme", "font"]
        let out = FrontMatter.withString(SourceText(longpage), key: "font", value: "mono", order: order)
        XCTAssertEqual(out, longpage.replacingOccurrences(of: "font: serif", with: "font: \"mono\""))
        let added = FrontMatter.withString(SourceText(out), key: "lang", value: "en-AU", order: order)
        XCTAssertTrue(added.contains("title: \"Trip\"\nlang: \"en-AU\"\nfont: \"mono\""))
    }

    func testBlocksAreRecognised() {
        let doc = ParsedDoc.parse(longpage)
        XCTAssertEqual(doc.blocks.count, 6)
        guard case .heading = doc.blocks[0].block, case .paragraph = doc.blocks[1].block,
              case .list(_, _, let items, _) = doc.blocks[2].block,
              case .quote(_, let alert) = doc.blocks[3].block,
              case .table(_, let aligns, let rows) = doc.blocks[4].block,
              case .code = doc.blocks[5].block else {
            return XCTFail("unexpected blocks: \(doc.blocks.map { $0.block })")
        }
        XCTAssertEqual(items.map { $0.task }, [true, false])
        XCTAssertEqual(alert, "TIP")
        XCTAssertEqual(aligns, [.none, .right])
        XCTAssertEqual(rows, [["Mon", "Hike"]])
        XCTAssertEqual(doc.font(), "serif")
        XCTAssertEqual(doc.title(), "Trip")
    }

    func testNestedListsAndOrderedStart() {
        let doc = ParsedDoc.parse("3. one\n4. two\n   - inner\n")
        XCTAssertEqual(doc.blocks.count, 1)
        guard case .list(let ordered, let start, let items, _) = doc.blocks[0].block else { return XCTFail() }
        XCTAssertTrue(ordered)
        XCTAssertEqual(start, 3)
        XCTAssertEqual(items.count, 2)
        XCTAssertTrue(items[1].children.contains { if case .list = $0 { return true } else { return false } })
    }

    func testSetextAndThematicBreak() {
        let doc = ParsedDoc.parse("Title\n=====\n\n---\n\nPara\n---\n")
        XCTAssertEqual(doc.blocks[0].block, .heading(level: 1, text: "Title"))
        XCTAssertEqual(doc.blocks[1].block, .thematicBreak)
        XCTAssertEqual(doc.blocks[2].block, .heading(level: 2, text: "Para"))
    }

    func testDirectivesOnlyAtTopLevel() {
        let doc = ParsedDoc.parse("::card{layout=title}\n\n```\n:::box\n```\n\n:::box{x=1 y=2 w=3 h=4}\nHi\n:::\n")
        guard case .leaf = doc.blocks[0].block, case .code = doc.blocks[1].block,
              case .container(let d, let content, _) = doc.blocks[2].block else { return XCTFail() }
        XCTAssertEqual(content, ["Hi"])
        XCTAssertEqual(d.intAttr("w"), 3)
    }

    func testAttributesQuoteExactlyWhenNeeded() {
        let attrs = Directives.parseAttrs("type=bar data=\"Costs!A2:B6\" x=24 name=\"a \\\"b\\\"\" flag")
        XCTAssertEqual(attrs[1].value, "Costs!A2:B6")
        XCTAssertEqual(attrs[3].value, "a \"b\"")
        XCTAssertEqual(attrs[4].value, "true")
        XCTAssertEqual(Directives.formatValue("image/png"), "image/png")
        XCTAssertEqual(Directives.formatValue("two words"), "\"two words\"")
    }

    func testInlineEmphasisLinksAndCode() {
        let inl = MarkdownInline.parse("A *b* **c** ~~d~~ `e` [f](https://x.org \"T\") ![g](image:1.png)")
        XCTAssertTrue(inl.contains(.emph([.text("b")])))
        XCTAssertTrue(inl.contains(.strong([.text("c")])))
        XCTAssertTrue(inl.contains(.strike([.text("d")])))
        XCTAssertTrue(inl.contains(.code("e")))
        XCTAssertTrue(inl.contains(.link(href: "https://x.org", title: "T", children: [.text("f")])))
        XCTAssertTrue(inl.contains(.image(src: "image:1.png", alt: "g", title: nil)))
    }

    func testInlineEdgeCases() {
        // Intraword underscores don't emphasise; nested emphasis does.
        XCTAssertEqual(MarkdownInline.parse("snake_case_name"), [.text("snake_case_name")])
        let nested = MarkdownInline.parse("***both***")
        XCTAssertEqual(nested.count, 1)
        XCTAssertEqual(MarkdownInline.plainText(nested), "both")
        XCTAssertEqual(MarkdownInline.parse("a   \nb"), [.text("a"), .hardBreak, .text("b")])
        XCTAssertEqual(MarkdownInline.plainText(MarkdownInline.parse("2 * 3 * 4")), "2 * 3 * 4")
        let bare = MarkdownInline.parse("see https://example.org/a.")
        XCTAssertTrue(bare.contains(.link(href: "https://example.org/a", title: nil, children: [.text("https://example.org/a")])))
        XCTAssertEqual(MarkdownInline.plainText(MarkdownInline.parse("not [a link]")), "not [a link]")
    }

    func testReplacingOneBlockLeavesTheRestUntouched() {
        let crlf = longpage.replacingOccurrences(of: "\n", with: "\r\n")
        let doc = ParsedDoc.parse(crlf)
        let out = BlockEdits.replace(doc, 1, "New paragraph.")
        XCTAssertEqual(out, crlf.replacingOccurrences(of: "A *week* in **Tasmania**,\r\nmostly outdoors.", with: "New paragraph."))
    }

    func testInsertDeleteAndMoveRoundTrip() {
        let doc = ParsedDoc.parse(longpage)
        let d2 = ParsedDoc.parse(BlockEdits.insertAfter(doc, 0, "## Added"))
        XCTAssertEqual(d2.blocks[1].block, .heading(level: 2, text: "Added"))
        XCTAssertEqual(BlockEdits.delete(d2, 1), longpage)
        let d3 = ParsedDoc.parse(BlockEdits.move(doc, 1, -1))
        guard case .paragraph = d3.blocks[0].block else { return XCTFail() }
        XCTAssertEqual(BlockEdits.move(d3, 0, 1), longpage)
        XCTAssertEqual(BlockEdits.moveTo(ParsedDoc.parse(BlockEdits.moveTo(doc, from: 0, to: 3)), from: 3, to: 0), longpage)
    }

    func testInsertIntoAnEmptyBody() {
        let doc = ParsedDoc.parse("---\ntinybuero: \"longpage/1\"\n---\n")
        XCTAssertEqual(BlockEdits.insertAfter(doc, -1, "# Hi"), "---\ntinybuero: \"longpage/1\"\n---\n\n# Hi\n")
    }

    let deck = "---\ntinybuero: \"glidedeck/1\"\ncard-numbers: \"number\"\n---\n\n"
        + "::card{layout=title background=accent}\n\n# Hello\n\nSub\n\n:::notes\nSay hi\n:::\n\n"
        + "::card{layout=content}\n\n## Two\n\n:::box{x=24 y=440 w=312 h=150 anchor=bottom style=card}\n**42%**\n:::\n"

    func testCardsAndBoxes() {
        let doc = ParsedDoc.parse(deck)
        let cards = Glidedeck.cards(doc)
        XCTAssertEqual(cards.count, 2)
        XCTAssertEqual(cards[0].layout, "title")
        XCTAssertFalse(cards[0].showsNumber)
        XCTAssertEqual(cards[0].notes?.count, 1)
        XCTAssertEqual(cards[1].boxes.count, 1)
        XCTAssertEqual(cards[1].boxes[0].anchor, "bottom")
        XCTAssertEqual(Glidedeck.cardTitle(doc, cards[1]), "Two")
        XCTAssertEqual(Glidedeck.cardNumbers(doc), "number")
    }

    func testCardEditsRoundTrip() {
        let doc = ParsedDoc.parse(deck)
        let cards = Glidedeck.cards(doc)
        XCTAssertEqual(Glidedeck.replaceBody(doc, cards[1], Glidedeck.bodyEditText(doc, cards[1])), deck)
        let d2 = ParsedDoc.parse(Glidedeck.move(doc, cards, 0, 1))
        let c2 = Glidedeck.cards(d2)
        XCTAssertEqual(c2[0].layout, "content")
        XCTAssertEqual(Glidedeck.move(d2, c2, 0, 1), deck)
        let added = ParsedDoc.parse(Glidedeck.insertAfter(doc, cards, 1, layout: "statement", body: "**Big**"))
        XCTAssertEqual(Glidedeck.cards(added).count, 3)
        XCTAssertEqual(Glidedeck.delete(added, Glidedeck.cards(added), 2), deck)
        let relaid = Glidedeck.replaceDirective(doc, cards[1], [Attr("layout", "hero"), Attr("background", "image:a.jpg")])
        XCTAssertTrue(relaid.contains("::card{layout=hero background=image:a.jpg}\n\n## Two"))
        XCTAssertEqual(Glidedeck.moveTo(ParsedDoc.parse(Glidedeck.moveTo(doc, from: 1, to: 0)), from: 0, to: 1), deck)
    }

    func testCsvQuotesAndLineBreaks() {
        let rows = Csv.parse("a,\"b,c\",\"say \"\"hi\"\"\"\r\nx,\"two\nlines\",\n")
        XCTAssertEqual(rows[0].cells, ["a", "b,c", "say \"hi\""])
        XCTAssertEqual(rows[1].cells, ["x", "two\nlines", ""])
        XCTAssertEqual(rows[1].raw, "x,\"two\nlines\",\n")
        XCTAssertEqual(Csv.formatCell(":::"), "\":::\"")
    }

    let flip = "---\ntinybuero: \"flipfile/1\"\nsort: \"Name\"\n---\n\n:::fields\nName type=text role=title\n"
        + "\"Key holder\" type=boolean\nNotes type=longtext\n:::\n\n:::records\n_id,Name,Key holder,Notes\n"
        + "11111111-1111-4111-8111-111111111111,Ada,true,\"Line one\nLine two\"\n"
        + "22222222-2222-4222-8222-222222222222,Grace,false,\n:::\n"

    func testFlipfileParses() {
        let ff = Flipfile.parse(ParsedDoc.parse(flip))
        XCTAssertEqual(ff.fields.map { $0.name }, ["Name", "Key holder", "Notes"])
        XCTAssertEqual(ff.fields[1].type, "boolean")
        XCTAssertEqual(ff.records.count, 2)
        XCTAssertEqual(ff.records[0].value(2), "Line one\nLine two")
        XCTAssertEqual(ff.titleColumn, 0)
        XCTAssertEqual(ff.sortColumn, 0)
    }

    func testFlipfileEditsKeepOtherRows() {
        let ff = Flipfile.parse(ParsedDoc.parse(flip))
        var edited = ff.records
        edited[1] = FlipRecord(id: edited[1].id, values: ["Grace Hopper", "true", ""])
        edited.append(FlipRecord(id: nil, values: ["Mary", "false", "Bees"]))
        let out = Flipfile.withRecords(ff, edited, newId: { "33333333-3333-4333-8333-333333333333" })
        let expected = flip.replacingOccurrences(of: "22222222-2222-4222-8222-222222222222,Grace,false,\n",
            with: "22222222-2222-4222-8222-222222222222,Grace Hopper,true,\n33333333-3333-4333-8333-333333333333,Mary,false,Bees\n")
        XCTAssertEqual(out, expected)
        // Unchanged records round-trip exactly.
        XCTAssertEqual(Flipfile.withRecords(ff, ff.records), flip)
    }

    func testDuplicateAndMissingIdsAreReplacedOnSave() {
        let text = flip.replacingOccurrences(of: "22222222-2222-4222-8222-222222222222", with: "11111111-1111-4111-8111-111111111111")
        let ff = Flipfile.parse(ParsedDoc.parse(text))
        var k = 0
        let out = Flipfile.withRecords(ff, ff.records, newId: { defer { k += 1 }; return "new-\(k)" }) ?? ""
        XCTAssertTrue(out.contains("new-0,Grace,false,"))
    }

    func testSchemaChanges() {
        let ff = Flipfile.parse(ParsedDoc.parse(flip))
        // Only a type changes: the records keep their text.
        var plan = ff.fields.enumerated().map { ColumnPlan(field: $0.element, source: $0.offset) }
        plan[2].field.type = "text"
        let retyped = Flipfile.withSchema(ff, plan) ?? ""
        XCTAssertEqual(retyped, flip.replacingOccurrences(of: "Notes type=longtext", with: "Notes type=text"))
        // A new column: every row gains an empty value.
        plan.append(ColumnPlan(field: Field(name: "Phone", type: "phone"), source: nil))
        let widened = Flipfile.parse(ParsedDoc.parse(Flipfile.withSchema(ff, plan) ?? ""))
        XCTAssertEqual(widened.fields.map { $0.name }, ["Name", "Key holder", "Notes", "Phone"])
        XCTAssertEqual(widened.records[1].values, ["Grace", "false", "", ""])
        XCTAssertEqual(widened.records[0].id, "11111111-1111-4111-8111-111111111111")
    }

    func testPlainCsvIsReadOnly() {
        let ff = Flipfile.parseCsv("Name,Phone\nAda,1\n")
        XCTAssertTrue(ff.readOnly)
        XCTAssertEqual(ff.fields[0].role, "title")
        XCTAssertEqual(ff.records[0].value(0), "Ada")
        XCTAssertNil(Flipfile.withRecords(ff, ff.records))
    }

    func testSlugsLikeGitHub() {
        let s = Slugger()
        XCTAssertEqual(s.slug("Cost summary!"), "cost-summary")
        XCTAssertEqual(s.slug("Cost summary"), "cost-summary-1")
    }

    func testKindsAndSidecarNames() {
        XCTAssertEqual(DocKind.fromName("Pitch.GLIDEDECK"), .glidedeck)
        XCTAssertEqual(DocKind.markdown.shownAs, .longpage)
        XCTAssertNil(DocKind.fromName("x.txt"))
        XCTAssertEqual(DocKind.sidecarName("trip.longpage"), "trip.longpage-images")
        XCTAssertTrue(Sidecar.isEntryName("0b9a7c64-2f4e-4d1a-9c3b-5e8f1a2d6c70.jpg"))
    }

    func testTemplatesParse() {
        XCTAssertEqual(Glidedeck.cards(ParsedDoc.parse(Templates.glidedeck("Deck"))).count, 2)
        let ff = Flipfile.parse(ParsedDoc.parse(Templates.flipfile("People")))
        XCTAssertEqual(ff.records.count, 0)
        XCTAssertEqual(ff.fields.count, 2)
        XCTAssertEqual(ParsedDoc.parse(Templates.glidedeck("Deck")).title(), "Deck")
    }

    func testSidecarRoundTripIsReproducible() throws {
        let a = "0b9a7c64-2f4e-4d1a-9c3b-5e8f1a2d6c70.jpg"
        let b = "1b9a7c64-2f4e-4d1a-9c3b-5e8f1a2d6c70.png"
        let entries = [b: Data([1, 2, 3]), a: Data(repeating: 7, count: 100)]
        let zip = Sidecar.write(entries)
        XCTAssertEqual(zip, Sidecar.write(entries))
        XCTAssertEqual(try Sidecar.read(zip), entries)
        XCTAssertEqual(Sidecar.crc32(Data("123456789".utf8)), 0xCBF4_3926)
        let text = "![x](image:\(a)) and ![y](image:\(b))"
        XCTAssertEqual(Sidecar.references(in: text), [a, b])
        XCTAssertEqual(Sidecar.entriesToRemove(atStart: [a], inserted: [b], now: [], existing: [a, b]), [a, b])
        XCTAssertEqual(Sidecar.entriesToRemove(atStart: [], inserted: [], now: [], existing: [a]), [])
    }

    /// The repository's example documents: every block survives a no-op edit exactly.
    func testExampleDocumentsSurviveNoOpEdits() throws {
        let examples = URL(fileURLWithPath: #filePath)
            .deletingLastPathComponent().deletingLastPathComponent().deletingLastPathComponent()
            .deletingLastPathComponent().appendingPathComponent("examples")
        let files = (try? FileManager.default.contentsOfDirectory(at: examples, includingPropertiesForKeys: nil)) ?? []
        for f in files {
            guard let kind = DocKind.fromName(f.lastPathComponent) else { continue }
            let text = TextCodec.decode(try Data(contentsOf: f))
            let doc = ParsedDoc.parse(text)
            for i in doc.blocks.indices {
                XCTAssertEqual(BlockEdits.replace(doc, i, doc.blockEditText(i)), text, "\(f.lastPathComponent) block \(i)")
            }
            switch kind {
            case .glidedeck:
                let cards = Glidedeck.cards(doc)
                XCTAssertFalse(cards.isEmpty)
                for c in cards {
                    XCTAssertEqual(Glidedeck.replaceBody(doc, c, Glidedeck.bodyEditText(doc, c)), text,
                                   "\(f.lastPathComponent) card \(c.index)")
                }
            case .flipfile:
                let ff = Flipfile.parse(doc)
                XCTAssertFalse(ff.records.isEmpty)
                XCTAssertEqual(Flipfile.withRecords(ff, ff.records), text)
            default:
                break
            }
        }
        // The example sidecar opens.
        let sidecar = examples.appendingPathComponent("welcome.longpage-images")
        if let data = try? Data(contentsOf: sidecar) {
            XCTAssertFalse(try Sidecar.read(data).isEmpty)
        }
    }
}
