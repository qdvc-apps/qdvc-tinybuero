"""Glidedeck cards drawn with Cairo and Pango (GLIDEDECK §3), a port of the
macOS CardView and its Markdown rendering.

A card's text scales with the card: everything is measured in design units
of the 360 × 640 design area, so one painter serves the stage, the
thumbnails, the presenter and PNG files. The design area is always fully
visible: in a taller frame the extra height is bleed, and boxes move with
their anchor; in a wider frame the design area is centred and the
background extends sideways.
"""

from __future__ import annotations

import math

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("PangoCairo", "1.0")
import cairo  # noqa: E402
from gi.repository import Gtk, Pango, PangoCairo  # noqa: E402

from .. import blocks as B  # noqa: E402
from .. import glidedeck as G  # noqa: E402
from .. import inline as I  # noqa: E402
from .. import ui_prefs as U  # noqa: E402
from ..markup import inline_markup  # noqa: E402
from ..sidecar import entry_of  # noqa: E402

DW, DH = G.DESIGN_WIDTH, G.DESIGN_HEIGHT


def rgb(hexstr: str) -> tuple[float, float, float]:
    return U.hex_rgb(hexstr) or (0, 0, 0)


def rounded_rect(cr, x, y, w, h, r):
    r = max(0.0, min(r, w / 2, h / 2))
    cr.new_sub_path()
    cr.arc(x + w - r, y + r, r, -math.pi / 2, 0)
    cr.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
    cr.arc(x + r, y + h - r, r, math.pi / 2, math.pi)
    cr.arc(x + r, y + r, r, math.pi, 3 * math.pi / 2)
    cr.close_path()


def draw_cover(cr, surf, x, y, w, h):
    """An image filling the rectangle, cropped (scaledToFill)."""
    iw, ih = surf.get_width(), surf.get_height()
    if iw <= 0 or ih <= 0 or w <= 0 or h <= 0:
        return
    s = max(w / iw, h / ih)
    cr.save()
    cr.rectangle(x, y, w, h)
    cr.clip()
    cr.translate(x + (w - iw * s) / 2, y + (h - ih * s) / 2)
    cr.scale(s, s)
    cr.set_source_surface(surf, 0, 0)
    cr.get_source().set_filter(cairo.FILTER_GOOD)
    cr.paint()
    cr.restore()


class Style:
    """How Markdown is drawn: the family, a scale (a card's design unit), colours, alignment."""

    def __init__(self, family: str, scale: float, text: str, accent: str, align: str = "left",
                 dim: float = 1.0):
        self.family = family
        self.scale = scale
        self.text = rgb(text)
        self.text_hex = text
        self.accent = accent
        self.align = align
        self.dim = dim

    def s(self, v: float) -> float:
        return v * self.scale

    def dimmed(self) -> "Style":
        return Style(self.family, self.scale, self.text_hex, self.accent, self.align, self.dim * 0.75)

    def aligned(self, align: str) -> "Style":
        return Style(self.family, self.scale, self.text_hex, self.accent, align, self.dim)


