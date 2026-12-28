import Foundation

// Text primitives shared by the whole core.
//
// Offsets in this core count Swift Characters (grapheme clusters), never
// UTF-16 units. Note that "\r\n" is a single Character in Swift, so line
// endings are always tested with `isLineBreak`, and `hasSuffix("\n")` is
// never used to ask whether text ends with a line ending (it is false for
// "\r\n").

/// Whether a Character is a line ending: LF, CR, or CR LF (one Character).
@inline(__always)
public func isLineBreak(_ c: Character) -> Bool {
    c == "\n" || c == "\r" || c == "\r\n"
}

/// Line-ending Characters, for trimming.
public let lineBreakCharacters: Set<Character> = ["\n", "\r", "\r\n"]

/// Whether a string is empty or only whitespace (like Kotlin's isBlank).
public func isBlank(_ s: String) -> Bool {
    s.allSatisfy { $0.isWhitespace }
}

extension Array where Element == Character {
    /// The characters from `from` up to `to` (exclusive), as a string.
    func str(_ from: Int, _ to: Int) -> String {
        let a = Swift.max(0, Swift.min(from, count))
        let b = Swift.max(a, Swift.min(to, count))
        return a >= b ? "" : String(self[a..<b])
    }

    /// The characters from `from` to the end.
    func str(from: Int) -> String { str(from, count) }

    /// Whether `word` occurs at position `at`.
    func has(_ word: String, at: Int) -> Bool {
        var i = at
        for c in word {
            if i >= count || self[i] != c { return false }
            i += 1
        }
        return true
    }
}

extension String {
    /// The string with any of `set` removed from its end.
    func trimmingEnd(_ set: Set<Character>) -> String {
        var s = Substring(self)
        while let last = s.last, set.contains(last) { s = s.dropLast() }
        return String(s)
    }

    /// The string with any of `set` removed from its start.
    func trimmingStart(_ set: Set<Character>) -> String {
        var s = Substring(self)
        while let first = s.first, set.contains(first) { s = s.dropFirst() }
        return String(s)
    }

    /// The string with any of `set` removed from both ends.
    func trimming(_ set: Set<Character>) -> String {
        trimmingStart(set).trimmingEnd(set)
    }

    /// Whitespace (including line breaks) removed from both ends, like Kotlin's trim().
    var trimmedWS: String { trimmingCharacters(in: .whitespacesAndNewlines) }

    /// Leading whitespace removed, like Kotlin's trimStart().
    var trimmedStartWS: String { String(drop(while: { $0.isWhitespace })) }
}

/// A small wrapper over NSRegularExpression (it works the same on macOS and
/// Linux). Capture groups that didn't take part in a match are nil.
public final class RX: @unchecked Sendable {
    let re: NSRegularExpression
    let whole: NSRegularExpression

    public init(_ pattern: String, caseInsensitive: Bool = false) {
        let options: NSRegularExpression.Options = caseInsensitive ? [.caseInsensitive] : []
        re = try! NSRegularExpression(pattern: pattern, options: options)
        // Like Kotlin's matchEntire: the whole input must match. `\z` rather
        // than `$`, which would also match before a final line break.
        whole = try! NSRegularExpression(pattern: "^(?:" + pattern + ")\\z", options: options)
    }

    public struct Match {
        /// Group 0 is the whole match.
        public let groups: [String?]
        /// Where the match ends in the input.
        public let end: String.Index

        /// A group's text, or "" if it didn't take part (like Kotlin's groupValues).
        public func g(_ i: Int) -> String { i < groups.count ? (groups[i] ?? "") : "" }
        /// Whether a group took part in the match.
        public func has(_ i: Int) -> Bool { i < groups.count && groups[i] != nil }
    }

    private static func groups(_ m: NSTextCheckingResult, in s: String) -> [String?] {
        (0..<m.numberOfRanges).map { k in
            let r = m.range(at: k)
            guard r.location != NSNotFound, let range = Range(r, in: s) else { return nil }
            return String(s[range])
        }
    }

    /// The match of the whole string, or nil.
    public func matchEntire(_ s: String) -> Match? {
        let ns = s as NSString
        guard let m = whole.firstMatch(in: s, options: [], range: NSRange(location: 0, length: ns.length)) else { return nil }
        return Match(groups: RX.groups(m, in: s), end: s.endIndex)
    }

    /// Whether the whole string matches.
    public func matches(_ s: String) -> Bool { matchEntire(s) != nil }

