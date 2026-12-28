"""Document kinds, the parsed document and block edits (port of Document.swift).

The text is the model: every edit produces new text, which is parsed again,
so anything the user didn't touch keeps its exact characters (COMMON §6.2).
"""

from __future__ import annotations

import os
from dataclasses import dataclass

from . import blocks as B
from . import inline as I
from .frontmatter import FrontMatter
from .sourcetext import SourceText, ends_with_break, is_blank

# --- kinds -------------------------------------------------------------------------------------------

LONGPAGE, GLIDEDECK, FLIPFILE, MARKDOWN, CSV = "longpage", "glidedeck", "flipfile", "md", "csv"
KINDS = (LONGPAGE, GLIDEDECK, FLIPFILE, MARKDOWN, CSV)
#: The three TinyBüro types, in the order they are offered.
TYPES = (LONGPAGE, GLIDEDECK, FLIPFILE)


def kind_from_name(name: str) -> str | None:
    """The kind for a file name, by its extension, or None."""
    lower = name.lower()
    if lower.endswith(".longpage"):
        return LONGPAGE
    if lower.endswith(".glidedeck"):
        return GLIDEDECK
    if lower.endswith(".flipfile"):
        return FLIPFILE
    if lower.endswith(".md") or lower.endswith(".markdown"):
        return MARKDOWN
    if lower.endswith(".csv"):
        return CSV
    return None


def shown_as(kind: str) -> str:
    """The type whose viewer shows this kind (plain Markdown as a longpage, CSV as a flipfile)."""
    return {MARKDOWN: LONGPAGE, CSV: FLIPFILE}.get(kind, kind)


def editable(kind: str) -> bool:
    """Whether TinyBüro edits this kind (plain CSV is view-only)."""
    return kind != CSV


def extension(kind: str) -> str:
    return kind


def sidecar_name(document_name: str) -> str:
    """The image sidecar's file name for a document (COMMON §9.2)."""
    return document_name + "-images"


def sidecar_path(document_path: str) -> str:
    return os.path.join(os.path.dirname(document_path), sidecar_name(os.path.basename(document_path)))


# --- the parsed document -----------------------------------------------------------------------------

@dataclass
class TopBlock:
    """A top-level block of a document body, with its line range in the whole file."""
    block: object
    start_line: int
    end_line: int


class ParsedDoc:
    __slots__ = ("source", "front_matter", "blocks")

    def __init__(self, source: SourceText, front_matter: FrontMatter, blocks: list[TopBlock]):
        self.source = source
        self.front_matter = front_matter
        self.blocks = blocks

    @property
    def text(self) -> str:
        return self.source.text

    def title(self) -> str | None:
        """The document's title: front matter, else the first level-1 heading."""
        t = self.front_matter.string("title")
        if t:
            return t
        for b in self.blocks:
            if isinstance(b.block, B.Heading) and b.block.level == 1:
                return I.plain_text(I.parse(b.block.text))
        return None

    def font(self) -> str:
        """The `font` key: sans (default), serif or mono (COMMON §3)."""
        f = self.front_matter.string("font")
        return f if f in ("serif", "mono") else "sans"

    def block_source(self, index: int) -> str:
        """The exact source of a block, line endings included."""
        b = self.blocks[index]
        return self.source.slice(b.start_line, b.end_line)

    def block_edit_text(self, index: int) -> str:
        """A block's source as the editor shows it: "\\n" line breaks, no trailing break."""
        return SourceText.to_lf(self.block_source(index)).rstrip("\n")

    @staticmethod
    def parse(text: str) -> "ParsedDoc":
        src = SourceText(text)
        fm = FrontMatter.parse(src)
        start = fm.body_start_line
        body = src.lines[min(start, len(src.lines)):]
        blocks = [TopBlock(b.block, b.start_line + start, b.end_line + start)
                  for b in B.parse(body, directives=True)]
        return ParsedDoc(src, fm, blocks)


