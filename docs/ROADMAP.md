# Roadmap

| # | Item | Status |
| --- | --- | --- |
| 1 | Think through the open questions in the longpage and glidedeck concepts, including the file format | Done: [CONCEPT.md](CONCEPT.md), [formats/](formats/), [DECISIONS.md](DECISIONS.md) |
| 2 | ~~The phone-native equivalent of a spreadsheet~~ Replaced by flipfiles, a record viewer for structured data | Done: [formats/FLIPFILE.md](formats/FLIPFILE.md) |
| 3 | Branding: suite icon, app icons, document icons, wordmark | Fifth round done (sky blue and crimson): [branding/](../branding/). Android launcher and document icons are generated from it |
| 4 | Android app: open and view all types, read-only by default, with a lightweight editor | First version written: [android/](../android/). Not yet built or tried on a phone |
| 5 | macOS app: classic office-suite UI, excellent editing, read-only by default | First version written: [macos/](../macos/). Not yet built |
| 6 | GNOME app: the macOS app ported to GTK 4 and libadwaita, as a Flatpak | First version written and run: [gtk4/](../gtk4/). Tested under Xvfb with GTK 4.14 and libadwaita 1.5; the Flatpak not yet built |

## Suggested order of work

1. **Build and try the apps** (the Android app on a phone, the Mac app with
   `scripts/build-app.sh mac --install`, the GNOME app with
   `scripts/build-app.sh gnome --install`), and fix what that turns up: the
   Android and Mac first versions were written without their toolchains at
   hand, and the GNOME app's Flatpak hasn't met the GNOME 50 runtime yet.
2. **Conformance corpus** (`conformance/`): input files plus expected block
   trees, canonical re-serialisations and sidecar bytes, covering the
   specifications' edge cases rather than only typical files. The Android
   core's unit tests are a start; the GNOME core runs ports of the Mac
   core's tests. Sidecar bytes first need the header fields pinned (D38).
3. **Android, second round**: inserting images (writing the sidecar),
   presenter notes, restoring open documents after the app is closed, links
   between documents, and the macOS-side decisions that affect the formats.
4. **macOS, second round**: Quick Look previews, printing, find in the
   rendered view, dragging images in, and a shared conformance run of the
   Swift and Kotlin cores.
5. **Exports**: HTML for longpages and glidedecks, PDF, and CSV (with a
   byte-order mark, for Excel) for records.
