import Foundation

/// The kinds of file TinyBüro opens, by extension.
public enum DocKind: String, CaseIterable, Sendable {
    case longpage
    case glidedeck
    case flipfile
    /// A plain Markdown file, shown as a longpage (LONGPAGE.md §1).
    case markdown = "md"
    /// A plain CSV file, shown read-only as a flipfile (FLIPFILE.md §5).
    case csv

    public var fileExtension: String { rawValue }

    /// Whether TinyBüro edits this kind (plain CSV is view-only).
    public var editable: Bool { self != .csv }

    /// The type whose viewer shows this kind.
    public var shownAs: DocKind {
        switch self {
        case .markdown: return .longpage
        case .csv: return .flipfile
        default: return self
        }
    }

    /// The kind for a file name, by its extension, or nil.
    public static func fromName(_ name: String) -> DocKind? {
        let lower = name.lowercased()
        if lower.hasSuffix(".longpage") { return .longpage }
        if lower.hasSuffix(".glidedeck") { return .glidedeck }
        if lower.hasSuffix(".flipfile") { return .flipfile }
        if lower.hasSuffix(".md") || lower.hasSuffix(".markdown") { return .markdown }
        if lower.hasSuffix(".csv") { return .csv }
        return nil
    }

    /// The image sidecar's file name for a document (COMMON §9.2).
    public static func sidecarName(_ documentName: String) -> String { documentName + "-images" }
}

/// A top-level block of a document body, with its line range in the whole file.
public struct TopBlock: Equatable {
    public var block: MdBlock
    public var startLine: Int
    public var endLine: Int
}

/**
 A parsed document: its source text, front matter and top-level blocks. The
 text is the model: every edit produces new text, which is parsed again, so
 anything the user didn't touch keeps its exact characters (COMMON §6.2).
 */
public final class ParsedDoc {
    public let source: SourceText
    public let frontMatter: FrontMatter
    public let blocks: [TopBlock]

    init(source: SourceText, frontMatter: FrontMatter, blocks: [TopBlock]) {
        self.source = source
        self.frontMatter = frontMatter
        self.blocks = blocks
    }

    public var text: String { source.text }

    /// The document's title: front matter, else the first level-1 heading.
    public func title() -> String? {
        if let t = frontMatter.string("title"), !t.isEmpty { return t }
        for b in blocks {
            if case .heading(1, let text) = b.block {
                return MarkdownInline.plainText(MarkdownInline.parse(text))
            }
        }
        return nil
    }

    /// The `font` key: sans (default), serif or mono (COMMON §3).
    public func font() -> String {
        switch frontMatter.string("font") {
        case "serif"?: return "serif"
        case "mono"?: return "mono"
        default: return "sans"
        }
    }

    /// The exact source of a block, line endings included.
    public func blockSource(_ index: Int) -> String {
        let b = blocks[index]
        return source.slice(b.startLine, b.endLine)
    }

    /// A block's source as the editor shows it: "\n" line breaks, no trailing break.
    public func blockEditText(_ index: Int) -> String {
        SourceText.toLf(blockSource(index)).trimmingEnd(["\n"])
    }

    public static func parse(_ text: String) -> ParsedDoc {
        let src = SourceText(text)
        let fm = FrontMatter.parse(src)
        let start = fm.bodyStartLine
        let body = Array(src.lines[Swift.min(start, src.lines.count)...])
        let blocks = MarkdownBlocks.parse(body, directives: true).map {
            TopBlock(block: $0.block, startLine: $0.startLine + start, endLine: $0.endLine + start)
        }
        return ParsedDoc(source: src, frontMatter: fm, blocks: blocks)
    }
}

/**
 Edits on a document's text, block by block. Each returns the new text.
 Blocks the edit doesn't touch, and the blank lines between them, are
 carried over unchanged.
 */
public enum BlockEdits {

    /// Editor text ("\n" breaks) ready to go into the file: file line endings, one trailing break.
    static func prepare(_ markdown: String, _ le: String) -> String {
        let t = SourceText.toLf(markdown).trimmingEnd(["\n", " ", "\t"]).trimmingStart(["\n"])
        return SourceText.withEnding(t, le) + le
    }