    /// The first match anywhere in the string, or nil.
    public func find(_ s: String) -> Match? {
        let ns = s as NSString
        guard let m = re.firstMatch(in: s, options: [], range: NSRange(location: 0, length: ns.length)),
              let range = Range(m.range, in: s) else { return nil }
        return Match(groups: RX.groups(m, in: s), end: range.upperBound)
    }

    /// Whether the pattern occurs anywhere in the string.
    public func containsMatch(in s: String) -> Bool { find(s) != nil }

    /// Every match in the string.
    public func findAll(_ s: String) -> [Match] {
        let ns = s as NSString
        return re.matches(in: s, options: [], range: NSRange(location: 0, length: ns.length)).compactMap { m in
            guard let range = Range(m.range, in: s) else { return nil }
            return Match(groups: RX.groups(m, in: s), end: range.upperBound)
        }
    }
}

/**
 A document's text, split into lines that remember where they start, so any
 range of whole lines can be reproduced exactly, line endings included
 (COMMON §6.2: untouched blocks keep their source).

 Lines are split on CR LF, LF or a lone CR. A final line ending does not
 produce an extra empty line.
 */
public final class SourceText {
    public let text: String
    /// The text as Characters; every offset in the core indexes this.
    public let chars: [Character]
    /// Each line's content, without its line ending.
    public let lines: [String]
    /// Offset of each line's first Character; `starts[lines.count] == chars.count`.
    private let starts: [Int]
    /// The file's own line ending, used for anything written into it.
    public let lineEnding: String

    public init(_ text: String) {
        self.text = text
        let cs = Array(text)
        chars = cs
        var content: [String] = []
        var begin: [Int] = []
        var crlf = 0, lf = 0, cr = 0
        var lineStart = 0
        for (i, c) in cs.enumerated() where isLineBreak(c) {
            content.append(cs.str(lineStart, i))
            begin.append(lineStart)
            if c == "\r\n" { crlf += 1 } else if c == "\n" { lf += 1 } else { cr += 1 }
            lineStart = i + 1
        }
        if lineStart < cs.count {
            content.append(cs.str(from: lineStart))
            begin.append(lineStart)
        }
        lines = content
        starts = begin + [cs.count]
        if crlf > lf && crlf >= cr {
            lineEnding = "\r\n"
        } else if cr > lf && cr > crlf {
            lineEnding = "\r"
        } else {
            lineEnding = "\n"
        }
    }

    /// Character offset where line `index` starts (`lines.count` gives the end).
    public func offsetOf(_ index: Int) -> Int {
        starts[Swift.min(Swift.max(index, 0), lines.count)]
    }

    /// The exact text of lines `from` up to `to` (exclusive), with their endings.
    public func slice(_ from: Int, _ to: Int) -> String {
        chars.str(offsetOf(from), offsetOf(to))
    }

    /// The text before Character offset `offset`.
    public func before(_ offset: Int) -> String { chars.str(0, offset) }

    /// The text from Character offset `offset` on.
    public func after(_ offset: Int) -> String { chars.str(from: offset) }

    /// Whether the text ends with a line ending.
    public var endsWithNewline: Bool { chars.last.map(isLineBreak) ?? false }

    /// Converts the editor's "\n" line breaks to `lineEnding`.
    public static func withEnding(_ s: String, _ lineEnding: String) -> String {
        lineEnding == "\n" ? s : s.replacingOccurrences(of: "\n", with: lineEnding)
    }

    /// Normalises any line endings to "\n" (for showing text in an editor).
    public static func toLf(_ s: String) -> String {
        s.replacingOccurrences(of: "\r\n", with: "\n").replacingOccurrences(of: "\r", with: "\n")
    }
}

/// Decoding and encoding of document bytes (COMMON §1).
public enum TextCodec {
    /// UTF-8 bytes to text, dropping a byte-order mark if there is one.
    /// Invalid UTF-8 is replaced rather than refused, so a damaged file still opens.
    public static func decode(_ data: Data) -> String {
        var bytes = data
        if bytes.starts(with: [0xEF, 0xBB, 0xBF]) { bytes = bytes.dropFirst(3) }
        return String(decoding: bytes, as: UTF8.self)
    }

    /// Text to UTF-8 bytes. Writers never add a byte-order mark.
    public static func encode(_ text: String) -> Data { Data(text.utf8) }
}
