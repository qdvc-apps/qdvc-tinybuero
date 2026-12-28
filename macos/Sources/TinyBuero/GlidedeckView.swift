import AppKit
import SwiftUI
import TinyBueroCore

/// A glidedeck, laid out like a slide editor: card thumbnails down the
/// sidebar (drag to reorder while editing), the current card on a grey
/// stage, and, while editing, the card's Markdown beside it with a live
/// preview.
struct GlidedeckView: View {
    @Bindable var session: DocSession
    let doc: ParsedDoc

    var body: some View {
        let cards = Glidedeck.cards(doc)
        let index = Swift.min(Swift.max(session.selectedCard ?? 0, 0), Swift.max(cards.count - 1, 0))
        NavigationSplitView(columnVisibility: $session.sidebar) {
            CardNavigator(session: session, doc: doc, cards: cards)
                .navigationSplitViewColumnWidth(min: 140, ideal: 170, max: 260)
        } detail: {
            HStack(spacing: 0) {
                CardStage(session: session, doc: doc, cards: cards, index: index)
                if session.editing && !cards.isEmpty {
                    Divider()
                    CardEditorPanel(session: session, doc: doc, card: cards[index], index: index)
                        .frame(minWidth: 320, idealWidth: 380, maxWidth: 460)
                        .id("card-editor-\(index)")
                }
            }
        }
    }
}

struct CardNavigator: View {
    let session: DocSession
    let doc: ParsedDoc
    let cards: [Card]

    var body: some View {
        List(selection: Binding<Int?>(
            get: { session.selectedCard },
            set: { new in
                session.commitOpenEditor()
                session.selectedCard = new
            })) {
            ForEach(cards.indices, id: \.self) { i in
                HStack(alignment: .top, spacing: 6) {
                    Text("\(i + 1)")
                        .font(.caption)
                        .monospacedDigit()
                        .foregroundStyle(.secondary)
                        .frame(width: 20, alignment: .trailing)
                    FittedCard(doc: doc, cards: cards, index: i, images: session.images)
                        .frame(height: 140)
                        .overlay(RoundedRectangle(cornerRadius: 10).strokeBorder(Color(nsColor: .separatorColor)))
                        .shadow(color: .black.opacity(0.12), radius: 2, y: 1)
                        .allowsHitTesting(false)
                }
                .padding(.vertical, 4)
                .tag(i as Int?)
                .contextMenu {
                    if session.editing {
                        Button("New Card After") { session.selectedCard = i; session.addCard() }
                        Button("Duplicate") { session.selectedCard = i; session.duplicateCard() }
                        Divider()
                        Button("Move Up") { session.selectedCard = i; session.moveCard(-1) }
                            .disabled(i == 0)
                        Button("Move Down") { session.selectedCard = i; session.moveCard(1) }
                            .disabled(i == cards.count - 1)
                        Divider()
                        Button("Delete Card") { session.selectedCard = i; session.deleteCard() }
                    } else {
                        Button("Play from This Card") {
                            Presenter.shared.start(session: session, doc: doc, from: i)
                        }
                    }
                }
            }
            .onMove(perform: session.editing ? move : nil)
        }
        .listStyle(.sidebar)
    }

    private func move(_ source: IndexSet, _ destination: Int) {
        guard let from = source.first else { return }
        let to = destination > from ? destination - 1 : destination
        session.moveCard(from: from, to: to)
    }
}

struct CardStage: View {
    let session: DocSession
    let doc: ParsedDoc
    let cards: [Card]
    let index: Int

    @FocusState private var focused: Bool

    var body: some View {
        VStack(spacing: 0) {
            ZStack {
                Color(nsColor: .underPageBackgroundColor)
                if cards.isEmpty {
                    VStack(spacing: 12) {
                        Text("This deck has no cards yet.")
                            .foregroundStyle(.secondary)
                        if session.editing {
                            Button("Add a Card") { session.addCard(layout: "title") }
                        } else if session.canEdit {
                            Button("Edit") { session.startEditing() }
                        }
                    }
                } else {
                    FittedCard(doc: doc, cards: cards, index: index, images: session.images)
                        .shadow(color: .black.opacity(0.22), radius: 14, y: 5)
                        .padding(.horizontal, 32)
                        .padding(.top, 28)
                        .padding(.bottom, 56)
                        .environment(\.openURL, OpenURLAction { url in
                            Links.open(url.absoluteString, relativeTo: session.fileURL)
                            return .handled
                        })
                }
            }
            .overlay(alignment: .bottom) {
                if !cards.isEmpty {
                    HStack(spacing: 14) {
                        Button { session.showCard(-1) } label: { Image(systemName: "chevron.left") }
                            .disabled(index == 0)
                        Text("Card \(index + 1) of \(cards.count)")
                            .monospacedDigit()
                        Button { session.showCard(1) } label: { Image(systemName: "chevron.right") }
                            .disabled(index >= cards.count - 1)
                    }
                    .buttonStyle(.borderless)
                    .font(.callout)
                    .padding(.horizontal, 14)
                    .padding(.vertical, 6)
                    .background(.regularMaterial, in: Capsule())
                    .padding(.bottom, 14)
                }
            }
            .contentShape(Rectangle())
            .onTapGesture { focused = true }

            if session.showNotes, cards.indices.contains(index) {
                Divider()
                NotesPanel(notes: cards[index].notes, doc: doc, session: session)
                    .frame(height: 150)
            }
        }
        .focusable()
        .focused($focused)
        .focusEffectDisabled()
        .onKeyPress(.leftArrow) { session.showCard(-1); return .handled }
        .onKeyPress(.rightArrow) { session.showCard(1); return .handled }
        .onKeyPress(.upArrow) { session.showCard(-1); return .handled }
        .onKeyPress(.downArrow) { session.showCard(1); return .handled }
    }
}

