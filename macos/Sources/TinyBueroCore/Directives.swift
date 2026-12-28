import Foundation

/// One attribute of a directive or of a flipfile field line (COMMON §5.2).
public struct Attr: Equatable, Hashable {
    public var key: String
    public var value: String
    public init(_ key: String, _ value: String) {
        self.key = key
        self.value = value
    }
}

/// A parsed directive line: `::name{…}` (leaf) or `:::name{…}` (container).
public struct DirectiveLine: Equatable {
    public var colons: Int
    public var name: String
    public var label: String?
    public var attrs: [Attr]

    public init(colons: Int, name: String, label: String? = nil, attrs: [Attr] = []) {
        self.colons = colons
        self.name = name
        self.label = label
        self.attrs = attrs
    }

    public var isLeaf: Bool { colons == 2 }
    public var isContainer: Bool { colons >= 3 }

    public func attr(_ key: String) -> String? { attrs.first { $0.key == key }?.value }

    public func intAttr(_ key: String) -> Int? {
        guard let s = attr(key), let d = Double(s), d.isFinite, abs(d) < 1e9 else { return nil }
        return Int(d)
    }
}

public enum Directives {
    private static let line = RX("(:{2,})([a-z][a-z0-9-]*)(\\[([^\\]]*)\\])?(\\{(.*)\\})?[ \\t]*")
    private static let unquoted = RX("[A-Za-z0-9_.\\-+#%/:]+")

    /// Parses a directive opener line, or returns nil if it isn't one.
    public static func parse(_ s: String) -> DirectiveLine? {
        guard let m = line.matchEntire(s) else { return nil }
        let label: String? = m.has(3) ? m.g(4) : nil
        let attrs = m.has(5) ? parseAttrs(m.g(6)) : []
        return DirectiveLine(colons: m.g(1).count, name: m.g(2), label: label, attrs: attrs)
    }

    /// Whether `line` closes a container opened with `colons` colons.
    public static func isClosing(_ line: String, colons: Int) -> Bool {
        let t = line.trimmingEnd([" ", "\t"])
        return t.count >= colons && t.allSatisfy { $0 == ":" }
    }

    /// Parses `key=value key="quoted value" .class #id flag`, as found between a
    /// directive's braces or after a flipfile field name.
    public static func parseAttrs(_ text: String) -> [Attr] {
        let s = Array(text)
        var out: [Attr] = []
        var i = 0
        let n = s.count
        func isSpace(_ c: Character) -> Bool { c == " " || c == "\t" }
        while i < n {
            while i < n && isSpace(s[i]) { i += 1 }
            if i >= n { break }
            let c = s[i]
            if c == "." || c == "#" {
                i += 1
                let start = i
                while i < n && !isSpace(s[i]) { i += 1 }
                out.append(Attr(String(c), s.str(start, i)))
                continue
            }
            let keyStart = i
            while i < n && s[i] != "=" && !isSpace(s[i]) { i += 1 }
            let key = s.str(keyStart, i)
            if i < n && s[i] == "=" {
                i += 1
                if i < n && (s[i] == "\"" || s[i] == "'") {
                    let q = s[i]
                    i += 1
                    var value = ""
                    while i < n && s[i] != q {
                        if s[i] == "\\" && q == "\"" && i + 1 < n {
                            value.append(s[i + 1])
                            i += 2
                            continue
                        }
                        value.append(s[i])
                        i += 1
                    }
                    if i < n { i += 1 } // closing quote
                    out.append(Attr(key, value))
                } else {
                    let vs = i
                    while i < n && !isSpace(s[i]) { i += 1 }
                    out.append(Attr(key, s.str(vs, i)))
                }
            } else if !key.isEmpty {
                out.append(Attr(key, "true"))
            }
        }
        return out
    }

    /// One attribute value, quoted exactly when COMMON §5.2 requires it.
    public static func formatValue(_ v: String) -> String {
        if !v.isEmpty && unquoted.matches(v) { return v }
        return "\"" + v.replacingOccurrences(of: "\\", with: "\\\\").replacingOccurrences(of: "\"", with: "\\\"") + "\""
    }

    /// Attributes as written inside braces, in the given order.
    public static func formatAttrs(_ attrs: [Attr]) -> String {
        attrs.map { a in
            (a.key == "." || a.key == "#") ? a.key + a.value : a.key + "=" + formatValue(a.value)
        }.joined(separator: " ")
    }

    /// A whole directive line.
    public static func format(_ d: DirectiveLine) -> String {
        var s = String(repeating: ":", count: d.colons) + d.name
        if let label = d.label { s += "[" + label + "]" }
        if !d.attrs.isEmpty { s += "{" + formatAttrs(d.attrs) + "}" }
        return s
    }

    /// `attrs` with `key` set to `value` (or removed if nil), keeping order.
    public static func withAttr(_ attrs: [Attr], _ key: String, _ value: String?) -> [Attr] {
        var out = attrs
        let idx = attrs.firstIndex { $0.key == key }
        switch (value, idx) {
        case (nil, let i?): out.remove(at: i)
        case (nil, nil): break
        case (let v?, let i?): out[i] = Attr(key, v)
        case (let v?, nil): out.append(Attr(key, v))
        }
        return out
    }
}
