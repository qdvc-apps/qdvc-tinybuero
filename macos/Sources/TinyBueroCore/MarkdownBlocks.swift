import Foundation

/*
 The block structure of TinyBüro Markdown (COMMON §4, §5): CommonMark blocks,
 GFM tables, task list items and alerts, plus top-level directives.

 This is the same practical subset of CommonMark as the Android core
 (android/app/.../core/MarkdownBlocks.kt), ported line for line so both apps
 see the same blocks. Known gaps, all of which only affect how a block is
 *shown* (never what is saved, since untouched blocks are written back from
 their source text):
  - link reference definitions and reference-style links,
  - HTML blocks are recognised only by their first line,
  - list items' lazy continuation is simplified.
 */

public enum Align: Equatable {
    case none, left, center, right
}

/// `task` is nil for an ordinary item, else whether its box is ticked.
public struct ListItem: Equatable {
    public var task: Bool?
    public var children: [MdBlock]
}

public enum MdBlock: Equatable {
    case heading(level: Int, text: String)
    case paragraph(String)
    case thematicBreak
    case code(info: String, code: String)
    /// `alert` is NOTE, TIP, IMPORTANT, WARNING or CAUTION for GitHub alerts.
    case quote(children: [MdBlock], alert: String?)
    case list(ordered: Bool, start: Int, items: [ListItem], tight: Bool)
    case table(header: [String], aligns: [Align], rows: [[String]])
    case html(String)
    case leaf(DirectiveLine)
    case container(DirectiveLine, content: [String], closed: Bool)

    /// The directive of a leaf or container block.
    public var directive: DirectiveLine? {
        switch self {
        case .leaf(let d): return d
        case .container(let d, _, _): return d
        default: return nil
        }
    }

    /// The name of a container block, or nil.
    public var containerName: String? {
        if case .container(let d, _, _) = self { return d.name }
        return nil
    }
}

/// A block with the range of lines it came from (`endLine` exclusive).
public struct Located: Equatable {
    public var block: MdBlock
    public var startLine: Int
    public var endLine: Int
}

public enum MarkdownBlocks {

    static let atx = RX(" {0,3}(#{1,6})(?:[ \\t]+(.*?))?(?:[ \\t]+#+)?[ \\t]*")
    static let fence = RX("( {0,3})(`{3,}|~{3,})(.*)")
    static let thematic = RX(" {0,3}(?:(?:\\*[ \\t]*){3,}|(?:-[ \\t]*){3,}|(?:_[ \\t]*){3,})")
    static let quoteStart = RX("^ {0,3}>")
    static let setext1 = RX(" {0,3}=+[ \\t]*")
    static let setext2 = RX(" {0,3}-+[ \\t]*")
    static let htmlStart = RX("^ {0,3}<(?:!--|/?[A-Za-z][A-Za-z0-9-]*(?:[\\s/>]|$)|\\?|![A-Z])")
    static let bullet = RX("( {0,3})([-+*])([ \\t]+|$)(.*)")
    static let ordered = RX("( {0,3})([0-9]{1,9})([.)])([ \\t]+|$)(.*)")
    static let delimRow = RX(" {0,3}\\|?[ \\t]*:?-+:?[ \\t]*(\\|[ \\t]*:?-+:?[ \\t]*)*\\|?[ \\t]*")
    static let alert = RX("\\[!(NOTE|TIP|IMPORTANT|WARNING|CAUTION)\\][ \\t]*", caseInsensitive: true)
    static let task = RX("^\\[([ xX])\\](?:[ \\t]+|$)")

    /// Columns of leading whitespace, tabs counting to the next multiple of 4.
    public static func indentOf(_ s: String) -> Int {
        var col = 0
        for c in s {
            switch c {
            case " ": col += 1
            case "\t": col += 4 - col % 4
            default: return col
            }
        }
        return col
    }

