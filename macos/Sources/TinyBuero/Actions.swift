import AppKit
import SwiftUI
import TinyBueroCore

// What the menus, toolbar and context menus do, per document type. Every
// action produces new text through the core (the text is the model), as one
// undoable change.

extension DocSession {

    // MARK: Longpage blocks

    /// The block new blocks go after: the one being edited or selected, else the last.
    var insertionBlock: Int {
        let count = currentDoc.blocks.count
        if let b = activeBlock ?? selectedBlock, b < count { return b }
        return count - 1
    }

    /// Opens block `index` in the inline editor, closing (and keeping) the one that was open.
    func beginBlockEdit(_ index: Int) {
        guard editing else { return }
        var target = index
        if let open = activeBlock {
            let before = currentDoc.blocks.count
            commitOpenEditor()
            let after = currentDoc.blocks.count
            if index > open { target += after - before }
        }
        activeBlock = target
        selectedBlock = target
    }

    /// Inserts a block after the insertion point and opens it for editing.
    func insertBlock(_ markdown: String, select: Bool = true) {
        guard editing else { return }
        commitOpenEditor()
        let doc = currentDoc
        let after = insertionBlock
        setText(BlockEdits.insertAfter(doc, after, markdown), action: "Insert")
        let index = after + 1
        selectedBlock = index
        scrollTarget = index
        if select { activeBlock = index }
    }

    func moveBlock(_ delta: Int) {
        guard editing, let b = activeBlock ?? selectedBlock else { return }
        commitOpenEditor()
        let doc = currentDoc
        guard doc.blocks.indices.contains(b), doc.blocks.indices.contains(b + delta) else { return }
        setText(BlockEdits.move(doc, b, delta), action: delta < 0 ? "Move Up" : "Move Down")
        activeBlock = nil
        selectedBlock = b + delta
        scrollTarget = b + delta
    }

    func moveBlock(from: Int, to: Int) {
        guard editing else { return }
        commitOpenEditor()
        setText(BlockEdits.moveTo(currentDoc, from: from, to: to), action: "Move")
        activeBlock = nil
        selectedBlock = to
    }

    func deleteBlock() {
        guard editing, let b = activeBlock ?? selectedBlock else { return }
        pendingCommit = nil
        activeBlock = nil
        let doc = currentDoc
        guard doc.blocks.indices.contains(b) else { return }
        setText(BlockEdits.delete(doc, b), action: "Delete")
        let count = currentDoc.blocks.count
        selectedBlock = count == 0 ? nil : Swift.min(b, count - 1)
    }

    /// Replaces block `index` with `markdown` (from the inline editor).
    func replaceBlock(_ index: Int, with markdown: String) {
        let doc = currentDoc
        guard doc.blocks.indices.contains(index) else { return }
        if markdown == doc.blockEditText(index) { return }
        setText(BlockEdits.replace(doc, index, markdown), action: "Typing")
    }

    // MARK: Glidedeck cards

    var currentCardIndex: Int {
        let count = Glidedeck.cards(currentDoc).count
        return Swift.min(Swift.max(selectedCard ?? 0, 0), Swift.max(count - 1, 0))
    }

    func addCard(layout: String = "content") {
        guard editing else { return }
        commitOpenEditor()
        let doc = currentDoc
        let cards = Glidedeck.cards(doc)
        let at = cards.isEmpty ? -1 : currentCardIndex
        setText(Glidedeck.insertAfter(doc, cards, at, layout: layout, body: layout == "title" ? "# Title" : "## Title"),
                action: "New Card")
        selectedCard = at + 1
    }

    func duplicateCard() {
        guard editing else { return }
        commitOpenEditor()
        let doc = currentDoc
        let cards = Glidedeck.cards(doc)
        guard cards.indices.contains(currentCardIndex) else { return }
        let card = cards[currentCardIndex]
        let body = Glidedeck.bodyEditText(doc, card)
        // A duplicate must not repeat the card's id.
        let attrs = Directives.withAttr(card.directive?.attrs ?? [Attr("layout", card.layout)], "id", nil)
        let inserted = ParsedDoc.parse(Glidedeck.insertAfter(doc, cards, currentCardIndex, layout: card.layout, body: body))
        let newCards = Glidedeck.cards(inserted)
        let text = Glidedeck.replaceDirective(inserted, newCards[currentCardIndex + 1], attrs)
        setText(text, action: "Duplicate Card")
        selectedCard = currentCardIndex + 1
    }

