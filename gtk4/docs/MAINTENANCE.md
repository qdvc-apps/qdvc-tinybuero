# TinyBüro for GNOME — Maintenance Guide

The shared conventions of the QDVC GTK apps are in the **QDVC Python desktop
applications specification**,
<https://github.com/qdvc-apps/qdvc-python-gtk-app-specification/>. This guide
covers only what is specific to this app, and every place it departs from
the specification (§6).

The one rule that matters most: **the formats are the contract.** They are
specified in [../../docs/formats/](../../docs/formats/) and shared with the
Mac and Android apps. The core here (`qdvc/`) is a port of the macOS
`TinyBueroCore`, itself a port of the Android core, and `tests/test_core.py`
holds ports of its tests. A change to how a file is read or written is made
in every core together, with its test.

## 1. Layout

```
qdvc_tinybuero.py        entry point (checks Python, GTK 4 and libadwaita ≥ 1.5)
qdvc/                    the pure core and the session: no GTK imports
qdvc/gtk4/               the GTK 4 / libadwaita front-end (every module gtk4_*)
tests/                   test_core.py (the ported core tests and this edition's own), test_session.py,
                         test_images.py (needs GdkPixbuf), test_gtk4_smoke.py (stub-gi imports; the
                         window with a display), test_gtk4_input.py (real clicks and keys through xdotool)
tests/stubs/             the permissive fake gi and cairo used by the smoke test
data/                    desktop file, metainfo, MIME types, launcher, icons (generated)
flatpak/                 the manifest, qdvc.tinybuero.gtk4app.yml
scripts/build-app.sh     checks, tests, builds and installs the Flatpak
tools/make_icons.py      data/icons/ from ../branding/svg
tools/snapshot.py        screenshots of every view and mode, without a desktop
docs/                    DESIGN and this guide
```

## 2. Modules

Pure (`qdvc/`), with the macOS file each was ported from:

| Module | Responsibility | macOS origin |
| --- | --- | --- |
| `sourcetext.py` | `SourceText` (lines that remember their source and line endings), decoding and encoding | `Core/Text.swift` |
| `frontmatter.py` | the YAML subset with the 1.2 core schema; one-key edits | `Core/FrontMatter.swift` |
| `directives.py` | directive lines and attributes | `Core/Directives.swift` |
| `blocks.py` | CommonMark blocks, GFM tables, task items, alerts, directives | `Core/MarkdownBlocks.swift` |
| `inline.py` | inline Markdown (delimiter runs, links, images, autolinks) | `Core/MarkdownInline.swift` |
| `document.py` | kinds, `ParsedDoc`, block edits | `Core/Document.swift` |
| `glidedeck.py` | cards, boxes, notes, card edits | `Core/Glidedeck.swift` |
| `flipfile.py` | CSV, fields, records, schema changes; sorting, grouping and search; CSV to flipfile | `Core/Flipfile.swift`, `FlipfileView.swift` (`RecordGroups`) |
| `sidecar.py` | the image sidecar ZIP, read and written reproducibly | `Core/Sidecar.swift` |
| `outline.py` | anchors, outlines, word counts, templates | `Core/Misc.swift` |
| `markup.py` | inline Markdown as Pango markup | `Render.swift` (`InlineText`) |
| `mdedit.py` | what Return continues in a list, line prefixes | `MarkdownEditor.swift` |
| `session.py` | a window's document, edit mode, undo, view state and every action; `ImageStore`; block templates | `DocSession.swift`, `Actions.swift`, `Images.swift` (`ImageStore`) |
| `links.py` | where a link goes | `LongpageView.swift` (`Links`) |
| `fileio.py`, `drafts.py`, `config.py` | atomic writes and sidecar copies; crash-recovery drafts; preferences and view state | (NSDocument, UserDefaults) |
| `ui_prefs.py` | `SHORTCUTS`, the palette, card colours, formatting | `Style.swift`, `CardView.swift` (`CardPalette`) |

Front-end (`qdvc/gtk4/`):

