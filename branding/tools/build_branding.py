#!/usr/bin/env python3
"""Generate TinyBüro's branding artwork: SVG masters, PNG renders and previews.

Everything is drawn from the geometry in this file, the colours in
../palette.json and the bundled League Spartan font (../fonts, SIL OFL), so
a change is made once here and re-run:

    python3 branding/tools/build_branding.py

Needs: rsvg-convert (librsvg 2.52 or later, for feDropShadow), and Python
with Pillow, numpy and fontTools. On macOS: `brew install librsvg` and
`pip3 install pillow numpy fonttools`.
"""

import json
import math
import os
import subprocess
import tempfile

import numpy as np
from fontTools.pens.basePen import BasePen
from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.recordingPen import DecomposingRecordingPen
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.ttLib import TTFont
from PIL import Image, ImageDraw, ImageFont

import angled_icons

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
SVG = os.path.join(ROOT, "svg")
PNG = os.path.join(ROOT, "png")
PREVIEW = os.path.join(ROOT, "preview")
FONTS = os.path.join(ROOT, "fonts")

with open(os.path.join(ROOT, "palette.json"), encoding="utf-8") as f:
    PAL = json.load(f)
B, LP, GD, FF = PAL["brand"], PAL["longpage"], PAL["glidedeck"], PAL["flipfile"]
INK, PAPER = B["ink"], B["paper"]


# ----------------------------------------------------------------- helpers

def svg_doc(defs, body):
    return ('<svg xmlns="http://www.w3.org/2000/svg" width="1024" '
            'height="1024" viewBox="0 0 1024 1024">\n'
            f"<defs>{defs}</defs>\n{body}\n</svg>\n")


def lin(gid, stops, x1=0, y1=0, x2=0, y2=1):
    s = "".join(f'<stop offset="{o}" stop-color="{c}"'
                + (f' stop-opacity="{a}"' if a is not None else "") + "/>"
                for o, c, a in stops)
    return (f'<linearGradient id="{gid}" x1="{x1}" y1="{y1}" x2="{x2}" '
            f'y2="{y2}">{s}</linearGradient>')


def rad(gid, stops, cx=0.5, cy=0.5, r=0.5, fx=None, fy=None):
    s = "".join(f'<stop offset="{o}" stop-color="{c}"'
                + (f' stop-opacity="{a}"' if a is not None else "") + "/>"
                for o, c, a in stops)
    f = (f' fx="{fx}" fy="{fy}"' if fx is not None else "")
    return (f'<radialGradient id="{gid}" cx="{cx}" cy="{cy}" r="{r}"{f}>'
            f"{s}</radialGradient>")


def shadow(fid, dy, blur, opacity, colour="#0B0026"):
    return (f'<filter id="{fid}" x="-30%" y="-30%" width="160%" height="170%">'
            f'<feDropShadow dx="0" dy="{dy}" stdDeviation="{blur}" '
            f'flood-color="{colour}" flood-opacity="{opacity}"/></filter>')


def rr(x, y, w, h, r, fill, extra=""):
    return (f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" '
            f'rx="{r:.1f}" fill="{fill}" {extra}/>')


# Apple's macOS icon template: a 1024 canvas holding an 824 tile (100 px
# margin) with a 185.4 px continuous-curvature ("squircle") corner and a soft
# drop shadow (28 px blur, 12 px down, 50 % black), as the sibling QDVC Mac
# apps draw theirs (qdvc-progress-mac, tools/make_icon.py). The corner is the
# curve UIKit draws for continuous corners, as published by PaintCode.
TILE_ORIGIN, TILE_SIZE, TILE_CORNER = 100, 824, 185.4
_CORNER = [
    ("L", (1.52866471, 0.0)),
    ("C", (1.08849323, 0.0), (0.86840689, 0.0), (0.66993427, 0.06549600)),
    ("L", (0.63149399, 0.07491100)),
    ("C", (0.37282392, 0.16905899), (0.16906013, 0.37282401), (0.07491176, 0.63149399)),
    ("C", (0.0, 0.86840701), (0.0, 1.08849299), (0.0, 1.52866483)),
]


def squircle(x, y, w, h, r):
    """SVG path of a rounded rectangle with Apple's continuous corners."""
    r = min(r, min(w, h) / 2 / 1.52866483)
    corners = [
        lambda u, v: (x + w - u * r, y + v * r),
        lambda u, v: (x + w - v * r, y + h - u * r),
        lambda u, v: (x + u * r, y + h - v * r),
        lambda u, v: (x + v * r, y + u * r),
    ]

    def fmt(p):
        return f"{p[0]:.2f},{p[1]:.2f}"

    d = [f"M{fmt((x + 1.52866483 * r, y))}"]
    for corner in corners:
        for seg in _CORNER:
            if seg[0] == "L":
                d.append("L" + fmt(corner(*seg[1])))
            else:
                d.append("C" + " ".join(fmt(corner(*pt)) for pt in seg[1:]))
    d.append("Z")
    return " ".join(d)


TILE = squircle(TILE_ORIGIN, TILE_ORIGIN, TILE_SIZE, TILE_SIZE, TILE_CORNER)
TILE_EDGE = squircle(TILE_ORIGIN + 1.5, TILE_ORIGIN + 1.5, TILE_SIZE - 3, TILE_SIZE - 3, TILE_CORNER - 1.5)


