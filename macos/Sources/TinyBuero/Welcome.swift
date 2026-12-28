import AppKit
import SwiftUI
import TinyBueroCore
import UniformTypeIdentifiers

/// The window shown at launch (as Keynote's and Xcode's are): start a new
/// longpage, glidedeck or flipfile, open one, or pick a recent document.
/// It is also File › New… (⌘N), the "Start Center" of this one app that
/// becomes whichever of the three a document needs (D31).
struct WelcomeView: View {
    static let id = "welcome"
    /// Set when the window is asked for from a menu, so it shows even when
    /// "show at launch" is off.
    @MainActor static var requested = false

    @Environment(\.newDocument) private var newDocument
    @Environment(\.dismissWindow) private var dismissWindow
    @Environment(\.openWindow) private var openWindow
    @AppStorage(Prefs.showWelcome) private var showAtLaunch = true
    @State private var recents: [URL] = []
    @State private var selection: URL?

    private var version: String {
        Bundle.main.infoDictionary?["CFBundleShortVersionString"] as? String ?? "development build"
    }

    var body: some View {
        HStack(spacing: 0) {
            VStack(spacing: 0) {
                Spacer(minLength: 24)
                Image(nsImage: NSApp.applicationIconImage)
                    .resizable()
                    .frame(width: 112, height: 112)
                Text("TinyBüro")
                    .font(.system(size: 28, weight: .bold))
                    .padding(.top, 4)
                Text("Version \(version)")
                    .foregroundStyle(.secondary)
                    .padding(.top, 2)
                Spacer(minLength: 22)
                VStack(alignment: .leading, spacing: 4) {
                    NewTile(kind: .longpage, detail: "A page that grows downwards, like a well-made web page") {
                        create(LongpageFile())
                    }
                    .keyboardShortcut("1", modifiers: [])
                    NewTile(kind: .glidedeck, detail: "Full-screen cards you glide through") {
                        create(GlidedeckFile())
                    }
                    .keyboardShortcut("2", modifiers: [])
                    NewTile(kind: .flipfile, detail: "A card file of records, with the table underneath") {
                        create(FlipfileFile())
                    }
                    .keyboardShortcut("3", modifiers: [])
                    Divider().padding(.vertical, 6)
                    WelcomeAction(symbol: "folder", title: "Open…", detail: "Open a document on this Mac") {
                        NSDocumentController.shared.openDocument(nil)
                    }
                    .keyboardShortcut("o")
                }
                .frame(width: 360)
                Spacer(minLength: 22)
                Toggle("Show this window when TinyBüro opens", isOn: $showAtLaunch)
                    .toggleStyle(.checkbox)
                    .font(.caption)
                    .foregroundStyle(.secondary)
                    .padding(.bottom, 16)
            }
            .frame(width: 440)

            Divider()

            Group {
                if recents.isEmpty {
                    ContentUnavailableView("No Recent Documents", systemImage: "clock",
                                           description: Text("Documents you open appear here."))
                } else {
                    List(selection: $selection) {
                        Section("Recent") {
                            ForEach(recents, id: \.self) { url in
                                RecentRow(url: url).tag(url)
                            }
                        }
                    }
                    .listStyle(.sidebar)
                    .contextMenu(forSelectionType: URL.self) { urls in
                        if let url = urls.first {
                            Button("Open") { open(url) }
                            Button("Show in Finder") { NSWorkspace.shared.activateFileViewerSelecting([url]) }
                        }
                    } primaryAction: { urls in
                        if let url = urls.first { open(url) }
                    }
                }
            }
            .frame(width: 300)
        }
        .frame(height: 470)
        .onAppear {
            recents = NSDocumentController.shared.recentDocumentURLs
            let open = openWindow
            AppDelegate.shared?.showWelcome = { open(id: WelcomeView.id) }
            // At launch, honour the setting, and step aside for documents that
            // opened (restored, or double-clicked in Finder); from a menu, always show.
            let atLaunch = AppDelegate.shared?.atLaunch ?? false
            if !Self.requested && atLaunch && (!showAtLaunch || !NSDocumentController.shared.documents.isEmpty) {
                dismissWindow(id: Self.id)
            }
            Self.requested = false
        }
        .onReceive(NotificationCenter.default.publisher(for: .tinyDocumentOpened)) { _ in
            dismissWindow(id: Self.id)
        }
    }

    private func create<D: FileDocument>(_ document: @autoclosure @escaping () -> D) {
        newDocument(document())
        dismissWindow(id: Self.id)
    }

    private func open(_ url: URL) {
        // The document controller reports a failure itself.
        NSDocumentController.shared.openDocument(withContentsOf: url, display: true) { _, _, _ in }
    }
}

/// One of the three "New" buttons, with the type's document icon.
struct NewTile: View {
    let kind: DocKind
    let detail: String
    let action: () -> Void
    @State private var hovering = false

    var body: some View {
        Button(action: action) {
            HStack(spacing: 12) {
                Image(nsImage: NSWorkspace.shared.icon(for: kind.utType))
                    .resizable()
                    .frame(width: 40, height: 40)
                VStack(alignment: .leading, spacing: 1) {
                    Text("New \(kind.displayName)").font(.headline)
                    Text(detail).font(.callout).foregroundStyle(.secondary).lineLimit(1)
                }
                Spacer()
            }
            .padding(.horizontal, 10)
            .padding(.vertical, 6)
            .background(RoundedRectangle(cornerRadius: 8).fill(Color.primary.opacity(hovering ? 0.07 : 0)))
            .contentShape(Rectangle())
        }
        .buttonStyle(.plain)
        .onHover { hovering = $0 }
    }
}

struct WelcomeAction: View {
    let symbol: String
    let title: String
    let detail: String
    let action: () -> Void
    @State private var hovering = false

    var body: some View {
        Button(action: action) {
            HStack(spacing: 12) {
                Image(systemName: symbol)
                    .font(.system(size: 22))
                    .foregroundStyle(.secondary)
                    .frame(width: 40, height: 40)
                VStack(alignment: .leading, spacing: 1) {
                    Text(title).font(.headline)
                    Text(detail).font(.callout).foregroundStyle(.secondary)
                }
                Spacer()
            }
            .padding(.horizontal, 10)
            .padding(.vertical, 6)
            .background(RoundedRectangle(cornerRadius: 8).fill(Color.primary.opacity(hovering ? 0.07 : 0)))
            .contentShape(Rectangle())
        }
        .buttonStyle(.plain)
        .onHover { hovering = $0 }
    }
}

struct RecentRow: View {
    let url: URL

    var body: some View {
        HStack(spacing: 10) {
            Image(nsImage: Platform.icon(for: url))
                .resizable()
                .frame(width: 32, height: 32)
            VStack(alignment: .leading, spacing: 1) {
                Text(url.deletingPathExtension().lastPathComponent).lineLimit(1)
                Text(url.deletingLastPathComponent().path.replacingOccurrences(of: NSHomeDirectory(), with: "~"))
                    .font(.caption)
                    .foregroundStyle(.secondary)
                    .lineLimit(1)
                    .truncationMode(.middle)
            }
        }
        .padding(.vertical, 2)
    }
}

extension DocKind {
    var utType: UTType {
        switch self {
        case .longpage: return .longpage
        case .glidedeck: return .glidedeck
        case .flipfile: return .flipfile
        case .markdown: return .markdownText
        case .csv: return .commaSeparatedText
        }
    }
}