class Painter:
    """Draws blocks top to bottom; every method returns the height it used.
    With draw=False it only measures (for centring and fitting)."""

    def __init__(self, cr, images, cache):
        self.cr = cr
        self.images = images
        self.cache = cache

    # --- text ---------------------------------------------------------------------------------------

    def layout(self, markup: str, style: Style, size: float, width: float, weight=Pango.Weight.NORMAL,
               family: str | None = None, spacing: float = 0, wrap: bool = True):
        lay = PangoCairo.create_layout(self.cr)
        fd = Pango.FontDescription()
        fd.set_family(family or style.family)
        fd.set_absolute_size(max(1.0, style.s(size)) * Pango.SCALE)
        fd.set_weight(weight)
        lay.set_font_description(fd)
        lay.set_markup(markup, -1)
        if wrap:
            lay.set_width(max(1, int(width * Pango.SCALE)))
            lay.set_wrap(Pango.WrapMode.WORD_CHAR)
        if spacing:
            lay.set_spacing(int(style.s(spacing) * Pango.SCALE))
        lay.set_alignment({"center": Pango.Alignment.CENTER, "right": Pango.Alignment.RIGHT}.get(
            style.align, Pango.Alignment.LEFT))
        return lay

    @staticmethod
    def height_of(lay) -> float:
        return lay.get_size()[1] / Pango.SCALE

    def text(self, lay, x, y, style: Style, alpha: float = 1.0, draw: bool = True,
             colour: tuple | None = None) -> float:
        if draw:
            r, g, b = colour or style.text
            self.cr.set_source_rgba(r, g, b, alpha * style.dim)
            self.cr.move_to(x, y)
            PangoCairo.show_layout(self.cr, lay)
        return self.height_of(lay)

    def markup(self, text: str, style: Style) -> str:
        return inline_markup(I.parse(text), link_colour=style.accent, code_background=style.text_hex,
                             code_alpha=10, clickable=False)

    # --- blocks -------------------------------------------------------------------------------------

    def blocks(self, blocks: list, x, y, w, style: Style, spacing: float = 12, draw: bool = True) -> float:
        h = 0.0
        for k, b in enumerate(blocks):
            if k:
                h += style.s(spacing)
            h += self.block(b, x, y + h, w, style, draw)
        return h

    def block(self, b, x, y, w, style: Style, draw: bool) -> float:
        cr = self.cr
        s = style.s
        if isinstance(b, B.Heading):
            level = min(max(b.level, 1), 6)
            top = s(8 if level <= 2 else 4)
            lay = self.layout(self.markup(b.text, style), style, U.HEADING_SIZES[level - 1], w,
                              Pango.Weight.BOLD if level <= 2 else Pango.Weight.SEMIBOLD)
            th = self.text(lay, x, y + top, style, draw=draw)
            h = top + th
            if level <= 2 and style.align == "left":
                if draw:
                    r, g, bb = style.text
                    cr.set_source_rgba(r, g, bb, 0.18 * style.dim)
                    cr.rectangle(x, y + h + s(4), w, max(1.0, s(1)))
                    cr.fill()
                h += s(4) + max(1.0, s(1))
            return h
        if isinstance(b, B.Paragraph):
            inl = I.parse(b.text)
            fig = I.figure(inl)
            if fig is not None:
                return self.figure(fig, x, y, w, style, draw)
            lay = self.layout(inline_markup(inl, link_colour=style.accent, code_background=style.text_hex,
                                            code_alpha=10, clickable=False), style, U.BODY_SIZE, w, spacing=3)
            return self.text(lay, x, y, style, draw=draw)
        if isinstance(b, B.ThematicBreak):
            if draw:
                r, g, bb = style.text
                cr.set_source_rgba(r, g, bb, 0.2 * style.dim)
                cr.rectangle(x, y + s(6), w, max(1.0, s(1)))
                cr.fill()
            return s(12) + max(1.0, s(1))
        if isinstance(b, B.Code):
            pad = s(12)
            lay = self.layout(_esc(b.code), style, 13, w - 2 * pad, family="Monospace", wrap=False)
            h = self.height_of(lay) + 2 * pad
            if draw:
                r, g, bb = style.text
                cr.save()
                rounded_rect(cr, x, y, w, h, s(8))
                cr.set_source_rgba(r, g, bb, 0.10)
                cr.fill_preserve()
                cr.clip()
                self.text(lay, x + pad, y + pad, style)
                cr.restore()
            return h
        if isinstance(b, B.Quote):
            if b.alert:
                colour, _icon, title = U.ALERTS.get(b.alert, U.ALERTS["NOTE"])
                pad = s(12)
                tl = self.layout(_esc(title), style.aligned("left"), 14, w - 2 * pad, Pango.Weight.SEMIBOLD)
                th = self.height_of(tl)
                ch = self.blocks(b.children, x + pad, 0, w - 2 * pad, style, 8, draw=False)
                h = 2 * pad + th + s(6) + ch
                if draw:
                    cr.save()
                    rounded_rect(cr, x, y, w, h, s(8))
                    cr.clip()
                    cr.set_source_rgba(*rgb(colour), 0.10)
                    cr.paint()
                    cr.set_source_rgb(*rgb(colour))
                    cr.rectangle(x, y, max(2.0, s(4)), h)
                    cr.fill()
                    cr.restore()
                    self.text(tl, x + pad, y + pad, style, colour=rgb(colour))
                    self.blocks(b.children, x + pad, y + pad + th + s(6), w - 2 * pad, style, 8)
                return h
            inner = style.dimmed()
            ch = self.blocks(b.children, x + s(15), y, w - s(15), inner, 12, draw)
            if draw:
                r, g, bb = style.text
                cr.set_source_rgba(r, g, bb, 0.4 * style.dim)
                rounded_rect(cr, x, y, max(2.0, s(3)), ch, s(1.5))
                cr.fill()
            return ch
        if isinstance(b, B.ListBlock):
            return self.list(b, x, y, w, style, draw)
        if isinstance(b, B.Table):
            return self.table(b, x, y, w, style, draw)
        if isinstance(b, B.Html):
            return self.placeholder("HTML isn’t shown", x, y, w, style, draw)
        if isinstance(b, (B.Leaf, B.Container)):
            return self.placeholder(f"“{b.directive.name}” block isn’t shown", x, y, w, style, draw)
        return 0.0

    def placeholder(self, text: str, x, y, w, style: Style, draw: bool) -> float:
        pad = style.s(10)
        lay = self.layout(_esc(text), style.aligned("left"), 12, w - 2 * pad, Pango.Weight.MEDIUM)
        h = self.height_of(lay) + 2 * pad
        if draw:
            cr = self.cr
            r, g, b = style.text
            cr.save()
            cr.set_dash([style.s(4), style.s(3)])
            cr.set_line_width(max(1.0, style.s(1)))
            rounded_rect(cr, x + 0.5, y + 0.5, w - 1, h - 1, style.s(6))
            cr.set_source_rgba(r, g, b, 0.35)
            cr.stroke()
            cr.restore()
            self.text(lay, x + pad, y + pad, style, alpha=0.75)
        return h

    def figure(self, fig: I.Image, x, y, w, style: Style, draw: bool) -> float:
        cr = self.cr
        s = style.s
        surf = self.cache.surface(self.images, fig.src) if entry_of(fig.src) else None
        if surf is not None:
            iw, ih = surf.get_width(), surf.get_height()
            dw = w
            dh = dw * ih / max(iw, 1)
            if dh > s(320):
                dh = s(320)
                dw = dh * iw / max(ih, 1)
            dx = x + (w - dw) / 2
            if draw:
                cr.save()
                rounded_rect(cr, dx, y, dw, dh, s(8))
                cr.clip()
                draw_cover(cr, surf, dx, y, dw, dh)
                cr.restore()
            h = dh
        else:
            h = s(120)
            if draw:
                r, g, b = style.text
                cr.save()
                cr.set_dash([s(5), s(4)])
                cr.set_line_width(max(1.0, s(1)))
                rounded_rect(cr, x + 0.5, y + 0.5, w - 1, h - 1, s(8))
                cr.set_source_rgba(r, g, b, 0.4)
                cr.stroke()
                cr.restore()
                lay = self.layout(_esc(fig.alt or fig.src), style.aligned("center"), 13, w - s(20))
                self.text(lay, x + s(10), y + (h - self.height_of(lay)) / 2, style, alpha=0.7)
        if fig.title:
            lay = self.layout(_esc(fig.title), style.aligned("center"), 13, w)
            h += s(6) + self.text(lay, x, y + h + s(6), style, alpha=0.75, draw=draw)
        return h

    def list(self, b: B.ListBlock, x, y, w, style: Style, draw: bool) -> float:
        s = style.s
        mw = s(18)
        gap = s(8)
        h = 0.0
        for i, item in enumerate(b.items):
            if i:
                h += s(4 if b.tight else 10)
            cy = y + h
            ch = self.blocks(item.children, x + mw + gap, cy, w - mw - gap, style.aligned("left"),
                             4 if b.tight else 8, draw)
            if draw:
                self.marker(b, i, item, x, cy, mw, style)
            h += max(ch, s(U.BODY_SIZE * 1.2))
        return h

    def marker(self, b: B.ListBlock, i: int, item: B.ListItem, x, y, mw, style: Style):
        cr = self.cr
        s = style.s
        if item.task is not None:
            size = s(13)
            bx, by = x + mw - size, y + s(4)
            cr.save()
            rounded_rect(cr, bx, by, size, size, s(3))
            if item.task:
                cr.set_source_rgb(*rgb(style.accent))
                cr.fill()
                cr.set_source_rgb(1, 1, 1) if style.accent != "#FFFFFF" else cr.set_source_rgb(*rgb(U.CRIMSON))
                cr.set_line_width(max(1.2, s(1.8)))
                cr.move_to(bx + size * 0.22, by + size * 0.52)
                cr.line_to(bx + size * 0.43, by + size * 0.72)
                cr.line_to(bx + size * 0.78, by + size * 0.3)
                cr.stroke()
            else:
                r, g, bb = style.text
                cr.set_source_rgba(r, g, bb, 0.6 * style.dim)
                cr.set_line_width(max(1.0, s(1.3)))
                cr.stroke()
            cr.restore()
            return
        text = f"{b.start + i}." if b.ordered else "•"
        lay = self.layout(_esc(text), style.aligned("right"), U.BODY_SIZE, mw,
                          Pango.Weight.NORMAL if b.ordered else Pango.Weight.BOLD)
        self.text(lay, x, y, style, alpha=0.75)

    def table(self, b: B.Table, x, y, w, style: Style, draw: bool) -> float:
        cr = self.cr
        s = style.s
        pad = s(12)
        hsp = s(18)
        vsp = s(8)
        ncols = max(1, len(b.header))
        inner = w - 2 * pad - hsp * (ncols - 1)
        rows = [b.header] + b.rows
        natural = [s(40)] * ncols
        for r_ in rows:
            for c in range(ncols):
                cell = r_[c] if c < len(r_) else ""
                lay = self.layout(self.markup(cell, style), style, 15, 0, wrap=False)
                natural[c] = min(s(320), max(natural[c], lay.get_size()[0] / Pango.SCALE))
        total = sum(natural)
        widths = natural if total <= inner else [max(s(24), n * inner / total) for n in natural]
        h = pad
        for ri, r_ in enumerate(rows):
            if ri == 1:
                if draw:
                    rr, g, bb = style.text
                    cr.set_source_rgba(rr, g, bb, 0.2)
                    cr.rectangle(x + pad, y + h, w - 2 * pad, max(1.0, s(1)))
                    cr.fill()
                h += max(1.0, s(1)) + vsp
            rh = 0.0
            cx = x + pad
            for c in range(ncols):
                cell = r_[c] if c < len(r_) else ""
                align = b.aligns[c] if c < len(b.aligns) else B.ALIGN_NONE
                st = style.aligned({"center": "center", "right": "right"}.get(align, "left"))
                lay = self.layout(self.markup(cell, style), st, 15, widths[c],
                                  Pango.Weight.SEMIBOLD if ri == 0 else Pango.Weight.NORMAL)
                rh = max(rh, self.text(lay, cx, y + h, st, draw=draw))
                cx += widths[c] + hsp
            h += rh + vsp
        h += pad - vsp
        if draw:
            rr, g, bb = style.text
            cr.save()
            cr.set_line_width(max(1.0, s(1)))
            rounded_rect(cr, x + 0.5, y + 0.5, w - 1, h - 1, s(8))
            cr.set_source_rgba(rr, g, bb, 0.18)
            cr.stroke()
            cr.restore()
        return h


