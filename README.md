# QDVC TinyBüro

An office suite reimagined for the phone. Part of the
[QDVC apps](https://github.com/qdvc-apps).

| Instead of… | TinyBüro has… | File |
| --- | --- | --- |
| word-processor documents | **longpages**: one page that grows downwards, like a well-made web page | `.longpage` |
| slide decks | **glidedecks**: full-screen vertical cards you glide through | `.glidedeck` |
| spreadsheets | **stacksheets** (working name): a vertical stack of small named grids, calculations and charts | `.stacksheet` |

Every document opens **read-only**. Editing is something you switch on
deliberately, so a stray tap can't change a document you only meant to
read.

All three file types are plain UTF-8 text (Markdown with YAML front matter
and a few block directives), so they open in any text editor and diff
cleanly in Git.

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
| [`docs/formats/`](docs/formats/) | Format specifications: [common base](docs/formats/COMMON.md), [longpage](docs/formats/LONGPAGE.md), [glidedeck](docs/formats/GLIDEDECK.md), [stacksheet](docs/formats/STACKSHEET.md) |
| [`examples/`](examples/) | One example document of each type |
| [`cursed-knowledge-reports/`](cursed-knowledge-reports/) | Reports of platform gotchas met while building this, for the [QDVC Cursed Knowledge](https://github.com/qdvc-apps/qdvc-cursed-knowledge) collection |
| [`ai-assistance-logs/`](ai-assistance-logs/) | Chat logs of the AI-assisted build, per the [Vibecoding Recordkeeping Specification](https://github.com/blairwang-online/vibecoding-recordkeeping-specification) |

Planned: `conformance/` (shared format test corpus), `android/`, `macos/`,
`branding/`.
