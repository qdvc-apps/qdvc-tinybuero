import Foundation

/// One CSV row: its values and its exact source text (line ending included).
public struct CsvRow: Equatable {
    public var cells: [String]
    public var raw: String
}

/// RFC 4180 CSV, keeping each row's source so untouched rows are written back as they were.
public enum Csv {

    /// Parses `text` into rows. Quoted values may contain commas, quotes and line breaks.
    public static func parse(_ source: String) -> [CsvRow] {
        let text = Array(source)
        var rows: [CsvRow] = []
        var i = 0
        let n = text.count
        while i < n {
            let rowStart = i
            var cells: [String] = []
            var cell = ""
            var inQuotes = false
            var atCellStart = true
            while i < n {
                let c = text[i]
                if inQuotes {
                    if c == "\"" {
                        if i + 1 < n && text[i + 1] == "\"" {
                            cell.append("\"")
                            i += 2
                            continue
                        }
                        inQuotes = false
                        i += 1
                        continue
                    }
                    // A quoted line break is kept as written ("\r\n" is one Character).
                    cell.append(c)
                    i += 1
                    continue
                }
                if c == "\"" && atCellStart {
                    inQuotes = true
                    atCellStart = false
                    i += 1
                } else if c == "," {
                    cells.append(cell)
                    cell = ""
                    atCellStart = true
                    i += 1
                } else if isLineBreak(c) {
                    i += 1
                    break
                } else {
                    cell.append(c)
                    atCellStart = false
                    i += 1
                }
            }
            cells.append(cell)
            let raw = text.str(rowStart, i)
            // A row that is only a line ending is a blank line: skip it.
            if !(cells.count == 1 && cells[0].isEmpty && isBlank(raw)) {
                rows.append(CsvRow(cells: cells, raw: raw))
            }
        }
        return rows
    }

    /// One value, quoted when RFC 4180 needs it, or when it starts with `:` (FLIPFILE.md §4).
    public static func formatCell(_ v: String) -> String {
        let needs = v.contains { $0 == "," || $0 == "\"" || isLineBreak($0) } || v.hasPrefix(":")
        return needs ? "\"" + v.replacingOccurrences(of: "\"", with: "\"\"") + "\"" : v
    }

    /// One row with its line ending. Line breaks inside values are written as LF.
    public static func formatRow(_ cells: [String], _ lineEnding: String) -> String {
        cells.map { formatCell(SourceText.toLf($0)) }.joined(separator: ",") + lineEnding
    }
}

/// A flipfile field (FLIPFILE.md §3).
public struct Field: Equatable, Hashable {
    public var name: String
    public var type: String
    public var role: String?
    public var options: [String]
    public var currency: String?

    public init(name: String, type: String = "text", role: String? = nil, options: [String] = [], currency: String? = nil) {
        self.name = name
        self.type = type
        self.role = role
        self.options = options
        self.currency = currency
    }

    public static let types = ["text", "longtext", "number", "currency", "date", "time", "boolean",
                               "choice", "phone", "email", "url", "image"]
}

/// A record: its `_id` and one value per column, plus its source row when unchanged.
public struct FlipRecord: Equatable {
    public var id: String?
    public var values: [String]
    public var raw: String?

    public init(id: String?, values: [String], raw: String? = nil) {
        self.id = id
        self.values = values
        self.raw = raw
    }

    public func value(_ column: Int) -> String { column >= 0 && column < values.count ? values[column] : "" }
}

/// A column in a schema change: the new field, and the existing column its
/// values come from (nil for a new, empty column).
public struct ColumnPlan: Equatable {
    public var field: Field
    public var source: Int?
    public init(field: Field, source: Int?) {
        self.field = field
        self.source = source
    }
}

/**
 A flipfile (or a plain CSV file shown as one). `fields` are the data
 columns in file order, excluding `_id`; each has a Field, declared or
 inferred.
 */
public struct Flipfile {
    public let doc: ParsedDoc?
    public let fields: [Field]
    public let hasIdColumn: Bool
    public let records: [FlipRecord]
    /// Index into `ParsedDoc.blocks` of the `records` block, or -1.
    public let recordsBlock: Int
    public let readOnly: Bool

    public var titleColumn: Int { fields.firstIndex { $0.role == "title" } ?? 0 }
    public var subtitleColumn: Int { fields.firstIndex { $0.role == "subtitle" } ?? -1 }

    public func columnOf(_ name: String?) -> Int {
        guard let name else { return -1 }
        return fields.firstIndex { $0.name == name } ?? -1
    }

    /// Front-matter `sort`, else the title field.
    public var sortColumn: Int {
        let c = columnOf(doc?.frontMatter.string("sort"))
        return c < 0 ? titleColumn : c
    }

    /// Front-matter `group`, or -1.
    public var groupColumn: Int { columnOf(doc?.frontMatter.string("group")) }

