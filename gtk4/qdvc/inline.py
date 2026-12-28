"""Inline Markdown: emphasis, strong, strikethrough, code spans, links,
images, autolinks and line breaks, following CommonMark's delimiter-run rules
for `*`, `_` and GFM's `~~`. Raw inline HTML is shown as text (COMMON §4.2).
Reference-style links aren't resolved (they show as text).

A line-for-line port of MarkdownInline.swift (itself a port of the Android
core's MarkdownInline.kt).
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field

# --- the inlines -----------------------------------------------------------------------------------


@dataclass
class Text:
    text: str


@dataclass
class CodeSpan:
    text: str


@dataclass
class Emph:
    children: list


@dataclass
class Strong:
    children: list


@dataclass
class Strike:
    children: list


@dataclass
class Link:
    href: str
    title: str | None
    children: list = field(default_factory=list)


@dataclass
class Image:
    src: str
    alt: str
    title: str | None = None


@dataclass
class SoftBreak:
    pass


@dataclass
class HardBreak:
    pass


_PUNCT = set("!\"#$%&'()*+,-./:;<=>?@[\\]^_`{|}~")
_SPECIAL = set("\\`<![]*_~\n")
_TRAILING_URL_PUNCT = set(".,:;!?'\")*_~")
_AUTOLINK = re.compile(r"[A-Za-z][A-Za-z0-9+.-]{1,31}:[^\s<>]*")
_EMAIL = re.compile(r"[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?"
                    r"(?:\.[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?)*")


def _is_punct(c: str) -> bool:
    return c in _PUNCT or unicodedata.category(c).startswith("P")


def _ws(c: str) -> bool:
    return c.isspace()


# The parser's working list: text, finished inlines, delimiter runs and brackets.
class _Txt:
    __slots__ = ("s",)

    def __init__(self, s: str):
        self.s = s


class _Done:
    __slots__ = ("inline",)

    def __init__(self, inline):
        self.inline = inline


class _Delim:
    __slots__ = ("ch", "count", "can_open", "can_close", "orig")

    def __init__(self, ch, count, can_open, can_close, orig):
        self.ch = ch
        self.count = count
        self.can_open = can_open
        self.can_close = can_close
        self.orig = orig


class _Bracket:
    __slots__ = ("image", "active")

    def __init__(self, image: bool):
        self.image = image
        self.active = True


def _add_text(nodes: list, s: str) -> None:
    if nodes and isinstance(nodes[-1], _Txt):
        nodes[-1].s += s
    else:
        nodes.append(_Txt(s))


def parse(source: str) -> list:
    """Parses `source` (a paragraph's or heading's content) into inlines."""
    text = source
    nodes: list = []
    i = 0
    n = len(text)
    while i < n:
        c = text[i]
        if c == "\\" and i + 1 < n and text[i + 1] == "\n":
            nodes.append(_Done(HardBreak()))
            i += 2
        elif c == "\\" and i + 1 < n and text[i + 1] in _PUNCT:
            _add_text(nodes, text[i + 1])
            i += 2
        elif c == "`":
            run = 0
            while i + run < n and text[i + run] == "`":
                run += 1
            close = _find_backtick_run(text, i + run, run)
            if close < 0:
                _add_text(nodes, "`" * run)
                i += run
            else:
                code = text[i + run:close].replace("\n", " ")
                if len(code) >= 2 and code.startswith(" ") and code.endswith(" ") and code.strip() != "":
                    code = code[1:-1]
                nodes.append(_Done(CodeSpan(code)))
                i = close + run
        elif c == "<":
            end = text.find(">", i + 1)
            inner = text[i + 1:end] if end > 0 else ""
            if end > 0 and _AUTOLINK.fullmatch(inner):
                nodes.append(_Done(Link(inner, None, [Text(inner)])))
                i = end + 1
            elif end > 0 and _EMAIL.fullmatch(inner):
                nodes.append(_Done(Link("mailto:" + inner, None, [Text(inner)])))
                i = end + 1
            else:
                _add_text(nodes, "<")
                i += 1
        elif c == "!" and i + 1 < n and text[i + 1] == "[":
            nodes.append(_Bracket(True))
            i += 2
        elif c == "[":
            nodes.append(_Bracket(False))
            i += 1
        elif c == "]":
            i = _close_bracket(text, i, nodes)
        elif c in "*_~":
            run = 0
            while i + run < n and text[i + run] == c:
                run += 1
            if c == "~" and run > 2:
                _add_text(nodes, "~" * run)
                i += run
            else:
                before = " " if i == 0 else text[i - 1]
                after = " " if i + run >= n else text[i + run]
                left = not _ws(after) and (not _is_punct(after) or _ws(before) or _is_punct(before))
                right = not _ws(before) and (not _is_punct(before) or _ws(after) or _is_punct(after))
                if c == "_":
                    can_open = left and (not right or _is_punct(before))
                    can_close = right and (not left or _is_punct(after))
                else:
                    can_open = left
                    can_close = right
                nodes.append(_Delim(c, run, can_open, can_close, run))
                i += run
        elif c == "\n":
            hard = False
            if nodes and isinstance(nodes[-1], _Txt):
                last = nodes[-1]
                stripped = last.s.rstrip(" ")
                spaces = len(last.s) - len(stripped)
                last.s = stripped
                if spaces >= 2:
                    hard = True
            nodes.append(_Done(HardBreak() if hard else SoftBreak()))
            i += 1
            while i < n and text[i] == " ":
                i += 1
        elif c in "hw" and _starts_bare_url(text, i):
            j = i
            while j < n and not _ws(text[j]) and text[j] != "<":
                j += 1
            url = text[i:j]
            while url and url[-1] in _TRAILING_URL_PUNCT:
                if url[-1] == ")" and url.count("(") >= url.count(")"):
                    break
                url = url[:-1]
            href = "http://" + url if url.startswith("www.") else url
            nodes.append(_Done(Link(href, None, [Text(url)])))
            i += len(url)
        else:
            start = i
            i += 1
            while i < n and text[i] not in _SPECIAL and text[i] not in "hw":
                i += 1
            _add_text(nodes, text[start:i])
    _process_emphasis(nodes, 0)
    return _to_inlines(nodes)


def _starts_bare_url(t: str, i: int) -> bool:
    if i > 0 and (t[i - 1].isalnum() or t[i - 1] == "/"):
        return False
    if t.startswith("https://", i) or t.startswith("http://", i):
        return True
    return t.startswith("www.", i) and i + 4 < len(t) and t[i + 4].isalnum()


def _find_backtick_run(t: str, start: int, length: int) -> int:
    i = start
    while i < len(t):
        if t[i] == "`":
            run = 0
            while i + run < len(t) and t[i + run] == "`":
                run += 1
            if run == length:
                return i
            i += run
        else:
            i += 1
    return -1


def _close_bracket(text: str, at: int, nodes: list) -> int:
    """Handles a `]`: makes a link or image if a destination follows. Returns the next index."""
    open_idx = next((k for k in range(len(nodes) - 1, -1, -1) if isinstance(nodes[k], _Bracket)), None)
    if open_idx is None:
        _add_text(nodes, "]")
        return at + 1
    opener = nodes[open_idx]
    if not opener.active:
        nodes[open_idx] = _Txt("![" if opener.image else "[")
        _add_text(nodes, "]")
        return at + 1
    dest = _parse_destination(text, at + 1)
    if dest is None:
        nodes[open_idx] = _Txt("![" if opener.image else "[")
        _add_text(nodes, "]")
        return at + 1
    inner = nodes[open_idx + 1:]
    _process_emphasis(inner, 0)
    children = _to_inlines(inner)
    del nodes[open_idx:]
    href, title, end = dest
    if opener.image:
        nodes.append(_Done(Image(href, plain_text(children), title)))
    else:
        nodes.append(_Done(Link(href, title, children)))
        # No links inside links: earlier openers can no longer make links.
        for k in range(open_idx):
            b = nodes[k]
            if isinstance(b, _Bracket) and not b.image:
                b.active = False
    return end


def _parse_destination(t: str, start: int):
    """Parses `(destination "title")` starting at `start`; None if there isn't one."""
    if start >= len(t) or t[start] != "(":
        return None
    i = start + 1
    while i < len(t) and _ws(t[i]):
        i += 1
    if i < len(t) and t[i] == "<":
        end = t.find(">", i + 1)
        if end < 0 or "\n" in t[i + 1:end]:
            return None
        href = t[i + 1:end]
        i = end + 1
    else:
        s0 = i
        depth = 0
        while i < len(t):
            c = t[i]
            if c == "\\" and i + 1 < len(t):
                i += 2
                continue
            if _ws(c):
                break
            if c == "(":
                depth += 1
            if c == ")":
                if depth == 0:
                    break
                depth -= 1
            i += 1
        href = _unescape(t[s0:i])
    while i < len(t) and _ws(t[i]):
        i += 1
    title = None
    if i < len(t) and t[i] in "\"'(":
        close = ")" if t[i] == "(" else t[i]
        s0 = i + 1
        j = s0
        while j < len(t) and t[j] != close:
            if t[j] == "\\":
                j += 1
            j += 1
        if j >= len(t):
            return None
        title = _unescape(t[s0:j])
        i = j + 1
        while i < len(t) and _ws(t[i]):
            i += 1
    if i >= len(t) or t[i] != ")":
        return None
    return href, title, i + 1