/// Presenter notes under the stage (View › Show Presenter Notes).
struct NotesPanel: View {
    let notes: [MdBlock]?
    let doc: ParsedDoc
    let session: DocSession

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 8) {
                Text("Presenter Notes")
                    .font(.caption.weight(.semibold))
                    .foregroundStyle(.secondary)
                if let notes, !notes.isEmpty {
                    MdBlocksView(blocks: notes,
                                 ctx: RenderContext(style: RenderStyle(design: fontDesign(doc.font()), scale: 0.9),
                                                    images: session.images, onLink: { _ in }))
                } else {
                    Text(session.editing ? "Add a :::notes block to this card’s Markdown." : "This card has no notes.")
                        .foregroundStyle(.tertiary)
                }
            }
            .padding(14)
            .frame(maxWidth: .infinity, alignment: .leading)
        }
        .background(Color(nsColor: .textBackgroundColor))
    }
}

/// The current card's settings and Markdown, beside the stage while editing.
/// Typing updates the card after a short pause, as one undoable change.
struct CardEditorPanel: View {
    let session: DocSession
    let doc: ParsedDoc
    let card: Card
    let index: Int

    @State private var buffer: DraftBuffer?

    var body: some View {
        let initial = Glidedeck.bodyEditText(doc, card)
        VStack(alignment: .leading, spacing: 0) {
            HStack(spacing: 10) {
                Text("Card \(index + 1)")
                    .font(.headline)
                Spacer()
                Picker("Layout", selection: Binding(get: { card.layout },
                                                    set: { session.setCardAttribute("layout", $0) })) {
                    ForEach(Glidedeck.layouts, id: \.self) { Text(layoutName($0)).tag($0) }
                }
                .labelsHidden()
                .fixedSize()
                .help("Layout")
                BackgroundMenu(session: session, card: card)
            }
            .padding(.horizontal, 12)
            .padding(.vertical, 8)
            Divider()
            ScrollView {
                MarkdownEditor(text: (buffer?.hasPending ?? false) ? (buffer?.text ?? initial) : initial,
                               font: nsFont(doc.font(), size: 14),
                               minHeight: 320,
                               onChange: { buffer?.update($0) })
                    .padding(10)
            }
            Divider()
            Text("Markdown. A :::box{x=… y=… w=… h=…} block places text freely on the 360 × 640 card; a :::notes block holds presenter notes.")
                .font(.caption)
                .foregroundStyle(.secondary)
                .fixedSize(horizontal: false, vertical: true)
                .padding(10)
        }
        .background(Color(nsColor: .textBackgroundColor))
        .onAppear {
            let s = session
            let i = index
            let b = DraftBuffer { text in s.replaceCardBody(i, text) }
            b.text = initial
            buffer = b
            session.pendingCommit = { b.flush() }
        }
        .onChange(of: initial) { _, new in
            if let b = buffer, !b.hasPending { b.text = new }
        }
        .onDisappear { buffer?.flush() }
    }
}

struct BackgroundMenu: View {
    let session: DocSession
    let card: Card

    var body: some View {
        Menu {
            ForEach(Glidedeck.backgrounds, id: \.self) { token in
                Button {
                    session.setCardAttribute("background", token == "surface" ? nil : token)
                } label: {
                    if card.background == token {
                        Label(backgroundName(token), systemImage: "checkmark")
                    } else {
                        Text(backgroundName(token))
                    }
                }
            }
            Divider()
            Button("Image…") { session.chooseCardBackgroundImage() }
        } label: {
            Label(backgroundName(card.background), systemImage: "paintpalette")
        }
        .fixedSize()
        .help("Background")
    }
}