def _esc(t: str) -> str:
    from ..markup import escape
    return escape(t)


# --- one card -------------------------------------------------------------------------------------------------

def paint_card(cr, w: float, h: float, doc, card: G.Card, number: int, total: int, numbers: str, images, cache,
               dark: bool, radius: float = 10.0) -> None:
    """Draws `card` filling (0, 0, w, h)."""
    if w <= 1 or h <= 1:
        return
    unit = w / DW if h / max(w, 1) >= DH / DW else h / DH
    offx = (w - unit * DW) / 2
    extra_h = h - unit * DH
    cr.save()
    if radius > 0:
        rounded_rect(cr, 0, 0, w, h, radius)
        cr.clip()
    token = card.background
    base = U.card_background(token, dark) or U.card_background("surface", dark)
    cr.set_source_rgb(*rgb(base))
    cr.paint()
    bg_surf = cache.surface(images, token) if entry_of(token) else None
    hero = card.layout == "hero"
    if bg_surf is not None:
        draw_cover(cr, bg_surf, 0, 0, w, h)
        if hero or card.layout != "content":
            grad = cairo.LinearGradient(0, 0, 0, h)
            grad.add_color_stop_rgba(0.4, 0, 0, 0, 0)
            grad.add_color_stop_rgba(1.0, 0, 0, 0, 0.6)
            cr.set_source(grad)
            cr.paint()
    white = bg_surf is not None and card.layout in ("hero", "title", "statement")
    fg = "#FFFFFF" if white else U.text_on(rgb(base))
    accent = "#FFFFFF" if fg == "#FFFFFF" else U.CRIMSON
    family = U.FONT_FAMILIES.get(doc.font(), "Sans")
    align = "center" if card.layout in ("title", "statement") else "left"
    p = Painter(cr, images, cache)
    flow = [doc.blocks[i].block for i in card.flow]
    pad = unit * 28
    inner_w = max(0.0, w - 2 * (offx + pad))
    x0 = offx + pad

    # Fitting (GLIDEDECK §3.2): reduce the text size down to 80%, then clip.
    available = h - unit * 40 - pad if card.layout in ("content", "blank") else h - 2 * pad
    scale = unit * U.layout_scale(card.layout)
    style = Style(family, scale, fg, accent, align)
    fh = p.blocks(flow, x0, 0, inner_w, style, draw=False) if flow else 0
    if fh > available > 0:
        shrink = max(0.8, available / fh)
        style = Style(family, scale * shrink, fg, accent, align)
        fh = p.blocks(flow, x0, 0, inner_w, style, draw=False)
    if flow:
        if card.layout in ("title", "statement"):
            top = (h - fh) / 2
        elif hero:
            top = h - unit * 48 - fh
        else:
            top = unit * 40
        p.blocks(flow, x0, top, inner_w, style)

    for box in card.boxes:
        paint_box(cr, p, box, unit, offx, extra_h, family, fg, dark, images, cache)

    if numbers != "none" and card.shows_number:
        text = f"{number} / {total}" if numbers == "number-of-total" else f"{number}"
        st = Style(family, unit, fg, accent, "right")
        lay = p.layout(_esc(text), st, 11, unit * 120, Pango.Weight.MEDIUM)
        lh = p.height_of(lay)
        p.text(lay, w - offx - unit * 18 - unit * 120, h - unit * 14 - lh, st, alpha=0.7)
    cr.restore()


