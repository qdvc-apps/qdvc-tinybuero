# TinyBüro branding

Status: **first round**, for choosing. Everything here is drawn by
[`tools/build_branding.py`](tools/build_branding.py) from the colours in
[`palette.json`](palette.json), so a change is made there and re-run:

```sh
python3 branding/tools/build_branding.py
```

It needs `rsvg-convert` (librsvg), Python with Pillow, numpy and fontTools,
and the Inter Display font (SIL Open Font License) for the wordmark and
preview labels. On a Mac: `brew install librsvg` and
`pip3 install pillow numpy fonttools`, plus Inter from
[rsms.me/inter](https://rsms.me/inter/).

Start with the preview sheets in [`preview/`](preview/):

| Sheet | Shows |
| --- | --- |
| [`app-icons.png`](preview/app-icons.png) | The suite icon concepts as a macOS tile, in Android launcher masks, at small sizes, and as Android 13+ themed (monochrome) icons |
| [`document-icons.png`](preview/document-icons.png) | The document icons at 256, 64, 32 and 16 px, on light and dark backgrounds, with the three records colour candidates |
| [`colour-vision.png`](preview/colour-vision.png) | The three document icons under simulated protanopia, deuteranopia and tritanopia, for each records colour candidate |
| [`banner.png`](preview/banner.png) | A 1280 × 640 banner (GitHub's social preview size) for the suite |

## Palette

| Role | Base | Mid | Light | On dark |
| --- | --- | --- | --- | --- |
| Longpage | `#2563EB` | `#5B8DF2` | `#A9C3F8` | `#5B93FF` |
| Glidedeck | `#E4572E` | `#EE8A6C` | `#F7C2B1` | `#FF7A52` |
| Records, teal (recommended) | `#0D9488` | `#4DB3AA` | `#A3DCD6` | `#2DC2B3` |
| Records, purple (candidate) | `#7C3AED` | `#9F6EF2` | `#CDB4F9` | `#A57BFF` |
| Records, green (candidate) | `#16A34A` | `#55BF7B` | `#A6DDB9` | `#34C46A` |
| Ink / paper / sky | `#1C2230` | | `#FAF8F4` / `#DCEAF7` | |

White details on every base colour meet the 3:1 contrast that WCAG asks of
graphical objects.

Why teal for records: see [CONCEPT.md §4.5](../docs/CONCEPT.md#45-colour).
In short, under red-green colour blindness purple becomes the same blue as
longpages and green the same olive as glidedecks; teal stays distinct.

## The suite icon

**Concept A, "the tiny ü"** (recommended). A geometric lowercase ü: the
letter that gives TinyBüro its character, and the one most likely to be
mangled into "ue" elsewhere, made into the mark. The two dots carry the two
document colours. It reads at 16 px, works in every launcher mask, survives
being reduced to one colour for Android's themed icons, and turns out a
little like a friendly face. Three variants:

- **A**: ink bowl on paper (recommended),
- **A, dark**: paper bowl on ink,
- **A, records-coloured bowl**: the bowl in the records colour, so all three
  document colours appear in the mark. Livelier; less calm.

**Concept B, "the tiny Büro"**: a small office block whose three portrait
windows (phone screens) are lit in the three document colours. Literal and
friendly, but less distinctive, and the windows blur below 32 px.

The same ü, with its coloured dots, is used in the **wordmark**
([`svg/wordmark.svg`](svg/wordmark.svg), and
[`svg/wordmark-on-dark.svg`](svg/wordmark-on-dark.svg)), set in Inter
Display Bold and converted to outlines.

## Document icons

All three share one optical size and one drawing language (a solid colour
shape with white details), but each has **its own silhouette**, so the
types can be told apart without colour:

| Type | Silhouette | Details |
| --- | --- | --- |
| Longpage | A tall page | Heading and text lines that fade towards the bottom, a scroll thumb, and a "more below" chevron: the page keeps going |
| Glidedeck | Three stacked portrait cards | Picture, title and pager dots on the front card, like an onboarding screen |
| Records | A card file seen from the front | Landscape cards standing one behind another; label/value rows on the front card; the rail slot of a rotary card file in its bottom edge |

The longpage deliberately has no folded corner, which would make it look
like Google Docs' icon.

## Files

| Path | What it is |
| --- | --- |
| `svg/app-<concept>-macos.svg` | macOS app icon: Apple's grid (an 824 px rounded square in a 1024 px canvas) with its drop shadow |
| `svg/app-<concept>-square.svg` | Full-bleed square, no mask: layer source for Apple's Icon Composer (macOS 26 Liquid Glass icons) and the Play Store's 512 px listing icon |
| `svg/app-<concept>-adaptive-background.svg`, `-foreground.svg` | Android adaptive icon layers on the 108 dp canvas (1024 px), with the art inside the 66 dp safe circle |
| `svg/app-<concept>-adaptive-monochrome.svg` | Android 13+ themed icon layer (only its shape counts) |
| `svg/doc-*.svg` | Document icons |
| `svg/wordmark*.svg` | Wordmark, for light and dark backgrounds |
| `png/` | 1024 px renders of the app and document icons, 512 px store icons, 1600 px wordmarks |
| `preview/` | The preview sheets above |

Platform packaging comes once a concept is chosen: Android vector
drawables (`mipmap-anydpi-v26/ic_launcher.xml` with background, foreground
and monochrome layers), and for macOS an `.icns` for the app and for each
document type, plus an Icon Composer document.
