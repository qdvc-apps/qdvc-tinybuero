import AppKit
import SwiftUI
import TinyBueroCore

/// A flipfile (or a CSV file), like Contacts: the records down the sidebar,
/// grouped and searchable, and the chosen record as a card. The Table view
/// shows the table underneath (FLIPFILE.md; CONCEPT §4.2).
struct FlipfileView: View {
    @Bindable var session: DocSession
    let doc: ParsedDoc
    let ff: Flipfile

    var body: some View {
        switch session.recordMode {
        case .cards:
            NavigationSplitView(columnVisibility: $session.sidebar) {
                RecordList(session: session, ff: ff)
                    .navigationSplitViewColumnWidth(min: 200, ideal: 250, max: 380)
            } detail: {
                RecordDetail(session: session, doc: doc, ff: ff)
            }
        case .table:
            RecordTable(session: session, ff: ff)
        }
    }
}

/// Records in display order: sorted by the chosen field (the file's `sort`,
/// else the title), grouped by the file's `group` field or the initial
/// letter, filtered by the search text.
struct RecordGroups {
    struct Group: Identifiable {
        let title: String
        var indices: [Int]
        var id: String { title }
    }

    let groups: [Group]

    init(ff: Flipfile, search: String, sortColumn: Int? = nil, ascending: Bool = true) {
        let q = search.trimmingCharacters(in: .whitespaces).lowercased()
        let sort = sortColumn ?? ff.sortColumn
        let order = ff.records.indices
            .filter { i in q.isEmpty || ff.records[i].values.contains { $0.lowercased().contains(q) } }
            .sorted { a, b in
                let x = ff.records[a].value(sort)
                let y = ff.records[b].value(sort)
                let c = x.localizedStandardCompare(y)
                if c == .orderedSame { return a < b }
                return ascending ? c == .orderedAscending : c == .orderedDescending
            }
        var out: [Group] = []
        for i in order {
            let title = Self.group(ff, ff.records[i], sort: sort)
            if let last = out.indices.last, out[last].title == title {
                out[last].indices.append(i)
            } else if let k = out.firstIndex(where: { $0.title == title }) {
                out[k].indices.append(i)
            } else {
                out.append(Group(title: title, indices: [i]))
            }
        }
        groups = out
    }

    var count: Int { groups.reduce(0) { $0 + $1.indices.count } }
    var flat: [Int] { groups.flatMap { $0.indices } }

    private static func group(_ ff: Flipfile, _ r: FlipRecord, sort: Int) -> String {
        if ff.groupColumn >= 0 {
            let g = r.value(ff.groupColumn)
            return g.isEmpty ? "—" : g
        }
        guard let first = r.value(sort).trimmingCharacters(in: .whitespaces).first else { return "#" }
        return first.isLetter ? String(first).uppercased() : "#"
    }
}

struct RecordList: View {
    @Bindable var session: DocSession
    let ff: Flipfile

    var body: some View {
        let groups = RecordGroups(ff: ff, search: session.search)
        List(selection: $session.selectedRecord) {
            ForEach(groups.groups) { group in
                Section(group.title) {
                    ForEach(group.indices, id: \.self) { i in
                        RecordRow(ff: ff, record: ff.records[i])
                            .tag(DocSession.recordKey(ff, i) as String?)
                            .contextMenu {
                                if session.editing {
                                    Button("Delete Record") { session.deleteRecord(key: DocSession.recordKey(ff, i)) }
                                }
                            }
                    }
                }
            }
        }
        .listStyle(.sidebar)
        .searchable(text: $session.search, placement: .sidebar, prompt: "Search \(ff.records.count) records")
        .overlay {
            if ff.records.isEmpty {
                ContentUnavailableView {
                    Label("No Records", systemImage: "person.crop.rectangle.stack")
                } description: {
                    Text(session.editing ? "Choose Insert › New Record to add one." : "This flipfile has no records yet.")
                } actions: {
                    if session.editing {
                        Button("New Record") { session.addRecord() }
                    }
                }
            } else if groups.count == 0 {
                ContentUnavailableView.search(text: session.search)
            }
        }
        .onAppear {
            if session.selectedRecord == nil, let first = groups.flat.first {
                session.selectedRecord = DocSession.recordKey(ff, first)
            }
        }
    }
}