    /// `s` with up to `n` columns of leading whitespace removed.
    public static func stripIndent(_ text: String, _ n: Int) -> String {
        let s = Array(text)
        var col = 0
        var i = 0
        while i < s.count && col < n {
            switch s[i] {
            case " ":
                col += 1
            case "\t":
                let w = 4 - col % 4
                if col + w > n {
                    // Partially consumed tab: keep the rest as spaces.
                    return String(repeating: " ", count: col + w - n) + s.str(from: i + 1)
                }
                col += w
            default:
                return s.str(from: i)
            }
            i += 1
        }
        return s.str(from: i)
    }

    private struct Marker {
        let ordered: Bool
        let bulletOrDelim: Character
        let number: Int
        let contentIndent: Int
        let firstContent: String
    }

    private static func listMarker(_ line: String) -> Marker? {
        if let m = bullet.matchEntire(line) {
            if thematic.matches(line) { return nil }
            return marker(false, m.g(2).first!, 0, m.g(1).count + 1, m.g(3), m.g(4))
        }
        if let m = ordered.matchEntire(line) {
            let w = m.g(1).count + m.g(2).count + 1
            return marker(true, m.g(3).first!, Int(m.g(2)) ?? 1, w, m.g(4), m.g(5))
        }
        return nil
    }

    private static func marker(_ ordered: Bool, _ ch: Character, _ num: Int, _ markerEnd: Int,
                               _ spaces: String, _ rest: String) -> Marker {
        let sp = indentOf(spaces + "x") // columns of the spaces after the marker
        if rest.isEmpty && spaces.isEmpty {
            return Marker(ordered: ordered, bulletOrDelim: ch, number: num, contentIndent: markerEnd + 1, firstContent: "")
        } else if (1...4).contains(sp) {
            return Marker(ordered: ordered, bulletOrDelim: ch, number: num, contentIndent: markerEnd + sp, firstContent: rest)
        } else {
            // 5+ spaces: content starts one column after the marker (indented code).
            return Marker(ordered: ordered, bulletOrDelim: ch, number: num, contentIndent: markerEnd + 1,
                          firstContent: String(repeating: " ", count: Swift.max(0, sp - 1)) + rest)
        }
    }

    /// Whether `line` can interrupt a paragraph.
    private static func interrupts(_ line: String, _ directives: Bool) -> Bool {
        if atx.matches(line) || fence.matches(line) || quoteStart.containsMatch(in: line) || thematic.matches(line) {
            return true
        }
        if htmlStart.containsMatch(in: line) { return true }
        if directives && Directives.parse(line) != nil { return true }
        guard let m = listMarker(line) else { return false }
        // A list can interrupt a paragraph only with content, and an ordered one only from 1.
        return !isBlank(m.firstContent) && (!m.ordered || m.number == 1)
    }

