"""Glidedeck cards (GLIDEDECK.md), port of Glidedeck.swift."""

from __future__ import annotations

from dataclasses import dataclass, field

from . import blocks as B
from . import directives as D
from . import inline as I
from .document import ParsedDoc
from .outline import heading_block
from .sourcetext import SourceText

DESIGN_WIDTH = 360
DESIGN_HEIGHT = 640
LAYOUTS = ["title", "content", "statement", "hero", "blank"]
BACKGROUNDS = ["surface", "surface-alt", "accent", "accent-soft", "inverse"]


@dataclass
class CardBox:
    """A free-placed box on a card (GLIDEDECK.md §3.3)."""
    x: int
    y: int
    w: int
    h: int
    anchor: str
    align: str
    style: str
    blocks: list


@dataclass
class Card:
    """One card (GLIDEDECK.md §2): from its `::card` line up to the next one.
    `directive` is None for content before the first `::card`."""
    index: int
    directive: D.DirectiveLine | None
    start_line: int   # document lines [start_line, end_line) of the whole card, its `::card` line included
    end_line: int
    flow: list[int] = field(default_factory=list)  # indexes into ParsedDoc.blocks of the flow content
    boxes: list[CardBox] = field(default_factory=list)
    notes: list | None = None

    @property
    def layout(self) -> str:
        return (self.directive.attr("layout") if self.directive else None) or "content"

    @property
    def background(self) -> str:
        return (self.directive.attr("background") if self.directive else None) or "surface"

    @property
    def id(self) -> str | None:
        return self.directive.attr("id") if self.directive else None

    @property
    def shows_number(self) -> bool:
        v = self.directive.attr("number") if self.directive else None
        if v == "true":
            return True
        if v == "false":
            return False
        return self.layout != "title"


def cards(doc: ParsedDoc) -> list[Card]:
    out: list[Card] = []
    body = doc.front_matter.body_start_line
    body_end = len(doc.source.lines)
    starts = [i for i, b in enumerate(doc.blocks) if isinstance(b.block, B.Leaf) and b.block.directive.name == "card"]
    leading = bool(doc.blocks) and (not starts or starts[0] > 0)
    groups: list[tuple[int | None, range]] = []
    if leading:
        groups.append((None, range(0, starts[0] if starts else len(doc.blocks))))
    for k, s in enumerate(starts):
        end = starts[k + 1] if k + 1 < len(starts) else len(doc.blocks)
        groups.append((s, range(s + 1, max(s + 1, end))))
    for k, (card_idx, rng) in enumerate(groups):
        directive = doc.blocks[card_idx].block.directive if card_idx is not None else None
        start_line = doc.blocks[card_idx].start_line if card_idx is not None else body
        if k + 1 < len(groups) and groups[k + 1][0] is not None:
            end_line = doc.blocks[groups[k + 1][0]].start_line
        else:
            end_line = body_end
        flow, boxes, notes = [], [], None
        for bi in rng:
            blk = doc.blocks[bi].block
            if isinstance(blk, B.Container) and blk.directive.name == "box":
                d = blk.directive
                boxes.append(CardBox(
                    x=d.int_attr("x") or 0, y=d.int_attr("y") or 0,
                    w=_or(d.int_attr("w"), DESIGN_WIDTH), h=_or(d.int_attr("h"), 100),
                    anchor=d.attr("anchor") or "top", align=d.attr("align") or "left",
                    style=d.attr("style") or "plain",
                    blocks=[x.block for x in B.parse(blk.content)]))
            elif isinstance(blk, B.Container) and blk.directive.name == "notes":
                notes = [x.block for x in B.parse(blk.content)]
            elif isinstance(blk, B.Container) and blk.directive.name == "attachment":
                pass  # not part of this format any more; preserved, not shown
            else:
                flow.append(bi)
        out.append(Card(k, directive, start_line, end_line, flow, boxes, notes))
    return out


def _or(v, default):
    return default if v is None else v


def card_title(doc: ParsedDoc, card: Card) -> str | None:
    """A card's title for outlines: its first heading, else its first line of text."""
    for i in card.flow:
        blk = doc.blocks[i].block
        if isinstance(blk, B.Heading):
            return I.plain_text(I.parse(blk.text))
        if isinstance(blk, B.Paragraph):
            return I.plain_text(I.parse(blk.text))[:80]
    return None


def card_numbers(doc: ParsedDoc) -> str:
    """`card-numbers`: none, number or number-of-total."""
    v = doc.front_matter.string("card-numbers")
    return v if v in ("number", "number-of-total") else "none"


def glide_vertical(doc: ParsedDoc) -> bool:
    return doc.front_matter.string("glide") == "vertical"


def transition(doc: ParsedDoc) -> str:
    """`transition`: glide (default), fade or none."""
    v = doc.front_matter.string("transition")
    return v if v in ("fade", "none") else "glide"


def body_edit_text(doc: ParsedDoc, card: Card) -> str:
    """The card's content (everything after its `::card` line) as the editor shows it."""
    start = card.start_line + 1 if card.directive is not None else card.start_line
    return SourceText.to_lf(doc.source.slice(start, card.end_line)).strip("\n")


