# QDVC TinyBüro

![TinyBüro: an office suite reimagined for the phone](branding/preview/banner.png)

An office suite reimagined for the phone. Part of the
[QDVC apps](https://github.com/qdvc-apps).

| Instead of… | TinyBüro has… | File |
| --- | --- | --- |
| word-processor documents | **longpages**: one page that grows downwards, like a well-made web page | `.longpage` |
| slide decks | **glidedecks**: full-screen vertical cards you glide through | `.glidedeck` |
| a spreadsheet used as a list of records | a **record viewer** (working name *flipfile*): a tappable list of records, each opening to show all its fields, like a card file, with the table underneath one tap away | `.flipfile` |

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

Design phase. Nothing is built yet; see the [roadmap](docs/ROADMAP.md).

## Repository layout

| Path | Contents |
| --- | --- |
| [`docs/CONCEPT.md`](docs/CONCEPT.md) | The product concept and the reasoning behind the formats |
| [`docs/DECISIONS.md`](docs/DECISIONS.md) | Decisions, settled and open |
| [`docs/ROADMAP.md`](docs/ROADMAP.md) | What's planned, in order |
| [`docs/formats/`](docs/formats/) | Format specifications: [common base](docs/formats/COMMON.md), [longpage](docs/formats/LONGPAGE.md), [glidedeck](docs/formats/GLIDEDECK.md) |
| [`examples/`](examples/) | Example documents, including an image sidecar |
| [`branding/`](branding/) | Icons, wordmark, palette and the script that draws them |
| [`tools/`](tools/) | Small reference tools (image sidecar builder) |
| [`cursed-knowledge-reports/`](cursed-knowledge-reports/) | Reports of platform gotchas met while building this, for the [QDVC Cursed Knowledge](https://github.com/qdvc-apps/qdvc-cursed-knowledge) collection |
| [`ai-assistance-logs/`](ai-assistance-logs/) | Chat logs of the AI-assisted build, per the [Vibecoding Recordkeeping Specification](https://github.com/blairwang-online/vibecoding-recordkeeping-specification) |

Planned: `conformance/` (shared format test corpus), `android/`, `macos/`.

## Fonts

The wordmark and preview sheets use [Inter Display](https://rsms.me/inter/)
(SIL Open Font License), converted to outlines, so no font is needed to
display them.