def apple_shadow(fid):
    return shadow(fid, 12, 14, 0.5, colour="#000000")


def write(name, text):
    path = os.path.join(SVG, name)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)
    return path


def render(svg_path, px, out_path):
    subprocess.run(["rsvg-convert", "-w", str(px), "-h", str(px), "-o",
                    out_path, svg_path], check=True)


def render_img(svg_path, px):
    fd, tmp = tempfile.mkstemp(suffix=".png")
    os.close(fd)
    render(svg_path, px, tmp)
    im = Image.open(tmp).convert("RGBA")
    im.load()
    os.unlink(tmp)
    return im


def font_file(weight):
    return os.path.join(FONTS, f"LeagueSpartan-{weight}-latin.ttf")


def pil_font(size, weight="Bold"):
    return ImageFont.truetype(font_file(weight), size)


# -------------------------------------------------- the ü from the font
# League Spartan's lowercase u has no tail (it is symmetric), so the bowl
# reads as a smile and the umlaut's dots as eyes.

class _Bounds(BasePen):
    pass


def glyph_parts(char, weight="ExtraBold"):
    """Return (body path commands in font units, list of dot circles
    (cx, cy, r)) for a glyph, splitting off contours above the x-height."""
    f = TTFont(font_file(weight))
    gs = f.getGlyphSet()
    name = f.getBestCmap()[ord(char)]
    rec = DecomposingRecordingPen(gs)
    gs[name].draw(rec)
    contours, cur = [], []
    for op, args in rec.value:
        cur.append((op, args))
        if op in ("closePath", "endPath"):
            contours.append(cur)
            cur = []
    xh = f["OS/2"].sxHeight
    body, dots = [], []
    for c in contours:
        bp = BoundsPen(gs)
        for op, args in c:
            getattr(bp, op)(*args)
        x0, y0, x1, y1 = bp.bounds
        if y0 > xh * 0.98:
            dots.append(((x0 + x1) / 2, (y0 + y1) / 2, max(x1 - x0, y1 - y0) / 2))
        else:
            body.append(c)
    return f, gs, body, dots, f["hmtx"][name][0]


def contours_to_d(gs, contours, sx, tx, ty):
    """SVG path data for font contours, scaled by sx, y flipped, then
    translated."""
    class T(SVGPathPen):
        def _tr(self, p):
            return (p[0] * sx + tx, -p[1] * sx + ty)

        def _moveTo(self, p):
            super()._moveTo(self._tr(p))

        def _lineTo(self, p):
            super()._lineTo(self._tr(p))

        def _curveToOne(self, a, b, c):
            super()._curveToOne(self._tr(a), self._tr(b), self._tr(c))

        def _qCurveToOne(self, a, b):
            super()._qCurveToOne(self._tr(a), self._tr(b))
    pen = T(gs)
    for c in contours:
        for op, args in c:
            getattr(pen, op)(*args)
    return pen.getCommands()


def _stem_width(gs, body, by0, by1):
    """Width of the u's left stem, measured on a horizontal line through
    the upper part of the glyph."""
    class Flat(BasePen):
        def __init__(self, gs):
            super().__init__(gs)
            self.segs, self.cur = [], None

        def _moveTo(self, p):
            self.cur = p
            self.start = p

        def _lineTo(self, p):
            self.segs.append((self.cur, p))
            self.cur = p

        def _curveToOne(self, a, b, c):
            p0 = self.cur
            prev = p0
            for t in [i / 16 for i in range(1, 17)]:
                mt = 1 - t
                q = (mt ** 3 * p0[0] + 3 * mt * mt * t * a[0] + 3 * mt * t * t * b[0] + t ** 3 * c[0],
                     mt ** 3 * p0[1] + 3 * mt * mt * t * a[1] + 3 * mt * t * t * b[1] + t ** 3 * c[1])
                self.segs.append((prev, q))
                prev = q
            self.cur = c

        def _qCurveToOne(self, a, b):
            p0 = self.cur
            prev = p0
            for t in [i / 16 for i in range(1, 17)]:
                mt = 1 - t
                q = (mt * mt * p0[0] + 2 * mt * t * a[0] + t * t * b[0],
                     mt * mt * p0[1] + 2 * mt * t * a[1] + t * t * b[1])
                self.segs.append((prev, q))
                prev = q
            self.cur = b

        def _closePath(self):
            if self.cur != self.start:
                self.segs.append((self.cur, self.start))
    pen = Flat(gs)
    for c in body:
        for op, args in c:
            getattr(pen, op)(*args)
    yl = by0 + (by1 - by0) * 0.8
    xs = sorted(a[0] + (yl - a[1]) * (b[0] - a[0]) / (b[1] - a[1])
                for a, b in pen.segs if (a[1] - yl) * (b[1] - yl) < 0)
    return xs[1] - xs[0]


