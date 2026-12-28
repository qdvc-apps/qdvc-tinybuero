import AppKit
import SwiftUI
import TinyBueroCore

/// What's on screen while presenting, shared by the deck and presenter windows.
@Observable
@MainActor
final class PresentationState {
    let doc: ParsedDoc
    let cards: [Card]
    let images: ImageStore
    let title: String
    var index: Int
    var forward = true
    let started = Date()

    init(doc: ParsedDoc, images: ImageStore, title: String, start: Int) {
        self.doc = doc
        cards = Glidedeck.cards(doc)
        self.images = images
        self.title = title
        index = Swift.min(Swift.max(start, 0), Swift.max(cards.count - 1, 0))
    }

    var transition: String { Glidedeck.transition(doc) }
    var vertical: Bool { Glidedeck.glideVertical(doc) }

    func go(_ delta: Int) {
        let next = index + delta
        guard cards.indices.contains(next) else {
            NSSound.beep()
            return
        }
        forward = delta > 0
        if transition == "none" {
            index = next
        } else {
            withAnimation(.easeInOut(duration: transition == "fade" ? 0.35 : 0.3)) { index = next }
        }
    }
}

/// A borderless window that can still take key presses.
final class PresentationWindow: NSWindow {
    override var canBecomeKey: Bool { true }
    override var canBecomeMain: Bool { true }
}

/// Presenting a glidedeck (GLIDEDECK.md §4; ⌥⌘P): the deck fills a screen on
/// black, and with a second display connected, a presenter window on the
/// main one shows the current and next card, the notes and a clock (§3.4).
@MainActor
final class Presenter {
    static let shared = Presenter()

    private var deckWindow: NSWindow?
    private var presenterWindow: NSWindow?
    private var previousSession: DocSession?
    private var closeObserver: NSObjectProtocol?

    var isPresenting: Bool { deckWindow != nil }

    func start(session: DocSession, doc: ParsedDoc, from index: Int) {
        stop()
        session.commitOpenEditor()
        let title = doc.title() ?? session.fileURL?.deletingPathExtension().lastPathComponent ?? "Glidedeck"
        let state = PresentationState(doc: doc, images: session.images, title: title, start: index)
        guard !state.cards.isEmpty else { return }
        previousSession = session

        let screens = NSScreen.screens
        let main = NSScreen.main ?? screens.first
        let usePresenter = UserDefaults.standard.bool(forKey: Prefs.presenterWindow) && screens.count > 1
        let deckScreen = usePresenter ? (screens.first { $0 != main } ?? main) : main
        guard let deckScreen else { return }

        let deck = PresentationWindow(contentRect: deckScreen.frame, styleMask: [.borderless], backing: .buffered,
                                      defer: false)
        deck.level = .statusBar
        deck.backgroundColor = .black
        deck.isReleasedWhenClosed = false
        deck.collectionBehavior = [.fullScreenAuxiliary, .canJoinAllSpaces]
        deck.contentView = NSHostingView(rootView: DeckPlayView(state: state, onEnd: { [weak self] in self?.stop() }))
        deck.setFrame(deckScreen.frame, display: true)
        deck.makeKeyAndOrderFront(nil)
        deckWindow = deck

        if usePresenter, let main {
            let size = NSSize(width: Swift.min(1200, main.visibleFrame.width * 0.9),
                              height: Swift.min(780, main.visibleFrame.height * 0.9))
            let presenter = NSWindow(contentRect: NSRect(origin: .zero, size: size),
                                     styleMask: [.titled, .closable, .resizable, .miniaturizable],
                                     backing: .buffered, defer: false)
            presenter.title = "Presenter — \(title)"
            presenter.isReleasedWhenClosed = false
            presenter.contentView = NSHostingView(rootView: PresenterView(state: state, onEnd: { [weak self] in self?.stop() }))
            presenter.center()
            presenter.makeKeyAndOrderFront(nil)
            closeObserver = NotificationCenter.default.addObserver(
                forName: NSWindow.willCloseNotification, object: presenter, queue: .main) { _ in
                MainActor.assumeIsolated { Presenter.shared.stop() }
            }
            presenterWindow = presenter
        }
        NSCursor.setHiddenUntilMouseMoves(true)
    }