def paint_box(cr, p: Painter, box: G.CardBox, unit, offx, extra_h, family, card_fg, dark, images, cache):
    shift = {"middle": extra_h / 2, "bottom": extra_h}.get(box.anchor, 0)
    bx, by = offx + unit * box.x, unit * box.y + shift
    bw, bh = unit * box.w, unit * box.h
    bg = U.box_background(box.style, dark)
    fg = U.text_on(rgb(bg)) if bg else card_fg
    accent = "#FFFFFF" if fg == "#FFFFFF" else U.CRIMSON
    align = {"center": "center", "right": "right"}.get(box.align, "left")
    cr.save()
    rounded_rect(cr, bx, by, bw, bh, unit * 14)
    cr.clip()
    if bg:
        cr.set_source_rgb(*rgb(bg))
        cr.paint()
    # An image alone in a box fills the box (GLIDEDECK §3.3).
    if len(box.blocks) == 1 and isinstance(box.blocks[0], B.Paragraph):
        fig = I.figure(I.parse(box.blocks[0].text))
        surf = cache.surface(images, fig.src) if fig is not None and entry_of(fig.src) else None
        if surf is not None:
            draw_cover(cr, surf, bx, by, bw, bh)
            cr.restore()
            return
    if box.style == "card":
        # A card-style box on a card of the same colour would vanish: a faint outline keeps its shape.
        r, g, b = rgb(fg)
        cr.set_source_rgba(r, g, b, 0.14)
        cr.set_line_width(max(1.0, unit))
        rounded_rect(cr, bx + 0.5, by + 0.5, bw - 1, bh - 1, unit * 14)
        cr.stroke()
    pad = unit * 14
    style = Style(family, unit, fg, accent, align)
    content_h = p.blocks(box.blocks, bx + pad, 0, bw - 2 * pad, style, 8, draw=False)
    top = by + pad
    if align == "center":
        top = by + max(pad, (bh - content_h) / 2)
    p.blocks(box.blocks, bx + pad, top, bw - 2 * pad, style, 8)
    cr.restore()