# --- block edits ---------------------------------------------------------------------------------------
# Each returns the new text. Blocks the edit doesn't touch, and the blank lines
# between them, are carried over unchanged.

def _prepare(markdown: str, le: str) -> str:
    """Editor text ("\\n" breaks) ready to go into the file: file line endings, one trailing break."""
    t = SourceText.to_lf(markdown).rstrip("\n \t").lstrip("\n")
    return SourceText.with_ending(t, le) + le


def replace_block(doc: ParsedDoc, index: int, markdown: str) -> str:
    """Replaces block `index` with `markdown`; blank `markdown` deletes it."""
    if is_blank(markdown):
        return delete_block(doc, index)
    b = doc.blocks[index]
    src = doc.source
    return src.before(src.offset_of(b.start_line)) + _prepare(markdown, src.line_ending) + src.after(
        src.offset_of(b.end_line))


def insert_after(doc: ParsedDoc, index: int, markdown: str) -> str:
    """Inserts `markdown` as a new block after block `index` (-1: before the
    first block), separated from its neighbours by blank lines."""
    src = doc.source
    le = src.line_ending
    text = src.text
    block = _prepare(markdown, le)
    if not doc.blocks:
        # Only front matter (or nothing) so far: one blank line, then the block.
        base = (text if (not text or src.ends_with_newline) else text + le).rstrip("\r\n")
        return block if not base else base + le + le + block
    if index < 0:
        at = src.offset_of(doc.blocks[0].start_line)
        return src.before(at) + block + le + src.after(at)
    b = doc.blocks[index]
    at = src.offset_of(b.end_line)
    prefix = le
    if b.end_line == len(src.lines) and not src.ends_with_newline:
        # The block ends the file without a line ending.
        at = len(src.text)
        prefix = le + le
    next_blank = b.end_line >= len(src.lines) or is_blank(src.lines[b.end_line])
    suffix = "" if next_blank else le
    return src.before(at) + prefix + block + suffix + src.after(at)


def delete_block(doc: ParsedDoc, index: int) -> str:
    """Deletes block `index` and the blank lines that separated it."""
    src = doc.source
    b = doc.blocks[index]
    if index + 1 < len(doc.blocks):
        return src.before(src.offset_of(b.start_line)) + src.after(src.offset_of(doc.blocks[index + 1].start_line))
    if index > 0:
        prev = doc.blocks[index - 1]
        return src.before(src.offset_of(prev.end_line)) + src.after(src.offset_of(b.end_line))
    return src.before(src.offset_of(b.start_line)) + src.after(src.offset_of(b.end_line))


def move_block(doc: ParsedDoc, index: int, delta: int) -> str:
    """Swaps block `index` with its neighbour (`delta` = -1 up, +1 down)."""
    other = index + delta
    if other < 0 or other >= len(doc.blocks):
        return doc.text
    a, b = (other, index) if delta < 0 else (index, other)
    src = doc.source
    le = src.line_ending

    def body(i: int) -> str:
        s = doc.block_source(i)
        return s if ends_with_break(s) else s + le

    ba = doc.blocks[a]
    bb = doc.blocks[b]
    return (src.before(src.offset_of(ba.start_line)) + body(b)
            + src.text[src.offset_of(ba.end_line):src.offset_of(bb.start_line)] + body(a)
            + src.after(src.offset_of(bb.end_line)))


def move_block_to(doc: ParsedDoc, start: int, to: int) -> str:
    """Moves block `start` to position `to` (drag and drop), one swap at a time."""
    if start == to or not (0 <= start < len(doc.blocks)):
        return doc.text
    target = max(0, min(to, len(doc.blocks) - 1))
    d = doc
    i = start
    while i != target:
        step = 1 if target > i else -1
        d = ParsedDoc.parse(move_block(d, i, step))
        i += step
        if len(d.blocks) != len(doc.blocks):
            break  # blocks merged: stop rather than guess
    return d.text
