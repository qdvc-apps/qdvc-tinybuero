# Roadmap

| # | Item | Status |
| --- | --- | --- |
| 1 | Think through the open questions in the longpage and glidedeck concepts, including the file format | Draft done: [CONCEPT.md](CONCEPT.md), [formats/](formats/), [DECISIONS.md](DECISIONS.md). Waiting on the Open decisions |
| 2 | Work out the phone-native equivalent of a spreadsheet, and its name | Draft done: CONCEPT §4, [formats/STACKSHEET.md](formats/STACKSHEET.md). Name to confirm |
| 3 | Branding: app icon, document icons (blue longpage, orange-red glidedeck, green stacksheet) | Not started |
| 4 | Android app: open and view all three types, read-only by default, with a lightweight editor | Not started |
| 5 | macOS app: classic office-suite UI, excellent editing, read-only by default | Not started |

## Suggested order of work after item 3

1. **Conformance corpus** (`conformance/`): input files plus expected block
   trees, canonical re-serialisations and computed values, covering the
   specifications' edge cases rather than only typical files.
2. **Android viewer**: open via "Open with" and the system file picker,
   render all three types read-only, glidedeck presenting.
3. **Android editor**: longpage block editing first, then glidedeck flow
   content, then stacksheet cells and calc lines.
4. **macOS app**: viewer and editor together, starting with longpages.
5. **Exports**: HTML first (all types), then PDF, then `.xlsx` for
   stacksheets.
