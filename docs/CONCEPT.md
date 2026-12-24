# TinyBüro: product concept

Status: draft for discussion (roadmap items 1 and 2). Decisions are tracked
one by one in [DECISIONS.md](DECISIONS.md); this document explains the
thinking behind them.

TinyBüro is an office suite reimagined for the phone. It keeps the three
things people actually use an office suite for (writing, presenting and
working with numbers) but drops the assumption that the output is a sheet of
A4 paper or a 16:9 projector. Each document type is shaped by the medium it
will mostly be read on: a narrow, tall, touch-driven screen.

| Classic | TinyBüro | Extension | Colour | Shape on a phone |
| --- | --- | --- | --- | --- |
| Word processor document | **longpage** | `.longpage` | blue | One page that grows downwards, like a well-styled web page |
| Slide deck | **glidedeck** | `.glidedeck` | orange-red | Full-screen vertical cards you glide through |
| Spreadsheet | **stacksheet** (working name) | `.stacksheet` | green | A vertical stack of small, named grids and calculations |

Where umlauts are risky (repository name, app IDs, file names, code
identifiers) the name is written `tinybuero`.

## 1. Principles that apply to all three

1. **Read first, edit on purpose.** Every document opens read-only. Editing
   is a mode you enter deliberately and leave visibly (see §5).
2. **Opening a file never changes it.** Not the line endings, not the key
   order, not a "last opened" timestamp. A file that has only been viewed is
   byte-for-byte what it was. This matters for Git, for sync services and for
   trust.
3. **One document, one plaintext file.** UTF-8, readable in any text
   editor, sensible in a Git diff. No sidecar files are required to open a
   document (see §2.5 for images).
4. **One grammar for all three formats.** All three are built on the same
   base: Markdown with YAML front matter and a small set of "directive"
   blocks (§2). A paragraph is written the same way in a longpage, on a
   glidedeck card or in a note in a stacksheet, and one parser serves the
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

