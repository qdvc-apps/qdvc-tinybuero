import Foundation

/*
 Inline Markdown: emphasis, strong, strikethrough, code spans, links,
 images, autolinks and line breaks, following CommonMark's delimiter-run
 rules for `*`, `_` and GFM's `~~`. Raw inline HTML is shown as text
 (COMMON §4.2). Reference-style links aren't resolved (they show as text).
 A line-for-line port of the Android core's MarkdownInline.kt.
 */

public enum Inline: Equatable {
    case text(String)
    case code(String)
    case emph([Inline])
    case strong([Inline])
    case strike([Inline])
    case link(href: String, title: String?, children: [Inline])
    case image(src: String, alt: String, title: String?)
    case softBreak
    case hardBreak
}

public enum MarkdownInline {

    private static let punct: Set<Character> = Set("!\"#$%&'()*+,-./:;<=>?@[\\]^_`{|}~")
    private static let special: Set<Character> = Set("\\`<![]*_~\n")
    private static let trailingUrlPunct: Set<Character> = Set(".,:;!?'\")*_~")
    private static let autolink = RX("[A-Za-z][A-Za-z0-9+.-]{1,31}:[^\\s<>]*")
    private static let email = RX("[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?(?:\\.[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?)*")

    private static func isPunct(_ c: Character) -> Bool {
        if punct.contains(c) { return true }
        guard let scalar = c.unicodeScalars.first else { return false }
        switch scalar.properties.generalCategory {
        case .connectorPunctuation, .dashPunctuation, .openPunctuation, .closePunctuation,
             .initialPunctuation, .finalPunctuation, .otherPunctuation:
            return true
        default:
            return false
        }
    }

    // The parser's working list: text, finished inlines, delimiter runs and brackets.
    private class Node {}
    private final class Txt: Node {
        var s: String
        init(_ s: String) { self.s = s }
    }
    private final class Done: Node {
        let inline: Inline
        init(_ inline: Inline) { self.inline = inline }
    }
    private final class Delim: Node {
        let ch: Character
        var count: Int
        let canOpen: Bool
        let canClose: Bool
        let orig: Int
        init(_ ch: Character, _ count: Int, _ canOpen: Bool, _ canClose: Bool, _ orig: Int) {
            self.ch = ch
            self.count = count
            self.canOpen = canOpen
            self.canClose = canClose
            self.orig = orig
        }
    }
    private final class Bracket: Node {
        let image: Bool
        var active = true
        init(image: Bool) { self.image = image }
    }

    private static func addText(_ nodes: inout [Node], _ s: String) {
        if let last = nodes.last as? Txt { last.s += s } else { nodes.append(Txt(s)) }
    }

