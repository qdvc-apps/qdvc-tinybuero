# Longpage format (`.longpage`)

Status: **draft 0**. Builds on [COMMON.md](COMMON.md); read that first.

A longpage is one long, vertically growing page: headings, paragraphs,
lists, tables, figures and call-outs, rendered like a phone-optimised
GitHub/Bootstrap web page.

## 1. Front matter

| Order | Key | Type | Default | Meaning |
| --- | --- | --- | --- | --- |
| 1 | `tinybuero` | string | (required) | `"longpage/1"` |
| 2 | `title` | string | first `#` heading, else file name | See COMMON.md §3 |
| 3 | `lang` | string | device language | See COMMON.md §3 |
| 4 | `theme` | string | `"default"` | Theme name |
| 5 | `toc` | boolean | `false` | Show a contents block (built from level-2 and level-3 headings) at the top of the rendered page |
| 6 | `description` | string | none | One-sentence summary, used in file lists and exports |

**Files without front matter.** A file with no front matter (for example a
plain `.md` file opened in TinyBüro) is read as a longpage. Viewing it
doesn't change it. If it is edited and saved as a `.longpage`, the writer
adds `tinybuero: "longpage/1"` front matter. If it's saved back to the `.md`
file, no front matter is added.

## 2. Blocks

The editor works in blocks. Each top-level Markdown block is one editor
block:

| Editor block | Markdown | Notes |
| --- | --- | --- |
| Heading 1–4 | `#` … `####` | 5 and 6 are read and shown, but the editor's menu offers 1–4 |
| Paragraph | text | Inline: strong, emphasis, strikethrough, code, links, line breaks |
| Bulleted list | `- item` | Nesting up to 3 levels in the editor |
| Numbered list | `1. item` | |
| Task list | `- [ ] item` | Ticking a box is an edit, so it is only possible in edit mode |
| Quote | `> text` | |
| Call-out | `> [!NOTE]` … | Types: note, tip, important, warning, caution |
| Code | fenced block | Monospace, horizontal scroll, no wrapping |
| Table | GFM table | See §3 |
| Figure | paragraph with one image | Title becomes the caption |
| Divider | `---` | |
| Attachment | `:::attachment` | Not shown as a block; see COMMON.md §5.5 |
| Unsupported | anything else (raw HTML, unknown directives) | Placeholder, preserved |

A list is one editor block containing its items (so reordering items
happens inside the list block), which matches how Markdown sees it.

## 3. Tables

- Tables are GFM tables: a header row, a delimiter row with optional
  alignment, and body rows. Cells hold inline content only.
- Rendering on a phone: the table keeps its natural column widths and
  scrolls sideways inside its own frame; the first column stays put while
  scrolling. Long text in a cell wraps at a maximum column width.
- Writers produce unpadded rows (COMMON.md §6.3), so editing one cell
  changes one line in a diff.
- Planned, not in v1: a per-table "cards" presentation for narrow screens.
  It would be stored as a leaf directive immediately before the table
  (`::table-view{as=cards}`) so the table itself stays plain GFM.

## 4. Rendering rules

- One column. On wide screens, text is limited to about 70 characters per
  line and centred; tables and figures may be wider than the text, up to the
  window width.
- Type scale and spacing follow the theme. The default theme resembles
  GitHub's Markdown rendering, with slightly larger body text for phones.
- Light and dark palettes come from the theme; documents can't set colours
  directly.
- Headings show their anchor link on tap-and-hold (view mode), to copy a
  link to that section.
- External links open in the browser; links to other TinyBüro documents open
  in TinyBüro, in view mode.

## 5. Example

See [`examples/welcome.longpage`](../../examples/welcome.longpage).

```markdown
---
tinybuero: "longpage/1"
title: "Trip notes"
lang: "en-AU"
---

# Trip notes

A week in Tasmania, mostly outdoors.

## Packing

- [x] Rain jacket
- [ ] Walking boots

> [!TIP]
> The weather changes fast. Pack layers.

| Day | Plan | Distance |
| --- | --- | --: |
| Mon | Mount Wellington | 12 km |
| Tue | Bruny Island | 0 km |
```