    func stop() {
        guard deckWindow != nil || presenterWindow != nil else { return }
        let deck = deckWindow
        let presenter = presenterWindow
        deckWindow = nil
        presenterWindow = nil
        if let token = closeObserver {
            NotificationCenter.default.removeObserver(token)
            closeObserver = nil
        }
        deck?.orderOut(nil)
        deck?.close()
        presenter?.orderOut(nil)
        presenter?.close()
        previousSession = nil
    }
}

/// The keys that move through a deck, for both windows.
private struct DeckKeys: ViewModifier {
    let state: PresentationState
    let onEnd: () -> Void

    func body(content: Content) -> some View {
        content
            .onKeyPress(.rightArrow) { state.go(1); return .handled }
            .onKeyPress(.downArrow) { state.go(1); return .handled }
            .onKeyPress(.space) { state.go(1); return .handled }
            .onKeyPress(.return) { state.go(1); return .handled }
            .onKeyPress(.leftArrow) { state.go(-1); return .handled }
            .onKeyPress(.upArrow) { state.go(-1); return .handled }
            .onKeyPress(.delete) { state.go(-1); return .handled }
            .onKeyPress(.escape) { onEnd(); return .handled }
            .onExitCommand { onEnd() }
    }
}

/// The deck itself, full screen. Click (or tap) the left fifth to go back,
/// anywhere else to go on.
struct DeckPlayView: View {
    let state: PresentationState
    let onEnd: () -> Void
    @FocusState private var focused: Bool

    var body: some View {
        GeometryReader { geo in
            ZStack {
                Color.black
                FittedCard(doc: state.doc, cards: state.cards, index: state.index, images: state.images, rounded: false)
                    .id(state.index)
                    .transition(transition)
            }
            .contentShape(Rectangle())
            .gesture(SpatialTapGesture().onEnded { tap in
                state.go(tap.location.x < geo.size.width / 5 ? -1 : 1)
            })
        }
        .ignoresSafeArea()
        .focusable()
        .focused($focused)
        .focusEffectDisabled()
        .modifier(DeckKeys(state: state, onEnd: onEnd))
        .onAppear { focused = true }
    }

    private var transition: AnyTransition {
        switch state.transition {
        case "none": return .identity
        case "fade": return .opacity
        default:
            if state.vertical {
                return .push(from: state.forward ? .bottom : .top)
            }
            return .push(from: state.forward ? .trailing : .leading)
        }
    }
}

/// The presenter window: current card, next card, notes and the time.
struct PresenterView: View {
    let state: PresentationState
    let onEnd: () -> Void
    @FocusState private var focused: Bool

    var body: some View {
        HStack(alignment: .top, spacing: 20) {
            VStack(alignment: .leading, spacing: 10) {
                Text("Card \(state.index + 1) of \(state.cards.count)")
                    .font(.headline)
                FittedCard(doc: state.doc, cards: state.cards, index: state.index, images: state.images)
                    .shadow(radius: 6)
            }
            VStack(alignment: .leading, spacing: 14) {
                TimelineView(.periodic(from: state.started, by: 1)) { context in
                    let elapsed = Int(context.date.timeIntervalSince(state.started))
                    Text(String(format: "%d:%02d", elapsed / 60, elapsed % 60))
                        .font(.system(size: 34, weight: .medium, design: .rounded))
                        .monospacedDigit()
                }
                Text("Next").font(.headline)
                if state.index + 1 < state.cards.count {
                    FittedCard(doc: state.doc, cards: state.cards, index: state.index + 1, images: state.images)
                        .frame(height: 220)
                } else {
                    Text("End of deck").foregroundStyle(.secondary).frame(height: 220)
                }
                Text("Notes").font(.headline)
                ScrollView {
                    if let notes = state.cards[state.index].notes, !notes.isEmpty {
                        MdBlocksView(blocks: notes, ctx: RenderContext(style: RenderStyle(scale: 1.1), images: state.images,
                                                                       onLink: { _ in }))
                            .frame(maxWidth: .infinity, alignment: .leading)
                    } else {
                        Text("No notes for this card.").foregroundStyle(.secondary)
                    }
                }
                HStack {
                    Button("Previous") { state.go(-1) }
                    Button("Next") { state.go(1) }
                        .keyboardShortcut(.defaultAction)
                    Spacer()
                    Button("End Presentation") { onEnd() }
                }
            }
            .frame(minWidth: 300, idealWidth: 380)
        }
        .padding(20)
        .focusable()
        .focused($focused)
        .focusEffectDisabled()
        .modifier(DeckKeys(state: state, onEnd: onEnd))
        .onAppear { focused = true }
    }
}
