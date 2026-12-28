# TinyBüro: product concept

Status: draft for discussion (roadmap items 1 and 2, revised after the
first round of feedback). Decisions are tracked
one by one in [DECISIONS.md](DECISIONS.md); this document explains the
thinking behind them.

TinyBüro is an office suite reimagined for the phone. It keeps what people
actually use an office suite for (writing, presenting and keeping lists of
things) but drops the assumption that the output is a sheet of A4 paper, a
16:9 projector or an endless grid. Each type is shaped by the medium it will
mostly be used on: a narrow, tall, touch-driven screen.

| Classic | TinyBüro | Extension | Colour | Shape on a phone |
| --- | --- | --- | --- | --- |
| Word processor document | **longpage** | `.longpage` | sky blue | One page that grows downwards, like a well-styled web page |
| Slide deck | **glidedeck** | `.glidedeck` | crimson | Full-screen vertical cards you glide through |
| (none: structured data) | **flipfile** | `.flipfile` | deep navy-violet | A tappable list of records, each opening to show all its fields, like a card file; the table underneath is one tap away |

There is deliberately **no spreadsheet equivalent** (decided after the first
round of discussion). Structured data gets its own phone-native type instead
(§4).

Where umlauts are risky (repository name, app IDs, file names, code
identifiers) the name is written `tinybuero`.

## 1. Principles that apply to every type

1. **Read first, edit on purpose.** Every document opens read-only. Editing
   is a mode you enter deliberately and leave visibly (see §3.3).
2. **Opening a file never changes it.** Not the line endings, not the key
   order, not a "last opened" timestamp. A file that has only been viewed is
   byte-for-byte what it was. This matters for Git, for sync services and for
   trust.
3. **One document, one plaintext file**, plus at most one sidecar ZIP for
   its images (§2.5). The text is UTF-8, readable in any text editor and
   sensible in a Git diff, and opens fine even without the sidecar.
4. **One grammar for the whole suite.** Longpages and glidedecks are
   Markdown with YAML front matter and a small set of "directive" blocks
   (§2); records files reuse the same front matter, directive syntax and
   image sidecar around a CSV table (§4.4). A paragraph is written the same
   way in a longpage or on a glidedeck card, and one parser serves the
   whole suite.
5. **Phone-first, not phone-only.** The macOS app is a first-class editor.
   But a document that looks good on a phone is the target, and the desktop
   shows a faithful preview of the phone rendering.
6. **Constrained styling.** Documents choose from themes and semantic
   colours, not arbitrary CSS or fonts. That keeps them legible in dark mode
   and on any screen size, and keeps the files small and diffable.

## 2. The file format question: JSON, Markdown or something else?

### 2.1 The candidates