def _unescape(s: str) -> str:
    out = []
    i = 0
    while i < len(s):
        if s[i] == "\\" and i + 1 < len(s) and s[i + 1] in _PUNCT:
            out.append(s[i + 1])
            i += 2
        else:
            out.append(s[i])
            i += 1
    return "".join(out)


def _process_emphasis(nodes: list, bottom: int) -> None:
    """CommonMark's "process emphasis", on `nodes` from index `bottom`."""
    c = bottom
    while c < len(nodes):
        closer = nodes[c]
        if not (isinstance(closer, _Delim) and closer.can_close):
            c += 1
            continue
        o = c - 1
        found = -1
        while o >= bottom:
            op = nodes[o]
            if isinstance(op, _Delim) and op.ch == closer.ch and op.can_open and op.count > 0:
                if closer.ch == "~":
                    ok = op.count == closer.count
                else:
                    ok = not ((op.can_close or closer.can_open) and (op.orig + closer.orig) % 3 == 0
                              and not (op.orig % 3 == 0 and closer.orig % 3 == 0))
                if ok:
                    found = o
                    break
            o -= 1
        if found < 0:
            c += 1
            continue
        opener = nodes[found]
        if closer.ch == "~":
            use = closer.count
        elif opener.count >= 2 and closer.count >= 2:
            use = 2
        else:
            use = 1
        children = _to_inlines(nodes[found + 1:c])
        if closer.ch == "~":
            wrapped = Strike(children)
        elif use == 2:
            wrapped = Strong(children)
        else:
            wrapped = Emph(children)
        # Replace everything between opener and closer with the new node.
        del nodes[found + 1:c]
        nodes.insert(found + 1, _Done(wrapped))
        opener.count -= use
        closer_idx = found + 2
        closer.count -= use
        if opener.count == 0:
            del nodes[found]
            c = closer_idx - 1
        else:
            c = closer_idx
        if closer.count == 0:
            del nodes[c]


