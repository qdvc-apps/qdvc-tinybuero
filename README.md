# QDVC TinyBüro

![TinyBüro: an office suite reimagined for the phone](branding/preview/banner.png)

An office suite reimagined for the phone. Part of the
[QDVC apps](https://github.com/qdvc-apps).

| Instead of… | TinyBüro has… | File |
| --- | --- | --- |
| word-processor documents | **longpages**: one page that grows downwards, like a well-made web page | `.longpage` |
| slide decks | **glidedecks**: full-screen vertical cards you glide through | `.glidedeck` |
| a spreadsheet used as a list of records | **flipfiles**: a tappable list of records, each opening to show all its fields, like a card file, with the table underneath one tap away | `.flipfile` |

Every document opens **read-only**. Editing is something you switch on
deliberately, so a stray tap can't change a document you only meant to
read.

Documents are plain UTF-8 text (Markdown or CSV with YAML front matter and a
few block directives), so they open in any text editor and diff cleanly in
Git. A document's images, if it has any, sit beside it in one ZIP file
(`name.longpage-images`).

Where umlauts are risky (repository, identifiers, file names) the name is
written `tinybuero`.

## Status

The formats and branding are done, and all three apps have a first version:

- [Android](android/): opens all three types (and plain `.md` and `.csv`
  files), shows them read-only, presents glidedecks, and has a lightweight
  editor for each type.
- [macOS](macos/): one Mac app that becomes Longpages, Glidedecks or
  Flipfiles depending on the document, with ordinary Mac document windows,
  an inspector, in-place block editing, a slide-editor layout for decks with
  a presenter window, and a Contacts-like layout for records.
- [GNOME](gtk4/): the same app for Linux desktops, with GTK 4 and
  libadwaita, as a Flatpak: a window per document that becomes Longpages,
  Glidedecks or Flipfiles, in-place block editing, the slide-editor layout
  with presenting, the Contacts-like layout with the table, and an
  inspector. It runs and its tests pass; its Flatpak hasn't been built yet.

The Android and Mac apps haven't been compiled yet (see each README). To
build one and install it, from the top of the repository:

```sh
scripts/build-app.sh android --install --java-home ~/android-studio/jbr
scripts/build-app.sh mac --install
scripts/build-app.sh gnome --install
```

or run `scripts/build-app.sh --install …` from inside `android/`, `macos/`
or `gtk4/`, as in the other QDVC apps. See the [roadmap](docs/ROADMAP.md) for what's next.

## Repository layout

| Path | Contents |
| --- | --- |
| [`docs/CONCEPT.md`](docs/CONCEPT.md) | The product concept and the reasoning behind the formats |
| [`docs/DECISIONS.md`](docs/DECISIONS.md) | Decisions, settled and open |
| [`docs/ROADMAP.md`](docs/ROADMAP.md) | What's planned, in order |
| [`docs/formats/`](docs/formats/) | Format specifications: [common base](docs/formats/COMMON.md), [longpage](docs/formats/LONGPAGE.md), [glidedeck](docs/formats/GLIDEDECK.md), [flipfile](docs/formats/FLIPFILE.md) |
| [`android/`](android/) | The Android app (Kotlin, Jetpack Compose) |
| [`macos/`](macos/) | The Mac app (Swift, SwiftUI and AppKit, SwiftPM) |
| [`gtk4/`](gtk4/) | The GNOME app (Python, GTK 4 and libadwaita, Flatpak) |
| [`scripts/`](scripts/) | `build-app.sh`, which builds and installs any of the apps |
| [`examples/`](examples/) | Example documents, including an image sidecar |
| [`branding/`](branding/) | Icons, wordmark, palette and the script that draws them |
| [`tools/`](tools/) | Small reference tools (image sidecar builder) |
| [`cursed-knowledge-reports/`](cursed-knowledge-reports/) | Reports of platform gotchas met while building this, for the [QDVC Cursed Knowledge](https://github.com/qdvc-apps/qdvc-cursed-knowledge) collection |
| [`ai-assistance-logs/`](ai-assistance-logs/) | Chat logs of the AI-assisted build, per the [Vibecoding Recordkeeping Specification](https://github.com/blairwang-online/vibecoding-recordkeeping-specification) |

Planned: `conformance/` (shared format test corpus).

## Fonts

The brand typeface is [League Spartan](https://github.com/theleagueof/league-spartan)
(SIL Open Font License 1.1), chosen because its lowercase u has no tail, so
the "ü" in the logo reads as a smiling face. A Latin subset is bundled in
[`branding/fonts/`](branding/fonts/) with its licence. The wordmark is
converted to outlines, so no font is needed to display it.
