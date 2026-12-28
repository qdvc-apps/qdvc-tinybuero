import AppKit
import SwiftUI
import TinyBueroCore

/// The inspector (⌥⌘I): the document's settings, which live in its front
/// matter and change only while editing, and facts about the file.
struct InspectorView: View {
    let session: DocSession
    let doc: ParsedDoc

    var body: some View {
        Form {
            DocumentSection(session: session, doc: doc)
            switch session.kind.shownAs {
            case .glidedeck:
                DeckSection(session: session, doc: doc)
                CardSection(session: session, doc: doc)
            case .flipfile:
                if session.kind == .flipfile {
                    ListSection(session: session, ff: session.flipfile(doc))
                    FieldsSection(session: session, ff: session.flipfile(doc))
                }
            default:
                EmptyView()
            }
            InfoSection(session: session, doc: doc)
        }
        .formStyle(.grouped)
    }
}

/// A text field that applies its value on Return or when it loses focus.
struct CommitField: View {
    let label: String
    let value: String
    var prompt: String = ""
    let commit: (String) -> Void

    @State private var draft = ""
    @FocusState private var focused: Bool

    var body: some View {
        TextField(label, text: $draft, prompt: Text(prompt))
            .focused($focused)
            .onSubmit { if draft != value { commit(draft) } }
            .onAppear { draft = value }
            .onChange(of: value) { _, new in if !focused { draft = new } }
            .onChange(of: focused) { _, now in if !now && draft != value { commit(draft) } }
    }
}

struct DocumentSection: View {
    let session: DocSession
    let doc: ParsedDoc

    var body: some View {
        Section("Document") {
            if session.hasSettings {
                if session.editing {
                    CommitField(label: "Title", value: doc.frontMatter.string("title") ?? "",
                                prompt: doc.title() ?? "Untitled") { new in
                        session.setFrontMatter("title", new.isEmpty ? nil : new, action: "Change Title")
                    }
                } else {
                    LabeledContent("Title", value: doc.title() ?? "—")
                }
                Picker("Font", selection: Binding(get: { doc.font() }, set: { new in
                    session.setFrontMatter("font", new == "sans" ? nil : new, action: "Change Font")
                })) {
                    Text("Sans Serif").tag("sans")
                    Text("Serif").tag("serif")
                    Text("Monospace").tag("mono")
                }
                .disabled(!session.editing)
            } else {
                Text(session.kind == .csv
                     ? "CSV files have no document settings."
                     : "Plain Markdown files have no document settings. They are shown in the system font.")
                    .foregroundStyle(.secondary)
            }
        }
    }
}

struct DeckSection: View {
    let session: DocSession
    let doc: ParsedDoc

    var body: some View {
        Section("Deck") {
            Picker("Glide", selection: Binding(get: { Glidedeck.glideVertical(doc) ? "vertical" : "horizontal" },
                                               set: { session.setFrontMatter("glide", $0 == "horizontal" ? nil : $0,
                                                                             action: "Change Glide") })) {
                Text("Sideways").tag("horizontal")
                Text("Up and Down").tag("vertical")
            }
            Picker("Transition", selection: Binding(get: { Glidedeck.transition(doc) },
                                                    set: { session.setFrontMatter("transition", $0 == "glide" ? nil : $0,
                                                                                  action: "Change Transition") })) {
                Text("Glide").tag("glide")
                Text("Fade").tag("fade")
                Text("None").tag("none")
            }
            Picker("Card Numbers", selection: Binding(get: { Glidedeck.cardNumbers(doc) },
                                                      set: { session.setFrontMatter("card-numbers", $0 == "none" ? nil : $0,
                                                                                    action: "Change Card Numbers") })) {
                Text("None").tag("none")
                Text("3").tag("number")
                Text("3 / 12").tag("number-of-total")
            }
        }
        .disabled(!session.editing || !session.hasSettings)
    }
}

struct CardSection: View {
    let session: DocSession
    let doc: ParsedDoc