    /// Parses `source` (a paragraph's or heading's content) into inlines.
    public static func parse(_ source: String) -> [Inline] {
        let text = Array(source)
        var nodes: [Node] = []
        var i = 0
        let n = text.count
        while i < n {
            let c = text[i]
            if c == "\\" && i + 1 < n && text[i + 1] == "\n" {
                nodes.append(Done(.hardBreak))
                i += 2
            } else if c == "\\" && i + 1 < n && punct.contains(text[i + 1]) {
                addText(&nodes, String(text[i + 1]))
                i += 2
            } else if c == "`" {
                var run = 0
                while i + run < n && text[i + run] == "`" { run += 1 }
                let close = findBacktickRun(text, i + run, run)
                if close < 0 {
                    addText(&nodes, String(repeating: "`", count: run))
                    i += run
                } else {
                    var code = text.str(i + run, close).replacingOccurrences(of: "\n", with: " ")
                    if code.count >= 2 && code.hasPrefix(" ") && code.hasSuffix(" ") && !isBlank(code) {
                        code = String(code.dropFirst().dropLast())
                    }
                    nodes.append(Done(.code(code)))
                    i = close + run
                }
            } else if c == "<" {
                var end = -1
                var k = i + 1
                while k < n { if text[k] == ">" { end = k; break }; k += 1 }
                let inner = end > 0 ? text.str(i + 1, end) : ""
                if end > 0 && autolink.matches(inner) {
                    nodes.append(Done(.link(href: inner, title: nil, children: [.text(inner)])))
                    i = end + 1
                } else if end > 0 && email.matches(inner) {
                    nodes.append(Done(.link(href: "mailto:" + inner, title: nil, children: [.text(inner)])))
                    i = end + 1
                } else {
                    addText(&nodes, "<")
                    i += 1
                }
            } else if c == "!" && i + 1 < n && text[i + 1] == "[" {
                nodes.append(Bracket(image: true))
                i += 2
            } else if c == "[" {
                nodes.append(Bracket(image: false))
                i += 1
            } else if c == "]" {
                i = closeBracket(text, i, &nodes)
            } else if c == "*" || c == "_" || c == "~" {
                var run = 0
                while i + run < n && text[i + run] == c { run += 1 }
                if c == "~" && run > 2 {
                    addText(&nodes, String(repeating: "~", count: run))
                    i += run
                } else {
                    let before: Character = i == 0 ? " " : text[i - 1]
                    let after: Character = i + run >= n ? " " : text[i + run]
                    let leftFlanking = !after.isWhitespace && (!isPunct(after) || before.isWhitespace || isPunct(before))
                    let rightFlanking = !before.isWhitespace && (!isPunct(before) || after.isWhitespace || isPunct(after))
                    let canOpen: Bool
                    let canClose: Bool
                    if c == "_" {
                        canOpen = leftFlanking && (!rightFlanking || isPunct(before))
                        canClose = rightFlanking && (!leftFlanking || isPunct(after))
                    } else {
                        canOpen = leftFlanking
                        canClose = rightFlanking
                    }
                    nodes.append(Delim(c, run, canOpen, canClose, run))
                    i += run
                }
            } else if c == "\n" {
                var hard = false
                if let last = nodes.last as? Txt {
                    var spaces = 0
                    while last.s.hasSuffix(" ") {
                        last.s.removeLast()
                        spaces += 1
                    }
                    if spaces >= 2 { hard = true }
                }
                nodes.append(Done(hard ? .hardBreak : .softBreak))
                i += 1
                while i < n && text[i] == " " { i += 1 }
            } else if (c == "h" || c == "w") && startsBareUrl(text, i) {
                var j = i
                while j < n && !text[j].isWhitespace && text[j] != "<" { j += 1 }
                var url = text.str(i, j)
                while let last = url.last, trailingUrlPunct.contains(last) {
                    if last == ")" && url.filter({ $0 == "(" }).count >= url.filter({ $0 == ")" }).count { break }
                    url.removeLast()
                }
                let href = url.hasPrefix("www.") ? "http://" + url : url
                nodes.append(Done(.link(href: href, title: nil, children: [.text(url)])))
                i += url.count
            } else {
                let start = i
                i += 1
                while i < n && !special.contains(text[i]) && !(text[i] == "h" || text[i] == "w") { i += 1 }
                addText(&nodes, text.str(start, i))
            }
        }
        processEmphasis(&nodes, 0)
        return toInlines(nodes)
    }

    private static func startsBareUrl(_ t: [Character], _ i: Int) -> Bool {
        if i > 0 && (t[i - 1].isLetter || t[i - 1].isNumber || t[i - 1] == "/") { return false }
        return t.has("https://", at: i) || t.has("http://", at: i)
            || (t.has("www.", at: i) && i + 4 < t.count && (t[i + 4].isLetter || t[i + 4].isNumber))
    }

    private static func findBacktickRun(_ t: [Character], _ from: Int, _ len: Int) -> Int {
        var i = from
        while i < t.count {
            if t[i] == "`" {
                var run = 0
                while i + run < t.count && t[i + run] == "`" { run += 1 }
                if run == len { return i }
                i += run
            } else {
                i += 1
            }
        }
        return -1
    }

    /// Handles a `]`: makes a link or image if a destination follows. Returns the next index.
    private static func closeBracket(_ text: [Character], _ at: Int, _ nodes: inout [Node]) -> Int {
        guard let openIdx = nodes.lastIndex(where: { $0 is Bracket }), let opener = nodes[openIdx] as? Bracket else {
            addText(&nodes, "]")
            return at + 1
        }
        if !opener.active {
            nodes[openIdx] = Txt(opener.image ? "![" : "[")
            addText(&nodes, "]")
            return at + 1
        }
        guard let dest = parseDestination(text, at + 1) else {
            nodes[openIdx] = Txt(opener.image ? "![" : "[")
            addText(&nodes, "]")
            return at + 1
        }
        var inner = Array(nodes[(openIdx + 1)...])
        processEmphasis(&inner, 0)
        let children = toInlines(inner)
        nodes.removeSubrange(openIdx...)
        if opener.image {
            nodes.append(Done(.image(src: dest.href, alt: plainText(children), title: dest.title)))
        } else {
            nodes.append(Done(.link(href: dest.href, title: dest.title, children: children)))
            // No links inside links: earlier openers can no longer make links.
            for k in 0..<openIdx {
                if let b = nodes[k] as? Bracket, !b.image { b.active = false }
            }
        }
        return dest.end
    }

    private struct Dest {
        let href: String
        let title: String?
        let end: Int
    }

