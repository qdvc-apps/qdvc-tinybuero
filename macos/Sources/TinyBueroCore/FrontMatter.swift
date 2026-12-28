import Foundation

/// A front-matter value, read with the YAML 1.2 core schema (COMMON §3).
public enum YamlValue: Equatable {
    case str(String)
    case num(String)
    case bool(Bool)
    case null
    /// Anything this subset doesn't interpret (nested mappings, lists).
    case other
}

/**
 The YAML front matter of a document (COMMON §3): a safe subset of YAML,
 read with the YAML 1.2 core schema, so `yes`, `no`, `on` and `off` stay
 strings. Only top-level `key: value` lines are interpreted; anything more
 complex (nested mappings, lists) is kept as raw text and written back as it
 was.
 */
public struct FrontMatter {
    public struct Entry {
        public let key: String
        public let value: YamlValue
        /// Document line of `key:`.
        public let firstLine: Int
        /// Last document line belonging to this key (inclusive).
        public let lastLine: Int
    }

    /// Whether the file starts with front matter at all.
    public let present: Bool
    /// Entries in file order, with the document lines they occupy.
    public let entries: [Entry]
    /// Index of the closing `---` line, or -1.
    public let closingLine: Int

    /// First line of the body (after the front matter).
    public var bodyStartLine: Int { present ? closingLine + 1 : 0 }

    public func entry(_ key: String) -> Entry? { entries.first { $0.key == key } }

    /// A string value, or nil if absent, null or not a scalar.
    public func string(_ key: String) -> String? {
        switch entry(key)?.value {
        case .str(let s)?: return s
        case .num(let raw)?: return raw
        case .bool(let b)?: return b ? "true" : "false"
        default: return nil
        }
    }

    /// The `tinybuero` key split into type and major version, e.g. ("longpage", 1).
    public func typeAndVersion() -> (type: String, major: Int)? {
        guard let v = string("tinybuero"), let slash = v.firstIndex(of: "/"), slash > v.startIndex,
              let major = Int(v[v.index(after: slash)...]) else { return nil }
        return (String(v[..<slash]), major)
    }

    private static let keyLine = RX("([A-Za-z0-9_][A-Za-z0-9_-]*)[ \\t]*:(?:[ \\t]+(.*))?[ \\t]*")
    private static let number = RX("[-+]?(\\.[0-9]+|[0-9]+(\\.[0-9]*)?)([eE][-+]?[0-9]+)?")

    /// Reads the front matter at the top of `source`, if any.
    public static func parse(_ source: SourceText) -> FrontMatter {
        let lines = source.lines
        guard let first = lines.first, first == "---" else {
            return FrontMatter(present: false, entries: [], closingLine: -1)
        }
        var close = -1
        for i in 1..<Swift.max(1, lines.count) where lines[i] == "---" {
            close = i
            break
        }
        if close < 0 { return FrontMatter(present: false, entries: [], closingLine: -1) }
        var entries: [Entry] = []
        var i = 1
        while i < close {
            guard let m = keyLine.matchEntire(lines[i]) else { i += 1; continue }
            var last = i
            // Indented or list continuation lines belong to this key.
            while last + 1 < close {
                let next = lines[last + 1]
                if next.isEmpty || next.hasPrefix(" ") || next.hasPrefix("\t") || next.hasPrefix("- ") {
                    last += 1
                } else {
                    break
                }
            }
            let inline = m.g(2)
            let value: YamlValue = (last > i && inline.isEmpty) ? .other : parseScalar(inline)
            entries.append(Entry(key: m.g(1), value: value, firstLine: i, lastLine: last))
            i = last + 1
        }
        return FrontMatter(present: true, entries: entries, closingLine: close)
    }