| Option | Readable as text | Diffs well | Round-trips losslessly | Rich structure | Notes |
| --- | --- | --- | --- | --- | --- |
| JSON block tree (Notion, Editor.js, Gutenberg's data model) | Poor: text is escaped into strings, `\n` inside values | Poor for prose (a paragraph is one long escaped string), fine for structure | Easy | Easy | Universal parsers; hand-editing is unpleasant |
| YAML block tree | Moderate | Moderate | Easy-ish | Easy | Indentation-sensitive; YAML 1.1 type guessing (`no` becomes `false`) |
| Plain Markdown | Excellent | Excellent for prose | **Hard**: many ways to write the same thing | Weak: no captions, callouts, card layouts, grids | Renders on GitHub if named `.md` |
| **Markdown + YAML front matter + directives** | Excellent | Excellent for prose, good for structure if every attribute set sits on one line | Achievable with the rules in §2.3 | Good, via directives | Same family as MyST, Docusaurus admonitions, `remark-directive`, Marp |
| Something new (a custom line format) | Whatever we make it | Whatever we make it | Easy | Easy | No ecosystem, no editor support, no syntax highlighting |

### 2.2 Decision: one Markdown dialect for longpages and glidedecks

Use **TinyBüro Markdown**: CommonMark plus the GitHub-flavoured extensions
(tables, task lists, strikethrough, autolinks), YAML front matter, and the
generic directive syntax (`:::name{attrs}` … `:::` for containers,
`::name{attrs}` for single-line leaf blocks). The full rules are in
[formats/COMMON.md](formats/COMMON.md).

Why this is right for longpages is fairly clear: a longpage *is* a
document of headings, paragraphs, lists and tables, which is exactly what
Markdown describes, and prose diffs are the main thing a Git user reads.

Your worry about glidedecks is the right one to have: once elements carry
positions, sizes and layers, Markdown's advantage can evaporate. It
evaporates only if layout data gets tangled into the text. The rule that
keeps it from tangling is: **every set of attributes sits on one line,
attached to the block it describes.** Moving a box changes one line:

```diff
-:::box{x=24 y=400 w=312 h=120}
+:::box{x=24 y=360 w=312 h=120}
```

and changing its text changes only the text lines. JSON would produce the
same one-line diff for the move, but a worse diff for the text. In other
words, the structured parts diff about as well as JSON and the prose parts
diff much better. Two further design choices make this hold:

- **Layout-first cards** (§3.2). Most cards use a named layout (`title`,
  `content`, `statement`, `hero`) and flow their content, so most cards have
  no coordinates at all. Free positioning is the exception, not the rule,
  which is also what makes decks survive different phone aspect ratios.
- **No deep nesting.** Directives may contain Markdown but, in v1, not other
  containers (except a card's boxes and notes, which are one level). If a
  future feature needs deep trees (grouped shapes, animation timelines),
  that is the moment to reconsider, and the version marker in the front
  matter (`tinybuero: glidedeck/1`) lets a v2 change course.

Where JSON would genuinely win: arbitrary vector shapes, animation
keyframes, or anything with cross-references between many elements. None of
those are in scope for a phone-first deck.

### 2.3 The hard part of Markdown: lossless round trips

The real risk with Markdown is not diff readability; it is the editor
rewriting a file the user wrote by hand. `*a*` and `_a_` mean the same
thing, as do `-` and `*` bullets, so a naive parse-then-serialise cycle
reformats everything. Three rules address this (detailed in COMMON.md §6):

1. **Canonical style for new content.** Anything TinyBüro creates is
   written one fixed way (ATX headings, `-` bullets, `**strong**`, unpadded
   tables, one blank line between blocks).
2. **Untouched blocks keep their bytes.** The parser keeps each block's
   source span. On save, a block the user didn't edit is written back exactly
   as it was read, so editing one paragraph in a hand-written file produces a
   one-paragraph diff.
3. **Unknown things survive.** Unknown front-matter keys, unknown
   directives and raw HTML are preserved verbatim and shown as an
   "unsupported block" placeholder, never dropped.

Two smaller Git-friendly choices follow from the same thinking:

- **No timestamps written into the file** (no `modified:` key). Git and the
  file system already know, and an auto-updated timestamp turns every save
  into a merge conflict.
- **Tables are written unpadded** (`| a | b |`, not aligned columns), so
  changing one cell changes one line instead of re-padding the whole table.

### 2.4 The extension and GitHub

Because the files are Markdown, a `.gitattributes` line gives them Markdown
syntax highlighting on GitHub and Markdown-aware diff hunk headers locally:

```gitattributes
*.longpage   text eol=lf diff=markdown linguist-language=Markdown
*.glidedeck  text eol=lf diff=markdown linguist-language=Markdown
```

GitHub will highlight them but not render them as pages, since rendering
goes by the file extension. That's an acceptable trade for the distinct
extensions; renaming a longpage to `.md` gives a readable rendering
anywhere, which is a nice escape hatch. A plain `.md` file can be opened as a
longpage too (it simply has no front matter).

### 2.5 Images: one sidecar ZIP per document (decided)

Images go into a single **sidecar ZIP** next to the document, with internal
UUID-based names; original file names are not kept. The full rules are in
[formats/COMMON.md §9](formats/COMMON.md#9-images-the-sidecar-file). The
points that shaped them:

- **Name: `report.longpage-images`, not `report.longpage.zip`.** macOS's
  sandbox lets an app open a file the user didn't pick only if it has the
  same name as the picked file with a different extension ("related items").
  The QDVC Mac apps aren't sandboxed today (they are signed ad hoc), but this
  keeps the door open at no cost, and the sidecar sorts right after its
  document. It is still an ordinary ZIP that any unzip tool opens.
- **Entries are `<uuid>.<ext>`**, flat, nothing else in the archive. The
  document's `image:` references are the manifest.
- **Reproducible archives.** The sidecar is rewritten only when the set of
  images changes, with sorted entries, a fixed timestamp and stored
  (uncompressed) photos, so re-saving a document never produces a spurious
  binary change in Git or a sync service.
- **Privacy.** Location and other metadata are stripped from photos on
  insertion, and photos are scaled to 2048 px on the long edge by default.
- **The Android catch.** Opening a file through "Open with" or the system
  picker grants access to that one file, not to the sidecar beside it.
  Images then need folder access (a workspace grant); the app shows the text
  at once and offers "Show images: allow access to this folder". Editing
  images in such a document needs the same grant. This is a platform limit,
  not a choice, and is worth knowing before step 4.
- **Sharing** a document from TinyBüro shares both files.

## 3. Ambiguities in the two defined types

### 3.1 Longpages

- **Which blocks in v1?** Headings 1–4 (5 and 6 are allowed but discouraged
  on a phone), paragraphs, bulleted, numbered and task lists, block quotes,
  code blocks, tables, images with optional captions, horizontal rules, and
  callouts (note, tip, warning, danger). Later: footnotes, maths,
  collapsible sections, a table of contents block.
- **What does "web page style" mean in practice?** A single readable column
  (about 70 characters at most on wide screens, edge to edge with comfortable
  margins on phones), GitHub/Bootstrap-like type scale, heading anchors, and
  tables that scroll sideways inside themselves rather than squashing.
- **Tables on a phone.** Wide tables are the weak point of every phone
  document. v1: horizontal scroll inside the table, first column sticky.
  Possible later option per table: "show as cards" (each row becomes a small
  card, using the header row as labels).
- **Theming.** A short list of themes, chosen in front matter, each with a
  light and dark palette. No per-paragraph fonts or colours; colour is
  available through callouts and semantic highlights.
- **Links between documents.** Relative links (`[contacts](club.flipfile)`,
  `[see](notes.longpage#costs)`) open in TinyBüro. Heading anchors use GitHub's
  slug rules so the same links also work if a file is renamed to `.md`.
- **Exports.** HTML (natural fit), PDF (paginated for printing, with print
  styling), and plain Markdown. Word export can come later.

### 3.2 Glidedecks

- **Aspect ratio is the big one.** Phones range from 9:16 to beyond 9:21,
  foldables are nearly square, and tablets are 3:4. Absolute positioning on a
  fixed canvas breaks across these. Proposal: every card has a **design
  area** of 360 × 640 logical units (9:16) that is always fully visible. On a
  taller screen the card grows and the extra height is **bleed**: the
  background extends into it, and content is anchored to the top, middle or
  bottom of the card according to the layout. On a wider screen (tablet,
  desktop window, a TV when casting) the card is shown at 9:16 with the
  background extended sideways or a neutral surround.
- **Layouts before boxes.** Most cards use a layout and flowing content.
  v1 layouts: `title`, `content`, `statement` (one big sentence or number),
  `hero` (full-bleed picture with text at the bottom), `blank`. Free-placed
  boxes (`:::box{x= y= w= h=}`) are available on any layout for the cases that
  need them.
- **Which way do you glide?** Onboarding screens and the deck metaphor
  suggest **horizontal** swipes (with tap zones on the left and right edges,
  as in Stories). Vertical swiping (TikTok/Reels) feels natural on phones too
  but fights with scrolling inside a card that has overflowing content.
  Recommendation: horizontal, with a deck-level option for vertical. Cards
  never scroll internally when presenting; overflow is flagged in the editor.
- **Fonts (open, D24).** A card has a fixed design area, so whether its
  text fits depends on the font. If each platform uses its own system font
  (Roboto on Android, San Francisco on the Mac), a card that fits on the Mac
  can overflow on a phone, and longpages look different on each. Bundling a
  small set of open-licence fonts with both apps makes documents look and
  fit the same everywhere, at the cost of app size and a less native look.
- **Card numbers.** Deck-level switch (`card-numbers: true`), format `3` or
  `3 / 12`, bottom right, hidden on title cards by default, with a per-card
  override (`number=false`).
- **Speaker notes.** Yes, per card (`:::notes`). Shown on the Mac when
  presenting and on the phone in a "presenter" view.
- **Presenting from a phone.** Full screen, immersive mode, screen kept on.
  Casting to a 16:9 display shows the vertical card in the middle; the
  presenter view stays on the phone.
- **Transitions.** One deck-wide transition (glide, fade, none). Per-element
  animations are out of scope for v1.
- **Exports.** PDF with one 9:16 page per card, PNG per card (good for
  sharing a card to social media, which is natively 9:16), and HTML.

### 3.3 Read-only by default, in detail

The behaviour, shared by both apps:

1. Opening any document shows it in **view mode**. Text can be selected
   and copied, links followed, tables scrolled, but nothing can change.
   Creating a new document is the only time a document opens in edit mode.
2. **Edit** is an explicit button in the top bar (Android) or toolbar
   (macOS), not a double tap, a long press or a floating button in the thumb
   zone, all of which are easy to trigger by accident.
3. Edit mode is **visibly different**: the top bar takes the document
   type's colour and shows "Editing" with a **Done** button. The block
   editor's handles and insertion points appear only in this mode.
4. **Done** saves and returns to view mode. System Back on Android also
   saves and returns to view mode (it never discards silently). **Discard
   changes** sits in the overflow menu and asks for confirmation.
5. While editing, the app keeps a crash-recovery draft in its private
   storage. The document file itself is written on Done (and on leaving the
   app), so a Git working tree sees one change per editing session, not one
   per keystroke.
6. Files the app can't write (opened from a read-only source, such as an
   email attachment) show **Save a copy** instead of Edit.
7. If the file changes on disk while it's open (sync, `git pull`): in view
   mode it reloads quietly; in edit mode the user is asked which version to
   keep.
8. Optional setting: return to view mode automatically after the app has
   been in the background for a while.

On macOS the same model fits inside the familiar document-window life
cycle: windows open in view mode, the toolbar has an Edit/Done toggle, and
autosaving (the macOS norm) only happens while a window is in edit mode.

## 4. Structured data: the record viewer

### 4.1 What it is (decided)

No spreadsheet equivalent. Instead, a type **exclusively for structured
data**: rows are records, columns are attributes. It is optimised for
looking things up and keeping them up to date on a phone, like a Rolodex or
card file:

- **List**: every record as one tappable row (a title and a subtitle).
- **Detail**: tap a record to see all of its attributes, labelled, one
  under the other.
- **Table**: the underlying grid, for when you want to see everything at
  once.

It is neither a spreadsheet (no formulas, no free-form 2D canvas) nor a
database (no relations, queries or forms designer): one flat table, shown
the way a phone wants to show it.

### 4.2 How it behaves

- **List view** (the default when opening): search box at the top; rows
  sorted by the title field, with an A–Z fast-scroll index on the right as
  in a phone's contacts; optional grouping by one field (for example by
  Category). A row shows the title field, the subtitle field and, if the
  table has an image field, a thumbnail.
- **Detail view**: every field with its label. Empty fields are hidden in
  view mode. Field types make values useful: phone numbers dial, email
  addresses compose, URLs open, addresses open in maps, dates show in the
  local format. Swipe left and right to move to the neighbouring records,
  in list order (this is the card-file flip).
- **Table view**: the raw grid, with a sticky header row and sticky first
  column, scrolling both ways. A toggle in the top bar switches between list
  and table; the table is also where column order and widths are seen.
- **Editing**: read-only by default, like every TinyBüro type. In edit
  mode, the detail view turns into a form (one input per field, with the
  right keyboard for each type) and the list gets "Add record" and swipe to
  delete. Fields themselves (adding, renaming, retyping) are edited in a
  separate "Fields" screen, mainly a desktop job.
- **On the Mac**: a classic three-pane layout (list, detail, and an
  inspector), plus the full table as an alternative view, closer to Apple's
  Contacts than to Numbers.

### 4.3 File format sketch

To be specified once the name is settled. The proposal:

```text
---
tinybuero: "flipfile/1"
title: "Club members"
sort: "Name"
group: "Team"
---

:::fields
Name type=text role=title
Team type=choice options="Juniors,Seniors,Masters" role=subtitle
Phone type=phone
Email type=email
Joined type=date
Photo type=image
Notes type=longtext
:::

:::records
Name,Team,Phone,Email,Joined,Photo,Notes
Ada Lovelace,Seniors,+61 400 000 001,ada@example.org,2024-03-02,image:0b9a7c64-2f4e-4d1a-9c3b-5e8f1a2d6c70.jpg,Captain
Grace Hopper,Masters,+61 400 000 002,grace@example.org,2025-11-19,,
:::
```

- **Front matter** as in COMMON.md §3. The table's own settings (sort,
  grouping) live there.
