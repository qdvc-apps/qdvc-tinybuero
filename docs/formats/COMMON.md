# TinyBüro Markdown: the shared base format

Status: **draft 0** (not yet frozen; breaking changes are still allowed).

Longpages and glidedecks are written in *TinyBüro Markdown*. Flipfiles
(the record viewer's files, see
[CONCEPT.md §4](../CONCEPT.md#4-structured-data-the-record-viewer)) use its
front matter, directives and image handling around a CSV table. This document defines what
they have in common. Each type's own document ([LONGPAGE.md](LONGPAGE.md),
[GLIDEDECK.md](GLIDEDECK.md), [FLIPFILE.md](FLIPFILE.md)) adds its front-matter keys, its directives and
its rendering rules.

The key words "must", "should" and "may" are used in the sense of RFC 2119.

## 1. Bytes and lines

- Files are **UTF-8**. Writers must not write a byte-order mark. Readers
  must accept and ignore one.
- New files use **LF** line endings. Readers must accept LF, CRLF and lone
  CR. When saving an existing file, writers should keep the line-ending style
  the file already used, so that saving doesn't rewrite every line.
- Writers end the file with exactly one line ending. Readers must accept a
  missing final line ending.
- Tabs are allowed in content (CommonMark treats them as tab stops of 4),
  but writers never produce them; indentation is written with spaces.

## 2. Overall structure

```text
---                       ← front matter (YAML), required
tinybuero: longpage/1
...
---
                          ← body: CommonMark + extensions + directives
# Heading

Paragraph with an image: ![…](image:5f0c…e1.jpg)
```

Images live in a sidecar ZIP file next to the document (§9).

## 3. Front matter

- The file must start with a line consisting of exactly `---`, and the front
  matter ends at the next line consisting of exactly `---`. (A file without
  front matter can still be opened, as a longpage, see LONGPAGE.md §1.)
- The content is YAML, restricted to a **safe subset**: a single mapping
  whose values are strings, integers, decimals, `true`/`false`, a list of
  those, or a one-level mapping of those. Anchors, aliases, tags, multi-
  document streams and flow collections spanning several lines are not
  allowed.
- Readers must interpret scalars with the **YAML 1.2 core schema**. In
  particular `yes`, `no`, `on`, `off`, `y` and `n` are strings, not booleans
  (the "Norway problem" of YAML 1.1). Because other tools may still read the
  file as YAML 1.1, writers **always double-quote string values**, even when
  quoting isn't strictly necessary. Numbers and `true`/`false` are unquoted.
- Keys are lowercase `kebab-case`.
- The required key `tinybuero` names the document type and the format's
  major version, as a quoted string: `"longpage/1"` or `"glidedeck/1"`
  (and `"flipfile/1"`). A reader that meets a major version it doesn't know must
  open the file read-only and say so.
- Unknown keys must be preserved, with their values and order, when the
  file is saved.
- Writers emit known keys in the order the type's specification lists them,
  followed by unknown keys in their original order.
- There are **no timestamp keys** such as `created` or `modified`. The file
  system and version control already track these, and a key that changes on
  every save turns every save into a merge conflict.

Keys every type understands:

| Key | Type | Meaning |
| --- | --- | --- |
| `tinybuero` | string | Required. Type and major version. |
| `title` | string | Optional. The document's title for lists, window titles and exports. If absent, the first level-1 heading is used, then the file name. |
| `lang` | string | Optional. BCP 47 language tag (`"en-AU"`, `"de-DE"`) for hyphenation, spell-checking and number display. Defaults to the device's language. |
| `theme` | string | Optional. Name of a built-in theme. Defaults to `"default"`. Unknown names fall back to the default theme. |
| `font` | string | Optional. The document's typeface family: `"sans"` (default), `"serif"` or `"mono"`. Only the family is chosen; each platform renders it with its own system font of that family (on Android, Roboto, Noto Serif and the system monospace font). Unknown values fall back to `"sans"`. |

## 4. Body

### 4.1 Base syntax

The body is [CommonMark 0.31.2](https://spec.commonmark.org/0.31.2/) with
these [GitHub Flavored Markdown](https://github.github.com/gfm/) extensions:

- tables,
- task list items (`- [ ]`, `- [x]`),
- strikethrough (`~~text~~`),
- extended autolinks (bare `https://…` URLs),
- alerts, GitHub's call-out syntax on block quotes (`> [!NOTE]`, `[!TIP]`,
  `[!IMPORTANT]`, `[!WARNING]`, `[!CAUTION]`), which TinyBüro renders as
  coloured call-out boxes.

The CommonMark specification, not typical example files, is the authority
on parsing. Implementations are tested against its examples.

### 4.2 Raw HTML

Raw HTML is **not rendered**. An HTML block is shown as an "unsupported
content" placeholder (with its source viewable), and inline HTML is shown
as literal text. Both are preserved on save. HTML comments (`<!-- … -->`)
are preserved and not displayed.

### 4.3 Figures

A paragraph that contains nothing but a single image is a **figure**. The
image's title, if present, is its caption:

```markdown
![A harbour at dusk](image:0b9a7c64-2f4e-4d1a-9c3b-5e8f1a2d6c70.jpg "Hobart, after the rain")
```

This keeps captions readable as plain Markdown elsewhere.

### 4.4 Image sources

An image source is one of:

- `image:<entry>`: an image in the document's sidecar file (§9). This is
  the only kind TinyBüro's editor creates.
- a relative path (`images/harbour.jpg`), resolved against the document's
  folder: read and shown, for hand-written files, but never created by the
  editor,
- an `https:` URL. Remote images are **not loaded** unless the user allows
  it, per document or in settings (for privacy, and because a phone may be
  offline).

### 4.5 Heading anchors

Every heading gets an anchor computed with GitHub's slug rules (lowercase,
spaces to hyphens, punctuation removed, `-1`, `-2` … appended to
duplicates), so `[link](other.longpage#cost-summary)` works the same in
TinyBüro and on GitHub.

### 4.6 Links between documents

Relative links to `.longpage` and `.glidedeck` files (and records files)
open in TinyBüro, in view mode. A glidedeck may be linked to a card with
`#card-<n>` or `#<card-id>`.

## 5. Directives

TinyBüro uses the block forms of the
[generic directives proposal](https://talk.commonmark.org/t/generic-directives-plugins-syntax/444),
as implemented by `remark-directive` and similar tools.

### 5.1 Syntax

**Leaf directive**: one line, no content:

```text
::name{attributes}
```

**Container directive**: an opening line, content, and a closing line:

```text
:::name{attributes}
content
:::
```

- `name` matches `[a-z][a-z0-9-]*`.
- An optional `[label]` may follow the name. TinyBüro doesn't use labels in
  v1, but readers must accept and preserve them.
- The opening fence has three or more colons. The container ends at the
  first line consisting only of at least as many colons (trailing spaces
  allowed). Writers always use exactly three for containers and two for
  leaves.
- Directive lines are only recognised at the top level of the body: not
  inside code blocks, block quotes or list items, and **containers do not
  nest** in v1. (No v1 directive needs nesting, and forbidding it keeps the
  format line-oriented.)
- A container that is never closed runs to the end of the file. Readers
  should flag this as a warning; writers close it when the block is saved.
- **Inline directives (`:name[…]`) are not part of the format.** They
  collide with ordinary text such as "note:this" and with emoji shortcodes.

### 5.2 Attributes

Attributes are `key=value` pairs separated by single spaces inside braces:

```text
:::box{x=24 y=400 w=312 h=120 anchor=bottom style=card}
::chart{type=bar data="Costs!A2:B6" title="Where the money goes"}
```

- Keys are lowercase `kebab-case`.
- A value may be unquoted if it consists only of ASCII letters, digits and
  `_ . - + # % / :` (enough for `image/png`, `#1E6FD9` and
  `image:<uuid>.jpg`). Otherwise it is written in double quotes, with `\"`
  and `\\` as the only escapes. Writers quote exactly when this rule
  requires it.
- `true` and `false` are booleans; a value matching
  `-?[0-9]+(\.[0-9]+)?` is a number; everything else is a string.
- Readers must also accept the proposal's other forms (`.class`, `#id`,
  single-quoted values) and preserve them, but TinyBüro does not write
  them.
- Unknown attributes are preserved. Writers emit known attributes in the
  order the directive's definition lists them, then unknown ones in their
  original order.
- **The whole attribute set stays on one line.** This is what makes a change
  to an element's layout show up as a one-line diff.

### 5.3 Content kinds

Each directive's definition states which kind of content it has:

- **Markdown**: the content is parsed as TinyBüro Markdown (without further
  directives).
- **Raw**: the lines are kept as they are, for the directive to interpret
  (for example the CSV rows and field definitions of a records file).
- **None**: leaf directives.

### 5.4 Unknown directives

A directive a reader doesn't know is shown as an "unsupported block"
placeholder and preserved byte for byte. Unknown directives are how newer
files remain openable in older apps.

## 6. Writing: canonical style and lossless round trips

### 6.1 Opening never writes

Opening, viewing, scrolling, searching or presenting a document must never
write to its file.

### 6.2 Untouched blocks keep their source

Readers record the source span of every top-level block. When saving, a
writer must write each block the user did not edit **exactly as it was
read**, byte for byte (including its original line endings, list markers,
emphasis characters, padding and wrapping). Only edited, inserted and moved
blocks are serialised afresh. Separators between untouched blocks are also
kept.

### 6.3 Canonical style for new and edited blocks

| Element | Written as |
| --- | --- |
| Headings | ATX: `# Title`, no closing hashes |
| Paragraphs | One line per paragraph (no hard wrapping) |
| Emphasis / strong / strikethrough | `*text*`, `**text**`, `~~text~~` |
| Inline code | Backticks; a longer run if the code contains backticks |
| Bulleted lists | `- ` with nested items indented to the content (2 spaces) |
| Numbered lists | `1. `, `2. `, … with real numbers; nested items indented 3 spaces |
| Task lists | `- [ ] ` and `- [x] ` |
| Block quotes | `> ` on every line, including blank lines inside (`>`) |
| Code blocks | Fenced with three backticks (more if the code contains a run of three), with the language as the info string |
| Tables | Unpadded: `\| a \| b \|`, delimiter row `\| --- \| --: \|` (`---`, `:--`, `--:`, `:-:`); pipes in cells escaped as `\|` |
| Thematic break | `---` |
| Between blocks | Exactly one blank line |

Escaping: a writer escapes a character only where it would otherwise be
read as syntax in that position (for example `1\.` only at the start of a
line, `\*` only where it would open emphasis). Blanket escaping makes the
source hard to read.

Long paragraphs on one line make line-based diffs coarse; reviewers should
use `git diff --word-diff` for prose. A "one sentence per line" writing
option may be added later.

## 7. File types and identifiers

| | Longpage | Glidedeck | Flipfile |
| --- | --- | --- | --- |
| Extension | `.longpage` | `.glidedeck` | `.flipfile` |
| Image sidecar (§9) | `.longpage-images` | `.glidedeck-images` | `.flipfile-images` |
| `tinybuero` key | `longpage/1` | `glidedeck/1` | `flipfile/1` |
| macOS UTI (exported) | `org.qdvc.tinybuero.longpage` | `org.qdvc.tinybuero.glidedeck` | `org.qdvc.tinybuero.flipfile` |
| UTI conforms to | `net.daringfireball.markdown`, `public.plain-text` | same | `public.plain-text` |
| Sidecar UTI | `org.qdvc.tinybuero.images`, conforming to `public.zip-archive`, declared with `NSIsRelatedItemType` (§9.5) | same | same |
| MIME type when sharing | `text/markdown; variant=GFM` (receivers know it); the extension identifies the type | same | `text/plain` |

App identifiers, following the sibling QDVC apps: Android
`qdvc.tinybuero.android.app`, macOS `org.qdvc.tinybuero.mac`, GNOME
`qdvc.tinybuero.gtk4app` (D34), whose Linux MIME types are
`application/x-tinybuero-longpage`, `-glidedeck`, `-flipfile` and, for
sidecars, `-images` (D36).

Recommended `.gitattributes` for repositories that hold TinyBüro files:

```gitattributes
*.longpage   text eol=lf diff=markdown linguist-language=Markdown
*.glidedeck  text eol=lf diff=markdown linguist-language=Markdown
*.flipfile   text eol=lf
*.longpage-images  binary diff=zip
*.glidedeck-images binary diff=zip
*.flipfile-images  binary diff=zip
```

With `git config diff.zip.textconv "unzip -l"`, a diff of a sidecar lists
which images were added or removed instead of saying "binary files differ".

## 8. Versioning

- Additions that older readers can safely ignore or preserve (a new
  front-matter key, a new directive, a new attribute) don't change the major
  version.
- A change that would make older readers misinterpret a file increments
  the major version (`longpage/2`).
- While this specification is at draft status, `/1` may still change
  incompatibly; the first released app freezes it.

## 9. Images: the sidecar file

### 9.1 Why a sidecar

Images are kept out of the text file, so the document stays small, readable
and cleanly diffable, and binary data never lands in the middle of text.
All of a document's images travel together in **one** sidecar file, which is
an ordinary ZIP archive.

### 9.2 Name and location

The sidecar sits in the same folder as the document and has the **same
name with a different extension**: the document's extension plus
`-images`.

```text
trip-notes.longpage
trip-notes.longpage-images      ← ZIP archive
pitch.glidedeck
pitch.glidedeck-images          ← ZIP archive
```

Why not `trip-notes.longpage.zip`: macOS only lets a sandboxed app open a
file the user didn't pick if it has the same name as the picked file with a
different extension ("related items", §9.5). `trip-notes.longpage.zip` has
a different name (`trip-notes.longpage`), so a sandboxed Mac build couldn't
read it. The chosen form also sorts directly after its document in every
file list. Any unzip tool opens it regardless of the extension; renaming a
copy to `.zip` makes double-click work.

A document without images has no sidecar. The sidecar is created when the
first image is inserted and deleted when the last one is removed.

### 9.3 Inside the archive

- Flat: no folders. Each entry is one image named
  **`<uuid>.<ext>`**, where `<uuid>` is a random (version 4) UUID in lower
  case with hyphens, and `<ext>` is `jpg`, `png`, `webp`, `gif` or `svg`
  according to the image's actual format.
  Example: `0b9a7c64-2f4e-4d1a-9c3b-5e8f1a2d6c70.jpg`.
- Original file names are **not** kept. They can leak private information
  (`IMG_20261224_Mums_house.jpg`), they collide, and they may contain
  characters that are awkward in ZIP files and URLs.
- Nothing else is in the archive: no manifest, no folders, no metadata
  files. The document's references are the manifest.
- The document refers to an image by its entry name:
  `![A harbour at dusk](image:0b9a7c64-2f4e-4d1a-9c3b-5e8f1a2d6c70.jpg)`.

### 9.4 Writing the archive

So that saving a document whose images didn't change doesn't change the
sidecar's bytes (which would show up as a modified binary file in Git and
in sync services):

