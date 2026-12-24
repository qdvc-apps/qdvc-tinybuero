#!/usr/bin/env python3
"""Generate TinyBüro's branding artwork: SVG masters, PNG renders and previews.

Everything is drawn from the geometry and palette in this file, so a change
of colour or proportion is made once here and re-run:

    python3 branding/tools/build_branding.py

Needs: rsvg-convert (librsvg), Pillow, numpy, fontTools, and the Inter
Display font (OFL) for the wordmark and preview labels. On macOS:
`brew install librsvg` and `pip install pillow numpy fonttools`.
"""

import json
import math
import os
import subprocess
import sys
import tempfile

import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
SVG = os.path.join(ROOT, "svg")
PNG = os.path.join(ROOT, "png")
PREVIEW = os.path.join(ROOT, "preview")

FONT_DIRS = ["/usr/share/fonts/opentype/inter", "/Library/Fonts",
             os.path.expanduser("~/Library/Fonts")]

with open(os.path.join(ROOT, "palette.json"), encoding="utf-8") as f:
    PAL = json.load(f)

INK = PAL["neutral"]["ink"]
PAPER = PAL["neutral"]["paper"]
LONG = PAL["longpage"]
GLIDE = PAL["glidedeck"]
RECORDS = PAL["records-candidates"]


# ----------------------------------------------------------------- helpers

def svg_doc(body, size=1024, defs=""):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{size}" '
            f'height="{size}" viewBox="0 0 1024 1024">\n'
            + (f"<defs>{defs}</defs>\n" if defs else "")
            + body + "\n</svg>\n")


def rrect(x, y, w, h, r, fill, extra=""):
    return (f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" '
            f'fill="{fill}" {extra}/>')


def write(name, text):
    path = os.path.join(SVG, name)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)
    return path


def render(svg_path, px, out_path):
    subprocess.run(["rsvg-convert", "-w", str(px), "-h", str(px), "-o",
                    out_path, svg_path], check=True)


def render_img(svg_path, px):
    with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as t:
        tmp = t.name
    render(svg_path, px, tmp)
    im = Image.open(tmp).convert("RGBA")
    im.load()
    os.unlink(tmp)
    return im


def font(size, weight="SemiBold"):
    for d in FONT_DIRS:
        p = os.path.join(d, f"InterDisplay-{weight}.otf")
        if os.path.exists(p):
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()


# ------------------------------------------------------ document icons
# All three share one optical box (about 720 x 880 in a 1024 canvas) and a
# white interior drawing language, but each has its own silhouette, so they
# stay distinguishable without colour (colour-vision deficiency, monochrome
# contexts, tiny sizes).

def longpage_icon(c):
    """A tall page whose text fades towards the bottom edge, with a scroll
    thumb and a "more below" chevron: the page keeps going."""
    x0, y0, w, h, r = 242, 72, 540, 880, 72
    x1, y1 = x0 + w, y0 + h
    parts = [rrect(x0, y0, w, h, r, c["base"]),
             rrect(x0 + 70, 178, 300, 76, 22, "#FFFFFF")]
    widths = [380, 330, 370, 260, 380, 320]
    opac = [0.95, 0.95, 0.9, 0.75, 0.55, 0.35]
    y = 318
    for lw, op in zip(widths, opac):
        parts.append(rrect(x0 + 70, y, lw, 46, 23, "#FFFFFF",
                           f'fill-opacity="{op}"'))
        y += 88
    cx, cy = x0 + w / 2, 866
    parts.append(f'<path d="M{cx - 58},{cy - 26} L{cx},{cy + 26} '
                 f'L{cx + 58},{cy - 26}" fill="none" stroke="#FFFFFF" '
                 f'stroke-width="34" stroke-linecap="round" '
                 f'stroke-linejoin="round"/>')
    parts.append(rrect(x1 - 50, 318, 18, 200, 9, "#FFFFFF",
                       'fill-opacity="0.55"'))
    return svg_doc("\n".join(parts))


