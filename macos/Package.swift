// swift-tools-version: 5.10
//
// QDVC TinyBüro for macOS — longpages, glidedecks and flipfiles in one app
// that becomes whichever of the three a document needs (D31). Documents are
// plain UTF-8 text files (docs/formats/), designed to be tracked with Git.
//
// Build:   swift build            (or open this folder in Xcode)
// Test:    swift test
// Bundle:  scripts/build-app.sh   (ad-hoc signed .app, no Apple account needed)

import PackageDescription

var products: [Product] = [
    .library(name: "TinyBueroCore", targets: ["TinyBueroCore"]),
]
var targets: [Target] = [
    // The formats: Foundation only, no AppKit/SwiftUI, unit-testable. A port
    // of the Android core (android/app/.../core), with the same tests.
    .target(name: "TinyBueroCore"),
    .testTarget(
        name: "TinyBueroCoreTests",
        dependencies: ["TinyBueroCore"]
    ),
]

#if os(macOS)
// The SwiftUI/AppKit front-end. Declared on macOS only, so the core and its
// tests also build with a Linux Swift toolchain.
products.insert(.executable(name: "TinyBuero", targets: ["TinyBuero"]), at: 0)
targets.insert(.executableTarget(name: "TinyBuero", dependencies: ["TinyBueroCore"]), at: 1)
#endif

let package = Package(
    name: "TinyBuero",
    platforms: [.macOS(.v14)],
    products: products,
    targets: targets
)