- **`fields`**: one line per field, in column order: the name (quoted if
  it contains spaces) and directive-style attributes. Types: `text`,
  `longtext`, `number`, `currency`, `date`, `time`, `boolean`, `choice`,
  `phone`, `email`, `url`, `address`, `image`. Roles: `title`, `subtitle`.
- **`records`**: CSV per RFC 4180 with a header row matching the field
  names. **One record per line**, so a Git diff of an edit is one changed
  line, an added record is one added line, and the table is readable in any
  text editor.
- **Values are stored locale-independently**: ISO dates (`2024-03-02`), `.`
  as the decimal point, `true`/`false`. A German user sees `02.03.2024` and
  `1.234,50 €`; the file says `2024-03-02` and `1234.5`.
- **Images** use the same sidecar as the other types
  (`club.flipfile-images`).
- **Why not Markdown tables or YAML records?** A Markdown table can't hold
  multi-line notes and diffs badly once cells contain pipes; YAML records
  diff well field by field but stop looking like a table. CSV keeps "the
  table underneath" literally true, and every tool on earth can read it.

Two format questions have no sensible default and are open (D25, D26):

- **Line breaks inside a value** (a multi-line note). Real CSV line breaks
  (quoted, per RFC 4180) keep the table plain CSV that any tool reads, but
  one record can then span several lines, so a diff no longer shows one
  record per line. Escaping them as `\n` keeps one record per line, at the
  cost of other tools showing a literal `\n`.