struct RecordRow: View {
    let ff: Flipfile
    let record: FlipRecord

    var body: some View {
        let title = record.value(ff.titleColumn)
        let subtitle = ff.subtitleColumn >= 0 ? record.value(ff.subtitleColumn) : ""
        VStack(alignment: .leading, spacing: 1) {
            Text(title.isEmpty ? "Untitled" : title)
                .foregroundStyle(title.isEmpty ? .secondary : .primary)
                .lineLimit(1)
            if !subtitle.isEmpty {
                Text(subtitle)
                    .font(.callout)
                    .foregroundStyle(.secondary)
                    .lineLimit(1)
            }
        }
        .padding(.vertical, 2)
    }
}

/// One record as a card: its title, then every field, label on the left,
/// value on the right, as in Contacts. While editing, each value is a field.
struct RecordDetail: View {
    let session: DocSession
    let doc: ParsedDoc
    let ff: Flipfile
    @Environment(\.colorScheme) private var scheme

    var body: some View {
        if let i = session.recordIndex(ff, key: session.selectedRecord) {
            let record = ff.records[i]
            let key = DocSession.recordKey(ff, i)
            let title = record.value(ff.titleColumn)
            ScrollView {
                VStack(alignment: .leading, spacing: 22 * session.zoom) {
                    HStack(spacing: 16) {
                        Monogram(text: title, colour: session.kind.colour(dark: scheme == .dark), size: 64 * session.zoom)
                        VStack(alignment: .leading, spacing: 2) {
                            Text(title.isEmpty ? "Untitled" : title)
                                .font(.system(size: 26 * session.zoom, weight: .bold, design: fontDesign(doc.font())))
                                .textSelection(.enabled)
                            if ff.subtitleColumn >= 0, !record.value(ff.subtitleColumn).isEmpty {
                                Text(record.value(ff.subtitleColumn))
                                    .font(.system(size: 15 * session.zoom, design: fontDesign(doc.font())))
                                    .foregroundStyle(.secondary)
                                    .textSelection(.enabled)
                            }
                        }
                    }
                    Grid(alignment: .leadingFirstTextBaseline, horizontalSpacing: 16, verticalSpacing: 12 * session.zoom) {
                        ForEach(Array(ff.fields.enumerated()), id: \.offset) { c, field in
                            let value = record.value(c)
                            if session.editing || !value.isEmpty {
                                GridRow {
                                    Text(field.name)
                                        .font(.system(size: 13 * session.zoom))
                                        .foregroundStyle(.secondary)
                                        .gridColumnAlignment(.trailing)
                                    if session.editing {
                                        FieldEditor(field: field, value: value, zoom: session.zoom) { new in
                                            session.setValue(record: key, column: c, new)
                                        }
                                        .id("\(key)-\(c)")
                                    } else {
                                        FieldValue(field: field, value: value, session: session, design: fontDesign(doc.font()))
                                    }
                                }
                            }
                        }
                    }
                    if session.editing {
                        Button(role: .destructive) {
                            session.deleteRecord(key: key)
                        } label: {
                            Label("Delete Record", systemImage: "trash")
                        }
                        .buttonStyle(.borderless)
                        .foregroundStyle(.red)
                    }
                }
                .padding(32)
                .frame(maxWidth: 680 * session.zoom, alignment: .leading)
                .frame(maxWidth: .infinity, alignment: .leading)
            }
            .background(Color(nsColor: .textBackgroundColor))
        } else {
            ContentUnavailableView("No Record Selected", systemImage: "person.crop.rectangle",
                                   description: Text("Choose a record in the list."))
        }
    }
}