def smiley_u(cx, cy, height, pid, dark=False, flat_colour=None, eye_scale=1.0):
    """The suite mark: League Spartan ExtraBold ü, centred on (cx, cy) with
    the given total height. Returns (defs, body)."""
    f, gs, body, dots, adv = glyph_parts("ü")
    bp = BoundsPen(gs)
    for c in body:
        for op, args in c:
            getattr(bp, op)(*args)
    bx0, by0, bx1, by1 = bp.bounds
    # Eyes: one over each stem, sized from the stem width, so the mark
    # reads as a face rather than a letter with two small dots.
    stem = _stem_width(gs, body, by0, by1)
    er = stem * 0.56 * eye_scale
    ey = max(y for x, y, r in dots)
    dots = [(bx0 + stem / 2, ey, er), (bx1 - stem / 2, ey, er)]
    top = max(y + r for x, y, r in dots)
    s = height / (top - by0)
    gx = (bx0 + bx1) / 2
    tx = cx - gx * s
    ty = cy + (top + by0) / 2 * s
    d = contours_to_d(gs, body, s, tx, ty)
    eyes = [(x * s + tx, -y * s + ty, r * s) for x, y, r in sorted(dots)]
    if flat_colour:
        body_svg = f'<path d="{d}" fill="{flat_colour}"/>' + "".join(
            f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r:.1f}" fill="{flat_colour}"/>'
            for x, y, r in eyes)
        return "", body_svg
    if dark:
        ufill = [(0, "#FFFFFF", None), (1, "#E4DEF6", None)]
        eye_cols = [(LP["on-dark"], LP["base"]), (GD["on-dark"], GD["base"])]
    else:
        ufill = [(0, "#2C0D86", None), (0.6, INK, None), (1, "#10003B", None)]
        eye_cols = [(LP["light"], LP["base"]), (GD["light"], GD["base"])]
    defs = (lin(f"{pid}u", ufill)
            + lin(f"{pid}gloss", [(0, "#FFFFFF", 0.28), (0.45, "#FFFFFF", 0)])
            + shadow(f"{pid}sh", 0.012 * height * 1.0 + 6, 0.012 * height + 5,
                     0.30, "#0B0026"))
    parts = [f'<g filter="url(#{pid}sh)">',
             f'<path d="{d}" fill="url(#{pid}u)"/>']
    if not dark:
        parts.append(f'<path d="{d}" fill="url(#{pid}gloss)"/>')
    for i, ((x, y, r), (hi, base)) in enumerate(zip(eyes, eye_cols)):
        defs += rad(f"{pid}e{i}", [(0, hi, None), (0.55, base, None),
                                   (1, base, None)], cx=0.38, cy=0.32, r=0.75)
        parts.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r:.1f}" '
                     f'fill="url(#{pid}e{i})"/>')
        parts.append(f'<ellipse cx="{x - r * 0.32:.1f}" cy="{y - r * 0.40:.1f}" '
                     f'rx="{r * 0.30:.1f}" ry="{r * 0.18:.1f}" fill="#FFFFFF" '
                     f'fill-opacity="0.75" transform="rotate(-30 '
                     f'{x - r * 0.32:.1f} {y - r * 0.40:.1f})"/>')
    parts.append("</g>")
    return defs, "".join(parts)


# ------------------------------------------------------------ app icons

def tile_defs(pid, dark):
    if dark:
        g = lin(f"{pid}tile", [(0, "#3A1693", None), (1, INK, None)])
    else:
        g = lin(f"{pid}tile", [(0, "#FFFFFF", None), (1, "#EEE8DE", None)])
    return g


def macos_icon(dark):
    pid = "md" if dark else "ml"
    defs = tile_defs(pid, dark) + apple_shadow(f"{pid}tsh")
    md, mb = smiley_u(512, 520, 560, pid, dark=dark)
    edge = "#FFFFFF" if not dark else "#7A5CE0"
    body = (f'<path d="{TILE}" fill="url(#{pid}tile)" filter="url(#{pid}tsh)"/>'
            + f'<path d="{TILE_EDGE}" fill="none" stroke="{edge}" stroke-opacity="0.7" stroke-width="3"/>'
            + mb)
    return svg_doc(defs + md, body)


def square_icon(dark):
    pid = "sd" if dark else "sl"
    md, mb = smiley_u(512, 520, 640, pid, dark=dark)
    return svg_doc(tile_defs(pid, dark) + md,
                   f'<rect width="1024" height="1024" fill="url(#{pid}tile)"/>' + mb)


def adaptive_background(dark):
    pid = "bd" if dark else "bl"
    return svg_doc(tile_defs(pid, dark),
                   f'<rect width="1024" height="1024" fill="url(#{pid}tile)"/>')


def adaptive_foreground(dark):
    # 108 dp canvas = 1024 px; the art stays inside the 66 dp safe circle
    # (radius ~313 px) so no launcher mask clips it.
    pid = "fd" if dark else "fl"
    md, mb = smiley_u(512, 516, 470, pid, dark=dark)
    return svg_doc(md, mb)


def adaptive_monochrome():
    _, mb = smiley_u(512, 516, 470, "mono", flat_colour="#000000")
    return svg_doc("", mb)


# ------------------------------------------------- the three app icons
# Following qdvc-markdown-notebook's launcher icon: the object sits on a
# full-bleed background of its own colour (a diagonal gradient with a soft
# highlight from the top left), and each platform shapes that background
# its own way (Android launchers mask it; on macOS it is a rounded square).

