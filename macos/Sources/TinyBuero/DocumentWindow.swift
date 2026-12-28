import AppKit
import SwiftUI
import TinyBueroCore

/// A document's window: the viewer for its type, the toolbar with Edit and
/// Done, the inspector, and the banners that say when it is being edited or
/// can't be. The app "morphs" into Longpages, Glidedecks or Flipfiles
/// depending on the document (D31).
struct DocumentWindow: View {
    @Binding var text: String
    let kind: DocKind
    let fileURL: URL?
    let isEditable: Bool

    @State private var session: DocSession
    @Environment(\.undoManager) private var undoManager
    @Environment(\.openWindow) private var openWindow
    @Environment(\.colorScheme) private var scheme

    init(text: Binding<String>, kind: DocKind, fileURL: URL?, isEditable: Bool) {
        _text = text
        self.kind = kind
        self.fileURL = fileURL
        self.isEditable = isEditable
        _session = State(initialValue: DocSession(kind: kind))
    }

    var body: some View {
        let _ = session.attach(text: $text, undoManager: undoManager)
        let doc = session.parsed(text)
        content(doc)
            .frame(minWidth: 680, minHeight: 440)
            .safeAreaInset(edge: .top, spacing: 0) {
                Banners(session: session)
            }
            .toolbar {
                DocumentToolbar(session: session, doc: doc, dark: scheme == .dark)
            }
            .inspector(isPresented: $session.showInspector) {
                InspectorView(session: session, doc: doc)
                    .inspectorColumnWidth(min: 250, ideal: 290, max: 400)
            }
            .navigationSubtitle(subtitle)
            .focusedSceneValue(\.docSession, session)
            .onAppear {
                session.configure(kind: kind, fileURL: fileURL, isEditable: isEditable)
                session.startEditingIfNew()
                NotificationCenter.default.post(name: .tinyDocumentOpened, object: nil)
                let open = openWindow
                AppDelegate.shared?.showWelcome = { open(id: WelcomeView.id) }
            }
            .onChange(of: fileURL) { _, new in
                session.configure(kind: kind, fileURL: new, isEditable: isEditable)
            }
            .onChange(of: isEditable) { _, new in
                session.configure(kind: kind, fileURL: fileURL, isEditable: new)
            }
    }

    @ViewBuilder
    private func content(_ doc: ParsedDoc) -> some View {
        if session.showSource {
            SourceView(session: session, text: text)
        } else {
            switch kind.shownAs {
            case .glidedeck:
                GlidedeckView(session: session, doc: doc)
            case .flipfile:
                FlipfileView(session: session, doc: doc, ff: session.flipfile(doc))
            default:
                LongpageView(session: session, doc: doc)
            }
        }
    }

    private var subtitle: String {
        if session.editing { return "Editing" }
        if !session.canWrite { return "Read-Only" }
        return kind.displayName
    }
}

/// Edit mode is visibly different (CONCEPT §3.3): a bar in the type's colour
/// says so, with Discard Changes and Done. Read-only documents say why.
struct Banners: View {
    let session: DocSession
    @Environment(\.colorScheme) private var scheme

    var body: some View {
        VStack(spacing: 0) {
            if session.editing {
                let colour = session.kind.colour(dark: scheme == .dark)
                HStack(spacing: 10) {
                    Image(systemName: "pencil")
                        .foregroundStyle(colour)
                    Text("Editing")
                        .fontWeight(.semibold)
                    Text("Changes are saved as you go. Choose Done when you’ve finished.")
                        .foregroundStyle(.secondary)
                        .lineLimit(1)
                    Spacer()
                    Button("Discard Changes…") { session.discardChanges() }
                        .buttonStyle(.borderless)
                    Button("Done") { session.finishEditing() }
                        .buttonStyle(.borderedProminent)
                        .tint(colour)
                        .controlSize(.small)
                }
                .font(.callout)
                .padding(.horizontal, 14)
                .padding(.vertical, 6)
                .background(colour.opacity(0.10))
                .overlay(alignment: .bottom) { colour.frame(height: 2) }
            } else if let reason = session.readOnlyReason {
                HStack(spacing: 8) {
                    Image(systemName: "lock")
                    Text(reason).lineLimit(2)
                    Spacer()
                }
                .font(.callout)
                .foregroundStyle(.secondary)
                .padding(.horizontal, 14)
                .padding(.vertical, 6)
                .background(.bar)
                .overlay(alignment: .bottom) { Divider() }
            }
            if session.images.state == .unreadable {
                HStack(spacing: 8) {
                    Image(systemName: "photo.badge.exclamationmark")
                    Text("This document’s images file couldn’t be read, so its images show as placeholders.")
                    Spacer()
                }
                .font(.callout)
                .foregroundStyle(.secondary)
                .padding(.horizontal, 14)
                .padding(.vertical, 6)
                .background(.bar)
            }
        }
    }
}