def _chunk(directive_line: str | None, body: str, le: str) -> str:
    b = SourceText.with_ending(SourceText.to_lf(body).strip("\n"), le)
    s = ""
    if directive_line is not None:
        s += directive_line + le
    if b:
        if directive_line is not None:
            s += le
        s += b + le
    s += le
    return s


def _original_directive_line(doc: ParsedDoc, card: Card) -> str | None:
    return doc.source.lines[card.start_line] if card.directive is not None else None


def replace_body(doc: ParsedDoc, card: Card, body: str) -> str:
    """Replaces a card's content, keeping its `::card` line exactly as it was."""
    return _splice(doc, card, _chunk(_original_directive_line(doc, card), body, doc.source.line_ending))


def replace_directive(doc: ParsedDoc, card: Card, attrs: list[D.Attr]) -> str:
    """Rewrites a card's `::card` line with `attrs` (adding one to an implicit first card)."""
    line = D.format_line(D.DirectiveLine(2, "card", None, attrs))
    src = doc.source
    if card.directive is not None:
        start = src.offset_of(card.start_line)
        end = src.offset_of(card.start_line + 1)
        had_ending = end > start + len(src.lines[card.start_line])
        return src.before(start) + line + (src.line_ending if had_ending else "") + src.after(end)
    at = src.offset_of(card.start_line)
    return src.before(at) + line + src.line_ending + src.line_ending + src.after(at)


def _splice(doc: ParsedDoc, card: Card, chunk: str) -> str:
    src = doc.source
    start = src.offset_of(card.start_line)
    end = src.offset_of(card.end_line)
    c = chunk
    # The last card ends the file: end with exactly one line ending.
    if card.end_line >= len(src.lines):
        c = c.rstrip("\r\n") + src.line_ending
    return src.before(start) + c + src.after(end)


def insert_after(doc: ParsedDoc, cs: list[Card], index: int, layout: str, body: str) -> str:
    """Inserts a new card after card `index` (-1: first)."""
    src = doc.source
    le = src.line_ending
    text = src.text
    line = D.format_line(D.DirectiveLine(2, "card", None, [D.Attr("layout", layout)]))
    c = _chunk(line, body, le)
    trimmed = c.rstrip("\r\n")
    if not cs:
        base = text.rstrip("\r\n")
        return trimmed + le if not base else base + le + le + trimmed + le
    if index < 0:
        at = src.offset_of(cs[0].start_line)
        return src.before(at) + c + src.after(at)
    card = cs[index]
    if card.end_line >= len(src.lines):
        return text.rstrip("\r\n") + le + le + trimmed + le
    at = src.offset_of(card.end_line)
    return src.before(at) + c + src.after(at)


def delete(doc: ParsedDoc, cs: list[Card], index: int) -> str:
    src = doc.source
    card = cs[index]
    result = src.before(src.offset_of(card.start_line)) + src.after(src.offset_of(card.end_line))
    return result.rstrip("\r\n") + src.line_ending if index == len(cs) - 1 else result


def move(doc: ParsedDoc, cs: list[Card], index: int, delta: int) -> str:
    """Swaps card `index` with its neighbour (`delta` -1 or +1)."""
    other = index + delta
    if other < 0 or other >= len(cs):
        return doc.text
    a, b = (other, index) if delta < 0 else (index, other)
    ca, cb = cs[a], cs[b]
    # An implicit first card (no `::card` line) stays first.
    if ca.directive is None or cb.directive is None:
        return doc.text
    src = doc.source
    le = src.line_ending

    def chunk_of(c: Card) -> str:
        return src.slice(c.start_line, c.end_line).rstrip("\r\n") + le + le

    result = src.before(src.offset_of(ca.start_line)) + chunk_of(cb) + chunk_of(ca) + src.after(
        src.offset_of(cb.end_line))
    return result.rstrip("\r\n") + le if cb.end_line >= len(src.lines) else result


def move_to(doc: ParsedDoc, start: int, to: int) -> str:
    """Moves card `start` to position `to` (drag and drop in the navigator)."""
    d = doc
    cs = cards(d)
    if start == to or not (0 <= start < len(cs)):
        return doc.text
    target = max(0, min(to, len(cs) - 1))
    i = start
    while i != target:
        step = 1 if target > i else -1
        nxt = move(d, cs, i, step)
        if nxt == d.text:
            break  # the implicit first card can't move
        d = ParsedDoc.parse(nxt)
        cs = cards(d)
        i += step
    return d.text


def card_index(doc: ParsedDoc, anchor: str) -> int | None:
    """The card with `id`, or the card holding the heading whose anchor is `anchor`."""
    cs = cards(doc)
    for c in cs:
        if c.id == anchor:
            return c.index
    if anchor.startswith("card-"):
        try:
            n = int(anchor[5:])
            if 1 <= n <= len(cs):
                return n - 1
        except ValueError:
            pass
    block = heading_block(doc, anchor)
    if block is None:
        return None
    for c in cs:
        if block in c.flow:
            return c.index
    return None
