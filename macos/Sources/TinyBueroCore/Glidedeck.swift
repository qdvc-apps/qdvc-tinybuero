import Foundation

/// A free-placed box on a card (GLIDEDECK.md §3.3).
public struct CardBox: Equatable {
    public var x: Int, y: Int, w: Int, h: Int
    public var anchor: String
    public var align: String
    public var style: String
    public var blocks: [MdBlock]
}

/**
 One card of a glidedeck (GLIDEDECK.md §2): from its `::card` line up to the
 next one. `directive` is nil for content before the first `::card`.
 */
public struct Card: Equatable {
    public var index: Int
    public var directive: DirectiveLine?
    /// Document lines [startLine, endLine) of the whole card, including its `::card` line.
    public var startLine: Int
    public var endLine: Int
    /// Indexes into `ParsedDoc.blocks` of the card's flow content.
    public var flow: [Int]
    public var boxes: [CardBox]
    public var notes: [MdBlock]?

    public var layout: String { directive?.attr("layout") ?? "content" }
    public var background: String { directive?.attr("background") ?? "surface" }
    public var id: String? { directive?.attr("id") }

    /// Whether this card shows its number, when the deck shows numbers.
    public var showsNumber: Bool {
        switch directive?.attr("number") {
        case "true"?: return true
        case "false"?: return false
        default: return layout != "title"
        }
    }
}

public enum Glidedeck {
    public static let designWidth = 360
    public static let designHeight = 640
    public static let layouts = ["title", "content", "statement", "hero", "blank"]
    public static let backgrounds = ["surface", "surface-alt", "accent", "accent-soft", "inverse"]

    /// The deck's cards.
    public static func cards(_ doc: ParsedDoc) -> [Card] {
        var cards: [Card] = []
        let body = doc.frontMatter.bodyStartLine
        let bodyEnd = doc.source.lines.count
        // Positions of the card lines, as indexes into doc.blocks.
        let starts = doc.blocks.indices.filter { i in
            if case .leaf(let d) = doc.blocks[i].block { return d.name == "card" }
            return false
        }
        let hasLeadingContent = !doc.blocks.isEmpty && (starts.isEmpty || starts[0] > 0)
        // (card line block index, block index range of content)
        var groups: [(Int?, Range<Int>)] = []
        if hasLeadingContent {
            groups.append((nil, 0..<(starts.first ?? doc.blocks.count)))
        }
        for (k, s) in starts.enumerated() {
            let end = k + 1 < starts.count ? starts[k + 1] : doc.blocks.count
            groups.append((s, (s + 1)..<Swift.max(s + 1, end)))
        }
        for (k, group) in groups.enumerated() {
            let (cardIdx, range) = group
            let directive: DirectiveLine? = cardIdx.flatMap { doc.blocks[$0].block.directive }
            let startLine = cardIdx.map { doc.blocks[$0].startLine } ?? body
            let endLine: Int
            if k + 1 < groups.count, let next = groups[k + 1].0 {
                endLine = doc.blocks[next].startLine
            } else {
                endLine = bodyEnd
            }
            var flow: [Int] = []
            var boxes: [CardBox] = []
            var notes: [MdBlock]?
            for bi in range {
                let blk = doc.blocks[bi].block
                if case .container(let d, let content, _) = blk, d.name == "box" {
                    boxes.append(CardBox(
                        x: d.intAttr("x") ?? 0, y: d.intAttr("y") ?? 0,
                        w: d.intAttr("w") ?? designWidth, h: d.intAttr("h") ?? 100,
                        anchor: d.attr("anchor") ?? "top",
                        align: d.attr("align") ?? "left",
                        style: d.attr("style") ?? "plain",
                        blocks: MarkdownBlocks.parse(content).map { $0.block }))
                } else if case .container(let d, let content, _) = blk, d.name == "notes" {
                    notes = MarkdownBlocks.parse(content).map { $0.block }
                } else if case .container(let d, _, _) = blk, d.name == "attachment" {
                    // Not part of this format any more; preserved, not shown.
                } else {
                    flow.append(bi)
                }
            }
            cards.append(Card(index: k, directive: directive, startLine: startLine, endLine: endLine,
                              flow: flow, boxes: boxes, notes: notes))
        }
        return cards
    }

