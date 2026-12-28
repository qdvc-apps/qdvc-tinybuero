"""A very small 3D-to-SVG renderer for angled (Bluecurve-style) icons.

Scenes are built from flat panels (optionally with thickness), cylinders,
discs and swept surfaces, seen through one fixed axonometric camera so that
every icon in the set shares the same angle. Because the projection is
orthographic, a flat panel maps to the screen by an affine transform, so its
artwork (text lines, pictures, gradients) is drawn in the panel's own 2D
coordinates and placed with an SVG `matrix(...)`. Surfaces are shaded by a
single light and drawn back to front (painter's algorithm), which is enough
for the convex, non-intersecting objects these icons are made of.
"""

import math

import numpy as np

LIGHT = np.array([-0.45, 0.80, 0.55])
LIGHT = LIGHT / np.linalg.norm(LIGHT)


def rot_x(a):
    c, s = math.cos(a), math.sin(a)
    return np.array([[1, 0, 0], [0, c, -s], [0, s, c]])


def rot_y(a):
    c, s = math.cos(a), math.sin(a)
    return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])


def rot_z(a):
    c, s = math.cos(a), math.sin(a)
    return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])


def hex_rgb(h):
    return np.array([int(h[i:i + 2], 16) for i in (1, 3, 5)], float)


def rgb_hex(c):
    c = np.clip(np.round(c), 0, 255).astype(int)
    return "#%02X%02X%02X" % tuple(c)


def shade(colour, n, ambient=0.62, gain=0.48, spec=0.0, view=None):
    """Lambert shading of a base colour for a surface normal, plus an
    optional specular highlight."""
    n = n / np.linalg.norm(n)
    k = ambient + gain * max(0.0, float(n @ LIGHT))
    c = hex_rgb(colour) * min(k, 1.0)
    if k > 1.0:
        c = c + (255 - c) * (k - 1.0)
    if spec and view is not None:
        h = LIGHT + view
        h = h / np.linalg.norm(h)
        s = max(0.0, float(n @ h)) ** 28 * spec
        c = c + (255 - c) * s
    return rgb_hex(c)


def rounded_rect(w, h, r, n=6):
    """Outline of a rounded rectangle in 2D local coordinates (y down)."""
    pts = []
    for cx, cy, a0 in ((w - r, r, -90), (w - r, h - r, 0), (r, h - r, 90),
                       (r, r, 180)):
        for i in range(n + 1):
            a = math.radians(a0 + 90 * i / n)
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return pts


