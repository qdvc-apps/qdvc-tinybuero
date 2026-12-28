import Foundation

/**
 A document's images, kept in one ZIP file beside it (COMMON §9):
 `trip.longpage` → `trip.longpage-images`, flat, one `<uuid>.<ext>` entry
 per image, written reproducibly so an unchanged set of images always gives
 the same bytes.
 */
public enum Sidecar {
    private static let entryPattern = "[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\\.(?:jpg|png|webp|gif|svg)"
    private static let entry = RX(entryPattern)
    private static let reference = RX("image:(" + entryPattern + ")")

    public static func isEntryName(_ name: String) -> Bool { entry.matches(name) }

    /// The entry an `image:` reference names, or nil for other sources.
    public static func entryOf(_ src: String) -> String? {
        src.hasPrefix("image:") ? String(src.dropFirst("image:".count)) : nil
    }

    /// Every sidecar entry a document's text refers to.
    public static func references(in text: String) -> Set<String> {
        Set(reference.findAll(text).map { $0.g(1) })
    }

    /// A fresh entry name for an image of the given extension.
    public static func newEntryName(ext: String) -> String { UUID().uuidString.lowercased() + "." + ext }

    /// Where a document's sidecar lives.
    public static func url(for documentURL: URL) -> URL {
        documentURL.deletingLastPathComponent().appendingPathComponent(DocKind.sidecarName(documentURL.lastPathComponent))
    }

    /**
     Which entries an editing session should remove when it is saved (COMMON
     §9.5): those referenced when the session began, or inserted during it,
     that are no longer referenced. Entries that were already unreferenced
     when the session began are kept.
     */
    public static func entriesToRemove(atStart: Set<String>, inserted: Set<String>, now: Set<String>,
                                       existing: Set<String>) -> Set<String> {
        atStart.union(inserted).subtracting(now).intersection(existing)
    }

    // MARK: - Reading

    public enum ZipError: Error {
        case notAZip
        case damaged
    }

    /// Entry name to bytes. Folders and anything nested are ignored.
    public static func read(_ data: Data) throws -> [String: Data] {
        let b = [UInt8](data)
        func u16(_ o: Int) -> Int { o + 1 < b.count ? Int(b[o]) | Int(b[o + 1]) << 8 : 0 }
        func u32(_ o: Int) -> Int {
            o + 3 < b.count ? Int(b[o]) | Int(b[o + 1]) << 8 | Int(b[o + 2]) << 16 | Int(b[o + 3]) << 24 : 0
        }
        // The end-of-central-directory record, searching back over a possible comment.
        guard b.count >= 22 else { throw ZipError.notAZip }
        var eocd = -1
        var p = b.count - 22
        while p >= Swift.max(0, b.count - 22 - 65_535) {
            if u32(p) == 0x0605_4b50 { eocd = p; break }
            p -= 1
        }
        guard eocd >= 0 else { throw ZipError.notAZip }
        let count = u16(eocd + 10)
        var cd = u32(eocd + 16)
        var out: [String: Data] = [:]
        for _ in 0..<count {
            guard u32(cd) == 0x0201_4b50 else { throw ZipError.damaged }
            let method = u16(cd + 10)
            let compressed = u32(cd + 20)
            let size = u32(cd + 24)
            let nameLen = u16(cd + 28)
            let extraLen = u16(cd + 30)
            let commentLen = u16(cd + 32)
            let local = u32(cd + 42)
            guard cd + 46 + nameLen <= b.count else { throw ZipError.damaged }
            let name = String(decoding: b[(cd + 46)..<(cd + 46 + nameLen)], as: UTF8.self)
            cd += 46 + nameLen + extraLen + commentLen
            guard !name.hasSuffix("/"), !name.contains("/"), u32(local) == 0x0403_4b50 else { continue }
            let start = local + 30 + u16(local + 26) + u16(local + 28)
            guard start + compressed <= b.count else { throw ZipError.damaged }
            let raw = Data(b[start..<(start + compressed)])
            switch method {
            case 0:
                out[name] = raw
            case 8:
                if let inflated = inflate(raw, expectedSize: size) { out[name] = inflated }
            default:
                continue
            }
        }
        return out
    }

    // MARK: - Writing

    /**
     A reproducible ZIP of `entries` (COMMON §9.4): entries in name order, a
     fixed 1980-01-01 timestamp, no extra fields and no comments. Photos are
     stored; SVG is deflated where the platform can (macOS), else stored.
     */
    public static func write(_ entries: [String: Data]) -> Data {
        var out = [UInt8]()
        var central = [UInt8]()
        func put16(_ v: Int, _ a: inout [UInt8]) { a.append(UInt8(v & 0xff)); a.append(UInt8((v >> 8) & 0xff)) }
        func put32(_ v: Int, _ a: inout [UInt8]) { put16(v & 0xffff, &a); put16((v >> 16) & 0xffff, &a) }
        let dosTime = 0
        let dosDate = (0 << 9) | (1 << 5) | 1 // 1980-01-01
        for name in entries.keys.sorted() {
            let data = entries[name]!
            let crc = crc32(data)
            var method = 0
            var payload = data
            if name.hasSuffix(".svg"), let deflated = deflate(data), deflated.count < data.count {
                method = 8
                payload = deflated
            }
            let nameBytes = Array(name.utf8)
            let offset = out.count
            // Local file header.
            put32(0x0403_4b50, &out); put16(20, &out); put16(0, &out); put16(method, &out)
            put16(dosTime, &out); put16(dosDate, &out); put32(Int(crc), &out)
            put32(payload.count, &out); put32(data.count, &out)
            put16(nameBytes.count, &out); put16(0, &out)
            out += nameBytes
            out += [UInt8](payload)
            // Central directory entry.
            put32(0x0201_4b50, &central); put16(20, &central); put16(20, &central); put16(0, &central)
            put16(method, &central); put16(dosTime, &central); put16(dosDate, &central); put32(Int(crc), &central)
            put32(payload.count, &central); put32(data.count, &central)
            put16(nameBytes.count, &central); put16(0, &central); put16(0, &central)
            put16(0, &central); put16(0, &central); put32(0, &central); put32(offset, &central)
            central += nameBytes
        }
        let cdOffset = out.count
        out += central
        // End of central directory.
        put32(0x0605_4b50, &out); put16(0, &out); put16(0, &out)
        put16(entries.count, &out); put16(entries.count, &out)
        put32(central.count, &out); put32(cdOffset, &out); put16(0, &out)
        return Data(out)
    }

    private static let crcTable: [UInt32] = (0..<256).map { n -> UInt32 in
        var c = UInt32(n)
        for _ in 0..<8 { c = (c & 1) != 0 ? 0xEDB8_8320 ^ (c >> 1) : c >> 1 }
        return c
    }

    public static func crc32(_ data: Data) -> UInt32 {
        var c: UInt32 = 0xFFFF_FFFF
        for byte in data { c = crcTable[Int((c ^ UInt32(byte)) & 0xff)] ^ (c >> 8) }
        return c ^ 0xFFFF_FFFF
    }

    // Raw DEFLATE (RFC 1951) through Foundation, which calls it "zlib".
    private static func inflate(_ data: Data, expectedSize: Int) -> Data? {
        #if canImport(Darwin)
        return try? (data as NSData).decompressed(using: .zlib) as Data
        #else
        return nil
        #endif
    }

    private static func deflate(_ data: Data) -> Data? {
        #if canImport(Darwin)
        return try? (data as NSData).compressed(using: .zlib) as Data
        #else
        return nil
        #endif
    }
}
