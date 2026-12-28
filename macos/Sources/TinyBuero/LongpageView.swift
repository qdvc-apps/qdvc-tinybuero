import AppKit
import SwiftUI
import TinyBueroCore

/// A longpage (or Markdown file): an outline in the sidebar, the page in the
/// middle, a readable column on a plain background like a well-made web
/// page. While editing, clicking a block opens its Markdown in place.
struct LongpageView: View {
    @Bindable var session: DocSession
    let doc: ParsedDoc

    var body: some View {
        NavigationSplitView(columnVisibility: $session.sidebar) {
            OutlineSidebar(session: session, doc: doc)
                .navigationSplitViewColumnWidth(min: 170, ideal: 220, max: 320)
        } detail: {
            LongpageCanvas(session: session, doc: doc)
        }
    }
}

struct OutlineSidebar: View {
    let session: DocSession
    let doc: ParsedDoc

    var body: some View {
        let entries = Outline.longpage(doc)
        List {
            Section("Outline") {
                if entries.isEmpty {
                    Text("Headings appear here.")
                        .foregroundStyle(.secondary)
                }
                ForEach(entries) { e in
                    Button {
                        session.selectedBlock = e.target
                        session.scrollTarget = e.target
                    } label: {
                        Text(e.title)
                            .lineLimit(2)
                            .fontWeight(e.level == 1 ? .semibold : .regular)
                            .padding(.leading, CGFloat(e.level - 1) * 12)
                            .frame(maxWidth: .infinity, alignment: .leading)
                            .contentShape(Rectangle())
                    }
                    .buttonStyle(.plain)
                }
            }
        }
        .listStyle(.sidebar)
    }
}

struct LongpageCanvas: View {
    let session: DocSession
    let doc: ParsedDoc
    @Environment(\.colorScheme) private var scheme

    var body: some View {
        let ctx = renderContext
        ScrollViewReader { proxy in
            ScrollView {
                LazyVStack(alignment: .leading, spacing: 14 * session.zoom) {
                    if doc.blocks.isEmpty {
                        EmptyPage(session: session)
                    }
                    ForEach(Array(doc.blocks.enumerated()), id: \.offset) { i, b in
                        BlockRow(session: session, doc: doc, index: i, block: b.block, ctx: ctx)
                            .id(i)
                    }
                    if session.editing && !doc.blocks.isEmpty {
                        AddBlockButton(session: session)
                            .padding(.top, 8)
                    }
                }
                .frame(maxWidth: 720 * session.zoom)
                .padding(.horizontal, 48)
                .padding(.vertical, 40)
                .frame(maxWidth: .infinity)
            }
            .background(Color(nsColor: .textBackgroundColor))
            .environment(\.openURL, OpenURLAction { url in
                follow(url)
                return .handled
            })
            .onChange(of: session.scrollTarget) { _, target in
                guard let target else { return }
                withAnimation(.easeInOut(duration: 0.25)) { proxy.scrollTo(target, anchor: .top) }
                session.scrollTarget = nil
            }
        }
    }

    private var renderContext: RenderContext {
        var style = RenderStyle()
        style.design = fontDesign(doc.font())
        style.scale = session.zoom
        style.accent = session.kind.colour(dark: scheme == .dark)
        return RenderContext(style: style, images: session.images, onLink: { _ in })
    }

    /// Links: web addresses open in the browser; `#anchor` scrolls to a
    /// heading; a relative path opens that document beside this one.
    private func follow(_ url: URL) {
        let href = url.absoluteString.removingPercentEncoding ?? url.absoluteString
        if href.hasPrefix("#") {
            if let block = Outline.headingBlock(doc, anchor: String(href.dropFirst())) {
                session.selectedBlock = block
                session.scrollTarget = block
            } else {
                NSSound.beep()
            }
            return
        }
        Links.open(href, relativeTo: session.fileURL)
    }
}

enum Links {
    /// Opens a link: a web address or mail link in its app; a relative path
    /// (another document, COMMON §4.6) in TinyBüro or its own app.
    @MainActor
    static func open(_ href: String, relativeTo fileURL: URL?) {
        if let url = URL(string: href), url.scheme != nil {
            NSWorkspace.shared.open(url)
            return
        }
        guard let base = fileURL?.deletingLastPathComponent() else {
            NSSound.beep()
            return
        }
        let path = href.split(separator: "#", maxSplits: 1).first.map(String.init) ?? href
        let target = base.appendingPathComponent(path).standardizedFileURL
        guard FileManager.default.fileExists(atPath: target.path) else {
            let alert = NSAlert()
            alert.messageText = "“\(path)” wasn’t found next to this document."
            alert.runModal()
            return
        }
        if DocKind.fromName(target.lastPathComponent) != nil {
            NSDocumentController.shared.openDocument(withContentsOf: target, display: true) { _, _, _ in }
        } else {
            NSWorkspace.shared.open(target)
        }
    }
}

/// The page when there is nothing on it yet.
struct EmptyPage: View {
    let session: DocSession