| Module | Responsibility |
| --- | --- |
| `gtk4_app.py` | `Adw.Application`: a window per document, the Welcome window, opening, recovering drafts, app actions, accelerators from `ui_prefs.SHORTCUTS` |
| `gtk4_window.py` | a document's window: header bar, banners, Edit/Done/Discard, saving, drafts, watching the file, links, images, every `win.*` action |
| `gtk4_longpage.py` | the outline and the page; in-place block editing, drag to move, context menu |
| `gtk4_cards.py` | the card painter (Cairo and Pango) and `CardArea` |
| `gtk4_glidedeck.py` | the navigator, the stage, notes, the card editor panel |
| `gtk4_presenter.py` | presenting: the deck full screen with transitions, the presenter window |
| `gtk4_flipfile.py` | the record list and card, the table (`Gtk.ColumnView`), value editors |
| `gtk4_inspector.py` | the inspector |
| `gtk4_render.py` | Markdown blocks as widgets (longpages, notes) |
| `gtk4_editor.py` | `MarkdownEditor`, the Markdown text view |
| `gtk4_source.py` | the Markdown source view |
| `gtk4_images.py` | preparing an image for the sidecar (GdkPixbuf) |
| `gtk4_welcome.py`, `gtk4_preferences.py` | the Welcome window; Preferences and Keyboard Shortcuts |
| `gtk4_widgets.py` | CSS, small widgets, dialogs and file choosers, links to other apps, `ImageCache`, the layout helpers of §3 |

The text is the model, as on the Mac: every action produces new text
through the core, as one undoable change, and the window rebuilds its view
from the text (coalesced to one rebuild per main-loop pass). Open editors
register a `pending_commit` with the session, which every action calls
first, so typing that hasn't been applied yet is never lost.

## 3. Behaviour to preserve

**Formats.**

- Opening never writes; untouched blocks, rows and cards keep their bytes,
  line endings included (CRLF and lone CR files stay that way); unknown
  front-matter keys, directives and HTML survive (`test_core`, `test_session`).
- The file is written on Done, on closing and on quitting, and only if the
  text changed; drafts are kept while editing (`test_session`, the window test).
- `#card-<n>` links (COMMON §4.6) work here; the macOS core's `cardIndex`
  doesn't handle them yet.

**The image sidecar's bytes.** The writer matches the macOS one
byte for byte: entries sorted, 1980-01-01, no extra fields, "version made
by" MS-DOS 2.0 (`0x0014`), external attributes 0, SVG deflated (raw
deflate, level 9 here). `tools/make_image_sidecar.py`, which wrote the
example sidecar, records Unix (`0x0314`) and mode 0644 instead, and
deflate output depends on the library and level, so the promise "the same
images give the same bytes" holds per writer, not between writers. COMMON
§9.4 doesn't pin these fields; `EditionTests.test_example_sidecar_rewrites_like_the_mac_writer`
records exactly where the two differ. See DECISIONS (D38).

**GTK layout traps** met while building this (each guarded where it is
handled):

- A wrapped `Gtk.TextView` asks for its size before laying out its text
  (one default-font line per paragraph, without its margins) and doesn't
  ask again afterwards: in a box it got 0 px, or two lines of a long
  paragraph. `resize_after_layout` calls `queue_resize` once after the
  first layout (`gtk4_widgets.py`).
- A `Gtk.ScrolledWindow` wraps its child in a `Gtk.Viewport` that
  allocates it at its *minimum* height. Anything whose minimum is below its
  natural height collapses inside: a `Gtk.Picture` that can shrink got
  0 px, a nested scrolled window a few. `page_scroller` sets the viewport's
  `vscroll-policy` to `NATURAL`.
- A sideways-scrolling table asks for its height without a width, and a
  wrapping label then reports its height at its narrowest; with
  `WORD_CHAR` wrapping that is one character per line. Table cells wrap by
  word, only when long, with a minimum width (`gtk4_render.table_widget`).
- A wrapping label's natural width is its whole text on one line, so a
  column of them takes all the room it can: the deck editor's hint and the
  presenter's notes column are capped.
- The window's first focus goes to the first focusable widget, and a
  selectable `Gtk.Label` that gets focus that way selects all its text:
  documents opened with their first heading highlighted.
  `unselect_initial_focus` clears it.