def hull(points):
    pts = sorted(set(points))
    if len(pts) < 3:
        return pts

    def cross(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    lower, upper = [], []
    for p in pts:
        while len(lower) >= 2 and cross(lower[-2], lower[-1], p) <= 0:
            lower.pop()
        lower.append(p)
    for p in reversed(pts):
        while len(upper) >= 2 and cross(upper[-2], upper[-1], p) <= 0:
            upper.pop()
        upper.append(p)
    return lower[:-1] + upper[:-1]


_UID = [0]


class Scene:
    def __init__(self, yaw=-32, pitch=20):
        self.R = rot_x(math.radians(pitch)) @ rot_y(math.radians(yaw))
        self.view = self.R.T @ np.array([0.0, 0.0, 1.0])  # towards camera
        self.items = []      # (depth, bias, fn(proj) -> svg)
        self.points = []     # every 3D point, for fitting
        self.defs = []
        self._id = 0

    # ---- utilities
    def uid(self, stem):
        _UID[0] += 1          # unique across scenes, so several can share an SVG
        return f"{stem}{_UID[0]}"

    def cam(self, p):
        return self.R @ np.asarray(p, float)

    def depth(self, p):
        return float(self.cam(p)[2])

    def facing(self, n):
        return float(np.asarray(n, float) @ self.view) > 0

    def add(self, depth, fn, pts3, bias=0.0):
        self.items.append((depth + bias, len(self.items), fn))
        self.points.extend(np.asarray(p, float) for p in pts3)

    # ---- primitives
    def polygon(self, pts3, fill, extra="", bias=0.0, depth=None):
        pts3 = [np.asarray(p, float) for p in pts3]
        d = depth if depth is not None else float(np.mean([self.depth(p) for p in pts3]))

        def fn(proj):
            pts = " ".join("%.1f,%.1f" % proj(p) for p in pts3)
            return f'<polygon points="{pts}" fill="{fill}" {extra}/>'
        self.add(d, fn, pts3, bias)

    def panel(self, origin, u, v, w, h, r, art=None, fill="#FFFFFF",
              thickness=0.0, edge="#D8D4CC", back_fill=None, bias=0.0,
              shading=True, units=100.0):
        """A rounded rectangular panel. origin is the 3D top-left corner;
        u and v are unit vectors along its width and down its height; w and
        h are its size in world units. `art(W, H)` returns SVG drawn in local
        coordinates W x H, where W = w * units (so artwork can be written in
        comfortable numbers). The panel's front faces along u x v... toward
        the side the camera sees; a panel seen from behind shows back_fill."""
        o, u, v = (np.asarray(x, float) for x in (origin, u, v))
        n = np.cross(v, u)  # front normal for (u right, v down)
        n = n / np.linalg.norm(n)
        W, H, Rr = w * units, h * units, r * units
        outline = rounded_rect(W, H, Rr)

        def to3(pt):
            return o + u * (pt[0] / units) + v * (pt[1] / units)
        front3 = [to3(p) for p in outline]
        front_visible = self.facing(n)
        back3 = [p - n * thickness for p in front3] if thickness else []
        d = float(np.mean([self.depth(p) for p in front3]))
        gid = self.uid("pc")

        def fn(proj):
            out = []
            if thickness:
                hp = hull([tuple(round(c, 2) for c in proj(p)) for p in front3 + back3])
                out.append('<polygon points="%s" fill="%s"/>'
                           % (" ".join("%.1f,%.1f" % q for q in hp), edge))
                # the visible face is the front if it faces us, else the back
            ox, oy = proj(o)
            ux, uy = (np.array(proj(o + u / units * 1.0)) - (ox, oy))
            vx, vy = (np.array(proj(o + v / units * 1.0)) - (ox, oy))
            if not front_visible and thickness:
                ox2, oy2 = proj(o - n * thickness)
                mat = f"matrix({ux:.5f} {uy:.5f} {vx:.5f} {vy:.5f} {ox2:.2f} {oy2:.2f})"
            else:
                mat = f"matrix({ux:.5f} {uy:.5f} {vx:.5f} {vy:.5f} {ox:.2f} {oy:.2f})"
            path = "M" + " L".join("%.2f,%.2f" % p for p in outline) + " Z"
            out.append(f'<g transform="{mat}">')
            out.append(f'<clipPath id="{gid}"><path d="{path}"/></clipPath>')
            face_fill = fill if (front_visible or back_fill is None) else back_fill
            out.append(f'<path d="{path}" fill="{face_fill}"/>')
            if art is not None and front_visible:
                out.append(f'<g clip-path="url(#{gid})">{art(W, H)}</g>')
            if shading:
                k = 0.62 + 0.48 * max(0.0, float((n if front_visible else -n) @ LIGHT))
                if k < 1:
                    out.append(f'<path d="{path}" fill="#0B0026" '
                               f'fill-opacity="{(1 - k) * 0.55:.3f}"/>')
                else:
                    out.append(f'<path d="{path}" fill="#FFFFFF" '
                               f'fill-opacity="{(k - 1) * 0.5:.3f}"/>')
            out.append("</g>")
            return "".join(out)
        self.add(d, fn, front3 + back3, bias)
        return n

    def cylinder(self, centre, axis, radius, length, colour, segments=56,
                 caps=True, cap_colour=None, spec=0.6, cap_art=None, bias=0.0):
        """A cylinder centred on `centre` along unit `axis`."""
        c, a = np.asarray(centre, float), np.asarray(axis, float)
        a = a / np.linalg.norm(a)
        t = np.cross(a, [0, 1, 0]) if abs(a[1]) < 0.9 else np.cross(a, [1, 0, 0])
        t = t / np.linalg.norm(t)
        b = np.cross(a, t)
        ends = (c - a * length / 2, c + a * length / 2)
        ring = [(math.cos(2 * math.pi * i / segments) * t
                 + math.sin(2 * math.pi * i / segments) * b) for i in range(segments)]
        for i in range(segments):
            n0, n1 = ring[i], ring[(i + 1) % segments]
            nm = (n0 + n1) / 2
            if not self.facing(nm):
                continue
            quad = [ends[0] + n0 * radius, ends[1] + n0 * radius,
                    ends[1] + n1 * radius, ends[0] + n1 * radius]
            col = shade(colour, nm, spec=spec, view=self.view)
            self.polygon(quad, col, f'stroke="{col}" stroke-width="0.8"', bias=bias,
                         depth=float(np.mean([self.depth(p) for p in quad])) - radius * 0.2)
        if caps:
            for sgn, e in ((-1, ends[0]), (1, ends[1])):
                if self.facing(a * sgn):
                    pts = [e + r_ * radius for r_ in ring]
                    col = shade(cap_colour or colour, a * sgn)
                    self.polygon(pts, col, bias=bias + 0.001,
                                 depth=self.depth(e) + radius * 0.3)
                    if cap_art:
                        cap_art(self, e, a * sgn, t, b, radius)

    def disc(self, centre, normal, radius, fill, extra="", segments=48, bias=0.0,
             depth=None):
        c, nrm = np.asarray(centre, float), np.asarray(normal, float)
        nrm = nrm / np.linalg.norm(nrm)
        t = np.cross(nrm, [0, 1, 0]) if abs(nrm[1]) < 0.9 else np.cross(nrm, [1, 0, 0])
        t = t / np.linalg.norm(t)
        b = np.cross(nrm, t)
        pts = [c + radius * (math.cos(2 * math.pi * i / segments) * t
                             + math.sin(2 * math.pi * i / segments) * b)
               for i in range(segments)]
        self.polygon(pts, fill, extra, bias=bias, depth=depth)

    def floor_shadow(self, centre, rx, rz, opacity=0.28, fid="fs", blur=14):
        c = np.asarray(centre, float)
        pts = [c + np.array([rx * math.cos(2 * math.pi * i / 48), 0,
                             rz * math.sin(2 * math.pi * i / 48)]) for i in range(48)]
        fid = self.uid(fid)
        self.defs.append(f'<filter id="{fid}" x="-30%" y="-30%" width="160%" '
                         f'height="160%"><feGaussianBlur stdDeviation="{blur}"/></filter>')
        self.polygon(pts, "#0B0026", f'fill-opacity="{opacity}" filter="url(#{fid})"',
                     depth=-1e9)

    # ---- output
    def render(self, box=(112, 112, 912, 912), extra_defs="", parts=False):
        """Fit the scene into `box` (x0, y0, x1, y1) of a 1024 canvas. With
        parts=True, return (defs, body) for composing into another SVG."""
        pts = np.array([self.cam(p) for p in self.points])
        xs, ys = pts[:, 0], -pts[:, 1]
        x0, x1, y0, y1 = xs.min(), xs.max(), ys.min(), ys.max()
        bw, bh = box[2] - box[0], box[3] - box[1]
        s = min(bw / (x1 - x0), bh / (y1 - y0))
        ox = box[0] + (bw - (x1 - x0) * s) / 2 - x0 * s
        oy = box[1] + (bh - (y1 - y0) * s) / 2 - y0 * s

        def proj(p):
            q = self.cam(p)
            return (q[0] * s + ox, -q[1] * s + oy)
        self.scale = s
        self.proj = proj
        body = [fn(proj) for _, _, fn in sorted(self.items, key=lambda t: (t[0], t[1]))]
        if parts:
            return "".join(self.defs) + extra_defs, "\n".join(body)
        return ('<svg xmlns="http://www.w3.org/2000/svg" width="1024" '
                'height="1024" viewBox="0 0 1024 1024">\n<defs>'
                + "".join(self.defs) + extra_defs + "</defs>\n"
                + "\n".join(body) + "\n</svg>\n")
