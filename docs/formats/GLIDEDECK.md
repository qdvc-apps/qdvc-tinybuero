# Glidedeck format (`.glidedeck`)

Status: **draft 0**. Builds on [COMMON.md](COMMON.md); read that first.

A glidedeck is a deck of full-screen vertical cards. The viewer glides from
card to card; the editor works like a slide editor with a portrait canvas.

## 1. Front matter

| Order | Key | Type | Default | Meaning |
| --- | --- | --- | --- | --- |
| 1 | `tinybuero` | string | (required) | `"glidedeck/1"` |
| 2 | `title` | string | first card's first heading, else file name | |
| 3 | `lang` | string | device language | |
| 4 | `theme` | string | `"default"` | Theme name; sets fonts, palette and layout styling |
| 5 | `glide` | string | `"horizontal"` | `"horizontal"` or `"vertical"`: the swipe direction when viewing |
| 6 | `transition` | string | `"glide"` | `"glide"`, `"fade"` or `"none"` |
| 7 | `card-numbers` | string | `"none"` | `"none"`, `"number"` (`3`) or `"number-of-total"` (`3 / 12`), drawn bottom right |

## 2. Cards

The body is a sequence of cards. Each card starts with a `card` leaf
directive on its own line and runs until the next `::card` (or the end of
the cards, before any attachments):

```text
::card{layout=title background=accent}

# Quarterly review

October to December

::card{layout=content}

## What went well
…
```

- Writers always start every card with `::card`, even when it has no
  attributes. Content before the first `::card` (in a hand-written file) is
  read as an implicit first card with the default layout.
- A card's content is ordinary TinyBüro Markdown (the **flow content**),
  followed by zero or more `box` and `notes` containers. Writers put the
  flow content first, then boxes in drawing order, then notes.

### 2.1 `card` attributes

| Order | Attribute | Values | Default | Meaning |
| --- | --- | --- | --- | --- |
| 1 | `id` | `[a-z0-9][a-z0-9-]*` | none | Stable name for links (`deck.glidedeck#results`). Optional; cards are also addressable as `#card-<n>` |
| 2 | `layout` | `title`, `content`, `statement`, `hero`, `blank` | `content` | How the flow content is placed (§3) |
| 3 | `background` | theme colour token, `#RRGGBB`, `attachment:<id>` or a relative image path | `surface` | Card background |
| 4 | `number` | `true`, `false` | `false` on `title` cards, else `true` | Whether this card shows its number, when the deck shows numbers |

Theme colour tokens: `surface`, `surface-alt`, `accent`, `accent-soft`,
`inverse`. Tokens adapt to light and dark mode; hex colours don't, so the
editor prefers tokens.

## 3. Geometry and layouts

### 3.1 The design area and bleed

Every card has a **design area** of **360 × 640 units** (9:16), with the
origin at the top left. The design area is always fully visible:

- On a screen taller than 9:16 (most modern phones), the card is scaled to
  the screen's width and grows taller. The extra height is **bleed**: the
  background fills it, and content is pushed apart according to each
  element's anchor (§3.3).
- On a screen wider than 9:16 (tablets, foldables, desktop windows,
  external displays), the card is scaled to the height and centred, and the
  background extends sideways or a neutral surround is drawn (theme setting).

Units scale uniformly with the card, so text set at a given size occupies
the same proportion of the design area on every device.

### 3.2 Layouts

| Layout | Flow content placement |
| --- | --- |
| `title` | Centred vertically. The first heading is set very large; the following paragraph is a subtitle. |
| `content` | Top-aligned below a safe margin. The first heading becomes the card title; the rest flows below. |
| `statement` | Centred, very large type. Meant for one sentence, quote or number. |
| `hero` | The background (normally an image) fills the card; flow content sits at the bottom over a legibility gradient. |
| `blank` | No flow content placement; the card holds boxes only. Flow content, if present, is drawn as in `content`. |

The theme decides fonts, sizes and margins for each layout. If flow content
doesn't fit the design area, the editor flags the card; when viewing, the
renderer first reduces the text size (down to 80%), then clips. Cards never
scroll internally when viewed.

### 3.3 Boxes: free placement

```text
:::box{x=24 y=440 w=312 h=150 anchor=bottom style=card}
**42%** of new members joined through a friend.
:::
```

| Order | Attribute | Values | Default | Meaning |
| --- | --- | --- | --- | --- |
| 1 | `x`, `y`, `w`, `h` | integers in design units | (required) | Position and size within the 360 × 640 design area |
| 2 | `anchor` | `top`, `middle`, `bottom` | `top` | Which part of a taller-than-9:16 card the box moves with. The editor sets this from where the box is placed and always writes it. |
| 3 | `align` | `left`, `center`, `right` | `left` | Horizontal text alignment |
| 4 | `style` | `plain`, `card`, `accent`, `inverse` | `plain` | Box appearance from the theme |

- Content: Markdown. An image alone in a box fills the box (cover).
- Boxes are drawn after the flow content, in file order (later boxes on
  top).
- Rotation, grouping and shapes are not in v1.

### 3.4 Speaker notes

```text
:::notes
Mention the volunteer numbers here.
:::
```

At most one per card. Shown in the presenter view (on the phone, a
presenter mode; on the Mac, the presenter window) and never in the deck
itself.

## 4. Viewing behaviour

- Swipe in the `glide` direction, or tap the right or left fifth of the
  screen, to go forward or back.
- Full screen, with the system bars hidden and the screen kept on while
  presenting.
- Card numbers, when enabled, sit in the bottom-right corner of the
  design area, in the theme's caption style.
- An overview (a grid of thumbnails) is one gesture away for jumping
  between cards.

## 5. Why this is diff-friendly

- Each card starts on a line of its own, so adding, removing or reordering
  cards shows up as whole-card hunks.
- Every element's layout sits on one line (`::card{…}`, `:::box{…}`), so a
  move or resize is a one-line change.
- Text is ordinary Markdown, so wording changes read like prose diffs.
- Images live at the end of the file (or in separate files), so they don't
  interleave with the text.

## 6. Example

See [`examples/quarterly-review.glidedeck`](../../examples/quarterly-review.glidedeck).