    /// Parses `(destination "title")` starting at `from`; nil if there isn't one.
    private static func parseDestination(_ t: [Character], _ from: Int) -> Dest? {
        if from >= t.count || t[from] != "(" { return nil }
        var i = from + 1
        while i < t.count && t[i].isWhitespace { i += 1 }
        let href: String
        if i < t.count && t[i] == "<" {
            var end = -1
            var k = i + 1
            while k < t.count { if t[k] == ">" { end = k; break }; k += 1 }
            if end < 0 || t.str(i + 1, end).contains("\n") { return nil }
            href = t.str(i + 1, end)
            i = end + 1
        } else {
            let start = i
            var depth = 0
            while i < t.count {
                let c = t[i]
                if c == "\\" && i + 1 < t.count { i += 2; continue }
                if c.isWhitespace { break }
                if c == "(" { depth += 1 }
                if c == ")" {
                    if depth == 0 { break }
                    depth -= 1
                }
                i += 1
            }
            href = unescape(t.str(start, i))
        }
        while i < t.count && t[i].isWhitespace { i += 1 }
        var title: String?
        if i < t.count && (t[i] == "\"" || t[i] == "'" || t[i] == "(") {
            let close: Character = t[i] == "(" ? ")" : t[i]
            let start = i + 1
            var j = start
            while j < t.count && t[j] != close {
                if t[j] == "\\" { j += 1 }
                j += 1
            }
            if j >= t.count { return nil }
            title = unescape(t.str(start, j))
            i = j + 1
            while i < t.count && t[i].isWhitespace { i += 1 }
        }
        if i >= t.count || t[i] != ")" { return nil }
        return Dest(href: href, title: title, end: i + 1)
    }

    private static func unescape(_ text: String) -> String {
        let s = Array(text)
        var out = ""
        var i = 0
        while i < s.count {
            if s[i] == "\\" && i + 1 < s.count && punct.contains(s[i + 1]) {
                out.append(s[i + 1])
                i += 2
            } else {
                out.append(s[i])
                i += 1
            }
        }
        return out
    }

    /// CommonMark's "process emphasis", on `nodes` from index `bottom`.
    private static func processEmphasis(_ nodes: inout [Node], _ bottom: Int) {
        var c = bottom
        while c < nodes.count {
            guard let closer = nodes[c] as? Delim, closer.canClose else { c += 1; continue }
            var o = c - 1
            var found = -1
            while o >= bottom {
                if let op = nodes[o] as? Delim, op.ch == closer.ch, op.canOpen, op.count > 0 {
                    let ok: Bool
                    if closer.ch == "~" {
                        ok = op.count == closer.count
                    } else {
                        ok = !((op.canClose || closer.canOpen) && (op.orig + closer.orig) % 3 == 0
                               && !(op.orig % 3 == 0 && closer.orig % 3 == 0))
                    }
                    if ok { found = o; break }
                }
                o -= 1
            }
            if found < 0 { c += 1; continue }
            guard let opener = nodes[found] as? Delim else { c += 1; continue }
            let use: Int
            if closer.ch == "~" {
                use = closer.count
            } else if opener.count >= 2 && closer.count >= 2 {
                use = 2
            } else {
                use = 1
            }
            let inner = Array(nodes[(found + 1)..<c])
            let children = toInlines(inner)
            let wrapped: Inline
            if closer.ch == "~" {
                wrapped = .strike(children)
            } else if use == 2 {
                wrapped = .strong(children)
            } else {
                wrapped = .emph(children)
            }
            // Replace everything between opener and closer with the new node.
            if c - 1 >= found + 1 { nodes.removeSubrange((found + 1)...(c - 1)) }
            nodes.insert(Done(wrapped), at: found + 1)
            opener.count -= use
            let closerIdx = found + 2
            closer.count -= use
            if opener.count == 0 {
                nodes.remove(at: found)
                c = closerIdx - 1
            } else {
                c = closerIdx
            }
            if closer.count == 0 {
                nodes.remove(at: c)
            }
            // Continue looking for closers from the current position.
        }
    }

    private static func toInlines(_ nodes: [Node]) -> [Inline] {
        var out: [Inline] = []
        var pending = ""
        func flush() {
            if !pending.isEmpty {
                out.append(.text(pending))
                pending = ""
            }
        }
        for nd in nodes {
            if let t = nd as? Txt {
                pending += t.s
            } else if let d = nd as? Delim {
                pending += String(repeating: String(d.ch), count: d.count)
            } else if let b = nd as? Bracket {
                pending += b.image ? "![" : "["
            } else if let d = nd as? Done {
                flush()
                out.append(d.inline)
            }
        }
        flush()
        return out
    }

    /// The plain text of `inlines` (for image alt text, outlines and search).
    public static func plainText(_ inlines: [Inline]) -> String {
        var out = ""
        for x in inlines {
            switch x {
            case .text(let t), .code(let t): out += t
            case .emph(let c), .strong(let c), .strike(let c): out += plainText(c)
            case .link(_, _, let c): out += plainText(c)
            case .image(_, let alt, _): out += alt
            case .softBreak, .hardBreak: out += " "
            }
        }
        return out
    }
}