    func deleteCard() {
        guard editing else { return }
        pendingCommit = nil
        let doc = currentDoc
        let cards = Glidedeck.cards(doc)
        let i = currentCardIndex
        guard cards.indices.contains(i) else { return }
        setText(Glidedeck.delete(doc, cards, i), action: "Delete Card")
        selectedCard = Swift.max(0, i - 1)
    }

    func moveCard(_ delta: Int) {
        guard editing else { return }
        commitOpenEditor()
        let doc = currentDoc
        let cards = Glidedeck.cards(doc)
        let i = currentCardIndex
        let next = Glidedeck.move(doc, cards, i, delta)
        guard next != doc.text else { return }
        setText(next, action: delta < 0 ? "Move Card Up" : "Move Card Down")
        selectedCard = i + delta
    }

    func moveCard(from: Int, to: Int) {
        guard editing else { return }
        commitOpenEditor()
        setText(Glidedeck.moveTo(currentDoc, from: from, to: to), action: "Move Card")
        selectedCard = to
    }

    /// Sets one attribute of the current card's `::card` line (nil removes it).
    func setCardAttribute(_ key: String, _ value: String?) {
        guard editing else { return }
        commitOpenEditor()
        let doc = currentDoc
        let cards = Glidedeck.cards(doc)
        guard cards.indices.contains(currentCardIndex) else { return }
        let card = cards[currentCardIndex]
        var attrs = card.directive?.attrs ?? []
        // Keep `layout` first, as writers do (GLIDEDECK.md §2.1).
        if card.directive == nil { attrs = [Attr("layout", card.layout)] }
        attrs = Directives.withAttr(attrs, key, value)
        setText(Glidedeck.replaceDirective(doc, card, attrs), action: "Change Card")
    }

    func replaceCardBody(_ index: Int, _ body: String) {
        let doc = currentDoc
        let cards = Glidedeck.cards(doc)
        guard cards.indices.contains(index) else { return }
        let card = cards[index]
        if body == Glidedeck.bodyEditText(doc, card) { return }
        setText(Glidedeck.replaceBody(doc, card, body), action: "Typing")
    }

    func showCard(_ delta: Int) {
        let count = Glidedeck.cards(currentDoc).count
        guard count > 0 else { return }
        commitOpenEditor()
        selectedCard = Swift.min(Swift.max(currentCardIndex + delta, 0), count - 1)
    }

    // MARK: Flipfile records

    /// A record's key: its `_id`, or its position for files without one.
    static func recordKey(_ ff: Flipfile, _ index: Int) -> String {
        ff.records[index].id ?? "#\(index)"
    }

    func recordIndex(_ ff: Flipfile, key: String?) -> Int? {
        guard let key else { return nil }
        return ff.records.indices.first { Self.recordKey(ff, $0) == key }
    }

    func addRecord() {
        guard editing else { return }
        commitOpenEditor()
        let ff = currentFlipfile
        let id = Flipfile.newId()
        let empty = FlipRecord(id: id, values: Array(repeating: "", count: ff.fields.count))
        setText(Flipfile.withRecords(ff, ff.records + [empty]), action: "New Record")
        recordMode = .cards
        search = ""
        selectedRecord = id
    }

    func deleteRecord(key: String? = nil) {
        guard editing else { return }
        pendingCommit = nil
        let ff = currentFlipfile
        guard let i = recordIndex(ff, key: key ?? selectedRecord) else { return }
        var records = ff.records
        records.remove(at: i)
        setText(Flipfile.withRecords(ff, records), action: "Delete Record")
        let after = currentFlipfile
        selectedRecord = after.records.isEmpty ? nil : Self.recordKey(after, Swift.min(i, after.records.count - 1))
    }

    func setValue(record key: String, column: Int, _ value: String) {
        guard editing else { return }
        let ff = currentFlipfile
        guard let i = recordIndex(ff, key: key) else { return }
        let r = ff.records[i]
        guard r.value(column) != value else { return }
        var values = (0..<Swift.max(ff.fields.count, r.values.count)).map { r.value($0) }
        values[column] = value
        var records = ff.records
        records[i] = FlipRecord(id: r.id, values: values)
        setText(Flipfile.withRecords(ff, records), action: "Change \(ff.fields[column].name)")
    }

    func setSchema(_ plan: [ColumnPlan], action: String) {
        guard editing else { return }
        commitOpenEditor()
        setText(Flipfile.withSchema(currentFlipfile, plan), action: action)
    }

    // MARK: Images

