import AppKit
import SwiftUI
import TinyBueroCore

/// An sRGB colour that also knows its luminance, so card text can pick
/// black or white against any background.
struct RGB: Equatable {
    var r: Double, g: Double, b: Double

    init(_ hex: UInt32) {
        r = Double((hex >> 16) & 0xff) / 255
        g = Double((hex >> 8) & 0xff) / 255
        b = Double(hex & 0xff) / 255
    }

    var color: Color { Color(.sRGB, red: r, green: g, blue: b, opacity: 1) }

    /// Relative luminance (WCAG).
    var luminance: Double {
        func lin(_ c: Double) -> Double { c <= 0.03928 ? c / 12.92 : pow((c + 0.055) / 1.055, 2.4) }
        return 0.2126 * lin(r) + 0.7152 * lin(g) + 0.0722 * lin(b)
    }

    /// Text colour for this background: near-black or white.
    var textOn: RGB { luminance > 0.40 ? RGB(0x1C1A2E) : RGB(0xFFFFFF) }

    /// A `#RRGGBB` value, or nil.
    static func parse(_ s: String) -> RGB? {
        guard s.count == 7, s.hasPrefix("#"), let v = UInt32(s.dropFirst(), radix: 16) else { return nil }
        return RGB(v)
    }
}

/// The brand palette (branding/palette.json).
enum Brand {
    static let ink = RGB(0x180052)
    static let inkLight = RGB(0x4A2BA6)
    static let inkOnDark = RGB(0x9C86F0)
    static let sky = RGB(0x0B9BE0)
    static let skyDark = RGB(0x0877B3)
    static let skyLighter = RGB(0xD6EFFC)
    static let skyOnDark = RGB(0x4CC2FF)
    static let crimson = RGB(0xDC143C)
    static let crimsonLighter = RGB(0xFCDDE3)
    static let crimsonOnDark = RGB(0xFF5C7A)
    static let sun = RGB(0xFFC94D)
}

extension DocKind {
    /// What the type is called in the interface.
    var displayName: String {
        switch self {
        case .longpage: return "Longpage"
        case .glidedeck: return "Glidedeck"
        case .flipfile: return "Flipfile"
        case .markdown: return "Markdown file"
        case .csv: return "CSV file"
        }
    }

    /// The type's colour: sky blue, crimson or navy-violet (D1).
    func colour(dark: Bool) -> Color {
        switch shownAs {
        case .glidedeck: return (dark ? Brand.crimsonOnDark : Brand.crimson).color
        case .flipfile: return (dark ? Brand.inkOnDark : Brand.inkLight).color
        default: return (dark ? Brand.skyOnDark : Brand.sky).color
        }
    }

    /// An SF Symbol for the type, where an icon is too big.
    var symbol: String {
        switch shownAs {
        case .glidedeck: return "rectangle.portrait.on.rectangle.portrait"
        case .flipfile: return "person.crop.rectangle.stack"
        default: return "doc.richtext"
        }
    }
}

/// The document's `font` key as a font design: each is the system's own
/// family (San Francisco, New York, SF Mono), as D24 asks.
func fontDesign(_ font: String) -> Font.Design {
    switch font {
    case "serif": return .serif
    case "mono": return .monospaced
    default: return .default
    }
}

/// The AppKit font for an editor in the document's family.
@MainActor
func nsFont(_ font: String, size: CGFloat) -> NSFont {
    switch font {
    case "mono":
        return NSFont.monospacedSystemFont(ofSize: size, weight: .regular)
    case "serif":
        let base = NSFont.systemFont(ofSize: size)
        if let d = base.fontDescriptor.withDesign(.serif), let f = NSFont(descriptor: d, size: size) { return f }
        return base
    default:
        return NSFont.systemFont(ofSize: size)
    }
}

enum Platform {
    /// Sends an action to the first responder (the focused text view, or the
    /// document's window). Beeps if nothing took it.
    @MainActor
    @discardableResult
    static func send(_ action: Selector) -> Bool {
        let handled = NSApp.sendAction(action, to: nil, from: nil)
        if !handled { NSSound.beep() }
        return handled
    }

    /// Opens the Settings window.
    @MainActor
    static func openSettings() {
        _ = NSApp.sendAction(Selector(("showSettingsWindow:")), to: nil, from: nil)
        NSApp.activate()
    }

    /// A Finder-style icon for a file or a type.
    @MainActor
    static func icon(for url: URL) -> NSImage { NSWorkspace.shared.icon(forFile: url.path) }
}

/// Preferences, kept in UserDefaults (Settings window).
enum Prefs {
    static let showWelcome = "showWelcomeAtLaunch"
    static let presenterWindow = "usePresenterWindow"
    static let defaultZoom = "defaultZoom"

    static func register() {
        UserDefaults.standard.register(defaults: [
            showWelcome: true,
            presenterWindow: true,
            defaultZoom: 1.0,
        ])
    }
}

extension Notification.Name {
    /// A document window appeared (the Welcome window then closes).
    static let tinyDocumentOpened = Notification.Name("org.qdvc.tinybuero.documentOpened")
}