- **Record identity.** Without an ID, a record is known only by its
  position and contents, so links to a record and Git merges of two edits
  to the same record are fragile. A stable ID column (a short random ID,
  hidden in the app) fixes both, at the cost of a column of noise in the
  file and in other tools.

The app keeps **view state on the device**, never in the file: changing
the sort order, switching between list and table, or the last card viewed
in a glidedeck never writes to the document (opening never writes, §1).
The `sort` and `group` keys in a flipfile are the author's defaults, changed
only in edit mode (D30).

**Plain CSV files** open too: any `.csv` opens in the record viewer
read-only, with the first row as field names, every field as text and the
first column as the title. "Save as records file" adds the `fields` block
(and guesses types, for the user to confirm). That gives TinyBüro a useful
job on day one with data people already have.

### 4.4 Name: flipfile (decided)

The suite's pattern is "how you move through it" plus a classic container:
long + page (you scroll), glide + deck (you swipe), flip + file (you flip
through a card file, the way you would a Rolodex). The extension is
`.flipfile`, singular like the others: one flipfile is one card file.

The alternatives considered were tapfile, cardfile, leafbook and tapbase.

### 4.5 Colour: deep navy-violet `#180052` (decided)

The flipfile colour is the same deep navy-violet as the bowl of the suite's
"ü" mark, which makes it the suite's brand ink as well. It replaces both
the near-black ink of the first round and the teal proposed for records.