KINDS = {
    "longpages": dict(name="Longpages", colour=LP, bg=("#5CC3F5", LP["dark"]),
                      obj=lambda box, shadow=True: angled_icons.longpages(LP, B, box, shadow)),
    "glidedecks": dict(name="Glidedecks", colour=GD, bg=("#F06A82", "#9E0C2A"),
                       obj=lambda box, shadow=True: angled_icons.glidedecks(GD, box, shadow)),
    "flipfiles": dict(name="Flipfiles", colour=FF, bg=("#5A36C2", "#0E0036"),
                      obj=lambda box, shadow=True: angled_icons.flipfiles(FF, box, shadow)),
}


def bg_defs(pid, kind):
    a, b = KINDS[kind]["bg"]
    return (lin(f"{pid}bg", [(0, a, None), (1, b, None)], 0, 0, 1, 1)
            + rad(f"{pid}hi", [(0, "#FFFFFF", 0.28), (1, "#FFFFFF", 0)],
                  cx=0.3, cy=0.2, r=0.75))


def type_macos(kind):
    pid = f"m{kind[:2]}"
    clip = f'<clipPath id="{pid}c"><path d="{TILE}"/></clipPath>'
    od, ob = KINDS[kind]["obj"]((205, 185, 819, 835))
    body = (f'<g filter="url(#{pid}sh)"><path d="{TILE}" fill="url(#{pid}bg)"/></g>'
            + f'<g clip-path="url(#{pid}c)">'
            + rr(100, 100, 824, 824, 0, f"url(#{pid}hi)") + "</g>"
            + f'<path d="{TILE_EDGE}" fill="none" stroke="#FFFFFF" stroke-opacity="0.35" stroke-width="3"/>'
            + ob)
    return svg_doc(bg_defs(pid, kind) + clip + apple_shadow(f"{pid}sh") + od, body)


def type_square(kind):
    pid = f"s{kind[:2]}"
    od, ob = KINDS[kind]["obj"]((170, 150, 854, 870))
    return svg_doc(bg_defs(pid, kind) + od,
                   rr(0, 0, 1024, 1024, 0, f"url(#{pid}bg)")
                   + rr(0, 0, 1024, 1024, 0, f"url(#{pid}hi)") + ob)


def type_adaptive_background(kind):
    pid = f"b{kind[:2]}"
    return svg_doc(bg_defs(pid, kind), rr(0, 0, 1024, 1024, 0, f"url(#{pid}bg)")
                   + rr(0, 0, 1024, 1024, 0, f"url(#{pid}hi)"))


def type_adaptive_foreground(kind):
    # inside the 66 dp safe circle of the 108 dp canvas
    od, ob = KINDS[kind]["obj"]((272, 262, 752, 762))
    return svg_doc(od, ob)


def type_adaptive_monochrome(kind):
    """Android 13+ themed icon: the object's silhouette (no floor shadow)."""
    od, ob = KINDS[kind]["obj"]((272, 262, 752, 762), shadow=False)
    f = (f'<filter id="mono{kind}"><feFlood flood-color="#000000"/>'
         f'<feComposite in2="SourceAlpha" operator="in"/></filter>')
    return svg_doc(od + f, f'<g filter="url(#mono{kind})">{ob}</g>')


# ------------------------------------------------------ document icons
# A page with a folded corner, with the app's icon as an emblem in the
# bottom-left corner, in the manner of Microsoft Office's document icons.
# The page carries a faint hint of the document type in the type's colour.

PAGE = dict(x=330, y=86, w=560, h=852, fold=150, r=34)


def page_path():
    x, y, w, h, f, r = (PAGE[k] for k in ("x", "y", "w", "h", "fold", "r"))
    return (f"M{x + r},{y} H{x + w - f} L{x + w},{y + f} V{y + h - r} "
            f"Q{x + w},{y + h} {x + w - r},{y + h} H{x + r} Q{x},{y + h} {x},{y + h - r} "
            f"V{y + r} Q{x},{y} {x + r},{y} Z")


def page_hint(kind):
    C = KINDS[kind]["colour"]
    x0, line = PAGE["x"] + 70, B["text-line"]
    out = []
    if kind == "longpages":
        out.append(rr(x0, 170, 250, 34, 17, C["base"]))
        y = 240
        for w in (400, 360, 410, 300, 390, 350, 400, 330, 380, 300):
            out.append(rr(x0, y, w, 20, 10, line))
            y += 52
    elif kind == "glidedecks":
        for i in range(3):
            out.append(rr(x0 + i * 128, 160, 108, 180, 16,
                          C["base"] if i == 0 else C["lighter"]))
        out.append(rr(x0 + 14, 178, 80, 60, 8, "#FFFFFF", 'fill-opacity="0.85"'))
        y = 390
        for w in (400, 360, 410, 300, 390, 340, 380):
            out.append(rr(x0, y, w, 20, 10, line))
            y += 52
    else:
        out.append(rr(x0, 160, 420, 46, 12, C["base"]))
        y = 236
        for _ in range(11):
            out.append(rr(x0, y + 6, 110, 18, 9, "#C9C0E8"))
            out.append(rr(x0 + 140, y + 4, 260, 22, 11, line))
            y += 54
    return "".join(out)


