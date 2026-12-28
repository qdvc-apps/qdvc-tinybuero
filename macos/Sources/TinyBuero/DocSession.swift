import AppKit
import SwiftUI
import TinyBueroCore
import UniformTypeIdentifiers

/// How a flipfile is shown.
enum RecordMode: String {
    case cards, table
}

/// Everything a document window knows besides the document itself: whether
/// it is being edited, what is selected, and the view settings. View state
/// stays on this Mac and is never written into the file (D30).
@Observable
@MainActor
final class DocSession {
    // MARK: The document

    @ObservationIgnored private var textBinding: Binding<String>?
    @ObservationIgnored private(set) weak var undoManager: UndoManager?
    @ObservationIgnored private var cachedText: String?
    @ObservationIgnored private var cachedDoc: ParsedDoc?

    private(set) var kind: DocKind = .longpage
    private(set) var fileURL: URL?
    /// Whether the file itself can be written (not opened read-only, not a CSV,
    /// not from a newer format version).
    private(set) var canWrite = true
    /// Why the document is read-only, if it is.
    private(set) var readOnlyReason: String?

    // MARK: Editing

    private(set) var editing = false
    @ObservationIgnored private var textAtEditStart = ""
    @ObservationIgnored private var refsAtEditStart: Set<String> = []
    @ObservationIgnored private(set) var insertedImages: Set<String> = []
    /// Commits the block or card editor that is open, if any (set by that editor).
    @ObservationIgnored var pendingCommit: (() -> Void)?

    // MARK: View state

    var showInspector = false
    var showSource = false
    var showNotes = false
    var zoom: Double = UserDefaults.standard.double(forKey: Prefs.defaultZoom).clamped(0.5, 3)
    var sidebar: NavigationSplitViewVisibility = .automatic

    /// Longpage: the selected block, the block open in the inline editor, and a block to scroll to.
    var selectedBlock: Int?
    var activeBlock: Int?
    var scrollTarget: Int?

    /// Glidedeck: the card shown.
    var selectedCard: Int? = 0

    /// Flipfile: the record shown (its key), the view, search and the table's sort.
    var selectedRecord: String?
    var recordMode: RecordMode = .cards
    var search = ""
    var tableSort: Int?
    var tableAscending = true

    let images = ImageStore()

    init(kind: DocKind) {
        self.kind = kind
    }

    // MARK: Wiring

    /// Called from the window's body: the document's text and undo manager.
    func attach(text: Binding<String>, undoManager: UndoManager?) {
        textBinding = text
        self.undoManager = undoManager
    }

    /// Called when the window appears and when the file moves.
    func configure(kind: DocKind, fileURL: URL?, isEditable: Bool) {
        let previous = self.fileURL
        self.kind = kind
        self.fileURL = fileURL
        let doc = currentDoc
        if !isEditable || !kind.editable {
            canWrite = false
            readOnlyReason = kind == .csv
                ? "CSV files open read-only. Use File › Duplicate and save the copy as a flipfile to edit it."
                : "This file can't be changed here. Use File › Duplicate to make a copy you can edit."
        } else if let version = doc.frontMatter.typeAndVersion(), version.major > 1 {
            canWrite = false
            readOnlyReason = "This document uses a newer format (\(version.type)/\(version.major)) than this version "
                + "of TinyBüro understands, so it opens read-only."
        } else if let url = fileURL, !FileManager.default.isWritableFile(atPath: url.path) {
            canWrite = false
            readOnlyReason = "You don't have permission to change this file. Use File › Duplicate to make a copy you can edit."
        } else {
            canWrite = true
            readOnlyReason = nil
        }
        if let old = previous, let new = fileURL, old != new {
            Self.moveSidecar(from: old, to: new)
        }
        images.load(for: fileURL)
    }

    /// The document and its image sidecar are one document (COMMON §9.5):
    /// when the document is renamed or moved, its sidecar goes with it.
    private static func moveSidecar(from old: URL, to new: URL) {
        let fm = FileManager.default
        let src = Sidecar.url(for: old)
        let dst = Sidecar.url(for: new)
        guard fm.fileExists(atPath: src.path), !fm.fileExists(atPath: dst.path) else { return }
        try? fm.moveItem(at: src, to: dst)
    }

    var text: String { textBinding?.wrappedValue ?? "" }

    /// The parsed document for `text`, cached until the text changes (the
    /// same object comes back for the same text, so views that get it as a
    /// parameter only redraw when the document really changed).
    func parsed(_ t: String) -> ParsedDoc {
        if let doc = cachedDoc, cachedText == t { return doc }
        let doc = ParsedDoc.parse(t)
        cachedText = t
        cachedDoc = doc
        return doc
    }

    /// The parsed document as it is now (for actions, not for drawing).
    var currentDoc: ParsedDoc { parsed(text) }

    @ObservationIgnored private var cachedFlipfile: Flipfile?
    @ObservationIgnored private var cachedFlipfileSource: ParsedDoc?

    /// The document as records (a flipfile, or a CSV file), cached like `parsed`.
    func flipfile(_ doc: ParsedDoc) -> Flipfile {
        if let ff = cachedFlipfile, cachedFlipfileSource === doc { return ff }
        let ff = kind == .csv ? Flipfile.parseCsv(doc.text) : Flipfile.parse(doc)
        cachedFlipfile = ff
        cachedFlipfileSource = doc
        return ff
    }

    /// The records as they are now (for actions).
    var currentFlipfile: Flipfile { flipfile(currentDoc) }

    var canEdit: Bool { canWrite && kind.editable }

