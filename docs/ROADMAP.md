# Roadmap

| # | Item | Status |
| --- | --- | --- |
| 1 | Think through the open questions in the longpage and glidedeck concepts, including the file format | Done: [CONCEPT.md](CONCEPT.md), [formats/](formats/), [DECISIONS.md](DECISIONS.md) |
| 2 | ~~The phone-native equivalent of a spreadsheet~~ Replaced by flipfiles, a record viewer for structured data | Done: [formats/FLIPFILE.md](formats/FLIPFILE.md) |
| 3 | Branding: suite icon, app icons, document icons, wordmark | Fifth round done (sky blue and crimson): [branding/](../branding/). Android launcher and document icons are generated from it |
| 4 | Android app: open and view all types, read-only by default, with a lightweight editor | First version written: [android/](../android/). Not yet built or tried on a phone |
| 5 | macOS app: classic office-suite UI, excellent editing, read-only by default | Not started |

## Suggested order of work

1. **Build and try the Android app** on a phone, and fix what that turns up
   (the first version was written without access to Google's Maven
   repository, so it has not been compiled yet).
2. **Conformance corpus** (`conformance/`): input files plus expected block
   trees, canonical re-serialisations and sidecar bytes, covering the
   specifications' edge cases rather than only typical files. The Android
   core's unit tests are a start.
3. **Android, second round**: inserting images (writing the sidecar),
   presenter notes, restoring open documents after the app is closed, links
   between documents, and the macOS-side decisions that affect the formats.
4. **macOS app**: viewer and editor together, starting with longpages.
5. **Exports**: HTML for longpages and glidedecks, PDF, and CSV (with a
   byte-order mark, for Excel) for records.
