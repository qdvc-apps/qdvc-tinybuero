"""The three app emblems, as angled (Bluecurve-style) 3D objects.

Each function builds a scene with iso3d (one shared camera for the set) and
returns (defs, body) fitted into `box` (x0, y0, x1, y1) of a 1024 canvas, so
the same object can sit on an app icon tile, an Android adaptive icon layer
or the corner badge of a document icon. The objects are mostly light (paper,
white cards, pale metal) because they sit on a tile of their own colour.
Artwork on flat faces is drawn in the face's own coordinates: the `art(W, H)`
functions return SVG for a W x H face.
"""

import math

import numpy as np

from iso3d import Scene, shade

_n = [0]


def gid(stem):
    _n[0] += 1
    return f"{stem}{_n[0]}"


def lg(stops, x2=0, y2=1):
    """An inline linear gradient; returns (id, defs)."""
    i = gid("g")
    s = "".join(f'<stop offset="{o}" stop-color="{c}"'
                + (f' stop-opacity="{a}"' if a is not None else "") + "/>"
                for o, c, a in stops)
    return i, (f'<linearGradient id="{i}" x1="0" y1="0" x2="{x2}" y2="{y2}">'
               f"{s}</linearGradient>")


def rr(x, y, w, h, r, fill, extra=""):
    return (f'<rect x="{x:.2f}" y="{y:.2f}" width="{w:.2f}" height="{h:.2f}" '
            f'rx="{r:.2f}" fill="{fill}" {extra}/>')


def _shadow_blur(box):
    return max(2.0, (box[2] - box[0]) * 0.022)


# ------------------------------------------------------------- longpages

def page_art(P, B):
    """A web-page-like layout: a blue header, text, a link and a picture."""
    def art(W, H):
        paper, d1 = lg([(0, "#FFFFFF", None), (1, "#F2EFE8", None)])
        head, d2 = lg([(0, P["light"], None), (1, P["dark"], None)])
        gloss, d3 = lg([(0, "#FFFFFF", 0.35), (1, "#FFFFFF", 0)])
        img, d4 = lg([(0, P["lighter"], None), (1, "#A9DCF7", None)])
        u = W / 160
        out = [f"<defs>{d1}{d2}{d3}{d4}</defs>",
               rr(0, 0, W, H, 0, f"url(#{paper})"),
               rr(0, 0, W, 52 * u, 0, f"url(#{head})"),
               rr(0, 0, W, 20 * u, 0, f"url(#{gloss})"),
               rr(14 * u, 16 * u, 86 * u, 13 * u, 5 * u, "#FFFFFF"),
               rr(14 * u, 34 * u, 56 * u, 7 * u, 3.5 * u, "#FFFFFF", 'fill-opacity="0.7"')]
        y = 64 * u
        for lw, col in ((122, B["text-line"]), (108, B["text-line"]), (56, P["base"])):
            out.append(rr(14 * u, y, lw * u, 7.5 * u, 3.75 * u, col))
            y += 15 * u
        ix, iy, iw, ih = 14 * u, y + 4 * u, 128 * u, 44 * u
        out.append(rr(ix, iy, iw, ih, 6 * u, f"url(#{img})"))
        out.append(f'<circle cx="{ix + iw * 0.8:.2f}" cy="{iy + ih * 0.3:.2f}" '
                   f'r="{6 * u:.2f}" fill="#FFFFFF"/>')
        out.append(f'<path d="M{ix},{iy + ih - 5 * u} L{ix + 36 * u},{iy + 16 * u} '
                   f'L{ix + 62 * u},{iy + ih - 12 * u} L{ix + 86 * u},{iy + 24 * u} '
                   f'L{ix + iw},{iy + ih - 5 * u} V{iy + ih} H{ix} Z" '
                   f'fill="{P["light"]}"/>')
        y = iy + ih + 12 * u
        k = 0
        while y < H:
            out.append(rr(14 * u, y, (118 if k % 2 == 0 else 96) * u, 7.5 * u,
                          3.75 * u, B["text-line"]))
            y += 15 * u
            k += 1
        return "".join(out)
    return art