    /// One YAML 1.2 core-schema scalar.
    public static func parseScalar(_ raw: String) -> YamlValue {
        let s = raw.trimmedWS
        if s.isEmpty || s == "~" || s == "null" || s == "Null" || s == "NULL" { return .null }
        if s.hasPrefix("\"") { return .str(unquoteDouble(s)) }
        if s.hasPrefix("'") {
            let cs = Array(s)
            let end = cs.lastIndex(of: "'") ?? 0
            let inner = end > 0 ? cs.str(1, end) : cs.str(from: 1)
            return .str(inner.replacingOccurrences(of: "''", with: "'"))
        }
        let plain = stripComment(s)
        if plain == "true" || plain == "True" || plain == "TRUE" { return .bool(true) }
        if plain == "false" || plain == "False" || plain == "FALSE" { return .bool(false) }
        if number.matches(plain) { return .num(plain) }
        return .str(plain)
    }

    private static func stripComment(_ s: String) -> String {
        guard let r = s.range(of: " #") else { return s }
        return String(s[..<r.lowerBound]).trimmingEnd([" ", "\t"])
    }

    private static func unquoteDouble(_ s: String) -> String {
        let cs = Array(s)
        var out = ""
        var i = 1
        while i < cs.count {
            let c = cs[i]
            if c == "\"" { break }
            if c == "\\" && i + 1 < cs.count {
                let n = cs[i + 1]
                switch n {
                case "n": out.append("\n")
                case "t": out.append("\t")
                case "r": out.append("\r")
                case "\"": out.append("\"")
                case "\\": out.append("\\")
                case "/": out.append("/")
                case "u":
                    let hex = cs.str(i + 2, Swift.min(i + 6, cs.count))
                    if hex.count == 4, let cp = UInt32(hex, radix: 16), let scalar = Unicode.Scalar(cp) {
                        out.unicodeScalars.append(scalar)
                        i += 4
                    } else {
                        out.append("\\u")
                    }
                default:
                    out.append("\\")
                    out.append(n)
                }
                i += 2
                continue
            }
            out.append(c)
            i += 1
        }
        return out
    }

    /// A double-quoted YAML string: writers always quote strings (COMMON §3).
    public static func quote(_ value: String) -> String {
        var out = "\""
        for scalar in value.unicodeScalars {
            switch scalar {
            case "\"": out += "\\\""
            case "\\": out += "\\\\"
            case "\n": out += "\\n"
            case "\t": out += "\\t"
            case "\r": out += "\\r"
            default:
                if scalar.value < 0x20 {
                    out += String(format: "\\u%04x", scalar.value)
                } else {
                    out.unicodeScalars.append(scalar)
                }
            }
        }
        return out + "\""
    }

    /**
     Returns `source`'s text with `key` set to the string `value` (or removed
     when `value` is nil). Only that key's lines change. A new key goes before
     the first existing key that comes after it in `order`, or last. The file
     must already have front matter (check `present`); otherwise the text is
     returned unchanged.
     */
    public static func withString(_ source: SourceText, key: String, value: String?, order: [String]) -> String {
        let fm = parse(source)
        guard fm.present else { return source.text }
        let le = source.lineEnding
        let newLine = value.map { "\(key): \(quote($0))" }
        if let existing = fm.entry(key) {
            let from = source.offsetOf(existing.firstLine)
            let to = source.offsetOf(existing.lastLine + 1)
            return source.before(from) + (newLine.map { $0 + le } ?? "") + source.after(to)
        }
        guard let line = newLine else { return source.text }
        let myRank = order.firstIndex(of: key) ?? Int.max
        let before = fm.entries.first { e in
            guard let r = order.firstIndex(of: e.key) else { return false }
            return r > myRank
        }
        let at = source.offsetOf(before?.firstLine ?? fm.closingLine)
        return source.before(at) + line + le + source.after(at)
    }

    /// Front-matter keys in the order writers keep them (COMMON §3 and the type specs).
    public static let keyOrder = ["tinybuero", "title", "lang", "theme", "font", "glide", "transition",
                                  "card-numbers", "sort", "group"]
}