    /**
     Parses `lines` into blocks. With `directives`, `::name` and `:::name`
     lines at this level become directive blocks (COMMON §5.1: only at the
     top level of the body).
     */
    public static func parse(_ lines: [String], directives: Bool = false) -> [Located] {
        var out: [Located] = []
        var i = 0
        let n = lines.count
        while i < n {
            let line = lines[i]
            if isBlank(line) { i += 1; continue }

            if directives, let d = Directives.parse(line) {
                if d.isLeaf {
                    out.append(Located(block: .leaf(d), startLine: i, endLine: i + 1))
                    i += 1
                    continue
                }
                var j = i + 1
                var closed = false
                while j < n {
                    if Directives.isClosing(lines[j], colons: d.colons) { closed = true; break }
                    j += 1
                }
                let content = Array(lines[(i + 1)..<Swift.min(j, n)])
                let end = closed ? j + 1 : n
                out.append(Located(block: .container(d, content: content, closed: closed), startLine: i, endLine: end))
                i = end
                continue
            }

            if let fm = fence.matchEntire(line), !(fm.g(2).first == "`" && fm.g(3).contains("`")) {
                let indent = fm.g(1).count
                let fenceText = fm.g(2)
                let info = fm.g(3).trimmedWS
                let close = RX(" {0,3}[" + String(fenceText.first!) + "]{" + String(fenceText.count) + ",}[ \\t]*")
                var body: [String] = []
                var j = i + 1
                var closed = false
                while j < n {
                    let t = lines[j]
                    if close.matches(t) { closed = true; break }
                    body.append(stripIndent(t, indent))
                    j += 1
                }
                let end = closed ? j + 1 : n
                let lang = info.split(separator: " ", maxSplits: 1, omittingEmptySubsequences: false).first.map(String.init) ?? ""
                out.append(Located(block: .code(info: lang, code: body.joined(separator: "\n")), startLine: i, endLine: end))
                i = end
                continue
            }

            if let am = atx.matchEntire(line) {
                out.append(Located(block: .heading(level: am.g(1).count, text: am.g(2).trimmedWS), startLine: i, endLine: i + 1))
                i += 1
                continue
            }

            if thematic.matches(line) {
                out.append(Located(block: .thematicBreak, startLine: i, endLine: i + 1))
                i += 1
                continue
            }

            if quoteStart.containsMatch(in: line) {
                var inner: [String] = []
                var j = i
                var lastWasText = false
                while j < n {
                    let t = lines[j]
                    if quoteStart.containsMatch(in: t) {
                        let cs = Array(t)
                        let gt = cs.firstIndex(of: ">") ?? 0
                        var s = cs.str(from: gt + 1)
                        if s.hasPrefix(" ") {
                            s = String(s.dropFirst())
                        } else if s.hasPrefix("\t") {
                            s = stripIndent(s, 1)
                        }
                        inner.append(s)
                        lastWasText = !isBlank(s) && !fence.matches(s)
                        j += 1
                    } else if lastWasText && !isBlank(t) && !interrupts(t, false) {
                        inner.append(t) // lazy continuation
                        j += 1
                    } else {
                        break
                    }
                }
                var alertName: String?
                if let firstText = inner.firstIndex(where: { !isBlank($0) }),
                   let am = alert.matchEntire(inner[firstText].trimmedWS) {
                    alertName = am.g(1).uppercased()
                    inner.remove(at: firstText)
                }
                out.append(Located(block: .quote(children: parse(inner).map { $0.block }, alert: alertName),
                                   startLine: i, endLine: j))
                i = j
                continue
            }

            if htmlStart.containsMatch(in: line) {
                var j = i
                if line.trimmedStartWS.hasPrefix("<!--") {
                    while j < n && !lines[j].contains("-->") { j += 1 }
                    j = Swift.min(j + 1, n)
                } else {
                    while j < n && !isBlank(lines[j]) { j += 1 }
                }
                out.append(Located(block: .html(lines[i..<j].joined(separator: "\n")), startLine: i, endLine: j))
                i = j
                continue
            }

            if listMarker(line) != nil {
                let (block, end) = parseList(lines, i)
                out.append(Located(block: block, startLine: i, endLine: end))
                i = end
                continue
            }

            if indentOf(line) >= 4 {
                var j = i
                var lastText = i
                while j < n && (isBlank(lines[j]) || indentOf(lines[j]) >= 4) {
                    if !isBlank(lines[j]) { lastText = j }
                    j += 1
                }
                let code = lines[i...lastText].map { stripIndent($0, 4) }.joined(separator: "\n")
                out.append(Located(block: .code(info: "", code: code), startLine: i, endLine: lastText + 1))
                i = lastText + 1
                continue
            }

            // Table: a header row and a delimiter row with the same cell count.
            if i + 1 < n && line.contains("|") && delimRow.matches(lines[i + 1]) {
                let header = splitRow(line)
                let delims = splitRow(lines[i + 1])
                if header.count == delims.count {
                    let aligns: [Align] = delims.map { d in
                        let t = d.trimmedWS
                        if t.hasPrefix(":") && t.hasSuffix(":") { return .center }
                        if t.hasSuffix(":") { return .right }
                        if t.hasPrefix(":") { return .left }
                        return .none
                    }
                    var rows: [[String]] = []
                    var j = i + 2
                    while j < n && !isBlank(lines[j]) && !interrupts(lines[j], directives) {
                        let cells = splitRow(lines[j])
                        rows.append((0..<header.count).map { k in k < cells.count ? cells[k] : "" })
                        j += 1
                    }
                    out.append(Located(block: .table(header: header, aligns: aligns, rows: rows), startLine: i, endLine: j))
                    i = j
                    continue
                }
            }

            // Paragraph, possibly turned into a setext heading.
            var para: [String] = []
            var j = i
            var setext = 0
            while j < n {
                let t = lines[j]
                if isBlank(t) { break }
                if !para.isEmpty {
                    if setext1.matches(t) { setext = 1; break }
                    if setext2.matches(t) { setext = 2; break }
                    if interrupts(t, directives) { break }
                }
                para.append(t.trimmedWS)
                j += 1
            }
            if setext > 0 {
                out.append(Located(block: .heading(level: setext, text: para.joined(separator: " ")), startLine: i, endLine: j + 1))
                i = j + 1
            } else {
                out.append(Located(block: .paragraph(para.joined(separator: "\n")), startLine: i, endLine: j))
                i = j
            }
        }
        return out
    }