    /// Markdown blocks shown as notes above the list (before the `fields` block).
    public func noteBlocks() -> [MdBlock] {
        guard let d = doc else { return [] }
        var out: [MdBlock] = []
        for b in d.blocks {
            if let name = b.block.containerName, name == "fields" || name == "records" { break }
            if b.block.directive == nil { out.append(b.block) }
        }
        return out
    }

    public static func newId() -> String { UUID().uuidString.lowercased() }

    /// Parses one `fields` line: a name, then attributes.
    public static func parseFieldLine(_ line: String) -> Field? {
        let t = line.trimmedWS
        if t.isEmpty || t.hasPrefix("#") { return nil }
        let cs = Array(t)
        let name: String
        let rest: String
        if t.hasPrefix("\"") {
            var s = ""
            var i = 1
            while i < cs.count && cs[i] != "\"" {
                if cs[i] == "\\" && i + 1 < cs.count {
                    s.append(cs[i + 1])
                    i += 2
                    continue
                }
                s.append(cs[i])
                i += 1
            }
            name = s
            rest = cs.str(from: Swift.min(i + 1, cs.count))
        } else if let sp = cs.firstIndex(where: { $0 == " " || $0 == "\t" }) {
            name = cs.str(0, sp)
            rest = cs.str(from: sp)
        } else {
            name = t
            rest = ""
        }
        let attrs = Directives.parseAttrs(rest)
        func a(_ k: String) -> String? { attrs.first { $0.key == k }?.value }
        let type = a("type").flatMap { Field.types.contains($0) ? $0 : nil } ?? "text"
        let role = a("role").flatMap { $0 == "title" || $0 == "subtitle" ? $0 : nil }
        let options = a("options")?.split(separator: ",").map { String($0).trimmedWS }.filter { !$0.isEmpty } ?? []
        return Field(name: name, type: type, role: role, options: options, currency: a("currency"))
    }

    /// Reads a `.flipfile`.
    public static func parse(_ doc: ParsedDoc) -> Flipfile {
        var declared: [Field] = []
        var recordsIdx = -1
        for (i, b) in doc.blocks.enumerated() {
            guard case .container(let d, let content, _) = b.block else { continue }
            if d.name == "fields" && declared.isEmpty {
                declared = content.compactMap { parseFieldLine($0) }
            } else if d.name == "records" && recordsIdx < 0 {
                recordsIdx = i
            }
        }
        if recordsIdx < 0 {
            return Flipfile(doc: doc, fields: declared, hasIdColumn: true, records: [], recordsBlock: -1, readOnly: false)
        }
        let rows = Csv.parse(recordsContent(doc, recordsIdx))
        guard let headerRow = rows.first else {
            return Flipfile(doc: doc, fields: declared, hasIdColumn: true, records: [], recordsBlock: recordsIdx, readOnly: false)
        }
        let header = headerRow.cells
        let hasId = header.first == "_id"
        let names = hasId ? Array(header.dropFirst()) : header
        // Columns follow the header; declared fields supply types, others are text.
        let fields = names.map { nm in declared.first { $0.name == nm } ?? Field(name: nm) }
            + declared.filter { d in !names.contains(d.name) }
        let records = rows.dropFirst().map { r -> FlipRecord in
            let cells = r.cells
            let id: String? = hasId ? cells.first.flatMap { isBlank($0) ? nil : $0 } : nil
            let vals = hasId ? Array(cells.dropFirst()) : cells
            return FlipRecord(id: id, values: vals, raw: r.raw)
        }
        return Flipfile(doc: doc, fields: fields, hasIdColumn: hasId, records: records, recordsBlock: recordsIdx, readOnly: false)
    }

    /// Reads a plain `.csv` file, read-only (FLIPFILE.md §5).
    public static func parseCsv(_ text: String) -> Flipfile {
        let rows = Csv.parse(text)
        guard let headerRow = rows.first else {
            return Flipfile(doc: nil, fields: [], hasIdColumn: false, records: [], recordsBlock: -1, readOnly: true)
        }
        let fields = headerRow.cells.enumerated().map { i, nm in
            Field(name: isBlank(nm) ? "Column \(i + 1)" : nm, type: "text", role: i == 0 ? "title" : nil)
        }
        let records = rows.dropFirst().map { FlipRecord(id: nil, values: $0.cells, raw: $0.raw) }
        return Flipfile(doc: nil, fields: fields, hasIdColumn: false, records: Array(records), recordsBlock: -1, readOnly: true)
    }

    private static func recordsContent(_ doc: ParsedDoc, _ blockIdx: Int) -> String {
        let b = doc.blocks[blockIdx]
        var closed = false
        if case .container(_, _, let c) = b.block { closed = c }
        let last = closed ? b.endLine - 1 : b.endLine
        return doc.source.slice(b.startLine + 1, last)
    }

