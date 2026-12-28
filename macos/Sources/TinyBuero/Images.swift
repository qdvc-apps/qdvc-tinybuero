import AppKit
import ImageIO
import SwiftUI
import TinyBueroCore
import UniformTypeIdentifiers

/// A document's images: the entries of its sidecar ZIP (COMMON §9), loaded
/// into memory (one document's images are a few megabytes once scaled).
@Observable
@MainActor
final class ImageStore {
    enum State { case none, loaded, missing, unreadable }

    private(set) var entries: [String: Data] = [:]
    private(set) var state: State = .none
    /// Bumped whenever the entries change, so views showing images redraw.
    private(set) var revision = 0
    @ObservationIgnored private var cache: [String: NSImage] = [:]

    /// Reads the sidecar next to `documentURL`, if there is one.
    func load(for documentURL: URL?) {
        cache = [:]
        guard let documentURL else {
            entries = [:]
            state = .none
            revision += 1
            return
        }
        let url = Sidecar.url(for: documentURL)
        if let data = try? Data(contentsOf: url) {
            if let read = try? Sidecar.read(data) {
                entries = read
                state = .loaded
            } else {
                entries = [:]
                state = .unreadable
            }
        } else {
            entries = [:]
            state = .missing
        }
        revision += 1
    }

    /// The image an `image:` source names, or nil (missing, or a format AppKit can't draw).
    func image(_ src: String) -> NSImage? {
        guard let entry = Sidecar.entryOf(src) else { return nil }
        if let hit = cache[entry] { return hit }
        guard let data = entries[entry], let image = NSImage(data: data) else { return nil }
        cache[entry] = image
        return image
    }

    /// Adds one image and rewrites the sidecar (to a temporary file, then
    /// replacing the old one, so an interrupted write can't damage it).
    func add(_ name: String, _ data: Data, documentURL: URL) throws {
        var next = entries
        next[name] = data
        try write(next, documentURL: documentURL)
    }

    /// Removes images; deletes the sidecar when none are left (COMMON §9.2).
    func remove(_ names: Set<String>, documentURL: URL) {
        var next = entries
        for n in names { next.removeValue(forKey: n) }
        try? write(next, documentURL: documentURL)
    }

    private func write(_ next: [String: Data], documentURL: URL) throws {
        let url = Sidecar.url(for: documentURL)
        let fm = FileManager.default
        if next.isEmpty {
            if fm.fileExists(atPath: url.path) { try fm.removeItem(at: url) }
        } else {
            let tmp = url.deletingLastPathComponent()
                .appendingPathComponent(".\(url.lastPathComponent).\(UUID().uuidString).tmp")
            try Sidecar.write(next).write(to: tmp)
            if fm.fileExists(atPath: url.path) {
                _ = try fm.replaceItemAt(url, withItemAt: tmp)
            } else {
                try fm.moveItem(at: tmp, to: url)
            }
        }
        entries = next
        cache = [:]
        state = next.isEmpty ? .none : .loaded
        revision += 1
    }
}

/// Getting an image ready for the sidecar (COMMON §9.4): turned upright,
/// stripped of metadata (including GPS location) by re-encoding, and scaled to
/// 2048 pixels on its long side. GIFs (which may be animated) and SVGs are
/// kept as they are.
enum ImageImport {
    struct Prepared {
        let data: Data
        let ext: String
    }

    enum Failure: LocalizedError {
        case unreadable
        var errorDescription: String? { "The file isn't an image TinyBüro can read." }
    }

    static func prepare(_ url: URL, maxPixels: Int = 2048) throws -> Prepared {
        let type = UTType(filenameExtension: url.pathExtension.lowercased())
        if type?.conforms(to: .svg) == true {
            return Prepared(data: try Data(contentsOf: url), ext: "svg")
        }
        guard let source = CGImageSourceCreateWithURL(url as CFURL, nil) else { throw Failure.unreadable }
        let sourceType = CGImageSourceGetType(source).map { $0 as String }
        if sourceType == UTType.gif.identifier {
            return Prepared(data: try Data(contentsOf: url), ext: "gif")
        }
        let options: [CFString: Any] = [
            kCGImageSourceCreateThumbnailFromImageAlways: true,
            kCGImageSourceCreateThumbnailWithTransform: true,
            kCGImageSourceShouldCacheImmediately: true,
            kCGImageSourceThumbnailMaxPixelSize: maxPixels,
        ]
        guard let image = CGImageSourceCreateThumbnailAtIndex(source, 0, options as CFDictionary) else {
            throw Failure.unreadable
        }
        let alpha = image.alphaInfo
        let opaque = alpha == .none || alpha == .noneSkipFirst || alpha == .noneSkipLast
        let png = sourceType == UTType.png.identifier || !opaque
        let outType = png ? UTType.png : UTType.jpeg
        let out = NSMutableData()
        guard let dest = CGImageDestinationCreateWithData(out as CFMutableData, outType.identifier as CFString, 1, nil) else {
            throw Failure.unreadable
        }
        let props: [CFString: Any] = png ? [:] : [kCGImageDestinationLossyCompressionQuality: 0.85]
        CGImageDestinationAddImage(dest, image, props as CFDictionary)
        guard CGImageDestinationFinalize(dest) else { throw Failure.unreadable }
        return Prepared(data: out as Data, ext: png ? "png" : "jpg")
    }
}