    /// A card's title for outlines: its first heading, else its first line of text.
    public static func cardTitle(_ doc: ParsedDoc, _ card: Card) -> String? {
        for i in card.flow {
            switch doc.blocks[i].block {
            case .heading(_, let text):
                return MarkdownInline.plainText(MarkdownInline.parse(text))
            case .paragraph(let text):
                return String(MarkdownInline.plainText(MarkdownInline.parse(text)).prefix(80))
            default:
                continue
            }
        }
        return nil
    }

    /// `card-numbers`: none, number or number-of-total.
    public static func cardNumbers(_ doc: ParsedDoc) -> String {
        switch doc.frontMatter.string("card-numbers") {
        case "number"?: return "number"
        case "number-of-total"?: return "number-of-total"
        default: return "none"
        }
    }

    /// `glide`: horizontal (default) or vertical.
    public static func glideVertical(_ doc: ParsedDoc) -> Bool { doc.frontMatter.string("glide") == "vertical" }

    /// `transition`: glide (default), fade or none.
    public static func transition(_ doc: ParsedDoc) -> String {
        switch doc.frontMatter.string("transition") {
        case "fade"?: return "fade"
        case "none"?: return "none"
        default: return "glide"
        }
    }

    /// The card's content (everything after its `::card` line) as the editor shows it.
    public static func bodyEditText(_ doc: ParsedDoc, _ card: Card) -> String {
        let from = card.directive != nil ? card.startLine + 1 : card.startLine
        return SourceText.toLf(doc.source.slice(from, card.endLine)).trimming(["\n"])
    }

    private static func chunk(_ directiveLine: String?, _ body: String, _ le: String) -> String {
        let b = SourceText.withEnding(SourceText.toLf(body).trimming(["\n"]), le)
        var s = ""
        if let line = directiveLine { s += line + le }
        if !b.isEmpty {
            if directiveLine != nil { s += le }
            s += b + le
        }
        s += le
        return s
    }

    private static func originalDirectiveLine(_ doc: ParsedDoc, _ card: Card) -> String? {
        card.directive != nil ? doc.source.lines[card.startLine] : nil
    }

    /// Replaces a card's content, keeping its `::card` line exactly as it was.
    public static func replaceBody(_ doc: ParsedDoc, _ card: Card, _ body: String) -> String {
        let c = chunk(originalDirectiveLine(doc, card), body, doc.source.lineEnding)
        return spliceCard(doc, card, c)
    }

    /// Rewrites a card's `::card` line with `attrs` (adding one to an implicit first card).
    public static func replaceDirective(_ doc: ParsedDoc, _ card: Card, _ attrs: [Attr]) -> String {
        let line = Directives.format(DirectiveLine(colons: 2, name: "card", label: nil, attrs: attrs))
        let src = doc.source
        if card.directive != nil {
            let from = src.offsetOf(card.startLine)
            let to = src.offsetOf(card.startLine + 1)
            let hadEnding = to > from + src.lines[card.startLine].count
            return src.before(from) + line + (hadEnding ? src.lineEnding : "") + src.after(to)
        } else {
            let at = src.offsetOf(card.startLine)
            return src.before(at) + line + src.lineEnding + src.lineEnding + src.after(at)
        }
    }

    private static func spliceCard(_ doc: ParsedDoc, _ card: Card, _ chunk: String) -> String {
        let src = doc.source
        let from = src.offsetOf(card.startLine)
        let to = src.offsetOf(card.endLine)
        var c = chunk
        // The last card ends the file: end with exactly one line ending.
        if card.endLine >= src.lines.count { c = c.trimmingEnd(lineBreakCharacters) + src.lineEnding }
        return src.before(from) + c + src.after(to)
    }

