"""Markdown blocks as GTK widgets, for longpages, presenter notes and a
flipfile's notes (a port of the macOS Render.swift). Inline Markdown becomes
Pango markup in a Gtk.Label, whose links are clickable; the document's font
family and the zoom are applied as the label's base attributes.

Cards are drawn with Cairo instead (gtk4_cards.py), because their text
scales with the card.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gtk, Pango  # noqa: E402

from .. import blocks as B  # noqa: E402
from .. import inline as I  # noqa: E402
from .. import ui_prefs as U  # noqa: E402
from ..markup import escape as mescape  # noqa: E402
from ..markup import inline_markup  # noqa: E402
from ..sidecar import entry_of  # noqa: E402
from .gtk4_widgets import attrs, hbox, label, vbox  # noqa: E402


@dataclass
class RenderCtx:
    family: str = "Sans"
    zoom: float = 1.0
    images: object = None
    cache: object = None
    #: Called with a link's target; return True if handled.
    on_link: object = None
    #: While editing: called with (item index) when a checklist box is ticked.
    on_task: object = None
    selectable: bool = True
    clickable_links: bool = True
    dim: bool = False
    extra: dict = field(default_factory=dict)

    def s(self, v: float) -> int:
        return max(0, int(round(v * self.zoom)))


def _label(markup: str, ctx: RenderCtx, size: float, bold=False, semibold=False, xalign=0.0,
           line_height: float | None = None) -> Gtk.Label:
    lab = label(markup, markup=True, wrap=True, xalign=xalign, selectable=ctx.selectable)
    al = attrs(ctx.family, size * ctx.zoom, bold=bold, semibold=semibold)
    if line_height and hasattr(Pango, "attr_line_height_new"):
        al.insert(Pango.attr_line_height_new(line_height))
    lab.set_attributes(al)
    lab.set_hexpand(True)
    if ctx.dim:
        lab.add_css_class("quote-text")
    if ctx.on_link is not None:
        lab.connect("activate-link", lambda _l, uri: bool(ctx.on_link(uri)))
    return lab


def _inline(text: str, ctx: RenderCtx) -> str:
    return inline_markup(I.parse(text), clickable=ctx.clickable_links, code_background="#808080", code_alpha=18)


def blocks_box(blocks: list, ctx: RenderCtx, spacing: float = 12) -> Gtk.Box:
    box = vbox(spacing=ctx.s(spacing))
    for b in blocks:
        box.append(block_widget(b, ctx))
    return box


def block_widget(b, ctx: RenderCtx) -> Gtk.Widget:
    if isinstance(b, B.Heading):
        level = min(max(b.level, 1), 6)
        lab = _label(_inline(b.text, ctx), ctx, U.HEADING_SIZES[level - 1], bold=level <= 2, semibold=level > 2)
        lab.set_margin_top(ctx.s(8 if level <= 2 else 4))
        lab.add_css_class("heading-label")
        if level <= 2:
            return vbox(lab, Gtk.Separator(), spacing=ctx.s(4))
        return lab
    if isinstance(b, B.Paragraph):
        inl = I.parse(b.text)
        fig = I.figure(inl)
        if fig is not None:
            return figure(fig, ctx)
        return _label(inline_markup(inl, clickable=ctx.clickable_links, code_background="#808080", code_alpha=18),
                      ctx, U.BODY_SIZE, line_height=1.25)
    if isinstance(b, B.ThematicBreak):
        sep = Gtk.Separator()
        sep.set_margin_top(ctx.s(6))
        sep.set_margin_bottom(ctx.s(6))
        return sep
    if isinstance(b, B.Code):
        lab = label(b.code, selectable=ctx.selectable)
        lab.set_attributes(attrs("Monospace", 13 * ctx.zoom))
        sw = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.AUTOMATIC,
                                vscrollbar_policy=Gtk.PolicyType.NEVER, propagate_natural_height=True,
                                child=lab, hexpand=True)
        sw.add_css_class("codeblock")
        return sw
    if isinstance(b, B.Quote):
        if b.alert:
            _colour, icon, title = U.ALERTS.get(b.alert, U.ALERTS["NOTE"])
            head = hbox(Gtk.Image(icon_name=icon), label(title, "callout-title"), spacing=6)
            head.add_css_class("callout-title")
            t = head.get_last_child()
            t.set_attributes(attrs(ctx.family, 14 * ctx.zoom, semibold=True))
            box = vbox(head, blocks_box(b.children, ctx, 8), spacing=ctx.s(6))
            box.add_css_class("callout")
            box.add_css_class(f"callout-{b.alert.lower()}")
            return box
        bar = Gtk.Box()
        bar.add_css_class("quote-bar")
        inner = RenderCtx(**{**ctx.__dict__, "dim": True})
        return hbox(bar, blocks_box(b.children, inner), spacing=ctx.s(12))
    if isinstance(b, B.ListBlock):
        return list_widget(b, ctx)
    if isinstance(b, B.Table):
        return table_widget(b, ctx)
    if isinstance(b, B.Html):
        return placeholder("HTML isn’t shown", b.raw, ctx)
    if isinstance(b, (B.Leaf, B.Container)):
        raw = "\n".join(b.content[:4]) if isinstance(b, B.Container) else None
        return placeholder(f"“{b.directive.name}” block isn’t shown", raw, ctx)
    return Gtk.Box()


def placeholder(title: str, raw: str | None, ctx: RenderCtx) -> Gtk.Widget:
    box = vbox(label(title), spacing=4)
    box.get_first_child().set_attributes(attrs(ctx.family, 12 * ctx.zoom, semibold=True))
    if raw:
        lines = raw.split("\n")
        shown = "\n".join(lines[:4]) + ("\n…" if len(lines) > 4 else "")
        r = label(shown, ellipsize=False)
        r.set_attributes(attrs("Monospace", 12 * ctx.zoom))
        box.append(r)
    box.add_css_class("placeholder")
    return box


def figure(fig: I.Image, ctx: RenderCtx) -> Gtk.Widget:
    """A paragraph that is only an image (COMMON §4.3), with its title as the caption."""
    tex = None
    if entry_of(fig.src) and ctx.images is not None and ctx.cache is not None:
        tex = ctx.cache.texture(ctx.images, fig.src)
    if tex is not None:
        pic = Gtk.Picture(paintable=tex, can_shrink=True, content_fit=Gtk.ContentFit.CONTAIN)
        pic.set_alternative_text(fig.alt or None)
        pic.set_hexpand(True)
        w = vbox(pic, spacing=ctx.s(6))
    else:
        icon = Gtk.Image(icon_name="image-missing-symbolic", pixel_size=ctx.s(28))
        what = fig.alt or fig.src
        reason = "Image not found" if entry_of(fig.src) else "Images from outside the document aren’t loaded"
        box = vbox(icon, label(what, xalign=0.5, wrap=True), spacing=6, valign=Gtk.Align.CENTER)
        frame = Gtk.Box(hexpand=True)
        frame.append(box)
        box.set_hexpand(True)
        frame.add_css_class("figure-missing")
        frame.set_tooltip_text(f"{reason}: {fig.src}")
        w = vbox(frame, spacing=ctx.s(6))
    if fig.title:
        cap = label(fig.title, xalign=0.5, wrap=True, selectable=ctx.selectable)
        cap.set_attributes(attrs(ctx.family, 13 * ctx.zoom))
        cap.add_css_class("dim-label")
        w.append(cap)
    w.add_css_class("figure")
    return w


def list_widget(b: B.ListBlock, ctx: RenderCtx) -> Gtk.Widget:
    box = vbox(spacing=ctx.s(4 if b.tight else 10))
    for i, item in enumerate(b.items):
        if item.task is not None:
            marker = Gtk.CheckButton(active=item.task, valign=Gtk.Align.START)
            if ctx.on_task is not None:
                marker.connect("toggled", lambda _b, i=i: ctx.on_task(i))
                marker.set_tooltip_text("Tick or untick")
            else:
                marker.set_can_target(False)
                marker.set_focusable(False)
        else:
            text = f"{b.start + i}." if b.ordered else "•"
            marker = label(text, "dim-label", xalign=1.0, valign=Gtk.Align.START)
            marker.set_attributes(attrs(ctx.family, U.BODY_SIZE * ctx.zoom, bold=not b.ordered))
            marker.set_size_request(ctx.s(18), -1)
        content = blocks_box(item.children, ctx, 4 if b.tight else 8)
        content.set_hexpand(True)
        box.append(hbox(marker, content, spacing=ctx.s(8)))
    return box


def table_widget(b: B.Table, ctx: RenderCtx) -> Gtk.Widget:
    grid = Gtk.Grid(column_spacing=ctx.s(18), row_spacing=ctx.s(8))
    ncols = len(b.header)

    def cell(text: str, col: int, bold: bool) -> Gtk.Label:
        align = b.aligns[col] if col < len(b.aligns) else B.ALIGN_NONE
        x = {"center": 0.5, "right": 1.0}.get(align, 0.0)
        # The table scrolls sideways, so its height is asked for without a width, and a
        # wrapping label then answers with its height at its narrowest (one character per
        # line with WORD_CHAR). Cells wrap by word, only when long, and never narrower
        # than 16 characters.
        long = len(I.plain_text(I.parse(text))) > 40
        lab = label(_inline(text, ctx), markup=True, xalign=x, selectable=ctx.selectable)
        if long:
            lab.set_wrap(True)
            lab.set_wrap_mode(Pango.WrapMode.WORD)
            lab.set_width_chars(16)
            lab.set_max_width_chars(40)
        lab.set_attributes(attrs(ctx.family, 15 * ctx.zoom, semibold=bold))
        if ctx.on_link is not None:
            lab.connect("activate-link", lambda _l, uri: bool(ctx.on_link(uri)))
        return lab

    for c, h in enumerate(b.header):
        grid.attach(cell(h, c, True), c, 0, 1, 1)
    grid.attach(Gtk.Separator(), 0, 1, max(1, ncols), 1)
    for r, row in enumerate(b.rows):
        for c in range(ncols):
            grid.attach(cell(row[c] if c < len(row) else "", c, False), c, r + 2, 1, 1)
    sw = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.AUTOMATIC, vscrollbar_policy=Gtk.PolicyType.NEVER,
                            propagate_natural_height=True, child=grid, hexpand=True)
    sw.add_css_class("table-frame")
    return sw


def plain(text: str) -> str:
    return mescape(text)