    /// Replaces the document's text (an undoable change). Only while editing.
    func setText(_ new: String?, action: String) {
        guard editing, let new, new != text else { return }
        textBinding?.wrappedValue = new
        undoManager?.setActionName(action)
    }

    // MARK: Edit mode (CONCEPT §3.3)

    func startEditing() {
        guard canEdit, !editing else { return }
        textAtEditStart = text
        refsAtEditStart = Sidecar.references(in: text)
        insertedImages = []
        editing = true
    }

    /// New, untitled documents open ready to edit.
    func startEditingIfNew() {
        if fileURL == nil && !editing { startEditing() }
    }

    func commitOpenEditor() {
        let commit = pendingCommit
        pendingCommit = nil
        commit?()
    }

    /// Done: saves, tidies the image sidecar and returns to viewing.
    func finishEditing() {
        guard editing else { return }
        commitOpenEditor()
        activeBlock = nil
        _ = NSApp.sendAction(#selector(NSDocument.save(_:)), to: nil, from: nil)
        cleanUpSessionImages()
        editing = false
    }

    func toggleEditing() {
        if editing { finishEditing() } else { startEditing() }
    }

    /// Discard Changes: back to the text as it was when Edit was chosen.
    func discardChanges() {
        guard editing else { return }
        let alert = NSAlert()
        alert.messageText = "Discard the changes made since you chose Edit?"
        alert.informativeText = "This can be undone with Edit › Undo."
        alert.addButton(withTitle: "Discard Changes")
        alert.addButton(withTitle: "Cancel")
        alert.buttons.first?.hasDestructiveAction = true
        guard alert.runModal() == .alertFirstButtonReturn else { return }
        pendingCommit = nil
        activeBlock = nil
        setText(textAtEditStart, action: "Discard Changes")
        _ = NSApp.sendAction(#selector(NSDocument.save(_:)), to: nil, from: nil)
        cleanUpSessionImages()
        editing = false
    }

    /// Removes images this session stopped using (COMMON §9.5).
    private func cleanUpSessionImages() {
        guard let url = fileURL else { return }
        let remove = Sidecar.entriesToRemove(atStart: refsAtEditStart, inserted: insertedImages,
                                             now: Sidecar.references(in: text), existing: Set(images.entries.keys))
        if !remove.isEmpty { images.remove(remove, documentURL: url) }
        insertedImages = []
    }

    /// File › Clean Up Images…: removes every image the document doesn't use.
    func cleanUpAllImages() {
        guard let url = fileURL else { return }
        let unused = Set(images.entries.keys).subtracting(Sidecar.references(in: text))
        let alert = NSAlert()
        if unused.isEmpty {
            alert.messageText = "Every image in this document's images file is in use."
            alert.runModal()
            return
        }
        alert.messageText = unused.count == 1
            ? "Remove 1 image that this document doesn't use?"
            : "Remove \(unused.count) images that this document doesn't use?"
        alert.informativeText = "They are deleted from \(Sidecar.url(for: url).lastPathComponent). This can't be undone."
        alert.addButton(withTitle: "Remove")
        alert.addButton(withTitle: "Cancel")
        alert.buttons.first?.hasDestructiveAction = true
        if alert.runModal() == .alertFirstButtonReturn {
            images.remove(unused, documentURL: url)
        }
    }

    // MARK: Front matter

    /// Whether the document has front matter to hold settings (plain Markdown may not).
    var hasSettings: Bool { currentDoc.frontMatter.present }

    func setFrontMatter(_ key: String, _ value: String?, action: String) {
        let doc = currentDoc
        guard doc.frontMatter.present else { return }
        setText(FrontMatter.withString(doc.source, key: key, value: value, order: FrontMatter.keyOrder), action: action)
    }

    // MARK: Images

    /// Insert › Image…: picks images, adds them to the sidecar and returns their references.
    func chooseImages() -> [String] {
        guard editing else { return [] }
        guard let url = fileURL else {
            let alert = NSAlert()
            alert.messageText = "Save the document before adding images."
            alert.informativeText = "A document's images are kept in a file next to it, so the document needs a place first."
            alert.runModal()
            return []
        }
        let panel = NSOpenPanel()
        panel.allowedContentTypes = [.image]
        panel.allowsMultipleSelection = true
        panel.message = "Images are scaled to 2048 pixels on their long side, turned upright, and stripped of location and other metadata."
        guard panel.runModal() == .OK else { return [] }
        var refs: [String] = []
        for file in panel.urls {
            do {
                let prepared = try ImageImport.prepare(file)
                let name = Sidecar.newEntryName(ext: prepared.ext)
                try images.add(name, prepared.data, documentURL: url)
                insertedImages.insert(name)
                refs.append(name)
            } catch {
                let alert = NSAlert()
                alert.messageText = "“\(file.lastPathComponent)” couldn't be added."
                alert.informativeText = error.localizedDescription
                alert.runModal()
            }
        }
        return refs
    }

    // MARK: Zoom

    func zoomIn() { zoom = (zoom * 1.15).clamped(0.5, 3) }
    func zoomOut() { zoom = (zoom / 1.15).clamped(0.5, 3) }
    func actualSize() { zoom = 1 }
}

extension Double {
    func clamped(_ lo: Double, _ hi: Double) -> Double { Swift.min(Swift.max(self, lo), hi) }
}

// The window's session, for the menu bar's commands.
struct DocSessionKey: FocusedValueKey {
    typealias Value = DocSession
}

extension FocusedValues {
    var docSession: DocSession? {
        get { self[DocSessionKey.self] }
        set { self[DocSessionKey.self] = newValue }
    }
}