struct Monogram: View {
    let text: String
    let colour: Color
    let size: CGFloat

    var body: some View {
        let letters = text.split(separator: " ").prefix(2).compactMap { $0.first }.map { String($0).uppercased() }.joined()
        ZStack {
            Circle().fill(colour.gradient)
            Text(letters.isEmpty ? "?" : letters)
                .font(.system(size: size * 0.38, weight: .semibold, design: .rounded))
                .foregroundStyle(.white)
        }
        .frame(width: size, height: size)
    }
}

/// A value as its field's type shows it: phone numbers, addresses and links
/// are links; yes/no is a tick or a cross; dates use the Mac's own format.
struct FieldValue: View {
    let field: Field
    let value: String
    let session: DocSession
    let design: Font.Design

    var body: some View {
        let font = Font.system(size: 15 * session.zoom, design: design)
        switch field.type {
        case "boolean":
            Image(systemName: value == "true" ? "checkmark.circle.fill" : "xmark.circle")
                .foregroundStyle(value == "true" ? Color.green : Color.secondary)
                .font(font)
                .help(value)
        case "phone":
            link(value, "tel:" + value.filter { $0.isNumber || $0 == "+" }, font)
        case "email":
            link(value, "mailto:" + value, font)
        case "url":
            link(value, value.contains("://") ? value : "https://" + value, font)
        case "date":
            Text(Self.date(value)).font(font).textSelection(.enabled)
        case "currency":
            Text(field.currency.map { "\(value) \($0)" } ?? value).font(font).monospacedDigit().textSelection(.enabled)
        case "number":
            Text(value).font(font).monospacedDigit().textSelection(.enabled)
        case "image":
            let _ = session.images.revision
            if let image = session.images.image(value) {
                Image(nsImage: image).resizable().scaledToFit().frame(maxWidth: 320, maxHeight: 240)
                    .clipShape(RoundedRectangle(cornerRadius: 8))
            } else {
                Text(value).font(font).foregroundStyle(.secondary)
            }
        default:
            Text(value).font(font).textSelection(.enabled).fixedSize(horizontal: false, vertical: true)
        }
    }

    private func link(_ label: String, _ target: String, _ font: Font) -> some View {
        Group {
            if let url = URL(string: target) {
                Link(label, destination: url).font(font)
            } else {
                Text(label).font(font)
            }
        }
    }

    static func date(_ value: String) -> String {
        let iso = DateFormatter()
        iso.locale = Locale(identifier: "en_US_POSIX")
        iso.dateFormat = "yyyy-MM-dd"
        guard let d = iso.date(from: value) else { return value }
        return d.formatted(date: .abbreviated, time: .omitted)
    }
}

/// A value's editor, by type. Text is applied when you press Return or
/// leave the field, so one value is one undoable change.
struct FieldEditor: View {
    let field: Field
    let value: String
    let zoom: Double
    let commit: (String) -> Void

    @State private var draft = ""
    @FocusState private var focused: Bool

    var body: some View {
        Group {
            switch field.type {
            case "boolean":
                Toggle("", isOn: Binding(get: { value == "true" }, set: { commit($0 ? "true" : "false") }))
                    .labelsHidden()
                    .toggleStyle(.checkbox)
            case "choice":
                Picker("", selection: Binding(get: { value }, set: { commit($0) })) {
                    Text("—").tag("")
                    ForEach(field.options, id: \.self) { Text($0).tag($0) }
                    if !value.isEmpty && !field.options.contains(value) {
                        Text(value).tag(value)
                    }
                }
                .labelsHidden()
                .fixedSize()
            case "longtext":
                TextField("", text: $draft, axis: .vertical)
                    .lineLimit(3...12)
                    .textFieldStyle(.roundedBorder)
                    .focused($focused)
            default:
                TextField(placeholder, text: $draft)
                    .textFieldStyle(.roundedBorder)
                    .focused($focused)
                    .onSubmit { apply() }
            }
        }
        .font(.system(size: 14 * zoom))
        .frame(maxWidth: 420, alignment: .leading)
        .onAppear { draft = value }
        .onChange(of: value) { _, new in if !focused { draft = new } }
        .onChange(of: focused) { _, now in if !now { apply() } }
        .onDisappear { apply() }
    }

