import SwiftUI
import TinyBueroCore
import UniformTypeIdentifiers

// The document types (COMMON §7). Info.plist declares the same identifiers,
// exported for TinyBüro's own types and imported for Markdown.

extension UTType {
    static let longpage = UTType(exportedAs: "org.qdvc.tinybuero.longpage", conformingTo: .plainText)
    static let glidedeck = UTType(exportedAs: "org.qdvc.tinybuero.glidedeck", conformingTo: .plainText)
    static let flipfile = UTType(exportedAs: "org.qdvc.tinybuero.flipfile", conformingTo: .plainText)
    static let tinyImages = UTType(exportedAs: "org.qdvc.tinybuero.images", conformingTo: .zip)
    static let markdownText = UTType(importedAs: "net.daringfireball.markdown", conformingTo: .plainText)
}

/// The kind of a file, from the type the system gave it. Every document type
/// below reads every kind, so a file is shown correctly whichever document
/// group the system hands it to (longpages and glidedecks both conform to
/// Markdown, so the match isn't always the obvious one).
func docKind(for type: UTType, fallback: DocKind) -> DocKind {
    if type.conforms(to: .longpage) { return .longpage }
    if type.conforms(to: .glidedeck) { return .glidedeck }
    if type.conforms(to: .flipfile) { return .flipfile }
    if type.conforms(to: .commaSeparatedText) { return .csv }
    if type.conforms(to: .markdownText) { return .markdown }
    return fallback
}

/// What every TinyBüro document is: its text, which is the model (COMMON §6),
/// and its kind.
protocol TinyDocument: FileDocument {
    var text: String { get set }
    var kind: DocKind { get }
}

extension TinyDocument {
    static func readText(_ configuration: ReadConfiguration) throws -> String {
        guard let data = configuration.file.regularFileContents else {
            throw CocoaError(.fileReadCorruptFile)
        }
        return TextCodec.decode(data)
    }

    func fileWrapper(configuration: WriteConfiguration) throws -> FileWrapper {
        FileWrapper(regularFileWithContents: TextCodec.encode(text))
    }
}

/// A longpage, or a plain Markdown file shown as one.
struct LongpageFile: TinyDocument {
    static var readableContentTypes: [UTType] { [.longpage, .markdownText] }
    static var writableContentTypes: [UTType] { [.longpage, .markdownText] }

    var text: String
    var kind: DocKind

    init() {
        text = Templates.longpage("Untitled")
        kind = .longpage
    }

    init(configuration: ReadConfiguration) throws {
        text = try Self.readText(configuration)
        kind = docKind(for: configuration.contentType, fallback: .markdown)
    }
}

struct GlidedeckFile: TinyDocument {
    static var readableContentTypes: [UTType] { [.glidedeck] }
    static var writableContentTypes: [UTType] { [.glidedeck] }

    var text: String
    var kind: DocKind

    init() {
        text = Templates.glidedeck("Untitled")
        kind = .glidedeck
    }

    init(configuration: ReadConfiguration) throws {
        text = try Self.readText(configuration)
        kind = docKind(for: configuration.contentType, fallback: .glidedeck)
    }
}

struct FlipfileFile: TinyDocument {
    static var readableContentTypes: [UTType] { [.flipfile] }
    static var writableContentTypes: [UTType] { [.flipfile] }

    var text: String
    var kind: DocKind

    init() {
        text = Templates.flipfile("Untitled")
        kind = .flipfile
    }

    init(configuration: ReadConfiguration) throws {
        text = try Self.readText(configuration)
        kind = docKind(for: configuration.contentType, fallback: .flipfile)
    }
}

/// A plain CSV file: shown as a flipfile, never written (FLIPFILE.md §5).
struct CSVFile: TinyDocument {
    static var readableContentTypes: [UTType] { [.commaSeparatedText] }
    static var writableContentTypes: [UTType] { [] }

    var text: String
    var kind: DocKind { .csv }

    init() { text = "" }

    init(configuration: ReadConfiguration) throws {
        text = try Self.readText(configuration)
    }

    func fileWrapper(configuration: WriteConfiguration) throws -> FileWrapper {
        throw CocoaError(.fileWriteNoPermission)
    }
}