    var body: some View {
        VStack(spacing: 12) {
            Text("This page is empty.")
                .foregroundStyle(.secondary)
            if session.editing {
                AddBlockButton(session: session)
            } else if session.canEdit {
                Button("Edit") { session.startEditing() }
            }
        }
        .frame(maxWidth: .infinity, minHeight: 200)
    }
}

struct AddBlockButton: View {
    let session: DocSession

    var body: some View {
        Menu {
            InsertItems(session: session)
        } label: {
            Label("Add", systemImage: "plus")
        }
        .menuStyle(.borderlessButton)
        .fixedSize()
        .foregroundStyle(.secondary)
    }
}

/// One block: drawn as it will look, and in edit mode selectable, draggable
/// and editable in place.
struct BlockRow: View {
    let session: DocSession
    let doc: ParsedDoc
    let index: Int
    let block: MdBlock
    let ctx: RenderContext

    @State private var hovering = false
    @State private var dropTargeted = false

    var body: some View {
        if session.editing && session.activeBlock == index {
            InlineBlockEditor(session: session, index: index, initial: doc.blockEditText(index),
                              font: nsFont(doc.font(), size: 15 * session.zoom),
                              selectAll: doc.blockEditText(index) == placeholderText)
                .id("editor-\(index)")
        } else if session.editing {
            editable
        } else {
            MdBlockView(block: block, ctx: ctx)
                .textSelection(.enabled)
        }
    }

    /// Templates open with their sample text selected.
    private var placeholderText: String? {
        BlockTemplate.allCases.first { $0.markdown == doc.blockEditText(index) }?.markdown
    }

    private var selected: Bool { session.selectedBlock == index }

    private var editable: some View {
        MdBlockView(block: block, ctx: ctx)
            .padding(8)
            .background(
                RoundedRectangle(cornerRadius: 6)
                    .fill(ctx.style.accent.opacity(selected ? 0.10 : (hovering ? 0.05 : 0)))
            )
            .overlay(
                RoundedRectangle(cornerRadius: 6)
                    .strokeBorder(ctx.style.accent.opacity(selected ? 0.6 : (dropTargeted ? 0.9 : 0)), lineWidth: dropTargeted ? 2 : 1)
            )
            .contentShape(Rectangle())
            .onHover { hovering = $0 }
            .onTapGesture { session.beginBlockEdit(index) }
            .draggable("tinybuero-block:\(index)")
            .dropDestination(for: String.self) { items, _ in
                guard let item = items.first, item.hasPrefix("tinybuero-block:"),
                      let from = Int(item.dropFirst("tinybuero-block:".count)), from != index else { return false }
                session.moveBlock(from: from, to: index)
                return true
            } isTargeted: { dropTargeted = $0 }
            .contextMenu {
                Button("Edit") { session.beginBlockEdit(index) }
                Menu("Insert After") {
                    ForEach(BlockTemplate.allCases) { t in
                        Button(t.title) {
                            session.commitOpenEditor()
                            session.activeBlock = nil
                            session.selectedBlock = index
                            session.insertBlock(t.markdown, select: t.opensEditor)
                        }
                    }
                }
                Divider()
                Button("Move Up") { session.selectedBlock = index; session.moveBlock(-1) }
                    .disabled(index == 0)
                Button("Move Down") { session.selectedBlock = index; session.moveBlock(1) }
                    .disabled(index >= doc.blocks.count - 1)
                Divider()
                Button("Delete") { session.selectedBlock = index; session.deleteBlock() }
            }
            .help("Click to edit; drag to move")
    }
}

/// A block's Markdown, edited in place. Escape or ⌘Return finishes; so does
/// clicking another block or choosing Done.
struct InlineBlockEditor: View {
    let session: DocSession
    let index: Int
    let initial: String
    let font: NSFont
    let selectAll: Bool

    @State private var buffer: DraftBuffer?
    @Environment(\.colorScheme) private var scheme

    var body: some View {
        VStack(alignment: .leading, spacing: 4) {
            MarkdownEditor(text: buffer?.text ?? initial, font: font, autofocus: true, selectAll: selectAll,
                           onChange: { buffer?.text = $0 },
                           onFinish: { finish() })
                .padding(6)
                .background(RoundedRectangle(cornerRadius: 6).fill(Color(nsColor: .textBackgroundColor)))
                .overlay(RoundedRectangle(cornerRadius: 6)
                    .strokeBorder(session.kind.colour(dark: scheme == .dark), lineWidth: 1.5))
            HStack(spacing: 12) {
                Text("Markdown")
                Text("Esc or ⌘↩ to finish")
                Spacer()
                Button("Done") { finish() }
                    .buttonStyle(.link)
            }
            .font(.caption)
            .foregroundStyle(.secondary)
        }
        .onAppear {
            let s = session
            let i = index
            let b = DraftBuffer { text in s.replaceBlock(i, with: text) }
            b.text = initial
            buffer = b
            session.pendingCommit = { b.flush() }
        }
    }

    private func finish() {
        let commit = session.pendingCommit
        session.pendingCommit = nil
        commit?()
        session.activeBlock = nil
    }
}