    /**
     The flipfile's text with `records` in place of the current ones.
     Unchanged records (with a source row and an id) keep their exact text;
     records without an id, or with a repeated one, get a fresh UUID.
     Returns nil for a plain CSV file, which is read-only.
     */
    public static func withRecords(_ ff: Flipfile, _ records: [FlipRecord], newId: () -> String = Flipfile.newId) -> String? {
        guard let doc = ff.doc else { return nil }
        let src = doc.source
        let le = src.lineEnding
        var content = Csv.formatRow(["_id"] + ff.fields.map { $0.name }, le)
        var seen = Set<String>()
        for r in records {
            if let raw = r.raw, let id = r.id, ff.hasIdColumn, !seen.contains(id) {
                seen.insert(id)
                content += (raw.last.map(isLineBreak) ?? false) ? raw : raw + le
            } else {
                var id = r.id ?? newId()
                if seen.contains(id) { id = newId() }
                seen.insert(id)
                let values = (0..<ff.fields.count).map { r.value($0) }
                content += Csv.formatRow([id] + values, le)
            }
        }
        if ff.recordsBlock < 0 {
            let hasFields = doc.blocks.contains { $0.block.containerName == "fields" }
            let fieldsBlock = hasFields ? ""
                : ":::fields" + le + ff.fields.map { formatFieldLine($0) + le }.joined() + ":::" + le + le
            let base = src.text.trimmingEnd(lineBreakCharacters)
            return base + le + le + fieldsBlock + ":::records" + le + content + ":::" + le
        }
        let b = doc.blocks[ff.recordsBlock]
        var closed = false
        if case .container(_, _, let c) = b.block { closed = c }
        let from = src.offsetOf(b.startLine + 1)
        if closed {
            return src.before(from) + content + src.after(src.offsetOf(b.endLine - 1))
        }
        return src.before(from) + content + ":::" + le
    }

    /**
     The flipfile's text with a new set of columns (FLIPFILE.md §3): the
     `fields` block is rewritten from `plan`, and, if the columns themselves
     changed (added, removed, renamed or reordered), so is every record row.
     If only types or roles changed, the records keep their exact text.
     */
    public static func withSchema(_ ff: Flipfile, _ plan: [ColumnPlan]) -> String? {
        guard ff.doc != nil else { return nil }
        let newFields = plan.map { $0.field }
        let sameColumns = plan.count == ff.fields.count
            && plan.enumerated().allSatisfy { i, p in p.source == i && p.field.name == ff.fields[i].name }
        let withRows: String
        if sameColumns, ff.recordsBlock >= 0 {
            withRows = ff.doc!.text
        } else {
            let remapped = ff.records.map { r in
                FlipRecord(id: r.id, values: plan.map { p in p.source.map { r.value($0) } ?? "" }, raw: nil)
            }
            let changed = Flipfile(doc: ff.doc, fields: newFields, hasIdColumn: ff.hasIdColumn, records: remapped,
                                   recordsBlock: ff.recordsBlock, readOnly: false)
            guard let t = withRecords(changed, remapped) else { return nil }
            withRows = t
        }
        // Now replace (or add) the fields block in that text.
        let doc = ParsedDoc.parse(withRows)
        let src = doc.source
        let le = src.lineEnding
        let lines = newFields.map { formatFieldLine($0) + le }.joined()
        if let fi = doc.blocks.firstIndex(where: { $0.block.containerName == "fields" }) {
            let b = doc.blocks[fi]
            var closed = false
            if case .container(_, _, let c) = b.block { closed = c }
            let from = src.offsetOf(b.startLine + 1)
            if closed {
                return src.before(from) + lines + src.after(src.offsetOf(b.endLine - 1))
            }
            return src.before(from) + lines + ":::" + le
        }
        let block = ":::fields" + le + lines + ":::" + le + le
        if let ri = doc.blocks.firstIndex(where: { $0.block.containerName == "records" }) {
            let at = src.offsetOf(doc.blocks[ri].startLine)
            return src.before(at) + block + src.after(at)
        }
        return withRows.trimmingEnd(lineBreakCharacters) + le + le + block
    }

    public static func formatFieldLine(_ f: Field) -> String {
        let bare = !f.name.isEmpty && !f.name.contains { " \t\"{}=".contains($0) } && !f.name.hasPrefix("_")
        let name = bare ? f.name
            : "\"" + f.name.replacingOccurrences(of: "\\", with: "\\\\").replacingOccurrences(of: "\"", with: "\\\"") + "\""
        var attrs = [Attr("type", f.type)]
        if let role = f.role { attrs.append(Attr("role", role)) }
        if !f.options.isEmpty { attrs.append(Attr("options", f.options.joined(separator: ","))) }
        if let currency = f.currency { attrs.append(Attr("currency", currency)) }
        return name + " " + Directives.formatAttrs(attrs)
    }
}
