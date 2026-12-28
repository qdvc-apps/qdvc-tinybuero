import Foundation

/// GitHub-style heading anchors (COMMON §4.5).
public final class Slugger {
    private var used: [String: Int] = [:]

    public init() {}

    public func slug(_ heading: String) -> String {
        let base = String(heading.lowercased()
            .filter { $0.isLetter || $0.isNumber || $0 == " " || $0 == "-" || $0 == "_" }
            .map { $0 == " " ? "-" : $0 })
        let n = used[base]
        used[base] = (n ?? 0) + 1
        return n.map { "\(base)-\($0)" } ?? base
    }
}

/// An entry in a document's outline (headings of a longpage, cards of a deck).
public struct OutlineEntry: Equatable, Identifiable {
    public var level: Int
    public var title: String
    /// The block index (longpage) or card index (glidedeck) it points to.
    public var target: Int
    public var id: Int { target }
}

public enum Outline {
    /// Level 1 to 3 headings of a longpage, each pointing at its block index.
    public static func longpage(_ doc: ParsedDoc) -> [OutlineEntry] {
        doc.blocks.enumerated().compactMap { i, b in
            guard case .heading(let level, let text) = b.block, level <= 3 else { return nil }
            return OutlineEntry(level: level, title: MarkdownInline.plainText(MarkdownInline.parse(text)), target: i)
        }
    }

    /// The block index of the heading whose GitHub-style anchor is `anchor` (COMMON §4.5).
    public static func headingBlock(_ doc: ParsedDoc, anchor: String) -> Int? {
        let slugger = Slugger()
        for (i, b) in doc.blocks.enumerated() {
            guard case .heading(_, let text) = b.block else { continue }
            if slugger.slug(MarkdownInline.plainText(MarkdownInline.parse(text))) == anchor { return i }
        }
        return nil
    }

    /// A rough word count of a document's text blocks, for the inspector.
    public static func wordCount(_ doc: ParsedDoc) -> Int {
        var n = 0
        func count(_ s: String) { n += s.split(whereSeparator: { $0.isWhitespace }).count }
        func walk(_ blocks: [MdBlock]) {
            for b in blocks {
                switch b {
                case .heading(_, let t), .paragraph(let t): count(MarkdownInline.plainText(MarkdownInline.parse(t)))
                case .quote(let children, _): walk(children)
                case .list(_, _, let items, _): for item in items { walk(item.children) }
                case .table(let header, _, let rows): header.forEach(count); rows.forEach { $0.forEach(count) }
                default: break
                }
            }
        }
        walk(doc.blocks.map { $0.block })
        return n
    }
}

/// New documents.
public enum Templates {
    public static func longpage(_ title: String) -> String {
        "---\ntinybuero: \"longpage/1\"\ntitle: \(FrontMatter.quote(title))\n---\n\n# \(title)\n\nStart writing here.\n"
    }

    public static func glidedeck(_ title: String) -> String {
        "---\ntinybuero: \"glidedeck/1\"\ntitle: \(FrontMatter.quote(title))\ncard-numbers: \"number-of-total\"\n---\n\n"
            + "::card{layout=title background=accent}\n\n# \(title)\n\nA subtitle\n\n"
            + "::card{layout=content}\n\n## A first point\n\n- One thing\n- Another thing\n"
    }

    public static func flipfile(_ title: String) -> String {
        "---\ntinybuero: \"flipfile/1\"\ntitle: \(FrontMatter.quote(title))\n---\n\n"
            + ":::fields\nName type=text role=title\nNotes type=longtext\n:::\n\n"
            + ":::records\n_id,Name,Notes\n:::\n"
    }
}
