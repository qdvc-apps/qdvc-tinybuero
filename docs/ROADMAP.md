# Roadmap

| # | Item | Status |
| --- | --- | --- |
| 1 | Think through the open questions in the longpage and glidedeck concepts, including the file format | Done: [CONCEPT.md](CONCEPT.md), [formats/](formats/), [DECISIONS.md](DECISIONS.md) |
| 2 | ~~The phone-native equivalent of a spreadsheet~~ Replaced by a record viewer for structured data | Concept done (CONCEPT §4). Name and colour to confirm; format spec to follow |
| 3 | Branding: suite app icon, document icons, wordmark | First round done: [branding/](../branding/). Waiting on the choice of app icon concept, records name and colour |
| 4 | Android app: open and view all types, read-only by default, with a lightweight editor | Not started |
| 5 | macOS app: classic office-suite UI, excellent editing, read-only by default | Not started |

## Suggested order of work

1. **Finish item 3**: pick the app icon concept and records colour, then
   produce the platform assets (Android vector drawables for the adaptive
   icon, `.icns` files and an Icon Composer source for macOS).
2. **Records format spec** (`docs/formats/FLIPFILE.md` or whatever the name
   becomes), from the sketch in CONCEPT §4.3.
3. **Conformance corpus** (`conformance/`): input files plus expected block
   trees, canonical re-serialisations and sidecar bytes, covering the
   specifications' edge cases rather than only typical files.
4. **Android viewer**: open via "Open with", workspaces (folder grants, needed
   for image sidecars) and the system picker; render all types read-only;
   glidedeck presenting; records list, detail and table.
5. **Android editor**: longpage block editing first, then glidedeck flow
   content, then record forms.
6. **macOS app**: viewer and editor together, starting with longpages.
7. **Exports**: HTML for longpages and glidedecks, PDF, and CSV (with a
   byte-order mark, for Excel) for records.