    /// Insert › Image…: into the longpage after the insertion point, or into the current card.
    func insertImages() {
        let refs = chooseImages()
        guard !refs.isEmpty else { return }
        let markdown = refs.map { "![](image:\($0))" }.joined(separator: "\n\n")
        switch kind.shownAs {
        case .glidedeck:
            commitOpenEditor()
            let doc = currentDoc
            let cards = Glidedeck.cards(doc)
            guard cards.indices.contains(currentCardIndex) else { return }
            let card = cards[currentCardIndex]
            let body = Glidedeck.bodyEditText(doc, card)
            setText(Glidedeck.replaceBody(doc, card, body.isEmpty ? markdown : body + "\n\n" + markdown), action: "Insert Image")
        default:
            insertBlock(markdown, select: false)
        }
    }

    /// Card inspector › Background › Image…: the chosen image becomes the card's background.
    func chooseCardBackgroundImage() {
        guard let ref = chooseImages().first else { return }
        setCardAttribute("background", "image:" + ref)
    }
}

/// Block templates for Insert (LONGPAGE.md §2). The text is selected when it
/// opens, so typing replaces it.
enum BlockTemplate: CaseIterable, Identifiable {
    case paragraph, heading1, heading2, heading3, bullets, numbers, checklist, quote, note, tip, warning, table, code, divider

    var id: Self { self }

    var title: String {
        switch self {
        case .paragraph: return "Paragraph"
        case .heading1: return "Heading 1"
        case .heading2: return "Heading 2"
        case .heading3: return "Heading 3"
        case .bullets: return "Bulleted List"
        case .numbers: return "Numbered List"
        case .checklist: return "Checklist"
        case .quote: return "Quote"
        case .note: return "Note Callout"
        case .tip: return "Tip Callout"
        case .warning: return "Warning Callout"
        case .table: return "Table"
        case .code: return "Code Block"
        case .divider: return "Divider"
        }
    }

    var symbol: String {
        switch self {
        case .paragraph: return "text.alignleft"
        case .heading1, .heading2, .heading3: return "textformat.size"
        case .bullets: return "list.bullet"
        case .numbers: return "list.number"
        case .checklist: return "checklist"
        case .quote: return "text.quote"
        case .note, .tip, .warning: return "exclamationmark.bubble"
        case .table: return "tablecells"
        case .code: return "chevron.left.forwardslash.chevron.right"
        case .divider: return "minus"
        }
    }

    var markdown: String {
        switch self {
        case .paragraph: return "New paragraph"
        case .heading1: return "# Heading"
        case .heading2: return "## Heading"
        case .heading3: return "### Heading"
        case .bullets: return "- Item\n- Item"
        case .numbers: return "1. Item\n2. Item"
        case .checklist: return "- [ ] Item\n- [ ] Item"
        case .quote: return "> Quotation"
        case .note: return "> [!NOTE]\n> Something worth knowing."
        case .tip: return "> [!TIP]\n> A helpful suggestion."
        case .warning: return "> [!WARNING]\n> Something to be careful about."
        case .table: return "| Column | Column |\n| --- | --- |\n|  |  |"
        case .code: return "```\ncode\n```"
        case .divider: return "---"
        }
    }

    /// Divider has nothing to type, so it doesn't open in the editor.
    var opensEditor: Bool { self != .divider }
}

/// The Insert menu's items, shared by the menu bar and the toolbar.
struct InsertItems: View {
    let session: DocSession

    var body: some View {
        switch session.kind.shownAs {
        case .glidedeck:
            Button("New Card") { session.addCard() }
            Menu("New Card with Layout") {
                ForEach(Glidedeck.layouts, id: \.self) { layout in
                    Button(layoutName(layout)) { session.addCard(layout: layout) }
                }
            }
            Button("Duplicate Card") { session.duplicateCard() }
            Divider()
            Button("Image…") { session.insertImages() }
        case .flipfile:
            Button("New Record") { session.addRecord() }
        default:
            ForEach(BlockTemplate.allCases) { t in
                Button {
                    session.insertBlock(t.markdown, select: t.opensEditor)
                } label: {
                    Label(t.title, systemImage: t.symbol)
                }
                if t == .heading3 || t == .checklist || t == .warning { Divider() }
            }
            Divider()
            Button("Image…") { session.insertImages() }
        }
    }
}

func layoutName(_ layout: String) -> String {
    switch layout {
    case "title": return "Title"
    case "statement": return "Statement"
    case "hero": return "Hero Image"
    case "blank": return "Blank"
    default: return "Content"
    }
}

func backgroundName(_ token: String) -> String {
    switch token {
    case "surface-alt": return "Tinted"
    case "accent": return "Accent"
    case "accent-soft": return "Soft Accent"
    case "inverse": return "Dark"
    case "surface": return "Plain"
    default: return token.hasPrefix("image:") ? "Image" : token
    }
}