    private var placeholder: String {
        switch field.type {
        case "date": return "YYYY-MM-DD"
        case "time": return "HH:MM"
        case "number", "currency": return "0.00"
        case "email": return "name@example.org"
        case "url": return "https://"
        case "image": return "image:…"
        default: return ""
        }
    }

    private func apply() {
        guard field.type != "boolean" && field.type != "choice", draft != value else { return }
        commit(draft)
    }
}

/// The table underneath: every field as a column. Click a column title to
/// sort by it (on this Mac only, D30); double-click a row to open it.
struct RecordTable: View {
    let session: DocSession
    let ff: Flipfile

    var body: some View {
        let groups = RecordGroups(ff: ff, search: session.search, sortColumn: session.tableSort,
                                  ascending: session.tableAscending)
        let widths = ff.fields.indices.map { c -> CGFloat in
            let longest = ([ff.fields[c].name] + ff.records.prefix(200).map { $0.value(c) }).map { $0.count }.max() ?? 8
            return CGFloat(Swift.min(Swift.max(longest * 8 + 24, 80), 280))
        }
        VStack(spacing: 0) {
            HStack {
                Image(systemName: "magnifyingglass").foregroundStyle(.secondary)
                TextField("Search \(ff.records.count) records", text: Binding(get: { session.search },
                                                                               set: { session.search = $0 }))
                    .textFieldStyle(.plain)
            }
            .padding(8)
            Divider()
            ScrollView([.horizontal, .vertical]) {
                LazyVStack(alignment: .leading, spacing: 0, pinnedViews: [.sectionHeaders]) {
                    Section {
                        ForEach(Array(groups.flat.enumerated()), id: \.element) { n, i in
                            let key = DocSession.recordKey(ff, i)
                            HStack(spacing: 0) {
                                ForEach(ff.fields.indices, id: \.self) { c in
                                    Text(ff.records[i].value(c).replacingOccurrences(of: "\n", with: " "))
                                        .lineLimit(1)
                                        .frame(width: widths[c], alignment: ff.fields[c].type == "number" || ff.fields[c].type == "currency" ? .trailing : .leading)
                                        .padding(.horizontal, 8)
                                }
                            }
                            .padding(.vertical, 5)
                            .background(session.selectedRecord == key ? Color.accentColor.opacity(0.18)
                                        : (n % 2 == 1 ? Color(nsColor: NSColor.alternatingContentBackgroundColors[1]) : Color.clear))
                            .contentShape(Rectangle())
                            .onTapGesture(count: 2) {
                                session.selectedRecord = key
                                session.recordMode = .cards
                            }
                            .onTapGesture { session.selectedRecord = key }
                        }
                    } header: {
                        HStack(spacing: 0) {
                            ForEach(ff.fields.indices, id: \.self) { c in
                                Button {
                                    if session.tableSort == c { session.tableAscending.toggle() } else {
                                        session.tableSort = c
                                        session.tableAscending = true
                                    }
                                } label: {
                                    HStack(spacing: 4) {
                                        Text(ff.fields[c].name).fontWeight(.semibold).lineLimit(1)
                                        if session.tableSort == c {
                                            Image(systemName: session.tableAscending ? "chevron.up" : "chevron.down")
                                                .font(.caption2)
                                        }
                                    }
                                    .frame(width: widths[c], alignment: .leading)
                                    .padding(.horizontal, 8)
                                    .contentShape(Rectangle())
                                }
                                .buttonStyle(.plain)
                            }
                        }
                        .padding(.vertical, 6)
                        .background(.bar)
                        .overlay(alignment: .bottom) { Divider() }
                    }
                }
            }
        }
        .background(Color(nsColor: .textBackgroundColor))
    }
}