def card_frame(w: float, h: float, margin: float = 0.0) -> tuple[float, float, float, float]:
    """The 9:16 rectangle that fits in (w, h) less a margin, centred."""
    aw, ah = max(1.0, w - 2 * margin), max(1.0, h - 2 * margin)
    if ah / aw >= DH / DW:
        cw, ch = aw, aw * DH / DW
    else:
        ch, cw = ah, ah * DW / DH
    return (w - cw) / 2, (h - ch) / 2, cw, ch


def paint_shadow(cr, x, y, w, h, radius, strength=0.22, spread=14):
    """A soft drop shadow: a few translucent rounded rectangles."""
    steps = 6
    for k in range(steps, 0, -1):
        grow = spread * k / steps
        cr.set_source_rgba(0, 0, 0, strength / steps * 0.9)
        rounded_rect(cr, x - grow / 2, y - grow / 2 + spread * 0.35, w + grow, h + grow, radius + grow / 2)
        cr.fill()


def render_png(path: str, doc, card, number, total, numbers, images, cache, dark=False, width=720) -> None:
    """One card as a PNG (for tests, screenshots and, later, the PNG export)."""
    height = int(width * DH / DW)
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, width, height)
    paint_card(cairo.Context(surf), width, height, doc, card, number, total, numbers, images, cache, dark, 0)
    surf.write_to_png(path)


