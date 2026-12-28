# TinyBüro for macOS

The Mac app for [QDVC TinyBüro](../README.md): longpages, glidedecks and
flipfiles in one app that becomes whichever of the three a document needs,
the way LibreOffice does (D31). Swift, SwiftUI and AppKit, built with SwiftPM
and a build script, like the other
[QDVC Mac apps](https://github.com/qdvc-apps#native-macos-applications-swift)
([QDVC Progress](https://github.com/qdvc-apps/qdvc-progress-mac),
[QDVC Response Letter](https://github.com/qdvc-apps/qdvc-response-letter-mac)).

> **Status:** first version. It was written without a Swift toolchain at
> hand, so it has not been compiled yet. The format core is a line-for-line
> port of the Android core, whose tests pass, and carries the same tests
> (`swift test`). Expect a round of build fixes on the first
> `scripts/build-app.sh`.

## Requirements

- macOS 14 Sonoma or later.
- Xcode 16 or later (free from the Mac App Store); Xcode 26 or later for the
  Liquid Glass look. Full Xcode is needed, not just the Command Line Tools:
  from Xcode 27, SwiftUI's `@State` is a macro whose compiler plugin
  (SwiftUIMacros) ships only with Xcode, so a Command Line Tools or swift.org
  toolchain fails with "plugin for module 'SwiftUIMacros' not found".
- No paid Apple Developer account.

## Build and run

From this folder (`macos/`):

```sh
scripts/build-app.sh            # build "build/TinyBüro.app" (release)
scripts/build-app.sh --install  # …copy it to ~/Applications and register its document types
```

or from the top of the repository, `scripts/build-app.sh mac --install`.

The script is the one the other QDVC Mac apps use, and handles the two
traps they met (see
[the QDVC Progress log](https://github.com/qdvc-apps/qdvc-progress-mac/blob/main/ai-assistance-logs/2026-10-10-claude.md#5-user-request)):

- **Full Xcode.** When `xcode-select` points at the Command Line Tools, it
  builds with the newest Xcode installed (found with Spotlight and in
  `/Applications`), runs `xcrun swift` so Xcode's compiler wins over any
  other on `PATH`, and says which Xcode and macOS SDK it is using. An
  explicit `DEVELOPER_DIR` is respected.
- **Liquid Glass.** AppKit decides on Liquid Glass from the SDK version
  recorded in the executable's `LC_BUILD_VERSION`, and `swift build` records
  the deployment target there (`sdk 14.0`), so the app would keep the classic
  look whatever SDK built it. The script rewrites that field with
  `vtool -set-build-version` to the SDK it really used, before signing, and
  warns if that SDK predates Liquid Glass (older than 26). Check a build with
  `vtool -show-build "build/TinyBüro.app/Contents/MacOS/TinyBuero"`: `sdk`
  should be 26.0 or later.

The interface uses only standard controls (toolbar, sidebar, inspector,
grouped forms, materials) and no custom chrome, so it takes on Liquid Glass
by itself when built with SDK 26.

The app is ad-hoc signed ("Sign to Run Locally"), which is enough to run on
the Mac that built it. `--install` also registers it with Launch Services, so
Finder shows the document icons and offers TinyBüro under Open With straight
away.

To run or test from the command line, point the tools at Xcode the same way:

```sh
export DEVELOPER_DIR=/Applications/Xcode.app/Contents/Developer
swift run       # build and launch (debug, classic look)
swift test      # the format core's tests
```

The core (`TinyBueroCore`) has no AppKit or SwiftUI and its tests also run
with a Linux Swift toolchain.

## Using it

**Opening.** The Welcome window (⌘N, or Window › Welcome to TinyBüro) starts
a new longpage, glidedeck or flipfile (or press 1, 2 or 3), opens a document,
or picks up a recent one. Documents open like any Mac document: double-click
in Finder, File › Open, Open Recent, window tabs. TinyBüro also opens plain
Markdown (`.md`, as a longpage) and CSV files (read-only, as a flipfile).

**Read-only until Edit.** Every document opens for reading (CONCEPT §3.3):
text can be selected and copied, links followed, decks presented. **Edit**
in the toolbar (⇧⌘E) switches the window to editing: a bar in the type's
colour says so, with **Discard Changes…** and **Done**. While editing,
changes are saved as you go (macOS autosave, with File › Revert To and
versions); viewing never writes. **Done** saves and goes back to reading. New
documents open ready to edit. Files you can't write, CSV files and files from
a newer format version say why they're read-only; File › Duplicate makes an
editable copy.

**Longpages** read like a well-made web page: one column, the outline of
headings in the sidebar (click to jump), the document's own font family
(sans, serif or mono, D24). While editing:

- click a block to edit its Markdown in place; Escape, ⌘Return, or clicking
  another block finishes it;
- Insert (⇧⌘N, the toolbar's +, or the + under the last block) adds a
  paragraph, heading, list, checklist, quote, callout, table, code block,
  divider or image after the current block;
- drag a block onto another to move it, or use Arrange › Move Block Up/Down
  (⌥⌘↑/↓); the context menu has the same;
- Format (⌘B, ⌘I, ⌘K for a link, ⌃⌘1–3 for headings, ⇧⌘7/8/9 for lists,
  ⌘' for a quote) writes the Markdown for you; lists continue on Return.

**Glidedecks** work like a slide editor with a portrait canvas: card
thumbnails in the sidebar, the card on a grey stage (←/→ to move between
cards), presenter notes under it (View › Show Presenter Notes). While
editing, the card's Markdown sits beside it with a live preview, with its
layout and background; drag thumbnails to reorder. **Play** (⌥⌘P) presents
full screen: arrows, Space or a click to go on, the left fifth or ← to go
back, Escape to stop. With a second display, the deck goes there and a
presenter window with the next card, the notes and a clock stays on this
Mac (Settings › Presenting).

**Flipfiles** look like Contacts: records down the sidebar, grouped and
searchable, and the chosen record as a card, label on the left and value on
the right. Phone numbers, e-mail addresses and links are links. The toolbar
switches to the **Table** underneath (click a column title to sort it on
this Mac only, D30; double-click a row to open it). While editing, each value
is a field that suits its type, Insert › New Record adds a record (with a new
UUID, D26), and the inspector's **Fields** section renames, retypes,
reorders, adds and removes fields.

**Inspector** (⌥⌘I): the document's settings, which live in its front matter
and change only while editing: title, font; for decks the glide direction,
transition and card numbers, and the current card's layout, background,
number and link name; for flipfiles the default sort and grouping. And facts
about the file.

**Markdown source** (View › Show Markdown Source, ⌥⌘U) shows the whole
document as text; while editing, it is editable, for anything the visual
editors don't cover.

**Images** (Insert › Image…) are turned upright, stripped of their metadata
(including GPS location), scaled to 2048 pixels on their long side and kept
in the document's sidecar ZIP (`trip.longpage-images`, COMMON §9), which is
written reproducibly. Images removed while editing are removed from the
sidecar on Done; File › Clean Up Images… removes any the document doesn't
use. Renaming or moving a document in TinyBüro takes its sidecar along.
A new document needs saving once before it can hold images.

## Code layout

| Path | Contents |
| --- | --- |
| `Package.swift` | SwiftPM manifest (no Xcode project) |
| `Sources/TinyBueroCore/` | The formats, Foundation only: text and line endings, front matter, directives, Markdown blocks and inlines, block edits, glidedeck cards, CSV and flipfiles (records and fields), the image sidecar ZIP. Every edit produces new text; untouched lines keep their exact characters (COMMON §6.2). A port of the Android core. |
| `Sources/TinyBuero/` | The SwiftUI/AppKit app: `TinyBueroApp` (scenes, delegate, settings), `Documents` (UTTypes and document types), `DocSession` (a window's state and edit mode), `Actions`, `DocumentWindow` (toolbar, banners, source view), `LongpageView`, `GlidedeckView` and `CardView`, `Presenter`, `FlipfileView`, `InspectorView`, `Commands` (the menu bar), `Welcome`, `Render` (Markdown to SwiftUI), `MarkdownEditor` (the NSTextView editor), `Images` |
| `Tests/TinyBueroCoreTests/` | The core's tests: the Android core's cases, plus schema changes and the sidecar ZIP |
| `Resources/` | `Info.plist` (bundle id `org.qdvc.tinybuero.mac`, the exported UTIs and the sidecar as a related item) and the app and document icons |
| `scripts/build-app.sh` | Builds with the newest Xcode, records the SDK for Liquid Glass, ad-hoc signs, installs |

The `.icns` files are generated by
[`branding/tools/build_branding.py`](../branding/tools/build_branding.py)
from the same artwork as the Android icons: the smiling ü for the app, and
the three document icons. The tiles follow Apple's icon template (an 824 px
tile with continuous corners and the template's shadow), as the sibling apps'
icons do. Don't edit them by hand.

## Cursed Knowledge

This project follows the
[QDVC Cursed Knowledge](https://github.com/qdvc-apps/qdvc-cursed-knowledge)
document. Reports of new platform gotchas met while building it go in
[`cursed-knowledge-reports/`](../cursed-knowledge-reports/).
