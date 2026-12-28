# TinyBüro branding

Status: **fourth round**: the angled objects are now the app icons (on a
background of their own colour), and document icons are pages carrying the
app icon as an emblem. Everything here is drawn by
[`tools/build_branding.py`](tools/build_branding.py) from the colours in
[`palette.json`](palette.json) and the bundled League Spartan font, so a
change is made there and re-run:

```sh
python3 branding/tools/build_branding.py
```

It needs `rsvg-convert` (librsvg 2.52 or later, for drop shadows) and
Python with Pillow, numpy and fontTools. On a Mac: `brew install librsvg`
and `pip3 install pillow numpy fonttools`.

Start with the preview sheets in [`preview/`](preview/):

| Sheet | Shows |
| --- | --- |
| [`app-icons.png`](preview/app-icons.png) | The suite icon and the three app icons as macOS icons, in Android launcher masks, at small sizes, and as Android 13+ themed icons |
| [`document-icons.png`](preview/document-icons.png) | The document icons at 256 to 16 px, on light and dark window backgrounds |
| [`colour-vision.png`](preview/colour-vision.png) | The app and document icons under simulated protanopia, deuteranopia and tritanopia |
| [`banner.png`](preview/banner.png) | A 1280 × 640 banner (GitHub's social preview size) |

## Palette

| Role | Base | Light | Lighter | Dark | On dark |
| --- | --- | --- | --- | --- | --- |
| Longpage (sky blue) | `#0B9BE0` | `#4DB8F0` | `#D6EFFC` | `#0877B3` | `#4CC2FF` |
| Glidedeck (crimson) | `#DC143C` | `#EE5A75` | `#FCDDE3` | `#A80E2D` | `#FF5C7A` |
| Flipfile, and brand ink | `#180052` | `#4A2BA6` | `#E7E2F7` | `#0B0026` | `#9C86F0` |
| Paper | `#FFFDF8` | | | `#EFE9DF` (shade) | |

Why `#180052` holds up for colour-blind users, with measurements:
[CONCEPT.md §4.5](../docs/CONCEPT.md#45-colour-deep-navy-violet-180052-decided).

## Typeface

[League Spartan](https://github.com/theleagueof/league-spartan) (SIL Open
Font License 1.1), a geometric sans whose lowercase **u has no tail**. About 50
open-licence typefaces were measured for how symmetrical their u is, and
the most symmetrical were compared by eye; League Spartan was the best of
those suitable for a logo. A tailless u is what lets the bowl of the "ü"
read as a smile. Paytone One was the friendlier, rounder
runner-up.

[`fonts/`](fonts/) holds Latin subsets of the Regular, Bold and ExtraBold
weights (converted from Fontsource's distribution, version 2.002) and the
licence, [`fonts/OFL.txt`](fonts/OFL.txt).

## The suite icon: the smiling ü

League Spartan ExtraBold's ü, with two changes: the dots are enlarged and
moved over the centres of the stems, so they read as eyes, and the bowl
reads as a smile. The left eye is the longpage blue, the right eye the
glidedeck crimson, and the bowl is the flipfile navy-violet, so all three
document types are in the face.

It's drawn with depth rather than flat: glossy spherical eyes with
highlights, a gradient bowl with a soft sheen, a soft shadow, and a tile
with a gentle gradient and a light rim, in the manner of current macOS app
icons.

- **Light tile** (recommended): warm white tile, navy-violet smile.
- **Dark tile**: navy-violet tile, white smile.

The Android themed icon (Android 13+) uses the same shape in one colour.

The **wordmark** is "TinyBüro" in League Spartan Bold, in navy-violet, with
the umlaut dots in sky blue and crimson, converted to outlines
([`svg/wordmark.svg`](svg/wordmark.svg),
[`svg/wordmark-on-dark.svg`](svg/wordmark-on-dark.svg)).

## The app icons: Longpages, Glidedecks, Flipfiles

Each app icon is an angled object, in the spirit of the Bluecurve icons of
early-2000s Red Hat Linux, standing on a background of the app's colour.
The background follows [`qdvc-markdown-notebook`](https://github.com/qdvc-apps/qdvc-markdown-notebook)'s
launcher icon: a full-bleed diagonal gradient (lighter at the top left)
with a soft white highlight from the top left. The object is drawn on its
own layer, so each platform can shape the background its own way: Android
launchers mask it to their shape (the object stays inside the 66 dp safe
circle), and on macOS it is a rounded square.

| App | Background | Object |
| --- | --- | --- |
| Longpages | `#5CC3F5` → `#0877B3` | A sheet of paper laid out like a web page, its bottom curled up into a loose roll (the rest of the long page), with the spiral of the rolled paper visible at the open end. No rollers or handles: just paper |
| Glidedecks | `#F06A82` → `#9E0C2A` | Three white portrait cards with real thickness, standing one behind another and receding into the distance; the front one is an onboarding-style screen (a sunset picture, a crimson title, pager dots) |
| Flipfiles | `#5A36C2` → `#0E0036` | A rotary card file in pale lilac metal: cards fanned on an axle between two big knobs, on tapered side frames and a base; the open card shows a record |

The objects are mostly light (paper, white cards, pale metal) so they stand
out on their own colour.

**How they are drawn.** Each object is a small 3D scene, built by
[`tools/iso3d.py`](tools/iso3d.py) and [`tools/angled_icons.py`](tools/angled_icons.py),
seen through **one fixed camera** (yaw −32°, pitch 20°, orthographic), so
all three share a single point of view. Because the projection is
orthographic, each flat face's artwork (text lines, pictures, the record on
a card) is drawn in the face's own coordinates and mapped on with an SVG
`matrix()`. Faces are shaded by one light from the upper left and drawn
back to front.

**On Android**, the adaptive icon's background layer can be a vector
drawable (gradients are supported), but the object can't: vector drawables
have no blur (for the soft shadows) and no skewing transforms (for the
angled artwork). The foreground layer will therefore be PNG/WebP bitmaps at
each density, rendered from the SVG, with the themed icon's monochrome
layer as a vector silhouette. The sizes at which the details stop reading
(below about 32 px) suggest hand-simplified small versions later.

## Document icons

A page with a folded corner and the **app icon as an emblem** in its
bottom-left corner, overlapping the page edge, in the manner of Microsoft
Office's document icons. The emblem has a white rim and a soft shadow, so
it lifts off the page at any size; at 16 and 32 px it is essentially what
you recognise. The page carries a faint hint of the type in the type's
colour:

| Type | Hint on the page |
| --- | --- |
| `.longpage` | A blue heading over lines of text |
| `.glidedeck` | A row of three portrait card thumbnails over lines of text |
| `.flipfile` | A navy-violet header bar over label/value rows |

## Files

| Path | What it is |
| --- | --- |
| `svg/app-tinybuero-<light\|dark>-*.svg` | The suite icon (the smiling ü), light and dark tiles |
| `svg/app-<longpages\|glidedecks\|flipfiles>-macos.svg` | macOS app icon on Apple's icon template: an 824 px tile with continuous ("squircle") corners in a 1024 px canvas, with the template's shadow, as the sibling QDVC Mac apps draw theirs |
| `svg/app-*-square.svg` | Full-bleed square, no mask: layer source for Apple's Icon Composer (macOS 26 Liquid Glass icons) and the Play Store's 512 px listing icon |
| `svg/app-*-adaptive-background.svg`, `-foreground.svg` | Android adaptive icon layers on the 108 dp canvas (1024 px) |
| `svg/app-*-adaptive-monochrome.svg` | Android 13+ themed icon layer (only its shape counts) |
| `svg/doc-<longpage\|glidedeck\|flipfile>.svg` | Document icons |
| `svg/wordmark*.svg` | Wordmark, for light and dark backgrounds |
| `png/` | 1024 px renders of the app and document icons, 512 px store icons, 1600 px wordmarks |
| `preview/` | The preview sheets |
| `fonts/` | League Spartan (Latin subset) and its licence |
| `tools/` | The scripts that draw all of the above |
| `../android/app/src/main/res/…` | Written by the script: the Android launcher icon and in-app type icons |
| `../macos/Resources/*.icns` | Written by the script: the Mac app icon (the light ü tile) and the three document icons, every size rendered from the vector |