def glidedeck_icon(c):
    """Three portrait cards, the front one showing a picture, a title and
    pager dots."""
    w, h, r = 450, 800, 60
    cards = [(372, 72, c["light"]), (302, 122, c["mid"]), (232, 172, c["base"])]
    parts = [rrect(x, y, w, h, r, col) for x, y, col in cards]
    fx, fy = 232, 172
    parts.append(rrect(fx + 60, fy + 70, w - 120, 300, 32, "#FFFFFF",
                       'fill-opacity="0.92"'))
    parts.append(rrect(fx + 60, fy + 430, 280, 64, 22, "#FFFFFF"))
    parts.append(rrect(fx + 60, fy + 530, 210, 44, 22, "#FFFFFF",
                       'fill-opacity="0.75"'))
    cx, cy = fx + w / 2, fy + 705
    for i, dx in enumerate((-56, 0, 56)):
        op = "1" if i == 0 else "0.5"
        parts.append(f'<circle cx="{cx + dx}" cy="{cy}" r="17" '
                     f'fill="#FFFFFF" fill-opacity="{op}"/>')
    return svg_doc("\n".join(parts))


def records_icon(c):
    """A card file seen from the front: landscape record cards standing one
    behind the other, the front one holding label/value rows, with the slot
    notch of a rotary card file at its bottom edge."""
    parts = [rrect(282, 182, 460, 240, 44, c["light"]),
             rrect(217, 257, 590, 240, 50, c["mid"])]
    fx, fy, fw, fh = 152, 332, 720, 520
    parts.append(notched_card(fx, fy, fw, fh, 56, c["base"], fx + fw / 2))
    y = fy + 96
    for vw in (340, 410, 280):
        parts.append(rrect(fx + 72, y + 6, 130, 34, 17, "#FFFFFF",
                           'fill-opacity="0.6"'))
        parts.append(rrect(fx + 236, y, vw, 46, 23, "#FFFFFF"))
        y += 108
    return svg_doc("\n".join(parts))


def notched_card(x, y, w, h, r, fill, notch_cx):
    """A rounded card with a rounded slot cut into the middle of its bottom
    edge (where a rotary card file's rail passes through)."""
    x1, y1 = x + w, y + h
    nw, nh, nr = 64, 46, 20
    d = (f"M{x + r},{y} H{x1 - r} Q{x1},{y} {x1},{y + r} "
         f"V{y1 - r} Q{x1},{y1} {x1 - r},{y1} "
         f"H{notch_cx + nw} V{y1 - nh + nr} "
         f"Q{notch_cx + nw},{y1 - nh} {notch_cx + nw - nr},{y1 - nh} "
         f"H{notch_cx - nw + nr} Q{notch_cx - nw},{y1 - nh} "
         f"{notch_cx - nw},{y1 - nh + nr} V{y1} "
         f"H{x + r} Q{x},{y1} {x},{y1 - r} V{y + r} Q{x},{y} {x + r},{y} Z")
    return f'<path d="{d}" fill="{fill}"/>'


# ----------------------------------------------------------- app icons
# Concept A, "the tiny ü": a geometric lowercase ü. Its two dots carry the
# two document colours, and the bowl is ink (or the records colour).
# Concept B, "the tiny Büro": a small office block whose three portrait
# windows (phone screens) are lit in the three document colours.

def monogram(cx, cy, s, u_col, dot_l, dot_r):
    sw = 150 * s
    xl, xr = cx - 180 * s, cx + 180 * s
    top, mid, rr = cy - 90 * s, cy + 90 * s, 180 * s
    bottom = mid + rr + sw / 2
    u = (f'<path d="M{xl},{top} V{mid} A{rr},{rr} 0 0 0 {xr},{mid}" '
         f'fill="none" stroke="{u_col}" stroke-width="{sw}"/>'
         f'<rect x="{xr - sw / 2}" y="{top}" width="{sw}" '
         f'height="{bottom - top}" fill="{u_col}"/>')
    dy, dr = cy - 262 * s, 84 * s
    dots = (f'<circle cx="{xl}" cy="{dy}" r="{dr}" fill="{dot_l}"/>'
            f'<circle cx="{xr}" cy="{dy}" r="{dr}" fill="{dot_r}"/>')
    return u + dots


