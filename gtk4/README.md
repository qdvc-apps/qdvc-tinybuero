# TinyBüro for GNOME

The GNOME app for [QDVC TinyBüro](../README.md): longpages, glidedecks and
flipfiles in one app that becomes whichever of the three a document needs
(D31), built with Python, GTK 4 and libadwaita and packaged as a Flatpak
for local use. It is the companion of the [Mac app](../macos/README.md),
and reads and writes the same files.

> **Status:** first version. It was built and run here with GTK 4.14 and
> libadwaita 1.5 (under Xvfb, with screenshots of every view), and its
> tests pass, including a window test that edits and saves real documents.
> The Flatpak itself hasn't been built yet: the GNOME runtime couldn't be
> downloaded where it was written. Expect the first
> `scripts/build-app.sh --install` to be the first real run on GNOME 50.

## What it does

**Read first, edit on purpose** (CONCEPT §3.3). Every document opens for
reading: text can be selected and copied, links followed, decks presented.
**Edit** (Ctrl+E) switches the window to editing: the header bar takes the
type's colour and a banner says so, with **Discard Changes…**. **Done**
writes the file and goes back to reading. While editing, the text is kept
as a crash-recovery draft; the file itself is written only on Done, when
the window closes and when the app quits. Viewing never writes. New
documents open ready to edit. Files you can't write, CSV files and files
from a newer format version say why they're read-only; **Save a Copy…**
(Ctrl+Shift+S) makes an editable copy (for a CSV file, a flipfile).

**Longpages** read like a well-made web page: one column, the outline of
headings in a sidebar, the document's own font family (sans, serif or
mono, D24). While editing:

- click a block to edit its Markdown in place; Escape, Ctrl+Return or
  **Done** under it finishes;
- the **+** menu (or Ctrl+Shift+N for a paragraph) adds a paragraph,
  heading, list, checklist, quote, callout, table, code block, divider or
  image after the current block;
- drag a block onto another to move it, or Alt+Up and Alt+Down; right-click
  a block for the same, Insert After and Delete;
- tick checklist items;
- in a block editor, Ctrl+B, Ctrl+I, Ctrl+K (link), Ctrl+Shift+X
  (strikethrough), Ctrl+Alt+1–3 (headings) and Ctrl+Alt+0 write the
  Markdown for you, lists continue on Return, and the right-click menu has
  a Format section.

**Glidedecks** work like a slide editor with a portrait canvas: card
thumbnails in the sidebar, the card on a grey stage (arrow keys or Alt+Page
Up and Down move between cards), presenter notes under it (Ctrl+Alt+N).
While editing, the card's Markdown sits beside it with a live preview, with
its layout and background; drag thumbnails to reorder. **Play** (F5 from
the first card, Shift+F5 from this one) presents full screen with the
deck's transition: arrows, Space or a click go on, the left fifth or Left
goes back, Escape stops. With a second display, the deck goes there and a
presenter window with the next card, the notes and a clock stays on this
one (Preferences › Presenting).

**Flipfiles** look like GNOME Contacts: records down the sidebar, grouped
and searchable (Ctrl+F), and the chosen record as a card. Phone numbers,
e-mail addresses and links are links. The header bar switches to the
**table** underneath (Ctrl+2; click a column title to sort it on this
computer only, D30; double-click a row to open it). While editing, each
value is a field that suits its type, **+** adds a record (with a new UUID,
D26), and the inspector's **Fields** section renames, retypes, reorders,
adds and removes fields.

**Inspector** (F9): the document's settings, which live in its front
matter and change only while editing (title, font; for decks the glide
direction, transition and card numbers, and the current card's layout,
background, number and link name; for flipfiles the default sort and
grouping), and facts about the file.

**Markdown source** (Ctrl+U) shows the whole document as text; while
editing, it is editable, for anything the visual editors don't cover.

**Images** (+ › Image…) are turned upright, stripped of their metadata
(including GPS location), scaled to 2048 pixels on their long side and kept
in the document's sidecar ZIP (`trip.longpage-images`, COMMON §9), written
reproducibly. Images removed while editing are removed from the sidecar on
Done; **Clean Up Images…** removes any the document doesn't use. **Save a
Copy…** takes the sidecar along. A new document needs saving once before it
can hold images.