# --- the widget ---------------------------------------------------------------------------------------------------

class CardArea(Gtk.DrawingArea):
    """A card at its 9:16 shape inside whatever space it's given (or, `bleed`,
    filling a frame taller than 9:16, as on a phone)."""

    def __init__(self, images, cache, margin: float = 0, radius: float = 10, shadow: bool = False,
                 bleed: bool = False, bottom: float = 0):
        super().__init__()
        self.bottom = bottom  # room kept free under the card (for the stage's card navigator)
        self.images = images
        self.cache = cache
        self.margin = margin
        self.radius = radius
        self.shadow = shadow
        self.bleed = bleed
        self.doc = None
        self.cards: list[G.Card] = []
        self.index = 0
        self.dark = False
        self.set_draw_func(self._draw)

    def show(self, doc, cards: list[G.Card], index: int, dark: bool) -> None:
        self.doc, self.cards, self.index, self.dark = doc, cards, index, dark
        self.queue_draw()

    def frame(self, w, h):
        if self.bleed and h / max(w, 1) >= DH / DW:
            return 0, 0, w, h
        x, y, cw, ch = card_frame(w, max(1.0, h - self.bottom), self.margin)
        return x, y, cw, ch

    def _draw(self, _area, cr, w, h):
        if self.doc is None or not 0 <= self.index < len(self.cards):
            return
        x, y, cw, ch = self.frame(w, h)
        if self.shadow:
            paint_shadow(cr, x, y, cw, ch, self.radius)
        cr.translate(x, y)
        paint_card(cr, cw, ch, self.doc, self.cards[self.index], self.index + 1, len(self.cards),
                   G.card_numbers(self.doc), self.images, self.cache, self.dark, self.radius)
