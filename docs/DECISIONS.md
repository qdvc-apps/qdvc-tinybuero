# Decision record

One line of status per decision, so it's easy to see what is settled.
**Accepted** means agreed; **Proposed** means recommended and awaiting
agreement; **Open** means a real choice is still to be made; **Dropped**
means decided against. Reasoning lives in [CONCEPT.md](CONCEPT.md), the
format specifications and [branding/README.md](../branding/README.md).

| # | Decision | Status | Where |
| --- | --- | --- | --- |
| D1 | Longpage (blue) and glidedeck (orange-red), with singular extensions | Accepted | CONCEPT §1 |
| D2 | Longpages and glidedecks share one base: Markdown (CommonMark + GFM extensions) with YAML front matter and block directives, rather than JSON | Accepted | CONCEPT §2, formats/COMMON |
| D3 | Opening a document never writes to it; untouched blocks are saved byte for byte; unknown content is preserved | Accepted | COMMON §6 |
| D4 | No timestamps or other auto-updated values in files | Accepted | COMMON §3 |
| D5 | Front matter is a YAML subset read with the 1.2 core schema; writers always quote strings | Accepted | COMMON §3 |
| D6 | Raw HTML is never rendered, only preserved | Accepted | COMMON §4.2 |
| D7 | Images live in one sidecar ZIP per document (`name.<ext>-images`), entries named `<uuid>.<ext>`, original names dropped, archive written reproducibly | Accepted (naming detail Proposed) | CONCEPT §2.5, COMMON §9 |
| D7a | ~~Embedded base64 attachments~~ | Dropped | |
| D8 | Glidedeck cards are layout-first with optional free boxes, on a 360 × 640 design area with bleed and anchors for taller screens | Accepted | GLIDEDECK §3 |
| D9 | Glide direction: horizontal by default, vertical as a deck option | Accepted | CONCEPT §3.2 |
| D10 | ~~A spreadsheet equivalent (stacksheet)~~ | Dropped | |
| D11 | Instead: a record viewer for structured data only (list, detail, table; Rolodex-like), read-only by default | Accepted | CONCEPT §4 |
| D12 | Record viewer name: flipfile (alternatives: tapfile, cardfile, leafbook, tapbase) | Open (recommend flipfile) | CONCEPT §4.4 |
| D13 | Record viewer colour: teal, chosen for distinctness under colour-vision deficiency (alternatives: purple, green) | Open (recommend teal) | CONCEPT §4.5 |
| D14 | Records file format: front matter + `fields` block + CSV `records` block, one record per line; plain `.csv` opens read-only | Proposed | CONCEPT §4.3 |
| D15 | Stored values are locale-independent; display follows the document or device language | Accepted | CONCEPT §4.3 |
| D16 | Read-only by default, with an explicit Edit/Done mode, save on Done, recovery drafts, and Save a copy for read-only sources | Accepted | CONCEPT §3.3 |
| D17 | Native UI per platform (Compose on Android, SwiftUI/AppKit on macOS) | Accepted | CONCEPT §5 |
| D18 | Shared logic: two native cores tested against one shared conformance corpus | Accepted | CONCEPT §5 |
| D19 | Repository: one monorepo, `qdvc-tinybuero` | Accepted | README |
| D20 | Identifiers: Android `qdvc.tinybuero.android.app`, macOS `org.qdvc.tinybuero.mac`, UTIs `org.qdvc.tinybuero.<type>` | Accepted | COMMON §7 |
| D21 | Suite app icon: concept A ("the tiny ü": a ü whose dots are the longpage and glidedeck colours), plain, dark or records-coloured bowl; or concept B ("the tiny Büro") | Open (recommend A) | branding/README |
| D22 | Document icons: one silhouette per type (tall page with "more below" chevron; stacked portrait cards; card file), so types differ in shape as well as colour | Proposed | branding/README |