def longpages(P, B, box, shadow=True):
    """A sheet of paper whose bottom has curled up into a loose roll: the
    rest of the long page, not yet unrolled. No rollers or handles: just
    paper, with the open end of the roll showing its spiral."""
    sc = Scene()
    w, h, lean = 1.6, 2.2, math.radians(14)
    rad = 0.26
    u = np.array([1.0, 0, 0])
    v = np.array([0, -math.cos(lean), math.sin(lean)])
    n = np.cross(v, u)
    bottom = np.array([-w / 2, rad * 2 + 0.02, 0.0])
    top = bottom - v * h
    if shadow:
        sc.floor_shadow([0, 0, 0.3], 1.2, 0.45, blur=_shadow_blur(box))
    sc.panel(top, u, v, w, h, 0.0, art=page_art(P, B), thickness=0.018,
             edge="#DCD6CB")
    axis_c = np.array([0.0, bottom[1], bottom[2]]) + n * rad - np.array([0, 0.03, 0])
    sc.cylinder(axis_c, u, rad, w, "#F6F3EC", caps=False, spec=0.35, segments=144)
    # the open end of the roll that faces the camera: the inside of the
    # paper, shaded, with the spiral of the rolled layers
    for sgn in (-1, 1):
        nrm = u * sgn
        if not sc.facing(nrm):
            continue
        e = axis_c + nrm * (w / 2)
        t = np.array([0, 1.0, 0])
        b = np.cross(nrm, t)
        sc.disc(e, nrm, rad * 0.99, shade("#E2DCD0", -nrm),
                depth=sc.depth(e) + rad * 0.3)
        pts = []
        turns = 3.0
        for i in range(181):
            f = i / 180
            a = -math.pi / 2 + f * turns * 2 * math.pi
            r = rad * (0.97 - 0.62 * f)
            pts.append(e + nrm * 0.003 + r * (math.cos(a) * t + math.sin(a) * b))
        inner = e + nrm * 0.003

        def spiral(proj, pts=pts, inner=inner):
            pp = " ".join("%.1f,%.1f" % proj(p) for p in pts)
            sw = max(1.0, sc.scale * 0.022)
            cx, cy = proj(inner)
            return (f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{sc.scale * rad * 0.3:.1f}" '
                    f'fill="#C9C1B2" fill-opacity="0.6"/>'
                    f'<polyline points="{pp}" fill="none" stroke="#FFFFFF" '
                    f'stroke-width="{sw * 1.8:.1f}" stroke-linecap="round"/>'
                    f'<polyline points="{pp}" fill="none" stroke="#B3AA99" '
                    f'stroke-width="{sw * 0.6:.1f}" stroke-linecap="round"/>')
        sc.add(sc.depth(e) + rad * 0.3 + 0.01, spiral, pts)
    return sc.render(box=box, parts=True)


# ------------------------------------------------------------ glidedecks

def card_art(G, ghost=False, body=("#FFFFFF", "#F6EEF0")):
    """An onboarding-style screen on a white card: picture, title, pager."""
    def art(W, H):
        bg, d1 = lg([(0, body[0], None), (1, body[1], None)])
        sky, d2 = lg([(0, "#FFE6D6", None), (1, "#FFC3C8", None)])
        u = W / 130
        out = [f"<defs>{d1}{d2}</defs>", rr(0, 0, W, H, 0, f"url(#{bg})")]
        ix, iy, iw, ih = 12 * u, 12 * u, W - 24 * u, 92 * u
        if ghost:
            out.append(rr(ix, iy, iw, ih, 9 * u, G["lighter"]))
            out.append(rr(12 * u, 118 * u, 82 * u, 14 * u, 6 * u, G["lighter"]))
        else:
            cid = gid("cl")
            out.append(f'<clipPath id="{cid}">{rr(ix, iy, iw, ih, 9 * u, "#000")}</clipPath>')
            out.append(f'<g clip-path="url(#{cid})">' + rr(ix, iy, iw, ih, 0, f"url(#{sky})")
                       + f'<circle cx="{ix + iw - 26 * u}" cy="{iy + 30 * u}" r="{14 * u}" '
                         f'fill="{G["sun"]}"/>'
                       + f'<path d="M{ix - 3},{iy + ih} Q{ix + 28 * u},{iy + 48 * u} '
                         f'{ix + 60 * u},{iy + 66 * u} T{ix + iw + 3},{iy + 54 * u} '
                         f'V{iy + ih} Z" fill="{G["light"]}"/>'
                       + f'<path d="M{ix - 3},{iy + ih} Q{ix + 40 * u},{iy + 64 * u} '
                         f'{ix + iw + 3},{iy + 78 * u} V{iy + ih} Z" fill="{G["base"]}"/>'
                       + "</g>")
            out.append(rr(12 * u, 118 * u, 82 * u, 15 * u, 6 * u, G["base"]))
            out.append(rr(12 * u, 140 * u, 58 * u, 8 * u, 4 * u, "#EAD6DB"))
        for i, dx in enumerate((-14, 0, 14)):
            out.append(f'<circle cx="{W / 2 + dx * u:.2f}" cy="{H - 20 * u:.2f}" '
                       f'r="{4 * u:.2f}" fill="{G["base"]}" '
                       f'fill-opacity="{(1 if i == 0 else 0.35) * (0.5 if ghost else 1)}"/>')
        return "".join(out)
    return art


def glidedecks(G, box, shadow=True):
    """Three portrait cards with real thickness, standing one behind the
    other and receding into the distance."""
    sc = Scene()
    w, h, t = 1.3, 2.3, 0.07
    u = np.array([1.0, 0, 0])
    v = np.array([0, -1.0, 0])
    if shadow:
        sc.floor_shadow([0.45, 0, -0.6], 1.6, 0.9, opacity=0.25, blur=_shadow_blur(box))
    cards = [(True, ("#FFF2F4", "#FCE0E6"), "#EBC2CB"),
             (True, ("#FFF7F8", "#FDE9ED"), "#EFCCD3"),
             (False, ("#FFFFFF", "#F6EEF0"), "#E5BFC8")]
    for k, (ghost, body, edge) in enumerate(cards):
        back = 2 - k
        origin = np.array([-w / 2 + 0.42 * back, h, -0.62 * back])
        sc.panel(origin, u, v, w, h, 0.13, art=card_art(G, ghost, body),
                 thickness=t, edge=edge, fill=body[0])
    return sc.render(box=box, parts=True)