def doc_icon(kind):
    pid = f"d{kind[:2]}"
    x, y, w, f = PAGE["x"], PAGE["y"], PAGE["w"], PAGE["fold"]
    defs = (lin(f"{pid}pg", [(0, "#FFFFFF", None), (1, "#F1EEE8", None)])
            + lin(f"{pid}fd", [(0, "#FFFFFF", None), (1, "#D9D3C8", None)], 0, 1, 1, 0)
            + shadow(f"{pid}sh", 14, 16, 0.22) + shadow(f"{pid}esh", 10, 12, 0.35)
            + f'<clipPath id="{pid}pc"><path d="{page_path()}"/></clipPath>'
            + bg_defs(pid, kind))
    es, ex, ey = 470, 112, 478           # emblem size and position
    er = es * 0.225
    od, ob = KINDS[kind]["obj"]((ex + es * 0.12, ey + es * 0.10,
                                 ex + es * 0.88, ey + es * 0.92))
    body = (f'<g filter="url(#{pid}sh)"><path d="{page_path()}" fill="url(#{pid}pg)"/></g>'
            + f'<g clip-path="url(#{pid}pc)">{page_hint(kind)}</g>'
            + f'<path d="{page_path()}" fill="none" stroke="#0B0026" '
              f'stroke-opacity="0.10" stroke-width="3"/>'
            + f'<path d="M{x + w - f},{y} V{y + f - 26} Q{x + w - f},{y + f} '
              f'{x + w - f + 26},{y + f} H{x + w} Z" fill="url(#{pid}fd)" '
              f'stroke="#0B0026" stroke-opacity="0.10" stroke-width="3"/>'
            # the emblem: the app icon, with a white rim to lift it off the page
            + f'<g filter="url(#{pid}esh)">'
            + rr(ex - 8, ey - 8, es + 16, es + 16, er + 8, "#FFFFFF") + "</g>"
            + rr(ex, ey, es, es, er, f"url(#{pid}bg)")
            + f'<clipPath id="{pid}ec"><rect x="{ex}" y="{ey}" width="{es}" '
              f'height="{es}" rx="{er}"/></clipPath>'
            + f'<g clip-path="url(#{pid}ec)">{rr(ex, ey, es, es, 0, f"url(#{pid}hi)")}{ob}</g>')
    return svg_doc(defs + od, body)


# ------------------------------------------------------------ wordmark

def wordmark(text_col, dot_l, dot_r):
    f = TTFont(font_file("Bold"))
    gs = f.getGlyphSet()
    cmap = f.getBestCmap()
    xh = f["OS/2"].sxHeight
    asc, desc = f["hhea"].ascent, f["hhea"].descent
    x, paths = 0, []
    for ch in "TinyBüro":
        name = cmap[ord(ch)]
        rec = DecomposingRecordingPen(gs)
        gs[name].draw(rec)
        contours, cur = [], []
        for op, args in rec.value:
            cur.append((op, args))
            if op in ("closePath", "endPath"):
                contours.append(cur)
                cur = []
        keep, dot_boxes = [], []
        for c in contours:
            bp = BoundsPen(gs)
            for op, args in c:
                getattr(bp, op)(*args)
            x0, y0, x1, y1 = bp.bounds
            if ch == "ü" and y0 > xh * 0.98:
                dot_boxes.append((x0, y0, x1, y1))
            else:
                keep.append(c)
        # left dot longpage blue, right dot glidedeck orange (contour order
        # in the font is not left to right)
        for (x0, y0, x1, y1), col in zip(sorted(dot_boxes), (dot_l, dot_r)):
            paths.append(f'<circle cx="{(x0 + x1) / 2 + x:.1f}" '
                         f'cy="{-(y0 + y1) / 2:.1f}" '
                         f'r="{max(x1 - x0, y1 - y0) / 2 * 1.1:.1f}" fill="{col}"/>')
        d = contours_to_d(gs, keep, 1, x, 0)
        paths.append(f'<path d="{d}" fill="{text_col}"/>')
        x += f["hmtx"][name][0]
    pad = 40
    W, H = x + 2 * pad, asc - desc + 2 * pad
    return (f'<svg xmlns="http://www.w3.org/2000/svg" '
            f'viewBox="{-pad} {-asc - pad} {W} {H}" width="{W / 4:.0f}" '
            f'height="{H / 4:.0f}">{"".join(paths)}</svg>\n')


# ------------------------------------------------- colour-vision preview
CVD = {
    "Protanopia": np.array([[0.152286, 1.052583, -0.204868],
                            [0.114503, 0.786281, 0.099216],
                            [-0.003882, -0.048116, 1.051998]]),
    "Deuteranopia": np.array([[0.367322, 0.860646, -0.227968],
                              [0.280085, 0.672501, 0.047413],
                              [-0.011820, 0.042940, 0.968881]]),
    "Tritanopia": np.array([[1.255528, -0.076749, -0.178779],
                            [-0.078411, 0.930809, 0.147602],
                            [0.004733, 0.691367, 0.303900]]),
}


def simulate(im, m):
    a = np.asarray(im.convert("RGBA")).astype(np.float64) / 255
    rgb = a[..., :3]
    lin_ = np.where(rgb <= 0.04045, rgb / 12.92, ((rgb + 0.055) / 1.055) ** 2.4)
    lin_ = np.clip(lin_ @ m.T, 0, 1)
    a[..., :3] = np.where(lin_ <= 0.0031308, 12.92 * lin_,
                          1.055 * lin_ ** (1 / 2.4) - 0.055)
    return Image.fromarray((a * 255).round().astype(np.uint8), "RGBA")


