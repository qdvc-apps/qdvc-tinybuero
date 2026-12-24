# Decision record

One line of status per decision, so it's easy to see what is settled.
**Accepted** means agreed; **Proposed** means recommended and awaiting
agreement; **Open** means a real choice is still to be made. Reasoning
lives in [CONCEPT.md](CONCEPT.md) and the format specifications.

| # | Decision | Status | Where |
| --- | --- | --- | --- |
| D1 | Three document types: longpage (blue), glidedeck (orange-red) and a spreadsheet equivalent (green), with singular extensions | Accepted | CONCEPT §1 |
| D2 | All three formats share one base: Markdown (CommonMark + GFM extensions) with YAML front matter and block directives ("TinyBüro Markdown"), rather than JSON | Proposed | CONCEPT §2, formats/COMMON |
| D3 | Opening a document never writes to it; untouched blocks are saved byte for byte; unknown content is preserved | Proposed | COMMON §6 |
| D4 | No timestamps or other auto-updated values in files | Proposed | COMMON §3 |
| D5 | Front matter is a YAML subset read with the 1.2 core schema; writers always quote strings | Proposed | COMMON §3 |
| D6 | Raw HTML is never rendered, only preserved | Proposed | COMMON §4.2 |
| D7 | Images: embedded base64 attachments at the end of the file **and** relative image files are both supported; which is the default, and whether to offer embed/extract commands | Open (recommend embedded by default) | CONCEPT §2.5, COMMON §5.5 |
| D8 | Glidedeck cards are layout-first with optional free boxes, on a 360 × 640 design area with bleed and anchors for taller screens | Proposed | GLIDEDECK §3 |
| D9 | Glide direction: horizontal by default, vertical as a deck option | Open (recommend horizontal) | CONCEPT §3.2 |
| D10 | The spreadsheet equivalent is a vertical stack of small named grids, calc lines, charts and notes, with a records view for header-row grids | Proposed | CONCEPT §4 |
| D11 | Its name: `stacksheet` (alternatives: tallystack, foldsheet, pocketgrid) | Open (recommend stacksheet) | CONCEPT §4.5 |
| D12 | Numbers, dates and formulas are stored locale-independently; display follows the document or device language | Proposed | STACKSHEET §3.3, §4 |
| D13 | Computed values are never stored in the file | Proposed | STACKSHEET §3.3 |
| D14 | Read-only by default, with an explicit Edit/Done mode, save on Done, recovery drafts, and Save a copy for read-only sources | Proposed | CONCEPT §3.3 |
| D15 | Native UI per platform (Compose on Android, SwiftUI/AppKit on macOS) | Proposed | CONCEPT §5 |
| D16 | Shared logic: two native cores tested against one shared conformance corpus, or one Kotlin Multiplatform core | Open (recommend two cores + corpus) | CONCEPT §5 |
| D17 | Repository: one monorepo, `qdvc-tinybuero`, holding docs, examples, conformance tests and both apps | Proposed | README |
| D18 | Identifiers: Android `qdvc.tinybuero.android.app`, macOS `org.qdvc.tinybuero.mac`, UTIs `org.qdvc.tinybuero.<type>` | Proposed | COMMON §7 |