# ------------------------------------------------------------- flipfiles

def record_art(F, band=None, selected=False):
    def art(W, H):
        card, d1 = lg([(0, "#FFFFFF", None), (1, "#EEEAF7", None)])
        out = [f"<defs>{d1}</defs>", rr(0, 0, W, H, 0, f"url(#{card})")]
        u = W / 200
        if band:
            out.append(rr(0, 0, W, H * 0.09, 0, band))
        if selected:
            hd, d2 = lg([(0, F["light"], None), (1, F["base"], None)])
            out.insert(1, f"<defs>{d2}</defs>")
            out.append(rr(0, 0, W, 34 * u, 0, f"url(#{hd})"))
            out.append(rr(14 * u, 10 * u, 92 * u, 14 * u, 7 * u, "#FFFFFF"))
            y = 50 * u
            for vw in (86, 104, 70):
                out.append(rr(14 * u, y + 2 * u, 34 * u, 8 * u, 4 * u, "#BDB3E0"))
                out.append(rr(58 * u, y, vw * u, 11 * u, 5.5 * u, F["light"]))
                y += 20 * u
        else:
            for k in range(3):
                out.append(rr(14 * u, (22 + 22 * k) * u, (90 - 14 * k) * u, 7 * u,
                              3.5 * u, "#D9D3EC"))
        return "".join(out)
    return art


def flipfiles(F, box, shadow=True):
    """A rotary card file: cards fanned round an axle between two side
    frames with big knobs, on a base, all in pale lilac metal so it stands
    out on the navy-violet tile. The open card shows a record."""
    sc = Scene()
    cw, r0 = 2.0, 0.05
    u = np.array([1.0, 0, 0])
    hub_y = 1.05
    axle = np.array([0, hub_y, 0])
    metal, metal_dark = "#D8D0F2", "#A698D8"
    if shadow:
        sc.floor_shadow([0, 0, 0.05], 1.9, 0.95, opacity=0.35, blur=_shadow_blur(box))
    bw, bd, bt = 3.0, 1.5, 0.14
    sc.panel([-bw / 2, bt, -bd / 2], [1, 0, 0], [0, 0, 1], bw, bd, 0.28,
             fill=metal, thickness=bt, edge=metal_dark, bias=-50,
             art=lambda W, H: (lambda gi, d: f"<defs>{d}</defs>"
                               + rr(0, 0, W, H, 0, f"url(#{gi})"))(
                                   *lg([(0, "#EEEAFB", None), (1, "#C4B8EC", None)])))
    fx = cw / 2 + 0.2
    for sgn in (-1, 1):
        for face in (-1, 1):
            x = sgn * fx + face * 0.035
            nrm = np.array([face, 0, 0])
            if not sc.facing(nrm):
                continue
            pts = [[x, hub_y + 0.1, -0.13], [x, hub_y + 0.1, 0.13],
                   [x, bt, 0.55], [x, bt, -0.55]]
            sc.polygon(pts, shade(metal_dark, nrm))
        pts = [[sgn * fx - 0.035, hub_y + 0.1, 0.13], [sgn * fx + 0.035, hub_y + 0.1, 0.13],
               [sgn * fx + 0.035, bt, 0.55], [sgn * fx - 0.035, bt, 0.55]]
        sc.polygon(pts, shade(metal, np.array([0, 0.35, 0.94])))
    sc.cylinder(axle, u, 0.06, 2 * fx, "#B9B0DA", caps=False, spec=0.8)
    ch = 1.5
    angles = [(-82 + 9.5 * i) for i in range(8)] + [8]
    bands = ["#B9ABE6", None, F["light"], None, "#B9ABE6", None, F["light"], None]
    for i, deg in enumerate(angles):
        a = math.radians(deg)
        d = np.array([0, math.cos(a), math.sin(a)])
        origin = axle + np.array([-cw / 2, 0, 0]) + d * (r0 + ch)
        sel = deg == 8
        sc.panel(origin, u, -d, cw, ch, 0.09,
                 art=record_art(F, bands[i] if i < len(bands) else None, sel),
                 thickness=0.014, edge="#CFC7E6", back_fill="#E9E5F3", bias=0.02 * i)

    def hub(scene, e, nrm, t, b, r):
        scene.disc(e + nrm * 0.004, nrm, r * 0.42, shade("#FFFFFF", nrm),
                   depth=scene.depth(e) + r * 0.3 + 0.01)
    for sgn in (-1, 1):
        sc.cylinder(axle + np.array([sgn * (fx + 0.12), 0, 0]), u, 0.5, 0.17,
                    "#B3A6E2", spec=0.9, cap_colour="#CFC6F2", cap_art=hub)
    return sc.render(box=box, parts=True)