It also holds up well for colour-blind users, because it differs from the
other two colours in lightness and not only in hue.

The longpage and glidedeck colours were later moved away from Microsoft
Office's blue and orange, to **sky blue `#0B9BE0`** and **crimson
`#DC143C`**. That made the trio more distinct still. Smallest colour
difference (CIEDE2000) between any two of the three, under simulated
colour-vision deficiency (Machado et al., 2009):

| Trio | Typical vision | Protanopia | Deuteranopia | Tritanopia |
| --- | --- | --- | --- | --- |
| **Sky blue, crimson, navy-violet** (current) | 45 | 42 | 41 | 50 |
| Blue `#2563EB`, orange-red `#E4572E`, navy-violet (round 3) | 33 | 34 | 30 | 35 |
| Blue, orange-red, teal `#0D9488` (round 1) | 38 | 22 | 24 | 14 |
| Blue, orange-red, purple `#7C3AED` (rejected) | 15 | 5 | 0.5 | 19 |

(Sky blue is kept slightly deeper than the classic `#87CEEB` so white details
on it keep the 3:1 contrast that graphics need; it measures 3.1:1.)

The trade-off is dark mode: a very dark icon could vanish on a dark
background. The flipfile icon avoids that by being mostly white cards with
navy-violet hardware, and in the app the colour gets a lighter "on dark"
variant (`#9C86F0`) for text and accents on dark surfaces.