- The sidecar is only rewritten when the set of images changes. Editing
  text never touches it.
- Entries are written in name order, with a fixed timestamp
  (1980-01-01 00:00:00, the earliest a ZIP can hold), no extra fields and no
  comments, so the same images always produce the same bytes.
- JPEG, PNG, WebP and GIF entries are **stored** (not compressed; they are
  already compressed). SVG entries are deflated.
- The new archive is written to a temporary file and then replaces the old
  one, so an interrupted save can't leave a half-written archive.
- When an image is inserted, the editor applies its rotation (EXIF
  orientation), **removes its metadata** (including GPS location, which
  phone photos usually carry), and scales it down to 2048 pixels on its long
  edge unless the user chooses "original size".
- SVG images are shown without scripts or external references.

### 9.5 Lifecycle and edge cases

- **Removing images.** An image whose reference was deleted during an
  editing session is removed from the sidecar when that session is saved.
  Images that were already unreferenced when the document was opened (for
  example after a hand edit in a text editor) are kept until the user runs
  **Clean up images**; the app never deletes data it didn't see being
  deleted.
- **Missing images.** A reference to an entry that isn't in the sidecar, or
  a missing sidecar, shows a placeholder with the reference, and is
  preserved on save.
- **Rename, move, duplicate, share.** TinyBüro treats the pair as one
  document: renaming, moving or duplicating a document does the same to its
  sidecar, and sharing a document shares both files.
- **macOS.** The sidecar type is declared in the app's `Info.plist` as a
  related item (`NSIsRelatedItemType`), and the document coordinates access
  to it through a file presenter whose primary item is the document, so the
  app keeps working if it is ever sandboxed. (Quick Look extensions don't
  get related-item access, so Quick Look previews may show image
  placeholders.)
- **Android.** When a document is opened through "Open with" or the
  system's file picker, Android grants access to **that one file only**, not
  to its sidecar. Images can then only be shown (or added) if the user has
  granted TinyBüro access to the folder (a workspace). The app shows the
  text straight away, with a "Show images: allow access to this folder"
  prompt in place of the images.