# --------------------------------------------------------------- previews
GREY = "#6B6580"


def label(d, xy, text, size=26, col=INK, weight="Bold"):
    d.text(xy, text, fill=col, font=pil_font(size, weight))


def adaptive_preview(bg_svg, fg_svg, px, shape):
    full = int(px * 108 / 72)
    im = render_img(bg_svg, full)
    im.alpha_composite(render_img(fg_svg, full))
    off = (full - px) // 2
    im = im.crop((off, off, off + px, off + px))
    m = Image.new("L", (px, px), 0)
    if shape == "circle":
        ImageDraw.Draw(m).ellipse([0, 0, px - 1, px - 1], fill=255)
    else:
        ImageDraw.Draw(m).rounded_rectangle([0, 0, px - 1, px - 1], px * 0.3, fill=255)
    out = Image.new("RGBA", (px, px), (0, 0, 0, 0))
    out.paste(im, (0, 0), m)
    return out


def themed(mono_svg, bgc="#DCE3F7", fgc="#1D3A6B", px=200):
    full = int(px * 108 / 72)
    a = np.asarray(render_img(mono_svg, full))[..., 3]
    disc = Image.new("RGBA", (px, px), (0, 0, 0, 0))
    ImageDraw.Draw(disc).ellipse([0, 0, px - 1, px - 1], fill=bgc)
    g = Image.new("RGBA", (full, full), fgc)
    g.putalpha(Image.fromarray(a))
    off = (full - px) // 2
    disc.alpha_composite(g.crop((off, off, off + px, off + px)))
    return disc