    var body: some View {
        let cards = Glidedeck.cards(doc)
        let i = Swift.min(Swift.max(session.selectedCard ?? 0, 0), Swift.max(cards.count - 1, 0))
        if cards.indices.contains(i) {
            let card = cards[i]
            Section("Card \(i + 1)") {
                Picker("Layout", selection: Binding(get: { card.layout }, set: { session.setCardAttribute("layout", $0) })) {
                    ForEach(Glidedeck.layouts, id: \.self) { Text(layoutName($0)).tag($0) }
                }
                LabeledContent("Background") {
                    BackgroundMenu(session: session, card: card)
                }
                Picker("Number", selection: Binding(get: { card.directive?.attr("number") ?? "auto" },
                                                    set: { session.setCardAttribute("number", $0 == "auto" ? nil : $0) })) {
                    Text("Automatic").tag("auto")
                    Text("Show").tag("true")
                    Text("Hide").tag("false")
                }
                if session.editing {
                    CommitField(label: "Link Name", value: card.id ?? "", prompt: "for #links") { new in
                        let clean = new.trimmingCharacters(in: .whitespaces)
                        session.setCardAttribute("id", clean.isEmpty ? nil : clean)
                    }
                } else if let id = card.id {
                    LabeledContent("Link Name", value: "#" + id)
                }
            }
            .disabled(!session.editing)
        }
    }
}

struct ListSection: View {
    let session: DocSession
    let ff: Flipfile

    var body: some View {
        Section("List") {
            Picker("Sort By", selection: Binding(get: { ff.doc?.frontMatter.string("sort") ?? "" },
                                                 set: { session.setFrontMatter("sort", $0.isEmpty ? nil : $0, action: "Change Sort") })) {
                Text("Title Field").tag("")
                ForEach(ff.fields, id: \.name) { Text($0.name).tag($0.name) }
            }
            Picker("Group By", selection: Binding(get: { ff.doc?.frontMatter.string("group") ?? "" },
                                                  set: { session.setFrontMatter("group", $0.isEmpty ? nil : $0, action: "Change Grouping") })) {
                Text("First Letter").tag("")
                ForEach(ff.fields, id: \.name) { Text($0.name).tag($0.name) }
            }
            Text("The file’s defaults. Sorting the table by a column only changes it on this Mac.")
                .font(.caption)
                .foregroundStyle(.secondary)
        }
        .disabled(!session.editing)
    }
}

/// The fields (columns) of a flipfile: rename, retype, reorder, add, remove.
struct FieldsSection: View {
    let session: DocSession
    let ff: Flipfile

    private var plan: [ColumnPlan] { ff.fields.enumerated().map { ColumnPlan(field: $0.element, source: $0.offset) } }

    var body: some View {
        Section("Fields") {
            ForEach(Array(ff.fields.enumerated()), id: \.offset) { c, field in
                if session.editing {
                    FieldRow(field: field, isFirst: c == 0, isLast: c == ff.fields.count - 1,
                             names: Set(ff.fields.map { $0.name }),
                             change: { new in
                                 var p = plan
                                 p[c].field = new
                                 session.setSchema(p, action: "Change Field")
                             },
                             move: { delta in
                                 var p = plan
                                 p.swapAt(c, c + delta)
                                 session.setSchema(p, action: "Move Field")
                             },
                             remove: {
                                 var p = plan
                                 p.remove(at: c)
                                 session.setSchema(p, action: "Remove Field")
                             })
                } else {
                    LabeledContent(field.name, value: typeName(field.type) + (field.role.map { " · \($0)" } ?? ""))
                }
            }
            if session.editing {
                Button {
                    var p = plan
                    var name = "Field"
                    var n = 2
                    while ff.fields.contains(where: { $0.name == name }) { name = "Field \(n)"; n += 1 }
                    p.append(ColumnPlan(field: Field(name: name), source: nil))
                    session.setSchema(p, action: "Add Field")
                } label: {
                    Label("Add Field", systemImage: "plus")
                }
            }
        }
    }
}