    /// Replaces block `index` with `markdown`; blank `markdown` deletes it.
    public static func replace(_ doc: ParsedDoc, _ index: Int, _ markdown: String) -> String {
        if isBlank(markdown) { return delete(doc, index) }
        let b = doc.blocks[index]
        let src = doc.source
        let from = src.offsetOf(b.startLine)
        let to = src.offsetOf(b.endLine)
        return src.before(from) + prepare(markdown, src.lineEnding) + src.after(to)
    }

    /// Inserts `markdown` as a new block after block `index` (-1: before the
    /// first block), separated from its neighbours by blank lines.
    public static func insertAfter(_ doc: ParsedDoc, _ index: Int, _ markdown: String) -> String {
        let src = doc.source
        let le = src.lineEnding
        let text = src.text
        let block = prepare(markdown, le)
        if doc.blocks.isEmpty {
            // Only front matter (or nothing) so far: one blank line, then the block.
            let base = ((text.isEmpty || src.endsWithNewline) ? text : text + le).trimmingEnd(lineBreakCharacters)
            return base.isEmpty ? block : base + le + le + block
        }
        if index < 0 {
            let at = src.offsetOf(doc.blocks[0].startLine)
            return src.before(at) + block + le + src.after(at)
        }
        let b = doc.blocks[index]
        var at = src.offsetOf(b.endLine)
        var prefix = le
        if b.endLine == src.lines.count && !src.endsWithNewline {
            // The block ends the file without a line ending.
            at = src.chars.count
            prefix = le + le
        }
        let nextLineBlank = b.endLine >= src.lines.count || isBlank(src.lines[b.endLine])
        let suffix = nextLineBlank ? "" : le
        return src.before(at) + prefix + block + suffix + src.after(at)
    }

    /// Deletes block `index` and the blank lines that separated it.
    public static func delete(_ doc: ParsedDoc, _ index: Int) -> String {
        let src = doc.source
        let b = doc.blocks[index]
        if index + 1 < doc.blocks.count {
            return src.before(src.offsetOf(b.startLine)) + src.after(src.offsetOf(doc.blocks[index + 1].startLine))
        } else if index > 0 {
            let prev = doc.blocks[index - 1]
            return src.before(src.offsetOf(prev.endLine)) + src.after(src.offsetOf(b.endLine))
        } else {
            return src.before(src.offsetOf(b.startLine)) + src.after(src.offsetOf(b.endLine))
        }
    }

    /// Swaps block `index` with its neighbour (`delta` = -1 up, +1 down).
    public static func move(_ doc: ParsedDoc, _ index: Int, _ delta: Int) -> String {
        let other = index + delta
        if other < 0 || other >= doc.blocks.count { return doc.text }
        let (a, b) = delta < 0 ? (other, index) : (index, other)
        let src = doc.source
        let le = src.lineEnding
        func body(_ i: Int) -> String {
            let s = doc.blockSource(i)
            return (s.last.map(isLineBreak) ?? false) ? s : s + le
        }
        let ba = doc.blocks[a]
        let bb = doc.blocks[b]
        return src.before(src.offsetOf(ba.startLine)) + body(b)
            + src.chars.str(src.offsetOf(ba.endLine), src.offsetOf(bb.startLine)) + body(a)
            + src.after(src.offsetOf(bb.endLine))
    }

    /// Moves block `from` to position `to` (drag and drop), one swap at a time.
    public static func moveTo(_ doc: ParsedDoc, from: Int, to: Int) -> String {
        guard from != to, doc.blocks.indices.contains(from) else { return doc.text }
        let target = Swift.max(0, Swift.min(to, doc.blocks.count - 1))
        var d = doc
        var i = from
        while i != target {
            let step = target > i ? 1 : -1
            d = ParsedDoc.parse(move(d, i, step))
            i += step
            if d.blocks.count != doc.blocks.count { break } // blocks merged: stop rather than guess
        }
        return d.text
    }
}