**Links** to web and mail addresses open in their own apps; `#anchor`
links go to a heading, or to a card (`#card-3` or the card's link name); a
relative link to another document opens it in TinyBüro.

**Files changed elsewhere** (a sync service, `git pull`) reload by
themselves while you're reading; while you're editing, a banner asks which
version to keep.

The layout and its GNOME precedents are explained in
[docs/DESIGN.md](docs/DESIGN.md).

## Requirements

- Flatpak and flatpak-builder (`sudo apt install flatpak flatpak-builder`,
  `sudo dnf install flatpak flatpak-builder`).
- The GNOME 50 runtime and SDK from Flathub, installed once:

```sh
flatpak remote-add --user --if-not-exists flathub https://dl.flathub.org/repo/flathub.flatpakrepo
flatpak install --user flathub org.gnome.Platform//50 org.gnome.Sdk//50
```

The runtime brings Python, PyGObject, pycairo, GTK 4, libadwaita and
gdk-pixbuf: the app has no other dependencies.

## Build and install

From this folder (`gtk4/`):

```sh
scripts/build-app.sh --install   # check, test, build the Flatpak and install it for your user
scripts/build-app.sh --run       # build and start it without installing
scripts/build-app.sh --bundle    # also write build/qdvc-tinybuero.flatpak
scripts/build-app.sh --uninstall # remove it (your documents, drafts and settings are untouched)
scripts/build-app.sh --no-tests  # skip the unit tests
```

or from the top of the repository, `scripts/build-app.sh gnome --install`.

The app then appears in Activities; `flatpak run qdvc.tinybuero.gtk4app`
starts it from a terminal (documents may follow). Files shows longpages,
glidedecks and flipfiles with their own icons and offers TinyBüro under
Open With. Run the install again after pulling or editing the code: a
running copy is asked to quit (documents being edited are saved) and is
restarted.

**Permissions** (Flatseal, or `flatpak info --show-permissions
qdvc.tinybuero.gtk4app`): no network; the home folder
(`--filesystem=home`), because a document's images live in a file beside it
and its links point at documents beside it (D35); Wayland or X11 and the
GPU, as any GTK app. A document opened from outside the home folder (a USB
drive, say) still opens; its images show a banner instead.

To try it, open a copy of the shared [`../examples/`](../examples/).

## Developing

Without the Flatpak, with the distribution's GTK 4 and libadwaita 1.5 or
later (`python3-gi python3-gi-cairo gir1.2-gtk-4.0 gir1.2-adw-1` on Debian
and Ubuntu):

```sh
python3 qdvc_tinybuero.py [documents]          # run from the checkout
python3 -m unittest discover -s tests          # the tests (add xvfb-run -a for the window test)
xvfb-run -a python3 tools/snapshot.py /tmp/shots [--dark]   # screenshots of every view
python3 tools/make_icons.py                    # data/icons/ from ../branding/svg
```

## Where things are stored

- Documents: only where you save them, with their image sidecars beside
  them.
- Crash-recovery drafts while editing:
  `~/.var/app/qdvc.tinybuero.gtk4app/.local/state/qdvc-tinybuero/drafts/`
  (`~/.local/state/qdvc-tinybuero/` from a checkout). A draft is removed on
  Done or Discard; one left behind by a crash reopens its document at the
  next launch.
- Preferences, recent documents and view state (the last card shown, table
  or cards, D30): `~/.var/app/qdvc.tinybuero.gtk4app/config/qdvc-tinybuero/config.json`
  (`~/.config/qdvc-tinybuero/` from a checkout). Never in the documents.

## Keyboard shortcuts

All are listed in the app: main menu › Keyboard Shortcuts (Ctrl+?).

| Shortcut | Action |
| --- | --- |
| Ctrl+N / Ctrl+O | New document (the Welcome window: 1, 2 or 3 for the type) / open |
| Ctrl+Shift+S | Save a copy |
| Ctrl+W / Ctrl+Q | Close window / quit |
| Ctrl+E | Edit, or Done |
| Ctrl+Z / Ctrl+Shift+Z | Undo / redo (in a text field, its own undo) |
| Ctrl+Shift+N | New paragraph, card or record |
| Alt+Up / Alt+Down / Alt+Delete | Move block or card up / down; delete block, card or record |
| F9 / Ctrl+U | Inspector / Markdown source |
| Ctrl+Alt+N | Presenter notes |
| Ctrl+1 / Ctrl+2 / Ctrl+F | Records as cards / as a table / search |
| Ctrl+plus / Ctrl+minus / Ctrl+0 | Zoom in / out / actual size |
| F5 / Shift+F5 | Play from the first card / from this card |
| Alt+Page Up / Alt+Page Down | Previous / next card |
| Ctrl+, / Ctrl+? | Preferences / keyboard shortcuts |

## Cursed Knowledge

This project follows the
[QDVC Cursed Knowledge](https://github.com/qdvc-apps/qdvc-cursed-knowledge)
document. Reports of new platform gotchas met while building it go in
[`../cursed-knowledge-reports/`](../cursed-knowledge-reports/).