### 2.2 Recommendation: one Markdown dialect for all three types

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
*.stacksheet text eol=lf diff=markdown linguist-language=Markdown
```

GitHub will highlight them but not render them as pages, since rendering
goes by the file extension. That's an acceptable trade for the distinct
extensions; renaming a longpage to `.md` gives a readable rendering
anywhere, which is a nice escape hatch. A plain `.md` file can be opened as a
longpage too (it simply has no front matter).

### 2.5 Images and other attachments (open question)

"One plaintext file" and "images" pull against each other. Options:

| Option | Single file? | Git-friendly? | Phone sharing |
| --- | --- | --- | --- |
| A. Relative links to files beside the document (`photo.jpg` or `name.assets/photo.jpg`) | No | Yes: images are real binary files | Poor: sharing one file loses the images |
| B. Images embedded as base64 in an attachments section at the **end** of the file | Yes | Acceptable: the text diffs stay clean because attachments sit after the content; the repo grows ~33% more than with binaries | Good |
| C. A zipped package (`.longpage` + images in one archive) | Yes | No: binary | Good |

Recommendation: **support A and B, default to B on Android, offer
"Move images out to files" / "Embed images" as commands.** B keeps the
promise that a document is one file you can send in a chat; A is what a Git
user wants; both are plain text. C is ruled out because it breaks plaintext.
Embedded attachments use a leaf directive followed by base64 lines wrapped at
76 characters (COMMON.md §5), so an image that doesn't change never appears
in a diff.

## 3. Ambiguities in the two defined types

### 3.1 Longpages

- **Which blocks in v1?** Headings 1–4 (5 and 6 are allowed but discouraged
  on a phone), paragraphs, bulleted, numbered and task lists, block quotes,
  code blocks, tables, images with optional captions, horizontal rules, and
  callouts (note, tip, warning, danger). Later: footnotes, maths, embedded
  stacksheet grids, collapsible sections, a table of contents block.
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
- **Links between documents.** Relative links (`[budget](budget.stacksheet)`,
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

## 4. The spreadsheet equivalent (roadmap item 2)

### 4.1 What a spreadsheet is actually used for

You described two uses, and they pull in different directions:

1. **A quick and dirty database**: records in rows, attributes in columns,
   a header row. On a phone, this wants to be a list of cards with a
   search box and a form for editing one record.
2. **A 2D canvas for working with numbers**: a small budget, a cost
   comparison, a quote, a calculation with a few inputs and outputs, where
   position *is* meaning (a totals row, a block of assumptions in the corner,
   a second little table to the right).

A classic spreadsheet does both on one infinite grid. The infinite grid is
exactly what doesn't fit on a phone: you can see perhaps four columns and
fifteen rows, and the keyboard takes half of that away the moment you type.

### 4.2 The observation that unlocks it

When people build canvas-style spreadsheets, they rarely use the infinite
grid. They make **several small tables** placed near each other: inputs
here, a breakdown there, totals underneath. Apple Numbers formalised this
(a sheet is a canvas holding several separate tables). A phone can't show
them side by side, but it can do what a longpage does: **stack them
vertically**.

### 4.3 The proposal: a stacksheet

A **stacksheet** is a vertical stack of blocks:

- **Grids**: small named tables with a familiar A1 addressing system and
  formulas (`=SUM(B2:B6)`). Each grid is its own little 2D canvas,
  comfortably phone-sized (guidance: up to about six columns; no hard
  limit). Grids refer to each other by name: `=Income!B4 - Costs!C9`. A grid
  with a header row can be switched to a **records view** (each row as a
  card, with a form for editing), which covers the database use without a
  separate document type.
- **Calc lines**: one calculation per line, with the result shown on the
  right, in the spirit of Soulver or a paper calculation:
  `Yearly surplus = (Income!B4 - Costs!C9) * 12`. These are the most
  phone-friendly way to do arithmetic, and often all a "spreadsheet" really
  needs.
- **Charts**: a bar, line or pie chart drawn from a grid range.
- **Notes**: ordinary TinyBüro Markdown (headings, paragraphs, lists), so a
  stacksheet explains itself the way a well-made spreadsheet never quite
  manages to.

It grows vertically like a longpage and uses the same grammar, so the three
types are siblings rather than strangers. It could also allow a longpage to
embed a live grid later.

### 4.4 Editing numbers on a phone

- **Tap a cell to select, tap again (or Edit) to change it.** The cell
  editor is a bottom sheet with its own **formula bar and numeric keypad**
  (digits, operators, parentheses, `SUM`, and a "reference" key). The grid
  stays visible above it and scrolls so the active cell is never hidden.
- **Pick references by tapping cells**, including in another grid further
  up the stack (the sheet collapses, you scroll and tap, it comes back).
- **Drag-select** with handles, like text selection, for ranges.
- **Frozen header row and first column** per grid, and pinch to zoom.
- **Landscape** shows more columns; the stack layout doesn't change.
- **Records view** edits one record at a time in a form, which is how
  phone users want to enter data anyway.

### 4.5 Naming

The pattern so far is a word that describes the shape plus the classic
container word (long + page, glide + deck). Candidates:

| Name | Reading | For | Against |
| --- | --- | --- | --- |
| **stacksheet** | Spread-sheet becomes stack-sheet: instead of spreading wide, it stacks tall | Explains the reimagining in one word; keeps "sheet", so people know what it replaces | "stack" also suggests a call stack to developers |
| tallystack | A stack of tallies | Playful, distinctive, numbers-flavoured | Loses the "sheet" cue; "tally" suggests counting only |
| foldsheet | A sheet folded to fit a pocket | Nice image | Suggests folding UI that doesn't exist |
| pocketgrid | A grid for your pocket | Clear | Generic; "grid" undersells calc lines and notes |
| gridstack | Stack of grids | Accurate | Already the name of a well-known JavaScript library |

Recommendation: **stacksheet** (`.stacksheet`), singular for the same
reason as the others: one stacksheet is one sheet, made of stacked grids. It
is used as the working name throughout these documents until you decide.

### 4.6 What stays out (for now)

Pivot tables, macros, conditional formatting beyond simple number formats,
cell merging, and grids bigger than a few hundred rows (a big data set is
better kept as a CSV file next to the stacksheet and referenced from it,
which the format allows as a read-only source).

## 5. Architecture direction (for roadmap items 4 and 5)

Not decided yet, but it shapes the formats, so here is the current
thinking.

- **Native UI on each platform**: Kotlin + Jetpack Compose on Android
  (following the [QDVC Android app specification](https://github.com/qdvc-apps/qdvc-android-app-specification)
  where it applies), Swift + SwiftUI/AppKit on macOS (following the sibling
  Mac apps, built with SwiftPM and a build script).
- **One specification, two cores, one shared test corpus.** The format
  parsers/serialisers and the formula engine are written once per platform
  in a UI-free core module, and both are tested against the same
  `conformance/` folder of input files with expected outputs (parsed block
  tree as JSON, canonical re-serialisation, computed cell values). This is
  how the other QDVC Mac/Linux pairs share a format, and it avoids
  introducing Kotlin Multiplatform's toolchain into the Mac build. The cost
  is writing the formula engine twice; the conformance corpus is what keeps
  the two honest.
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
- macOS: register the three document types as exported UTIs conforming to
  `public.plain-text` (and Markdown), so Quick Look and text editors can
  open them.
- Formats: YAML 1.1 type guessing (`no`, `on`, `1.10`); CRLF and BOMs from
  Windows editors; decimal commas in German and other locales (stored
  numbers and formula separators must be locale-independent, see
  STACKSHEET.md §4).
