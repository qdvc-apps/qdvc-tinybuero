"""The block structure of TinyBüro Markdown (COMMON §4, §5): CommonMark
blocks, GFM tables, task list items and alerts, plus top-level directives.

A line-for-line port of the macOS core (MarkdownBlocks.swift), itself a port
of the Android core, so all three apps see the same blocks. Known gaps, all
of which only affect how a block is *shown* (never what is saved, since
untouched blocks are written back from their source text):

- link reference definitions and reference-style links,
- HTML blocks are recognised only by their first line,
- list items' lazy continuation is simplified.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from . import directives as D
from .sourcetext import is_blank

# --- the blocks ---------------------------------------------------------------------------------------

ALIGN_NONE, ALIGN_LEFT, ALIGN_CENTER, ALIGN_RIGHT = "none", "left", "center", "right"


@dataclass
class Heading:
    level: int
    text: str


@dataclass
class Paragraph:
    text: str


@dataclass
class ThematicBreak:
    pass


@dataclass
class Code:
    info: str
    code: str


@dataclass
class Quote:
    children: list
    alert: str | None = None  # NOTE, TIP, IMPORTANT, WARNING or CAUTION for GitHub alerts


@dataclass
class ListItem:
    task: bool | None  # None for an ordinary item, else whether its box is ticked
    children: list


@dataclass
class ListBlock:
    ordered: bool
    start: int
    items: list
    tight: bool


@dataclass
class Table:
    header: list
    aligns: list
    rows: list


@dataclass
class Html:
    raw: str


@dataclass
class Leaf:
    directive: D.DirectiveLine


@dataclass
class Container:
    directive: D.DirectiveLine
    content: list = field(default_factory=list)
    closed: bool = True


def directive_of(block) -> D.DirectiveLine | None:
    return block.directive if isinstance(block, (Leaf, Container)) else None


def container_name(block) -> str | None:
    return block.directive.name if isinstance(block, Container) else None


@dataclass
class Located:
    """A block with the range of lines it came from (`end_line` exclusive)."""
    block: object
    start_line: int
    end_line: int


# --- patterns -------------------------------------------------------------------------------------------

ATX = re.compile(r" {0,3}(#{1,6})(?:[ \t]+(.*?))?(?:[ \t]+#+)?[ \t]*")
FENCE = re.compile(r"( {0,3})(`{3,}|~{3,})(.*)")
THEMATIC = re.compile(r" {0,3}(?:(?:\*[ \t]*){3,}|(?:-[ \t]*){3,}|(?:_[ \t]*){3,})")
QUOTE_START = re.compile(r" {0,3}>")
SETEXT1 = re.compile(r" {0,3}=+[ \t]*")
SETEXT2 = re.compile(r" {0,3}-+[ \t]*")
HTML_START = re.compile(r" {0,3}<(?:!--|/?[A-Za-z][A-Za-z0-9-]*(?:[\s/>]|$)|\?|![A-Z])")
BULLET = re.compile(r"( {0,3})([-+*])([ \t]+|$)(.*)")
ORDERED = re.compile(r"( {0,3})([0-9]{1,9})([.)])([ \t]+|$)(.*)")
DELIM_ROW = re.compile(r" {0,3}\|?[ \t]*:?-+:?[ \t]*(\|[ \t]*:?-+:?[ \t]*)*\|?[ \t]*")
ALERT = re.compile(r"\[!(NOTE|TIP|IMPORTANT|WARNING|CAUTION)\][ \t]*", re.IGNORECASE)
TASK = re.compile(r"\[([ xX])\](?:[ \t]+|$)")


def indent_of(s: str) -> int:
    """Columns of leading whitespace, tabs counting to the next multiple of 4."""
    col = 0
    for c in s:
        if c == " ":
            col += 1
        elif c == "\t":
            col += 4 - col % 4
        else:
            return col
    return col


def strip_indent(s: str, n: int) -> str:
    """`s` with up to `n` columns of leading whitespace removed."""
    col = 0
    i = 0
    while i < len(s) and col < n:
        c = s[i]
        if c == " ":
            col += 1
        elif c == "\t":
            w = 4 - col % 4
            if col + w > n:
                # Partially consumed tab: keep the rest as spaces.
                return " " * (col + w - n) + s[i + 1:]
            col += w
        else:
            return s[i:]
        i += 1
    return s[i:]


@dataclass
class _Marker:
    ordered: bool
    char: str
    number: int
    content_indent: int
    first_content: str


def _list_marker(line: str) -> _Marker | None:
    m = BULLET.fullmatch(line)
    if m:
        if THEMATIC.fullmatch(line):
            return None
        return _marker(False, m.group(2), 0, len(m.group(1)) + 1, m.group(3), m.group(4))
    m = ORDERED.fullmatch(line)
    if m:
        w = len(m.group(1)) + len(m.group(2)) + 1
        return _marker(True, m.group(3), int(m.group(2)), w, m.group(4), m.group(5))
    return None


def _marker(ordered: bool, ch: str, num: int, marker_end: int, spaces: str, rest: str) -> _Marker:
    sp = indent_of(spaces + "x")  # columns of the spaces after the marker
    if rest == "" and spaces == "":
        return _Marker(ordered, ch, num, marker_end + 1, "")
    if 1 <= sp <= 4:
        return _Marker(ordered, ch, num, marker_end + sp, rest)
    # 5+ spaces: content starts one column after the marker (indented code).
    return _Marker(ordered, ch, num, marker_end + 1, " " * max(0, sp - 1) + rest)


def _interrupts(line: str, directives: bool) -> bool:
    """Whether `line` can interrupt a paragraph."""
    if ATX.fullmatch(line) or FENCE.fullmatch(line) or QUOTE_START.match(line) or THEMATIC.fullmatch(line):
        return True
    if HTML_START.match(line):
        return True
    if directives and D.parse(line) is not None:
        return True
    m = _list_marker(line)
    if m is None:
        return False
    # A list can interrupt a paragraph only with content, and an ordered one only from 1.
    return not is_blank(m.first_content) and (not m.ordered or m.number == 1)


def parse(lines: list[str], directives: bool = False) -> list[Located]:
    """Parses `lines` into blocks. With `directives`, `::name` and `:::name`
    lines at this level become directive blocks (COMMON §5.1: only at the top
    level of the body)."""
    out: list[Located] = []
    i = 0
    n = len(lines)
    while i < n:
        line = lines[i]
        if is_blank(line):
            i += 1
            continue

        if directives:
            d = D.parse(line)
            if d is not None:
                if d.is_leaf:
                    out.append(Located(Leaf(d), i, i + 1))
                    i += 1
                    continue
                j = i + 1
                closed = False
                while j < n:
                    if D.is_closing(lines[j], d.colons):
                        closed = True
                        break
                    j += 1
                content = lines[i + 1:min(j, n)]
                end = j + 1 if closed else n
                out.append(Located(Container(d, content, closed), i, end))
                i = end
                continue

        fm = FENCE.fullmatch(line)
        if fm and not (fm.group(2)[0] == "`" and "`" in fm.group(3)):
            indent = len(fm.group(1))
            fence_text = fm.group(2)
            info = fm.group(3).strip()
            close = re.compile(" {0,3}" + re.escape(fence_text[0]) + "{" + str(len(fence_text)) + r",}[ \t]*")
            body = []
            j = i + 1
            closed = False
            while j < n:
                t = lines[j]
                if close.fullmatch(t):
                    closed = True
                    break
                body.append(strip_indent(t, indent))
                j += 1
            end = j + 1 if closed else n
            lang = info.split(" ", 1)[0] if info else ""
            out.append(Located(Code(lang, "\n".join(body)), i, end))
            i = end
            continue

        am = ATX.fullmatch(line)
        if am:
            out.append(Located(Heading(len(am.group(1)), (am.group(2) or "").strip()), i, i + 1))
            i += 1
            continue

        if THEMATIC.fullmatch(line):
            out.append(Located(ThematicBreak(), i, i + 1))
            i += 1
            continue

        if QUOTE_START.match(line):
            inner: list[str] = []
            j = i
            last_was_text = False
            while j < n:
                t = lines[j]
                if QUOTE_START.match(t):
                    gt = t.find(">")
                    s = t[gt + 1:]
                    if s.startswith(" "):
                        s = s[1:]
                    elif s.startswith("\t"):
                        s = strip_indent(s, 1)
                    inner.append(s)
                    last_was_text = not is_blank(s) and not FENCE.fullmatch(s)
                    j += 1
                elif last_was_text and not is_blank(t) and not _interrupts(t, False):
                    inner.append(t)  # lazy continuation
                    j += 1
                else:
                    break
            alert_name = None
            first_text = next((k for k, s in enumerate(inner) if not is_blank(s)), None)
            if first_text is not None:
                am2 = ALERT.fullmatch(inner[first_text].strip())
                if am2:
                    alert_name = am2.group(1).upper()
                    del inner[first_text]
            out.append(Located(Quote([b.block for b in parse(inner)], alert_name), i, j))
            i = j
            continue

        if HTML_START.match(line):
            j = i
            if line.lstrip().startswith("<!--"):
                while j < n and "-->" not in lines[j]:
                    j += 1
                j = min(j + 1, n)
            else:
                while j < n and not is_blank(lines[j]):
                    j += 1
            out.append(Located(Html("\n".join(lines[i:j])), i, j))
            i = j
            continue

        if _list_marker(line) is not None:
            block, end = _parse_list(lines, i)
            out.append(Located(block, i, end))
            i = end
            continue

        if indent_of(line) >= 4:
            j = i
            last_text = i
            while j < n and (is_blank(lines[j]) or indent_of(lines[j]) >= 4):
                if not is_blank(lines[j]):
                    last_text = j
                j += 1
            code = "\n".join(strip_indent(x, 4) for x in lines[i:last_text + 1])
            out.append(Located(Code("", code), i, last_text + 1))
            i = last_text + 1
            continue

        # Table: a header row and a delimiter row with the same cell count.
        if i + 1 < n and "|" in line and DELIM_ROW.fullmatch(lines[i + 1]):
            header = split_row(line)
            delims = split_row(lines[i + 1])
            if len(header) == len(delims):
                aligns = []
                for d in delims:
                    t = d.strip()
                    if t.startswith(":") and t.endswith(":"):
                        aligns.append(ALIGN_CENTER)
                    elif t.endswith(":"):
                        aligns.append(ALIGN_RIGHT)
                    elif t.startswith(":"):
                        aligns.append(ALIGN_LEFT)
                    else:
                        aligns.append(ALIGN_NONE)
                rows = []
                j = i + 2
                while j < n and not is_blank(lines[j]) and not _interrupts(lines[j], directives):
                    cells = split_row(lines[j])
                    rows.append([cells[k] if k < len(cells) else "" for k in range(len(header))])
                    j += 1
                out.append(Located(Table(header, aligns, rows), i, j))
                i = j
                continue

        # Paragraph, possibly turned into a setext heading.
        para: list[str] = []
        j = i
        setext = 0
        while j < n:
            t = lines[j]
            if is_blank(t):
                break
            if para:
                if SETEXT1.fullmatch(t):
                    setext = 1
                    break
                if SETEXT2.fullmatch(t):
                    setext = 2
                    break
                if _interrupts(t, directives):
                    break
            para.append(t.strip())
            j += 1
        if setext > 0:
            out.append(Located(Heading(setext, " ".join(para)), i, j + 1))
            i = j + 1
        else:
            out.append(Located(Paragraph("\n".join(para)), i, j))
            i = j
    return out


def _parse_list(lines: list[str], start: int):
    first = _list_marker(lines[start])
    items = []
    i = start
    n = len(lines)
    tight = True
    end = start
    while i < n:
        m = _list_marker(lines[i])
        if m is None or m.ordered != first.ordered or m.char != first.char:
            break
        content = [m.first_content]
        j = i + 1
        last_text = i
        prev_text = not is_blank(m.first_content)
        while j < n:
            t = lines[j]
            if is_blank(t):
                content.append("")
                prev_text = False
                j += 1
                continue
            if indent_of(t) >= m.content_indent:
                content.append(strip_indent(t, m.content_indent))
                last_text = j
                prev_text = True
                j += 1
                continue
            if prev_text and _list_marker(t) is None and not _interrupts(t, False):
                content.append(t.strip())  # lazy paragraph continuation
                last_text = j
                j += 1
                continue
            break
        # Blank lines after the item's last text belong between items.
        keep = last_text - i + 1
        body = content[:min(keep, len(content))]
        if any(is_blank(x) for x in body[1:]):
            # A blank line between this item's own blocks makes the list loose.
            if len(parse(body)) > 1:
                tight = False
        task_state = None
        if body:
            tm = TASK.match(body[0])
            if tm:
                task_state = tm.group(1) != " "
                body[0] = body[0][tm.end():]
        items.append(ListItem(task_state, [b.block for b in parse(body)]))
        end = last_text + 1
        # Look past blank lines for the next item of the same list.
        k = last_text + 1
        while k < n and is_blank(lines[k]):
            k += 1
        if k < n and k > last_text + 1:
            nxt = _list_marker(lines[k])
            if nxt is not None and nxt.ordered == first.ordered and nxt.char == first.char:
                tight = False
        i = k
    return ListBlock(first.ordered, first.number, items, tight), end


def split_row(line: str) -> list[str]:
    """The cells of a table row, without the outer pipes, `\\|` unescaped."""
    s = line.strip()
    if s.startswith("|"):
        s = s[1:]
    if s.endswith("|") and not s.endswith("\\|"):
        s = s[:-1]
    cells = []
    cell = []
    i = 0
    while i < len(s):
        c = s[i]
        if c == "\\" and i + 1 < len(s) and s[i + 1] == "|":
            cell.append("|")
            i += 2
            continue
        if c == "|":
            cells.append("".join(cell).strip())
            cell = []
            i += 1
            continue
        cell.append(c)
        i += 1
    cells.append("".join(cell).strip())
    return cells