- A `Gtk.ListBox`'s headers are its children too, but `remove()` only
  takes rows ("Tried to remove non-child"): clear list boxes with
  `remove_all()`.
- Focus leaves a field when the mouse button goes *down* elsewhere. A
  record field commits on focus-out; the list it changes is updated in
  place, because rebuilding it would destroy the row being clicked before
  the button comes up (`test_gtk4_input`).
- GTK 4.14 has no CSS custom properties (`--name: value`); they came in
  4.16. Ubuntu 24.04 has 4.14, so the CSS doesn't use them.
- `GLib.idle_add` and `timeout_add` re-run a callback that returns a truthy
  value (Cursed Knowledge): use `idle()` and `timeout()` from
  `gtk4_widgets`, which always return False.

**Flatpak.** Icons and the MIME package are named with the app ID as their
prefix, because Flatpak exports only files named that way; each MIME type
therefore names its icon (`<icon name="qdvc.tinybuero.gtk4app-longpage"/>`)
instead of relying on the name derived from the type. Labels in libadwaita
rows are markup (`escape`), and Gio menu labels treat `_` as a mnemonic
(`menu_label`).

## 4. Undo

The document's undo (Ctrl+Z, Ctrl+Shift+Z) is handled by a key controller
in the window's bubble phase, not an application accelerator, so a text
field with the focus handles its own undo first. Undo history lasts one
editing session: Done and Discard clear it.

## 5. Tests

```sh
python3 -m unittest discover -s tests                                   # also run by scripts/build-app.sh
xvfb-run -a -s "-screen 0 1400x900x24" python3 -m unittest discover -s tests   # with the window and input tests
xvfb-run -a python3 tools/snapshot.py /tmp/shots [--dark]               # look at every view
```

The input test needs `xdotool` and an X11 display; the image test needs
GdkPixbuf. Without them they are skipped.

## 6. Deviations from the specification

| Spec | This app | Why |
| --- | --- | --- |
| §1, §2, §3, §8: GTK 3 primary front-end, `--gtk3`/`--gtk4` dispatcher, `ui_backend` | **GTK 4 / libadwaita only**. | A GNOME-native edition, as QDVC Articulate and My Fleet for GNOME. `qdvc/` is pure, so another front-end could be added. |
| §4: PyYAML | Not used: front matter is read by the core's own reader (the format's YAML subset, COMMON §3); preferences are JSON. | Nothing to add to the Flatpak, and the format needs exact source positions anyway. |
| §7.1: application ID `qdvc.<App>` | `qdvc.tinybuero.gtk4app` | As the sibling GNOME editions; the GApplication ID, desktop file, icons, MIME package and metainfo all use it. |
| §7.3: a stock themed icon | The suite icon from `../branding`; `x-office-document` from a checkout without `data/icons`. | Recognisable in the Dock; Flatpak apps export their own icons. |
| §9: `Adw.ViewStack` for a multi-view app | A window per document, plus a Welcome window. | Each window becomes Longpages, Glidedecks or Flipfiles (D31), as LibreOffice's do and as the Mac app's document windows do. |
| Articulate: no file access beyond the portal | `--filesystem=home` | A document's sidecar and its links are beside it, and the portal grants only the chosen file (D35). |

## 7. Tasks

**Add a command.** Add the `win.*` action in `DocumentWindow._install_actions`
(and its enabled state in `refresh_actions`), a menu item, and, with a
shortcut, an entry in `ui_prefs.SHORTCUTS` (which registers the accelerator
and lists it).

**Change the format.** Change the specification, then every core: here
`qdvc/`, the Mac `TinyBueroCore` and the Android `core/`, with a test in
each. Run `test_core.py`'s no-op-edit test over `../examples`.

**Change the runtime.** Change `runtime-version` in the manifest; the build
script reads it from there. libadwaita 1.5 is the minimum the code uses.

**Change the icons.** Change `../branding` (its README) and run
`python3 tools/make_icons.py`.

## 8. Roadmap

- Exports: HTML and PDF of longpages and decks, PNG per card
  (`gtk4_cards.render_png` already draws one), CSV with a byte-order mark.
- Printing.
- Inserting images by dragging them onto the page.
- A shared conformance corpus (ROADMAP item 2) run by all three cores.
