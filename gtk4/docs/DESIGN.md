# TinyBüro for GNOME — Design Notes

What the documents are and how they behave is the suite's
([../../docs/CONCEPT.md](../../docs/CONCEPT.md)). This note covers how the
windows are laid out for GNOME, following the GNOME HIG, and where they
differ from the Mac app.

## One app, three faces (D31)

As on the Mac and in LibreOffice, one app becomes Longpages, Glidedecks or
Flipfiles depending on the document: each document has its own window, and
the window takes the type's icon (in the header bar) and, while editing,
its colour. GNOME Text Editor's tabs were considered and not used: a tab
bar mixing a deck and a records file would change the header bar's
controls from tab to tab.

The **Welcome window** (as GNOME Builder's start screen and LibreOffice's
Start Center) opens at launch, and is New Document (Ctrl+N): the three types
with their document icons (press 1, 2 or 3), Open, and recent documents.
With "Show this window when TinyBüro opens" off, the most recent document
opens instead.

## Read first, edit on purpose

- **Viewing** is the default: the header bar is the normal one, the window
  subtitle says the type, and labels are selectable.
- **Edit** is a button with a label in the header bar (Ctrl+E), not a
  double click, which is too easy to do by accident (CONCEPT §3.3).
- **Editing** is visibly different: the header bar is tinted with the
  type's colour with a line of it along its bottom, the subtitle says
  "Editing", Edit becomes a filled **Done** button in the type's colour,
  and an `Adw.Banner` in the same colour says the file is written on Done,
  with **Discard Changes…**. The + menu (Insert) appears.
- **Read-only** documents say why in a banner, with Save a Copy… (or Save
  as Flipfile… for CSV); Edit is disabled with the reason as its tooltip.

The Mac app autosaves while editing, as Mac documents do. Here the file is
written on Done, as CONCEPT §3.3 describes for the phone, with a
crash-recovery draft in the meantime; closing the window or quitting saves
too ("leaving the app"), so nothing is lost and nothing asks, except a new
document that has never been saved.

## Longpages

An `Adw.OverlaySplitView` with the outline (level 1 to 3 headings; click
to jump) and the page: one column, at most 720 px wide (zoom scales it),
centred, on the view background, like a well-made web page. Text uses the
document's family through fontconfig's generic names (Sans, Serif,
Monospace: on GNOME, Adwaita Sans or Cantarell), as D24 asks.

While editing, a block highlights under the pointer, a click opens its
Markdown in place (in a frame of the type's colour, with "Esc or
Ctrl+Return to finish"), blocks drag onto one another to move, and a
right-click gives Edit, Insert After, Move Up, Move Down and Delete.
Checklist boxes tick. The + menu's templates open with their sample text
selected, so typing replaces it.

## Glidedecks

The slide-editor layout of the Mac app: card thumbnails in a sidebar, the
card on a grey stage with a floating "‹ Card 3 of 5 ›", notes under it,
and, while editing, the card's Markdown in a panel beside the stage with
its layout and background. Cards are drawn by one Cairo and Pango painter
everywhere (thumbnail, stage, presenter), so they look the same at every
size: the 360 × 640 design area is scaled, never re-flowed. Card colours
follow light and dark mode as the format's colour tokens ask.

Presenting is full screen on the display the window isn't on, if there is
one (and Preferences allow), with a dark presenter window on this one:
the current card large, the next card, the notes, a "Card 3 of 5" position,
the elapsed time and the clock, and Stop. The screen is kept awake
(`Gtk.Application.inhibit`) and the pointer hides after two seconds. F5 and
Shift+F5 are LibreOffice Impress's keys.

## Flipfiles

GNOME Contacts' layout: records in a sidebar list with group headers
(the file's `group` field, else initial letters) and a search entry; the
record as a card with a monogram, its title and subtitle, and labelled
values; links for phone numbers (`tel:`), addresses and web addresses; a
tick for yes. The table underneath is a `Gtk.ColumnView` with data-table
styling, sortable by clicking a column title (D30: never written to the
file). While editing, values become entries, switches and drop-downs that
suit their types, and the inspector edits the fields.

## Inspector

An `Adw.OverlaySplitView` sidebar at the end (F9, the QDVC GTK convention
for side panels, and a toggle in the header bar), built from libadwaita
preferences rows: Document, Deck, Card n, List, Fields (an expander per
field) and Info. Rows are insensitive while viewing, with the reason under
the first group's title.

## Shortcuts

Ctrl for ⌘. Where the Mac keys would clash with GTK or GNOME, others are
used:

| macOS | GNOME | Why |
| --- | --- | --- |
| ⇧⌘E (Edit, Done) | Ctrl+E | Simpler, and free in GTK's text views |
| ⌥⌘I (inspector) | F9 | The QDVC GTK convention for side panels |
| ⌥⌘U (source) | Ctrl+U | Free in GTK 4's text views |
| ⌥⌘↑ / ⌥⌘↓ (move block, previous/next card) | Alt+Up / Alt+Down (move); Alt+Page Up / Alt+Page Down (cards) | Ctrl+Alt+arrows switch workspaces |
| ⌥⌘P (play) | F5, Shift+F5 | LibreOffice Impress's keys |
| ⌥⌘1 / ⌥⌘2 (cards, table) | Ctrl+1 / Ctrl+2 | |
| ⌃⌘1–3 (headings) | Ctrl+Alt+1–3, in a block editor | |
| ⇧⌘7/8/9 (lists) | the editor's right-click menu › Format | Ctrl+Shift+digits type different characters on different keyboard layouts |
| ⇧⌘N (insert) | Ctrl+Shift+N | |

## Colours and icons

The type colours are the brand's (sky blue, crimson, navy-violet), with
the darker shade for filled buttons with white text and the "on dark"
variants in dark mode. Call-outs use GNOME's palette (green, orange) beside
the brand's. Icons are the branding's: the smiling ü as the app icon (the
macOS tile), the three app icons in the header bars, the three document
icons for files and in the Welcome window; everything else is standard
Adwaita symbolic icons.