def _to_inlines(nodes: list) -> list:
    out = []
    pending = []

    def flush():
        if pending:
            out.append(Text("".join(pending)))
            pending.clear()

    for nd in nodes:
        if isinstance(nd, _Txt):
            pending.append(nd.s)
        elif isinstance(nd, _Delim):
            pending.append(nd.ch * nd.count)
        elif isinstance(nd, _Bracket):
            pending.append("![" if nd.image else "[")
        elif isinstance(nd, _Done):
            flush()
            out.append(nd.inline)
    flush()
    return out


def plain_text(inlines: list) -> str:
    """The plain text of `inlines` (for image alt text, outlines and search)."""
    out = []
    for x in inlines:
        if isinstance(x, (Text, CodeSpan)):
            out.append(x.text)
        elif isinstance(x, (Emph, Strong, Strike, Link)):
            out.append(plain_text(x.children))
        elif isinstance(x, Image):
            out.append(x.alt)
        elif isinstance(x, (SoftBreak, HardBreak)):
            out.append(" ")
    return "".join(out)


def figure(inlines: list) -> Image | None:
    """A paragraph that is only an image is a figure (COMMON §4.3)."""
    meaningful = [x for x in inlines
                  if not (isinstance(x, Text) and x.text.strip() == "") and not isinstance(x, SoftBreak)]
    if len(meaningful) == 1 and isinstance(meaningful[0], Image):
        return meaningful[0]
    return None