def office(cx, cy, s, body, roof, windows, door):
    bw, bh = 520 * s, 470 * s
    x0, y0 = cx - bw / 2, cy - bh / 2 + 40 * s
    parts = [rrect(x0 - 30 * s, y0 - 60 * s, bw + 60 * s, 70 * s, 24 * s, roof),
             rrect(x0, y0, bw, bh, 18 * s, body)]
    ww, wh, gap = 110 * s, 190 * s, 45 * s
    wx = cx - (3 * ww + 2 * gap) / 2
    for i, col in enumerate(windows):
        parts.append(rrect(wx + i * (ww + gap), y0 + 60 * s, ww, wh, 22 * s, col))
    parts.append(rrect(cx - 60 * s, y0 + bh - 150 * s, 120 * s, 150 * s,
                       14 * s, door))
    return "".join(parts)


def app_concepts(records_col):
    return {
        "a": dict(name="Concept A: the tiny ü",
                  bg=PAPER,
                  art=lambda cx, cy, s: monogram(cx, cy, s, INK, LONG["base"],
                                                 GLIDE["base"]),
                  mono=lambda cx, cy, s, col: monogram(cx, cy, s, col, col, col)),
        "a-dark": dict(name="Concept A, dark",
                       bg=INK,
                       art=lambda cx, cy, s: monogram(cx, cy, s, PAPER,
                                                      LONG["on-dark"],
                                                      GLIDE["on-dark"]),
                       mono=None),
        "a-records": dict(name="Concept A, records-coloured bowl",
                          bg=PAPER,
                          art=lambda cx, cy, s: monogram(cx, cy, s, records_col,
                                                         LONG["base"],
                                                         GLIDE["base"]),
                          mono=None),
        "b": dict(name="Concept B: the tiny Büro",
                  bg=PAL["neutral"]["sky"],
                  art=lambda cx, cy, s: office(cx, cy, s, INK, INK,
                                               [LONG["base"], GLIDE["base"],
                                                records_col], PAPER),
                  mono=lambda cx, cy, s, col: office(cx, cy, s, col, col,
                                                     ["#000000"] * 3, "#000000")),
    }


def macos_icon(concept):
    # Apple's macOS app icon grid: an 824 x 824 rounded square centred in
    # the 1024 canvas, with a soft shadow below it.
    defs = ('<filter id="sh" x="-10%" y="-10%" width="120%" height="130%">'
            '<feDropShadow dx="0" dy="12" stdDeviation="14" '
            'flood-color="#000" flood-opacity="0.28"/></filter>')
    tile = rrect(100, 100, 824, 824, 185, concept["bg"], 'filter="url(#sh)"')
    return svg_doc(tile + concept["art"](512, 520, 0.84), defs=defs)


def adaptive_background(concept):
    return svg_doc(f'<rect width="1024" height="1024" fill="{concept["bg"]}"/>')


def adaptive_foreground(concept):
    # 108 dp canvas = 1024 px; keep art inside the 66 dp safe circle
    # (radius ~313 px) so no launcher mask can clip it.
    return svg_doc(concept["art"](512, 512, 0.70))


def adaptive_monochrome(concept):
    """Android 13+ themed icon layer: only the alpha channel matters, so
    details must be cut out (white in a mask), not drawn in another colour."""
    if concept["mono"] is None:
        return None
    art = concept["mono"](512, 512, 0.70, "#FFFFFF")
    defs = ('<mask id="m" maskUnits="userSpaceOnUse" x="0" y="0" '
            f'width="1024" height="1024">{art}</mask>')
    return svg_doc('<rect width="1024" height="1024" fill="#000000" '
                   'mask="url(#m)"/>', defs=defs)


def square_full(concept):
    """Full-bleed square (no mask): source for Icon Composer layers, the
    Play Store listing icon (512 px) and previews."""
    return svg_doc(f'<rect width="1024" height="1024" fill="{concept["bg"]}"/>'
                   + concept["art"](512, 512, 0.95))


# ------------------------------------------------------------ wordmark