struct DocumentToolbar: ToolbarContent {
    let session: DocSession
    let doc: ParsedDoc
    let dark: Bool

    var body: some ToolbarContent {
        ToolbarItemGroup(placement: .primaryAction) {
            switch session.kind.shownAs {
            case .glidedeck:
                Button {
                    Presenter.shared.start(session: session, doc: doc, from: session.selectedCard ?? 0)
                } label: {
                    Label("Play", systemImage: "play.fill")
                }
                .help("Present this deck from the current card (⌥⌘P)")
                .disabled(Glidedeck.cards(doc).isEmpty)
            case .flipfile:
                Picker("View", selection: Binding(get: { session.recordMode }, set: { session.recordMode = $0 })) {
                    Label("Cards", systemImage: "person.text.rectangle").tag(RecordMode.cards)
                    Label("Table", systemImage: "tablecells").tag(RecordMode.table)
                }
                .pickerStyle(.segmented)
                .help("Show one record at a time, or the table underneath")
            default:
                EmptyView()
            }

            if session.editing {
                Menu {
                    InsertItems(session: session)
                } label: {
                    Label("Insert", systemImage: "plus")
                }
                .help("Insert")
            }

            if session.editing {
                Button {
                    session.finishEditing()
                } label: {
                    Label("Done", systemImage: "checkmark")
                        .labelStyle(.titleAndIcon)
                }
                .buttonStyle(.borderedProminent)
                .tint(session.kind.colour(dark: dark))
                .help("Save and stop editing (⇧⌘E)")
            } else {
                Button {
                    session.startEditing()
                } label: {
                    Label("Edit", systemImage: "pencil")
                        .labelStyle(.titleAndIcon)
                }
                .disabled(!session.canEdit)
                .help(session.canEdit ? "Edit this document (⇧⌘E)" : (session.readOnlyReason ?? "This document is read-only"))
            }

            Button {
                session.showInspector.toggle()
            } label: {
                Label("Inspector", systemImage: "sidebar.right")
            }
            .help("Show or hide the inspector (⌥⌘I)")
        }
    }
}

/// A draft being typed, applied to the document after a pause in typing (so
/// one burst of typing is one undoable change) or when the editor closes.
/// A class, so closures that outlive a view body see the latest text.
@MainActor
final class DraftBuffer {
    var text = ""
    private var pending: Task<Void, Never>?
    private let apply: (String) -> Void

    init(apply: @escaping (String) -> Void) { self.apply = apply }

    var hasPending: Bool { pending != nil }

    func update(_ new: String, delay: UInt64 = 450_000_000) {
        text = new
        pending?.cancel()
        pending = Task { @MainActor [weak self] in
            try? await Task.sleep(nanoseconds: delay)
            if Task.isCancelled { return }
            self?.flush()
        }
    }

    func flush() {
        pending?.cancel()
        pending = nil
        apply(text)
    }
}

/// The whole document as Markdown (View › Show Source): read-only when
/// viewing, editable while editing, for anything the visual editors don't cover.
struct SourceView: View {
    let session: DocSession
    let text: String
    @State private var buffer: DraftBuffer?

    var body: some View {
        ScrollView {
            MarkdownEditor(text: session.editing ? (buffer?.text ?? text) : text,
                           font: NSFont.monospacedSystemFont(ofSize: 13 * session.zoom, weight: .regular),
                           editable: session.editing,
                           minHeight: 400,
                           onChange: { new in buffer?.update(new) })
                .padding(.horizontal, 24)
                .padding(.vertical, 16)
        }
        .background(Color(nsColor: .textBackgroundColor))
        .onAppear {
            let s = session
            let b = DraftBuffer { new in s.setText(new, action: "Edit Source") }
            b.text = text
            buffer = b
            session.pendingCommit = { b.flush() }
        }
        .onChange(of: text) { _, new in
            if let b = buffer, !b.hasPending { b.text = new }
        }
        .onDisappear { buffer?.flush() }
    }
}