### 4.6 What stays out

Formulas and calculated fields, relations between tables, multiple tables
per file, views saved as separate objects, and import from spreadsheets
beyond CSV. A calculated field (for example "age from birthday") is the
most likely later addition.

## 5. Architecture direction (for roadmap items 4 and 5)

Not decided yet, but it shapes the formats, so here is the current
thinking.

- **Native UI on each platform**: Kotlin + Jetpack Compose on Android
  (following the [QDVC Android app specification](https://github.com/qdvc-apps/qdvc-android-app-specification)
  where it applies), Swift + SwiftUI/AppKit on macOS (following the sibling
  Mac apps, built with SwiftPM and a build script).
- **One specification, two cores, one shared test corpus.** The format
  parsers/serialisers and the image sidecar handling are written once per platform
  in a UI-free core module, and both are tested against the same
  `conformance/` folder of input files with expected outputs (parsed block
  tree as JSON, canonical re-serialisation, sidecar bytes). This is
  how the other QDVC Mac/Linux pairs share a format, and it avoids
  introducing Kotlin Multiplatform's toolchain into the Mac build. With the
  spreadsheet gone, there is no formula engine to write twice, which makes
  this option clearly cheaper.
- **Alternative**: Kotlin Multiplatform for the core, consumed by the Mac
  app as an XCFramework. One implementation, but a heavier build on the Mac
  side, and a new toolchain for the QDVC family.
- **Native rendering** (Compose / SwiftUI) rather than a shared WebView.
  A WebView would make the two platforms look identical for free, but makes
  block editing, accessibility and performance harder. HTML is kept as an
  export target, produced by the core.
- **The conformance corpus must cover the format's definition, not just
  typical samples** (lesson from the cursed knowledge entry "Parser rules
  inferred from typical samples instead of the format's definition"): the
  CommonMark spec examples, RFC 4180 CSV edge cases, YAML type-guessing
  traps, CRLF input, a BOM, missing final newline, and unknown directives.

## 6. Traps to watch for later

Known from the QDVC [cursed knowledge](https://github.com/qdvc-apps/qdvc-cursed-knowledge)
and relevant here:

- Android SAF: no fabricated tree URIs; rename gives a new document ID; IDs
  leak paths; reads and writes off the main thread, with `"wt"` to truncate.
- Android "Open with" for custom extensions: file managers often hand over
  `application/octet-stream` with a `content://` URI whose path has no
  extension, so `pathPattern` matching is unreliable. Plan to accept
  `*/*`-ish VIEW intents and check the display name (`OpenableColumns`)
  ourselves. Not yet in the cursed knowledge document, so worth a report if
  it bites.
- Compose: insets with one owner per edge, IME handling under edge-to-edge,
  `AnimatedContent` size transforms, scroll state across tabs.
- Android: single-file grants from "Open with" don't extend to the image
  sidecar (§2.5); expect to need a workspace (folder) grant for images.
- macOS: register the document types as exported UTIs conforming to
  `public.plain-text` (and Markdown), so Quick Look and text editors can
  open them; declare the sidecar with `NSIsRelatedItemType`.
- Formats: YAML 1.1 type guessing (`no`, `on`, `1.10`); CRLF and BOMs from
  Windows editors; decimal commas and day-first dates in German and other
  locales (stored values must be locale-independent, §4.3). When exporting
  CSV for Excel or Numbers, write a byte-order mark (cursed knowledge entry
  "CSV for spreadsheets needs a byte-order mark"); the records file itself
  has none.
