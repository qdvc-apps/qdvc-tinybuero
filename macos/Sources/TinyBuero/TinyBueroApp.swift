import AppKit
import SwiftUI
import TinyBueroCore

/// TinyBüro for macOS: one app that becomes Longpages, Glidedecks or
/// Flipfiles depending on the document it opens (D31), like LibreOffice.
/// Each document is an ordinary Mac document window, with tabs, Open
/// Recent, autosave and versions, and opens read-only until Edit (CONCEPT §3.3).
@main
struct TinyBueroApp: App {
    @NSApplicationDelegateAdaptor(AppDelegate.self) private var appDelegate

    init() {
        Prefs.register()
    }

    var body: some Scene {
        // First, so it is what opens at launch (it steps aside for documents).
        Window("Welcome to TinyBüro", id: WelcomeView.id) {
            WelcomeView()
        }
        .windowStyle(.hiddenTitleBar)
        .windowResizability(.contentSize)
        .defaultPosition(.center)
        .commands { TinyCommands() }

        DocumentGroup(newDocument: LongpageFile()) { file in
            DocumentWindow(text: file.$document.text, kind: file.document.kind, fileURL: file.fileURL,
                           isEditable: file.isEditable)
        }
        .defaultSize(width: 1080, height: 780)

        DocumentGroup(newDocument: GlidedeckFile()) { file in
            DocumentWindow(text: file.$document.text, kind: file.document.kind, fileURL: file.fileURL,
                           isEditable: file.isEditable)
        }
        .defaultSize(width: 1180, height: 800)

        DocumentGroup(newDocument: FlipfileFile()) { file in
            DocumentWindow(text: file.$document.text, kind: file.document.kind, fileURL: file.fileURL,
                           isEditable: file.isEditable)
        }
        .defaultSize(width: 1080, height: 740)

        DocumentGroup(viewing: CSVFile.self) { file in
            DocumentWindow(text: .constant(file.document.text), kind: .csv, fileURL: file.fileURL,
                           isEditable: false)
        }
        .defaultSize(width: 1080, height: 740)

        Settings {
            SettingsView()
        }
    }
}

@MainActor
final class AppDelegate: NSObject, NSApplicationDelegate {
    static weak var shared: AppDelegate?

    /// Opens the Welcome window; set by any window that has the openWindow action.
    var showWelcome: (() -> Void)?
    private let launched = Date()

    /// Whether the app is still starting up (windows appearing now are launch windows).
    var atLaunch: Bool { Date().timeIntervalSince(launched) < 3 }

    override init() {
        super.init()
        AppDelegate.shared = self
    }

    func applicationDidFinishLaunching(_ notification: Notification) {
        // Needed when launched as a bare executable (`swift run`) rather than
        // from the .app bundle, so the app gets a Dock icon and menu bar.
        NSApp.setActivationPolicy(.regular)
        NSApp.activate()
    }

    /// No untitled document at launch: the Welcome window offers the three types.
    func applicationShouldOpenUntitledFile(_ sender: NSApplication) -> Bool { false }

    /// Clicking the Dock icon with no windows open brings back the Welcome window.
    func applicationShouldHandleReopen(_ sender: NSApplication, hasVisibleWindows flag: Bool) -> Bool {
        if !flag {
            WelcomeView.requested = true
            showWelcome?()
        }
        return false
    }

    func applicationWillTerminate(_ notification: Notification) {
        Presenter.shared.stop()
    }
}

struct SettingsView: View {
    @AppStorage(Prefs.showWelcome) private var showWelcome = true
    @AppStorage(Prefs.presenterWindow) private var presenterWindow = true
    @AppStorage(Prefs.defaultZoom) private var defaultZoom = 1.0

    var body: some View {
        Form {
            Section("Starting") {
                Toggle("Show the Welcome window when TinyBüro opens", isOn: $showWelcome)
            }
            Section("Viewing") {
                Picker("Text size in new windows", selection: $defaultZoom) {
                    Text("Smaller").tag(0.87)
                    Text("Normal").tag(1.0)
                    Text("Larger").tag(1.15)
                    Text("Largest").tag(1.32)
                }
                Text("Documents always open read-only. Choose Edit (⇧⌘E) to change one.")
                    .font(.caption)
                    .foregroundStyle(.secondary)
            }
            Section("Presenting") {
                Toggle("Use a presenter window when a second display is connected", isOn: $presenterWindow)
                Text("The deck goes on the second display; the presenter window, with the next card, notes and a clock, stays on this one.")
                    .font(.caption)
                    .foregroundStyle(.secondary)
            }
        }
        .formStyle(.grouped)
        .frame(width: 480)
        .fixedSize(horizontal: false, vertical: true)
    }
}