    /// Inserts a new card after card `index` (-1: first).
    public static func insertAfter(_ doc: ParsedDoc, _ cards: [Card], _ index: Int, layout: String, body: String) -> String {
        let src = doc.source
        let le = src.lineEnding
        let text = src.text
        let line = Directives.format(DirectiveLine(colons: 2, name: "card", label: nil, attrs: [Attr("layout", layout)]))
        let c = chunk(line, body, le)
        let trimmedChunk = c.trimmingEnd(lineBreakCharacters)
        if cards.isEmpty {
            let base = text.trimmingEnd(lineBreakCharacters)
            return base.isEmpty ? trimmedChunk + le : base + le + le + trimmedChunk + le
        }
        if index < 0 {
            let at = src.offsetOf(cards[0].startLine)
            return src.before(at) + c + src.after(at)
        }
        let card = cards[index]
        if card.endLine >= src.lines.count {
            return text.trimmingEnd(lineBreakCharacters) + le + le + trimmedChunk + le
        }
        let at = src.offsetOf(card.endLine)
        return src.before(at) + c + src.after(at)
    }

    /// Deletes card `index`.
    public static func delete(_ doc: ParsedDoc, _ cards: [Card], _ index: Int) -> String {
        let src = doc.source
        let card = cards[index]
        let result = src.before(src.offsetOf(card.startLine)) + src.after(src.offsetOf(card.endLine))
        return index == cards.count - 1 ? result.trimmingEnd(lineBreakCharacters) + src.lineEnding : result
    }

    /// Swaps card `index` with its neighbour (`delta` -1 or +1).
    public static func move(_ doc: ParsedDoc, _ cards: [Card], _ index: Int, _ delta: Int) -> String {
        let other = index + delta
        if other < 0 || other >= cards.count { return doc.text }
        let (a, b) = delta < 0 ? (other, index) : (index, other)
        let ca = cards[a]
        let cb = cards[b]
        // An implicit first card (no `::card` line) stays first.
        if ca.directive == nil || cb.directive == nil { return doc.text }
        let src = doc.source
        let le = src.lineEnding
        func chunkOf(_ c: Card) -> String { src.slice(c.startLine, c.endLine).trimmingEnd(lineBreakCharacters) + le + le }
        let result = src.before(src.offsetOf(ca.startLine)) + chunkOf(cb) + chunkOf(ca) + src.after(src.offsetOf(cb.endLine))
        return cb.endLine >= src.lines.count ? result.trimmingEnd(lineBreakCharacters) + le : result
    }

    /// Moves card `from` to position `to` (drag and drop in the navigator).
    public static func moveTo(_ doc: ParsedDoc, from: Int, to: Int) -> String {
        var d = doc
        var cards = Glidedeck.cards(d)
        guard from != to, cards.indices.contains(from) else { return doc.text }
        let target = Swift.max(0, Swift.min(to, cards.count - 1))
        var i = from
        while i != target {
            let step = target > i ? 1 : -1
            let next = move(d, cards, i, step)
            if next == d.text { break } // the implicit first card can't move
            d = ParsedDoc.parse(next)
            cards = Glidedeck.cards(d)
            i += step
        }
        return d.text
    }

    /// The card with `id`, or the card holding the heading whose anchor is `anchor`.
    public static func cardIndex(_ doc: ParsedDoc, anchor: String) -> Int? {
        let cards = Glidedeck.cards(doc)
        if let i = cards.firstIndex(where: { $0.id == anchor }) { return i }
        guard let block = Outline.headingBlock(doc, anchor: anchor) else { return nil }
        return cards.firstIndex { $0.flow.contains(block) }
    }
}
