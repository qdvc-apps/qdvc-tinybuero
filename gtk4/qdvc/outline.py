"""Heading anchors, outlines, word counts and new-document templates
(port of Misc.swift)."""

from __future__ import annotations

from dataclasses import dataclass

from . import blocks as B
from . import inline as I
from .frontmatter import quote


class Slugger:
    """GitHub-style heading anchors (COMMON §4.5)."""

    def __init__(self):
        self._used: dict[str, int] = {}

    def slug(self, heading: str) -> str:
        base = "".join("-" if c == " " else c for c in heading.lower() if c.isalnum() or c in " -_")
        n = self._used.get(base)
        self._used[base] = (n or 0) + 1
        return base if n is None else f"{base}-{n}"


@dataclass
class OutlineEntry:
    level: int
    title: str
    target: int  # the block index (longpage) or card index (glidedeck) it points to


def longpage(doc) -> list[OutlineEntry]:
    """Level 1 to 3 headings of a longpage, each pointing at its block index."""
    out = []
    for i, b in enumerate(doc.blocks):
        if isinstance(b.block, B.Heading) and b.block.level <= 3:
            out.append(OutlineEntry(b.block.level, I.plain_text(I.parse(b.block.text)), i))
    return out


def heading_block(doc, anchor: str) -> int | None:
    """The block index of the heading whose GitHub-style anchor is `anchor` (COMMON §4.5)."""
    slugger = Slugger()
    for i, b in enumerate(doc.blocks):
        if isinstance(b.block, B.Heading) and slugger.slug(I.plain_text(I.parse(b.block.text))) == anchor:
            return i
    return None


def word_count(doc) -> int:
    """A rough word count of a document's text blocks, for the inspector."""
    n = 0

    def count(s: str):
        nonlocal n
        n += len(s.split())

    def walk(bs):
        for b in bs:
            if isinstance(b, (B.Heading, B.Paragraph)):
                count(I.plain_text(I.parse(b.text)))
            elif isinstance(b, B.Quote):
                walk(b.children)
            elif isinstance(b, B.ListBlock):
                for item in b.items:
                    walk(item.children)
            elif isinstance(b, B.Table):
                for c in b.header:
                    count(c)
                for row in b.rows:
                    for c in row:
                        count(c)

    walk([b.block for b in doc.blocks])
    return n


# --- new documents --------------------------------------------------------------------------------------

def template_longpage(title: str) -> str:
    return f'---\ntinybuero: "longpage/1"\ntitle: {quote(title)}\n---\n\n# {title}\n\nStart writing here.\n'


def template_glidedeck(title: str) -> str:
    return (f'---\ntinybuero: "glidedeck/1"\ntitle: {quote(title)}\ncard-numbers: "number-of-total"\n---\n\n'
            f"::card{{layout=title background=accent}}\n\n# {title}\n\nA subtitle\n\n"
            "::card{layout=content}\n\n## A first point\n\n- One thing\n- Another thing\n")


def template_flipfile(title: str) -> str:
    return (f'---\ntinybuero: "flipfile/1"\ntitle: {quote(title)}\n---\n\n'
            ":::fields\nName type=text role=title\nNotes type=longtext\n:::\n\n"
            ":::records\n_id,Name,Notes\n:::\n")


def template(kind: str, title: str) -> str:
    return {"glidedeck": template_glidedeck, "flipfile": template_flipfile}.get(kind, template_longpage)(title)