def wordmark(text_col, dot_l, dot_r):
    from fontTools.ttLib import TTFont
    from fontTools.pens.svgPathPen import SVGPathPen
    from fontTools.pens.recordingPen import DecomposingRecordingPen
    from fontTools.pens.boundsPen import BoundsPen
    path = None
    for d in FONT_DIRS:
        p = os.path.join(d, "InterDisplay-Bold.otf")
        if os.path.exists(p):
            path = p
    if path is None:
        print("Inter Display not found; skipping wordmark", file=sys.stderr)
        return None, 0, 0
    f = TTFont(path)
    gs = f.getGlyphSet()
    cmap = f.getBestCmap()
    hmtx = f["hmtx"]
    upm = f["head"].unitsPerEm
    asc = f["hhea"].ascent
    x = 0
    paths = []
    for ch in "TinyBüro":
        gname = cmap[ord(ch)]
        rec = DecomposingRecordingPen(gs)
        gs[gname].draw(rec)
        # split into contours so the umlaut's dots can be recoloured
        contours, cur = [], []
        for op, args in rec.value:
            cur.append((op, args))
            if op in ("closePath", "endPath"):
                contours.append(cur)
                cur = []
        xh = f["OS/2"].sxHeight
        glyph_d = []  # a glyph's outer and inner contours share one path,
        # or counters (the holes in B, o) get filled in
        for cont in contours:
            bp = BoundsPen(gs)
            for op, args in cont:
                getattr(bp, op)(*args)
            sp = SVGPathPen(gs)
            for op, args in cont:
                getattr(sp, op)(*args)
            d = sp.getCommands()
            is_dot = ch == "ü" and bp.bounds and bp.bounds[1] > xh
            if is_dot:
                bx0, by0, bx1, by1 = bp.bounds
                ccx, ccy = (bx0 + bx1) / 2 + x, (by0 + by1) / 2
                rr = max(bx1 - bx0, by1 - by0) / 2 * 1.04
                col = dot_l if not any(p[0] == "dot" for p in paths) else dot_r
                paths.append(("dot", f'<circle cx="{ccx:.1f}" cy="{ccy:.1f}" '
                                     f'r="{rr:.1f}" fill="{col}"/>'))
            else:
                glyph_d.append(d)
        if glyph_d:
            paths.append(("glyph", f'<path transform="translate({x},0)" '
                                   f'd="{" ".join(glyph_d)}" fill="{text_col}"/>'))
        x += hmtx[gname][0] - 10  # slight tightening at display size
    width = x
    height = asc - f["hhea"].descent
    body = "".join(p[1] for p in paths)
    pad = 40
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" '
           f'viewBox="{-pad} {-asc - pad} {width + 2 * pad} {height + 2 * pad}" '
           f'width="{(width + 2 * pad) / 4:.0f}" height="{(height + 2 * pad) / 4:.0f}">'
           f'<g transform="scale(1,-1)">{body}</g></svg>\n')
    return svg, width, height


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
    lin = np.where(rgb <= 0.04045, rgb / 12.92, ((rgb + 0.055) / 1.055) ** 2.4)
    lin = np.clip(lin @ m.T, 0, 1)
    out = np.where(lin <= 0.0031308, 12.92 * lin, 1.055 * lin ** (1 / 2.4) - 0.055)
    a[..., :3] = out
    return Image.fromarray((a * 255).round().astype(np.uint8), "RGBA")


# --------------------------------------------------------------- previews

def label(draw, xy, text, size=26, col=INK, weight="SemiBold"):
    draw.text(xy, text, fill=col, font=font(size, weight))


def mask_circle(im):
    m = Image.new("L", im.size, 0)
    ImageDraw.Draw(m).ellipse([0, 0, im.size[0] - 1, im.size[1] - 1], fill=255)
    out = Image.new("RGBA", im.size, (0, 0, 0, 0))
    out.paste(im, (0, 0), m)
    return out


def adaptive_preview(bg_svg, fg_svg, px):
    """Simulate a launcher: composite at 108 dp and crop the central 72 dp."""
    full = int(px * 108 / 72)
    bg = render_img(bg_svg, full)
    fg = render_img(fg_svg, full)
    bg.alpha_composite(fg)
    off = (full - px) // 2
    return bg.crop((off, off, off + px, off + px))


