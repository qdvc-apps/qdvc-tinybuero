import AppKit
import SwiftUI
import TinyBueroCore

/// The menu bar. Commands that act on a document go to the focused window's
/// session; formatting goes to the focused text editor through the
/// responder chain.
struct TinyCommands: Commands {
    @FocusedValue(\.docSession) private var session: DocSession?

    private var editing: Bool { session?.editing ?? false }
    private var kind: DocKind? { session?.kind.shownAs }

    var body: some Commands {
        CommandGroup(replacing: .newItem) {
            NewDocumentItems()
            Divider()
            Button("Open…") { NSDocumentController.shared.openDocument(nil) }
                .keyboardShortcut("o")
            RecentDocumentsMenu()
        }

        CommandGroup(after: .saveItem) {
            Button("Clean Up Images…") { session?.cleanUpAllImages() }
                .disabled(!editing || session?.fileURL == nil)
        }

        CommandGroup(after: .toolbar) {
            Button(editing ? "Done Editing" : "Edit Document") { session?.toggleEditing() }
                .keyboardShortcut("e", modifiers: [.command, .shift])
                .disabled(session == nil || !(session?.canEdit ?? false))
            Divider()
            Button(session?.showInspector == true ? "Hide Inspector" : "Show Inspector") {
                session?.showInspector.toggle()
            }
            .keyboardShortcut("i", modifiers: [.command, .option])
            .disabled(session == nil)
            Button(session?.showSource == true ? "Hide Markdown Source" : "Show Markdown Source") {
                session?.commitOpenEditor()
                session?.activeBlock = nil
                session?.showSource.toggle()
            }
            .keyboardShortcut("u", modifiers: [.command, .option])
            .disabled(session == nil)
            if kind == .glidedeck {
                Button(session?.showNotes == true ? "Hide Presenter Notes" : "Show Presenter Notes") {
                    session?.showNotes.toggle()
                }
                .keyboardShortcut("n", modifiers: [.command, .option, .control])
            }
            if kind == .flipfile {
                Button("as Cards") { session?.recordMode = .cards }
                    .keyboardShortcut("1", modifiers: [.command, .option])
                Button("as Table") { session?.recordMode = .table }
                    .keyboardShortcut("2", modifiers: [.command, .option])
            }
            Divider()
            Button("Zoom In") { session?.zoomIn() }
                .keyboardShortcut("+")
                .disabled(session == nil)
            Button("Zoom Out") { session?.zoomOut() }
                .keyboardShortcut("-")
                .disabled(session == nil)
            Button("Actual Size") { session?.actualSize() }
                .keyboardShortcut("0")
                .disabled(session == nil)
            Divider()
        }

        CommandMenu("Insert") {
            if let session, editing {
                Button(newItemTitle) {
                    switch kind {
                    case .glidedeck: session.addCard()
                    case .flipfile: session.addRecord()
                    default: session.insertBlock(BlockTemplate.paragraph.markdown)
                    }
                }
                .keyboardShortcut("n", modifiers: [.command, .shift])
                .disabled(session.kind == .csv)
                Divider()
                InsertItems(session: session)
            } else {
                Button("Choose Edit to insert") {}
                    .disabled(true)
            }
        }

        CommandMenu("Format") {
            Button("Bold") { Platform.send(#selector(MarkdownTextView.tbBold(_:))) }
                .keyboardShortcut("b")
            Button("Italic") { Platform.send(#selector(MarkdownTextView.tbItalic(_:))) }
                .keyboardShortcut("i")
            Button("Strikethrough") { Platform.send(#selector(MarkdownTextView.tbStrikethrough(_:))) }
                .keyboardShortcut("x", modifiers: [.command, .shift])
            Button("Code") { Platform.send(#selector(MarkdownTextView.tbCode(_:))) }
                .keyboardShortcut("c", modifiers: [.command, .option])
            Button("Link…") { Platform.send(#selector(MarkdownTextView.tbLink(_:))) }
                .keyboardShortcut("k")
            Divider()
            Button("Heading 1") { Platform.send(#selector(MarkdownTextView.tbHeading1(_:))) }
                .keyboardShortcut("1", modifiers: [.command, .control])
            Button("Heading 2") { Platform.send(#selector(MarkdownTextView.tbHeading2(_:))) }
                .keyboardShortcut("2", modifiers: [.command, .control])
            Button("Heading 3") { Platform.send(#selector(MarkdownTextView.tbHeading3(_:))) }
                .keyboardShortcut("3", modifiers: [.command, .control])
            Button("Body Text") { Platform.send(#selector(MarkdownTextView.tbBody(_:))) }
                .keyboardShortcut("0", modifiers: [.command, .control])
            Divider()
            Button("Bulleted List") { Platform.send(#selector(MarkdownTextView.tbBullets(_:))) }
                .keyboardShortcut("7", modifiers: [.command, .shift])
            Button("Numbered List") { Platform.send(#selector(MarkdownTextView.tbNumbers(_:))) }
                .keyboardShortcut("8", modifiers: [.command, .shift])
            Button("Checklist") { Platform.send(#selector(MarkdownTextView.tbChecklist(_:))) }
                .keyboardShortcut("9", modifiers: [.command, .shift])
            Button("Quote") { Platform.send(#selector(MarkdownTextView.tbQuote(_:))) }
                .keyboardShortcut("'")
        }

        CommandMenu("Arrange") {
            switch kind {
            case .glidedeck:
                Button("Play") {
                    if let session { Presenter.shared.start(session: session, doc: session.currentDoc, from: session.currentCardIndex) }
                }
                .keyboardShortcut("p", modifiers: [.command, .option])
                Divider()
                Button("Previous Card") { session?.showCard(-1) }
                    .keyboardShortcut(.upArrow, modifiers: [.command, .option])
                Button("Next Card") { session?.showCard(1) }
                    .keyboardShortcut(.downArrow, modifiers: [.command, .option])
                Divider()
                Button("Move Card Up") { session?.moveCard(-1) }
                    .keyboardShortcut(.upArrow, modifiers: [.command, .option, .shift])
                    .disabled(!editing)
                Button("Move Card Down") { session?.moveCard(1) }
                    .keyboardShortcut(.downArrow, modifiers: [.command, .option, .shift])
                    .disabled(!editing)
                Button("Delete Card") { session?.deleteCard() }
                    .keyboardShortcut(.delete, modifiers: [.command, .option])
                    .disabled(!editing)
            case .flipfile:
                Button("Delete Record") { session?.deleteRecord() }
                    .keyboardShortcut(.delete, modifiers: [.command, .option])
                    .disabled(!editing || session?.selectedRecord == nil)
            default:
                Button("Move Block Up") { session?.moveBlock(-1) }
                    .keyboardShortcut(.upArrow, modifiers: [.command, .option])
                    .disabled(!editing)
                Button("Move Block Down") { session?.moveBlock(1) }
                    .keyboardShortcut(.downArrow, modifiers: [.command, .option])
                    .disabled(!editing)
                Button("Delete Block") { session?.deleteBlock() }
                    .keyboardShortcut(.delete, modifiers: [.command, .option])
                    .disabled(!editing)
            }
        }

        CommandGroup(before: .windowList) {
            WelcomeMenuItem()
            Divider()
        }
    }

    private var newItemTitle: String {
        switch kind {
        case .glidedeck: return "New Card"
        case .flipfile: return "New Record"
        default: return "New Paragraph"
        }
    }
}

/// File › New…: the three document types. Views, so they can use the
/// `newDocument` action, which creates a document of the given type.
struct NewDocumentItems: View {
    @Environment(\.newDocument) private var newDocument
    @Environment(\.openWindow) private var openWindow

    var body: some View {
        Button("New…") {
            WelcomeView.requested = true
            openWindow(id: WelcomeView.id)
        }
        .keyboardShortcut("n")
        Button("New Longpage") { newDocument(LongpageFile()) }
        Button("New Glidedeck") { newDocument(GlidedeckFile()) }
        Button("New Flipfile") { newDocument(FlipfileFile()) }
    }
}

/// File › Open Recent, from the system's list of recent documents.
struct RecentDocumentsMenu: View {
    var body: some View {
        Menu("Open Recent") {
            let urls = NSDocumentController.shared.recentDocumentURLs
            ForEach(urls, id: \.self) { url in
                Button(url.lastPathComponent) {
                    NSDocumentController.shared.openDocument(withContentsOf: url, display: true) { _, _, _ in }
                }
            }
            if !urls.isEmpty { Divider() }
            Button("Clear Menu") { NSDocumentController.shared.clearRecentDocuments(nil) }
                .disabled(urls.isEmpty)
        }
    }
}

struct WelcomeMenuItem: View {
    @Environment(\.openWindow) private var openWindow

    var body: some View {
        Button("Welcome to TinyBüro") {
            WelcomeView.requested = true
            openWindow(id: WelcomeView.id)
        }
        .keyboardShortcut("1", modifiers: [.command, .shift])
    }
}