    private static func parseList(_ lines: [String], _ start: Int) -> (MdBlock, Int) {
        let first = listMarker(lines[start])!
        var items: [ListItem] = []
        var i = start
        let n = lines.count
        var tight = true
        var end = start
        while i < n {
            guard let m = listMarker(lines[i]),
                  m.ordered == first.ordered, m.bulletOrDelim == first.bulletOrDelim else { break }
            var content: [String] = [m.firstContent]
            var j = i + 1
            var lastText = i
            var prevText = !isBlank(m.firstContent)
            while j < n {
                let t = lines[j]
                if isBlank(t) {
                    content.append("")
                    prevText = false
                    j += 1
                    continue
                }
                if indentOf(t) >= m.contentIndent {
                    content.append(stripIndent(t, m.contentIndent))
                    lastText = j
                    prevText = true
                    j += 1
                    continue
                }
                if prevText && listMarker(t) == nil && !interrupts(t, false) {
                    content.append(t.trimmedWS) // lazy paragraph continuation
                    lastText = j
                    j += 1
                    continue
                }
                break
            }
            // Blank lines after the item's last text belong between items.
            let keep = lastText - i + 1
            var body = Array(content.prefix(Swift.min(keep, content.count)))
            if body.dropFirst().contains(where: { isBlank($0) }) {
                // A blank line between this item's own blocks makes the list loose.
                if parse(body).count > 1 { tight = false }
            }
            var taskState: Bool?
            if let firstLine = body.first, let t = task.find(firstLine) {
                taskState = t.g(1) != " "
                body[0] = String(firstLine[t.end...])
            }
            items.append(ListItem(task: taskState, children: parse(body).map { $0.block }))
            end = lastText + 1
            // Look past blank lines for the next item of the same list.
            var k = lastText + 1
            while k < n && isBlank(lines[k]) { k += 1 }
            if k < n && k > lastText + 1, let next = listMarker(lines[k]),
               next.ordered == first.ordered, next.bulletOrDelim == first.bulletOrDelim {
                tight = false
            }
            i = k
        }
        return (.list(ordered: first.ordered, start: first.number, items: items, tight: tight), end)
    }

    /// The cells of a table row, without the outer pipes, `\|` unescaped.
    public static func splitRow(_ line: String) -> [String] {
        var s = line.trimmedWS
        if s.hasPrefix("|") { s = String(s.dropFirst()) }
        if s.hasSuffix("|") && !s.hasSuffix("\\|") { s = String(s.dropLast()) }
        let cs = Array(s)
        var cells: [String] = []
        var cell = ""
        var i = 0
        while i < cs.count {
            let c = cs[i]
            if c == "\\" && i + 1 < cs.count && cs[i + 1] == "|" {
                cell.append("|")
                i += 2
                continue
            }
            if c == "|" {
                cells.append(cell.trimmedWS)
                cell = ""
                i += 1
                continue
            }
            cell.append(c)
            i += 1
        }
        cells.append(cell.trimmedWS)
        return cells
    }
}