func typeName(_ type: String) -> String {
    switch type {
    case "longtext": return "Long Text"
    case "boolean": return "Yes/No"
    case "url": return "Link"
    default: return type.prefix(1).uppercased() + type.dropFirst()
    }
}

struct FieldRow: View {
    let field: Field
    let isFirst: Bool
    let isLast: Bool
    let names: Set<String>
    let change: (Field) -> Void
    let move: (Int) -> Void
    let remove: () -> Void

    @State private var confirmRemove = false

    var body: some View {
        VStack(alignment: .leading, spacing: 6) {
            HStack {
                CommitField(label: "Name", value: field.name) { new in
                    let clean = new.trimmingCharacters(in: .whitespaces)
                    guard !clean.isEmpty, !clean.hasPrefix("_"), clean == field.name || !names.contains(clean) else {
                        NSSound.beep()
                        return
                    }
                    var f = field
                    f.name = clean
                    change(f)
                }
                .labelsHidden()
                Menu {
                    Button("Move Up") { move(-1) }.disabled(isFirst)
                    Button("Move Down") { move(1) }.disabled(isLast)
                    Divider()
                    Button("Remove Field…", role: .destructive) { confirmRemove = true }
                } label: {
                    Image(systemName: "ellipsis.circle")
                }
                .menuStyle(.borderlessButton)
                .fixedSize()
            }
            HStack {
                Picker("Type", selection: Binding(get: { field.type }, set: { var f = field; f.type = $0; change(f) })) {
                    ForEach(Field.types, id: \.self) { Text(typeName($0)).tag($0) }
                }
                .labelsHidden()
                Picker("Role", selection: Binding(get: { field.role ?? "" }, set: { var f = field; f.role = $0.isEmpty ? nil : $0; change(f) })) {
                    Text("Plain").tag("")
                    Text("Title").tag("title")
                    Text("Subtitle").tag("subtitle")
                }
                .labelsHidden()
            }
            if field.type == "choice" {
                CommitField(label: "Choices", value: field.options.joined(separator: ", "), prompt: "One, Two, Three") { new in
                    var f = field
                    f.options = new.split(separator: ",").map { $0.trimmingCharacters(in: .whitespaces) }.filter { !$0.isEmpty }
                    change(f)
                }
            }
            if field.type == "currency" {
                CommitField(label: "Currency", value: field.currency ?? "", prompt: "AUD") { new in
                    var f = field
                    f.currency = new.isEmpty ? nil : new.uppercased()
                    change(f)
                }
            }
        }
        .padding(.vertical, 2)
        .confirmationDialog("Remove the field “\(field.name)” and its values from every record?",
                            isPresented: $confirmRemove) {
            Button("Remove Field", role: .destructive) { remove() }
        } message: {
            Text("This can be undone with Edit › Undo.")
        }
    }
}

struct InfoSection: View {
    let session: DocSession
    let doc: ParsedDoc

    var body: some View {
        Section("Info") {
            LabeledContent("Kind", value: session.kind.displayName)
            if let url = session.fileURL {
                LabeledContent("File", value: url.lastPathComponent)
            }
            switch session.kind.shownAs {
            case .glidedeck:
                LabeledContent("Cards", value: "\(Glidedeck.cards(doc).count)")
            case .flipfile:
                let ff = session.flipfile(doc)
                LabeledContent("Records", value: "\(ff.records.count)")
                LabeledContent("Fields", value: "\(ff.fields.count)")
            default:
                LabeledContent("Words", value: Outline.wordCount(doc).formatted())
            }
            LabeledContent("Images", value: imagesText)
            if let v = doc.frontMatter.typeAndVersion() {
                LabeledContent("Format", value: "\(v.type)/\(v.major)")
            }
            if session.editing && session.fileURL != nil {
                Button("Clean Up Images…") { session.cleanUpAllImages() }
            }
        }
    }

    private var imagesText: String {
        let _ = session.images.revision
        let used = Sidecar.references(in: doc.text).count
        let stored = session.images.entries.count
        if stored == 0 && used == 0 { return "None" }
        return "\(used) used, \(stored) stored"
    }
}