def build_previews(svgs, records_names):
    os.makedirs(PREVIEW, exist_ok=True)

    # 1. App icons
    concepts = ["a", "a-dark", "a-records", "b"]
    W, rowh = 1700, 330
    sheet = Image.new("RGBA", (W, 120 + rowh * len(concepts)), PAPER)
    d = ImageDraw.Draw(sheet)
    label(d, (40, 30), "TinyBüro app icon concepts", 40)
    label(d, (40, 80), "macOS tile · Android launcher (circle, squircle) · "
          "small sizes · Android themed (monochrome)", 22, "#6B7280", "Regular")
    for i, k in enumerate(concepts):
        y = 120 + i * rowh
        label(d, (40, y + 10), svgs["app"][k]["name"], 26)
        mac = render_img(svgs["app"][k]["macos"], 256)
        sheet.alpha_composite(mac, (30, y + 50))
        ad = adaptive_preview(svgs["app"][k]["bg"], svgs["app"][k]["fg"], 200)
        sheet.alpha_composite(mask_circle(ad), (330, y + 78))
        d.ellipse([329, y + 77, 530, y + 278], outline="#D5D0C8", width=2)
        d.rounded_rectangle([559, y + 77, 760, y + 278], 61, outline="#D5D0C8",
                            width=2)
        sq = ad.copy()
        m = Image.new("L", sq.size, 0)
        ImageDraw.Draw(m).rounded_rectangle([0, 0, 199, 199], 60, fill=255)
        sq2 = Image.new("RGBA", sq.size, (0, 0, 0, 0))
        sq2.paste(sq, (0, 0), m)
        sheet.alpha_composite(sq2, (560, y + 78))
        x = 800
        for px in (96, 48, 32, 16):
            ic = render_img(svgs["app"][k]["macos"], px)
            sheet.alpha_composite(ic, (x, y + 178 - px // 2))
            x += px + 30
        if svgs["app"][k].get("mono"):
            mono = render_img(svgs["app"][k]["mono"], 300)
            # tint as Android 13+ themed icons do: tinted glyph on a pale disc
            a = np.asarray(mono)[..., 3]
            disc = Image.new("RGBA", (200, 200), (0, 0, 0, 0))
            ImageDraw.Draw(disc).ellipse([0, 0, 199, 199], fill="#D7E3F8")
            g = Image.new("RGBA", mono.size, "#1D3A6B")
            g.putalpha(Image.fromarray(a))
            g = g.crop((50, 50, 250, 250))
            disc.alpha_composite(g)
            sheet.alpha_composite(disc, (1150, y + 78))
            label(d, (1370, y + 160), "themed", 20, "#6B7280", "Regular")
    sheet.convert("RGB").save(os.path.join(PREVIEW, "app-icons.png"))

    # 2. Document icons on light and dark
    docs = [("Longpage", svgs["doc"]["longpage"]),
            ("Glidedeck", svgs["doc"]["glidedeck"])] + \
           [(f"Records ({n})", svgs["doc"][f"records-{n}"]) for n in records_names]
    W = 1700
    sheet = Image.new("RGBA", (W, 160 + 300 * len(docs)), PAPER)
    d = ImageDraw.Draw(sheet)
    label(d, (40, 30), "Document icons", 40)
    label(d, (40, 80), "256 · 64 · 32 · 16 px, on light and dark backgrounds",
          22, "#6B7280", "Regular")
    dark = Image.new("RGBA", (W // 2, 300 * len(docs)), INK)
    sheet.alpha_composite(dark, (W // 2, 140))
    for i, (name, path) in enumerate(docs):
        y = 140 + i * 300
        for half, col in ((0, INK), (W // 2, PAPER)):
            label(d, (half + 40, y + 20), name, 26, col)
            big = render_img(path, 230)
            sheet.alpha_composite(big, (half + 30, y + 60))
            x = half + 300
            for px in (64, 32, 16):
                ic = render_img(path, px)
                sheet.alpha_composite(ic, (x, y + 175 - px // 2))
                x += px + 40
    sheet.convert("RGB").save(os.path.join(PREVIEW, "document-icons.png"))

    # 3. Colour vision: the trio with each records candidate
    modes = ["Typical colour vision"] + list(CVD)
    W = 300 + 360 * len(modes)
    sheet = Image.new("RGBA", (W, 170 + 200 * len(records_names)), PAPER)
    d = ImageDraw.Draw(sheet)
    label(d, (40, 30), "Telling the three apart with colour-vision deficiency", 36)
    label(d, (40, 80), "Simulated with Machado et al. (2009), severity 1.0. "
          "Shapes differ too, so colour is never the only cue.",
          22, "#6B7280", "Regular")
    for j, m in enumerate(modes):
        label(d, (300 + j * 360, 130), m, 22)
    for i, n in enumerate(records_names):
        y = 170 + i * 200
        label(d, (40, y + 70), f"Records: {n}", 24)
        trio = Image.new("RGBA", (330, 120), (0, 0, 0, 0))
        for k, p in enumerate([svgs["doc"]["longpage"], svgs["doc"]["glidedeck"],
                               svgs["doc"][f"records-{n}"]]):
            trio.alpha_composite(render_img(p, 110), (k * 110, 5))
        for j, m in enumerate(modes):
            im = trio if j == 0 else simulate(trio, CVD[m])
            sheet.alpha_composite(im, (290 + j * 360, y + 20))
    sheet.convert("RGB").save(os.path.join(PREVIEW, "colour-vision.png"))


def build_banner(svgs):
    """A 1280 x 640 banner (GitHub's social preview size) for the suite."""
    W, H = 1280, 640
    im = Image.new("RGBA", (W, H), PAPER)
    d = ImageDraw.Draw(im)
    im.alpha_composite(render_img(svgs["app"]["a"]["macos"], 300), (90, 150))
    wm = Image.open(os.path.join(PNG, "wordmark-1600.png")).convert("RGBA")
    wm = wm.resize((760, int(wm.height * 760 / wm.width)), Image.LANCZOS)
    im.alpha_composite(wm, (430, 120))
    label(d, (448, 382), "An office suite reimagined for the phone.", 34,
          "#4B5563", "Medium")
    x = 448
    rec = PAL["records-recommended"]
    for key, name in (("longpage", "longpage"), ("glidedeck", "glidedeck"),
                      (f"records-{rec}", "records")):
        im.alpha_composite(render_img(svgs["doc"][key], 96), (x, 460))
        label(d, (x + 104, 492), name, 28, INK, "SemiBold")
        x += 260
    im.convert("RGB").save(os.path.join(PREVIEW, "banner.png"))


def main():
    for p in (SVG, PNG, PREVIEW):
        os.makedirs(p, exist_ok=True)
    svgs = {"doc": {}, "app": {}}

    svgs["doc"]["longpage"] = write("doc-longpage.svg", longpage_icon(LONG))
    svgs["doc"]["glidedeck"] = write("doc-glidedeck.svg", glidedeck_icon(GLIDE))
    for n, c in RECORDS.items():
        svgs["doc"][f"records-{n}"] = write(f"doc-records-{n}.svg",
                                            records_icon(c))

    rec_default = RECORDS[PAL["records-recommended"]]["base"]
    for k, c in app_concepts(rec_default).items():
        e = {"name": c["name"]}
        e["macos"] = write(f"app-{k}-macos.svg", macos_icon(c))
        e["bg"] = write(f"app-{k}-adaptive-background.svg", adaptive_background(c))
        e["fg"] = write(f"app-{k}-adaptive-foreground.svg", adaptive_foreground(c))
        e["square"] = write(f"app-{k}-square.svg", square_full(c))
        mono = adaptive_monochrome(c)
        if mono:
            e["mono"] = write(f"app-{k}-adaptive-monochrome.svg", mono)
        svgs["app"][k] = e

    for name, args in (("wordmark", (INK, LONG["base"], GLIDE["base"])),
                       ("wordmark-on-dark", (PAPER, LONG["on-dark"],
                                             GLIDE["on-dark"]))):
        svg, _, _ = wordmark(*args)
        if svg:
            write(f"{name}.svg", svg)

    # PNG renders at 1024 px (512 for the Play Store listing comes from the
    # square variant) for everything that is a finished icon.
    for k, e in svgs["app"].items():
        render(e["macos"], 1024, os.path.join(PNG, f"app-{k}-macos-1024.png"))
        render(e["square"], 512, os.path.join(PNG, f"app-{k}-store-512.png"))
    for k, p in svgs["doc"].items():
        render(p, 1024, os.path.join(PNG, f"doc-{k}-1024.png"))
    for name in ("wordmark", "wordmark-on-dark"):
        p = os.path.join(SVG, f"{name}.svg")
        if os.path.exists(p):
            subprocess.run(["rsvg-convert", "-w", "1600", "-o",
                            os.path.join(PNG, f"{name}-1600.png"), p], check=True)

    build_previews(svgs, list(RECORDS))
    build_banner(svgs)
    print("done")


if __name__ == "__main__":
    main()