def build_previews(s):
    os.makedirs(PREVIEW, exist_ok=True)
    W = 1700

    # 1. App icons
    rows = [("TinyBüro (the suite)", s["suite"]["light"])] + \
           [(KINDS[k]["name"], s["app"][k]) for k in KINDS]
    sheet = Image.new("RGBA", (W, 170 + 300 * len(rows)), PAPER)
    d = ImageDraw.Draw(sheet)
    label(d, (40, 30), "App icons", 44)
    label(d, (40, 86), "macOS · Android launcher (circle, rounded square) · "
          "small sizes · Android themed icon", 24, GREY, "Regular")
    for i, (name, e) in enumerate(rows):
        y = 150 + i * 300
        label(d, (40, y), name, 28)
        sheet.alpha_composite(render_img(e["macos"], 240), (20, y + 36))
        for j, shape in enumerate(("circle", "squircle")):
            sheet.alpha_composite(adaptive_preview(e["bg"], e["fg"], 190, shape),
                                  (310 + j * 230, y + 60))
        x = 800
        for px in (96, 48, 32, 16):
            sheet.alpha_composite(render_img(e["macos"], px), (x, y + 155 - px // 2))
            x += px + 36
        sheet.alpha_composite(themed(e["mono"], px=190), (1390, y + 60))
    label(d, (1440, 118), "themed", 22, GREY, "Regular")
    sheet.convert("RGB").save(os.path.join(PREVIEW, "app-icons.png"))

    # 2. Document icons
    sheet = Image.new("RGBA", (W, 180 + 330 * 3), "#FFFFFF")
    d = ImageDraw.Draw(sheet)
    label(d, (40, 30), "Document icons", 44)
    label(d, (40, 86), "A page with the app's icon in the corner · 256 · 128 · 64 · 32 · 16 px, "
          "on light and dark window backgrounds", 24, GREY, "Regular")
    sheet.alpha_composite(Image.new("RGBA", (W // 2, 330 * 3 + 40), "#1E1E22"),
                          (W // 2, 140))
    for i, k in enumerate(KINDS):
        y = 160 + i * 330
        for half, col in ((0, INK), (W // 2, "#F2F0F7")):
            label(d, (half + 40, y), f".{k[:-1]}", 28, col)
            sheet.alpha_composite(render_img(s["doc"][k], 256), (half + 20, y + 40))
            x = half + 300
            for px in (128, 64, 32, 16):
                sheet.alpha_composite(render_img(s["doc"][k], px), (x, y + 170 - px // 2))
                x += px + 34
    sheet.convert("RGB").save(os.path.join(PREVIEW, "document-icons.png"))

    # 3. Colour vision
    modes = ["Typical colour vision"] + list(CVD)
    sheet = Image.new("RGBA", (60 + 400 * len(modes), 480), PAPER)
    d = ImageDraw.Draw(sheet)
    label(d, (40, 26), "Telling the three apart with colour-vision deficiency", 38)
    label(d, (40, 76), "Simulated with Machado et al. (2009), severity 1.0. The "
          "objects differ too, so colour is never the only cue.", 22, GREY, "Regular")
    for row, key in enumerate(("app", "doc")):
        trio = Image.new("RGBA", (372, 130), (0, 0, 0, 0))
        for kk, k in enumerate(KINDS):
            src = s[key][k]["macos"] if key == "app" else s[key][k]
            trio.alpha_composite(render_img(src, 124), (kk * 124, 3))
        for j, m in enumerate(modes):
            if row == 0:
                label(d, (40 + j * 400, 130), m, 24)
            sheet.alpha_composite(trio if j == 0 else simulate(trio, CVD[m]),
                                  (30 + j * 400, 170 + row * 150))
    sheet.convert("RGB").save(os.path.join(PREVIEW, "colour-vision.png"))

    # 4. Banner (GitHub social preview size)
    im = Image.new("RGBA", (1280, 640), PAPER)
    g = Image.new("RGBA", (1280, 640))
    gd = ImageDraw.Draw(g)
    for yy in range(640):
        t = yy / 639
        c = tuple(int(a_ * (1 - t) + b_ * t) for a_, b_ in
                  ((0xFF, 0xF3), (0xFD, 0xEE), (0xF8, 0xF9)))
        gd.line([(0, yy), (1280, yy)], fill=c + (255,))
    im.alpha_composite(g)
    d = ImageDraw.Draw(im)
    im.alpha_composite(render_img(s["suite"]["light"]["macos"], 330), (70, 140))
    wm = Image.open(os.path.join(PNG, "wordmark-1600.png")).convert("RGBA")
    wm = wm.resize((700, int(wm.height * 700 / wm.width)), Image.LANCZOS)
    im.alpha_composite(wm, (430, 120))
    label(d, (452, 360), "An office suite reimagined for the phone.", 36,
          "#4A4560", "Regular")
    x = 440
    for k in KINDS:
        im.alpha_composite(render_img(s["app"][k]["macos"], 120), (x, 430))
        label(d, (x + 118, 474), KINDS[k]["name"], 30, INK)
        x += 280
    im.convert("RGB").save(os.path.join(PREVIEW, "banner.png"))


ANDROID_RES = os.path.abspath(os.path.join(ROOT, "..", "android", "app", "src", "main", "res"))
DENSITIES = {"mdpi": 1, "hdpi": 1.5, "xhdpi": 2, "xxhdpi": 3, "xxxhdpi": 4}


def export_android(s):
    """Writes the launcher icon and the in-app type icons into the Android
    app's resources. The adaptive icon's background and the themed (monochrome)
    layer are vector drawables; the foreground is a bitmap per density, because
    vector drawables can't draw the ü's soft shadow and glossy eyes."""
    if not os.path.isdir(os.path.dirname(ANDROID_RES)):
        return
    def put(rel, text):
        path = os.path.join(ANDROID_RES, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)
    put("mipmap-anydpi-v26/ic_launcher.xml",
        '<?xml version="1.0" encoding="utf-8"?>\n'
        '<!-- Generated by branding/tools/build_branding.py: edit that, not this. -->\n'
        '<adaptive-icon xmlns:android="http://schemas.android.com/apk/res/android">\n'
        '    <background android:drawable="@drawable/ic_launcher_background" />\n'
        '    <foreground android:drawable="@mipmap/ic_launcher_foreground" />\n'
        '    <monochrome android:drawable="@drawable/ic_launcher_monochrome" />\n'
        '</adaptive-icon>\n')
    put("drawable/ic_launcher_background.xml",
        '<?xml version="1.0" encoding="utf-8"?>\n'
        '<!-- Generated by branding/tools/build_branding.py: edit that, not this. -->\n'
        '<vector xmlns:android="http://schemas.android.com/apk/res/android"\n'
        '    xmlns:aapt="http://schemas.android.com/aapt"\n'
        '    android:width="108dp" android:height="108dp"\n'
        '    android:viewportWidth="108" android:viewportHeight="108">\n'
        '    <path android:pathData="M0,0 H108 V108 H0 Z">\n'
        '        <aapt:attr name="android:fillColor">\n'
        '            <gradient android:type="linear" android:startX="0" android:startY="0"\n'
        '                android:endX="0" android:endY="108">\n'
        '                <item android:offset="0" android:color="#FFFFFFFF" />\n'
        '                <item android:offset="1" android:color="#FFEEE8DE" />\n'
        '            </gradient>\n'
        '        </aapt:attr>\n'
        '    </path>\n'
        '</vector>\n')
    # The themed layer: the ü's outline and its two dots, as one path.
    _, flat = smiley_u(512, 516, 470, "mono", flat_colour="#000000")
    import re
    d = re.search(r'<path d="([^"]+)"', flat).group(1)
    for cx, cy, r in re.findall(r'<circle cx="([\d.]+)" cy="([\d.]+)" r="([\d.]+)"', flat):
        cx, cy, r = float(cx), float(cy), float(r)
        d += (f" M{cx - r:.1f},{cy:.1f} A{r:.1f},{r:.1f} 0 1,0 {cx + r:.1f},{cy:.1f}"
              f" A{r:.1f},{r:.1f} 0 1,0 {cx - r:.1f},{cy:.1f} Z")
    put("drawable/ic_launcher_monochrome.xml",
        '<?xml version="1.0" encoding="utf-8"?>\n'
        '<!-- Generated by branding/tools/build_branding.py: edit that, not this. -->\n'
        '<vector xmlns:android="http://schemas.android.com/apk/res/android"\n'
        '    android:width="108dp" android:height="108dp"\n'
        '    android:viewportWidth="1024" android:viewportHeight="1024">\n'
        f'    <path android:fillColor="#FFFFFFFF" android:pathData="{d}" />\n'
        '</vector>\n')
    for dens, k in DENSITIES.items():
        out = os.path.join(ANDROID_RES, f"mipmap-{dens}", "ic_launcher_foreground.png")
        os.makedirs(os.path.dirname(out), exist_ok=True)
        render(s["suite"]["light"]["fg"], int(108 * k), out)
    # In-app icons: document icons for file lists, app icons for the types.
    nodpi = os.path.join(ANDROID_RES, "drawable-nodpi")
    os.makedirs(nodpi, exist_ok=True)
    for k in KINDS:
        render(s["doc"][k], 192, os.path.join(nodpi, f"doc_{k[:-1]}.png"))
        render(s["app"][k]["macos"], 192, os.path.join(nodpi, f"app_{k[:-1]}.png"))
    render(s["suite"]["light"]["macos"], 192, os.path.join(nodpi, "app_tinybuero.png"))


MAC_RES = os.path.abspath(os.path.join(ROOT, "..", "macos", "Resources"))

# The element types `iconutil` writes for a standard .iconset; all hold PNG data.
ICNS_ELEMENTS = [
    ("icp4", 16), ("ic11", 32), ("icp5", 32), ("ic12", 64),
    ("ic07", 128), ("ic13", 256), ("ic08", 256), ("ic14", 512),
    ("ic09", 512), ("ic10", 1024),
]


def write_icns(svg_path, out_path):
    """An .icns with every macOS size, each rendered from the vector (so
    Apple's iconutil isn't needed, and this runs on Linux too)."""
    import struct
    chunks = b""
    cache = {}
    for code, size in ICNS_ELEMENTS:
        if size not in cache:
            fd, tmp = tempfile.mkstemp(suffix=".png")
            os.close(fd)
            render(svg_path, size, tmp)
            with open(tmp, "rb") as f:
                cache[size] = f.read()
            os.unlink(tmp)
        data = cache[size]
        chunks += code.encode("ascii") + struct.pack(">I", len(data) + 8) + data
    with open(out_path, "wb") as f:
        f.write(b"icns" + struct.pack(">I", len(chunks) + 8) + chunks)


def export_macos(s):
    """The Mac app's icon (the smiling ü on its light tile) and the three
    document icons, as .icns files the build script copies into the app."""
    if not os.path.isdir(os.path.dirname(MAC_RES)):
        return
    os.makedirs(MAC_RES, exist_ok=True)
    write_icns(s["suite"]["light"]["macos"], os.path.join(MAC_RES, "AppIcon.icns"))
    names = {"longpages": "Longpage", "glidedecks": "Glidedeck", "flipfiles": "Flipfile"}
    for k, name in names.items():
        write_icns(s["doc"][k], os.path.join(MAC_RES, f"{name}.icns"))


def main():
    for p in (SVG, PNG, PREVIEW):
        os.makedirs(p, exist_ok=True)
        for old in os.listdir(p):
            os.unlink(os.path.join(p, old))
    s = {"suite": {}, "app": {}, "doc": {}}
    for key, dark in (("light", False), ("dark", True)):
        s["suite"][key] = {
            "macos": write(f"app-tinybuero-{key}-macos.svg", macos_icon(dark)),
            "square": write(f"app-tinybuero-{key}-square.svg", square_icon(dark)),
            "bg": write(f"app-tinybuero-{key}-adaptive-background.svg",
                        adaptive_background(dark)),
            "fg": write(f"app-tinybuero-{key}-adaptive-foreground.svg",
                        adaptive_foreground(dark)),
        }
    mono = write("app-tinybuero-adaptive-monochrome.svg", adaptive_monochrome())
    for key in ("light", "dark"):
        s["suite"][key]["mono"] = mono
    for k in KINDS:
        s["app"][k] = {
            "macos": write(f"app-{k}-macos.svg", type_macos(k)),
            "square": write(f"app-{k}-square.svg", type_square(k)),
            "bg": write(f"app-{k}-adaptive-background.svg", type_adaptive_background(k)),
            "fg": write(f"app-{k}-adaptive-foreground.svg", type_adaptive_foreground(k)),
            "mono": write(f"app-{k}-adaptive-monochrome.svg", type_adaptive_monochrome(k)),
        }
        s["doc"][k] = write(f"doc-{k[:-1]}.svg", doc_icon(k))
    write("wordmark.svg", wordmark(INK, LP["base"], GD["base"]))
    write("wordmark-on-dark.svg", wordmark("#FFFFFF", LP["on-dark"], GD["on-dark"]))

    for key in ("light", "dark"):
        render(s["suite"][key]["macos"], 1024,
               os.path.join(PNG, f"app-tinybuero-{key}-macos-1024.png"))
        render(s["suite"][key]["square"], 512,
               os.path.join(PNG, f"app-tinybuero-{key}-store-512.png"))
    for k in KINDS:
        render(s["app"][k]["macos"], 1024, os.path.join(PNG, f"app-{k}-macos-1024.png"))
        render(s["app"][k]["square"], 512, os.path.join(PNG, f"app-{k}-store-512.png"))
        render(s["doc"][k], 1024, os.path.join(PNG, f"doc-{k[:-1]}-1024.png"))
    for name in ("wordmark", "wordmark-on-dark"):
        subprocess.run(["rsvg-convert", "-w", "1600", "-o",
                        os.path.join(PNG, f"{name}-1600.png"),
                        os.path.join(SVG, f"{name}.svg")], check=True)
    build_previews(s)
    export_android(s)
    export_macos(s)
    print("done")


if __name__ == "__main__":
    main()
