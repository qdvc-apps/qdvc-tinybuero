"""The YAML front matter of a document (COMMON §3), port of FrontMatter.swift.

A safe subset of YAML, read with the YAML 1.2 core schema, so `yes`, `no`,
`on` and `off` stay strings. Only top-level `key: value` lines are
interpreted; anything more complex (nested mappings, lists) is kept as raw
text and written back as it was.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from .sourcetext import SourceText


@dataclass(frozen=True)
class YamlValue:
    """kind: "str", "num", "bool", "null" or "other" (anything this subset doesn't interpret)."""
    kind: str
    value: object = None

    @staticmethod
    def s(v: str) -> "YamlValue":
        return YamlValue("str", v)


NULL = YamlValue("null")
OTHER = YamlValue("other")


@dataclass(frozen=True)
class Entry:
    key: str
    value: YamlValue
    first_line: int   # document line of `key:`
    last_line: int    # last document line belonging to this key (inclusive)


_KEY_LINE = re.compile(r"([A-Za-z0-9_][A-Za-z0-9_-]*)[ \t]*:(?:[ \t]+(.*))?[ \t]*")
_NUMBER = re.compile(r"[-+]?(\.[0-9]+|[0-9]+(\.[0-9]*)?)([eE][-+]?[0-9]+)?")

#: Front-matter keys in the order writers keep them (COMMON §3 and the type specs).
KEY_ORDER = ["tinybuero", "title", "lang", "theme", "font", "glide", "transition", "card-numbers", "sort", "group"]


class FrontMatter:
    __slots__ = ("present", "entries", "closing_line")

    def __init__(self, present: bool, entries: list[Entry], closing_line: int):
        self.present = present
        self.entries = entries
        self.closing_line = closing_line

    @property
    def body_start_line(self) -> int:
        return self.closing_line + 1 if self.present else 0

    def entry(self, key: str) -> Entry | None:
        for e in self.entries:
            if e.key == key:
                return e
        return None

    def string(self, key: str) -> str | None:
        """A string value, or None if absent, null or not a scalar."""
        e = self.entry(key)
        if e is None:
            return None
        v = e.value
        if v.kind in ("str", "num"):
            return v.value
        if v.kind == "bool":
            return "true" if v.value else "false"
        return None

    def type_and_version(self) -> tuple[str, int] | None:
        """The `tinybuero` key split into type and major version, e.g. ("longpage", 1)."""
        v = self.string("tinybuero")
        if not v or "/" not in v:
            return None
        t, _, major = v.partition("/")
        if not t:
            return None
        try:
            return t, int(major)
        except ValueError:
            return None

    # --- reading ------------------------------------------------------------------------------------

    @staticmethod
    def parse(source: SourceText) -> "FrontMatter":
        lines = source.lines
        if not lines or lines[0] != "---":
            return FrontMatter(False, [], -1)
        close = -1
        for i in range(1, len(lines)):
            if lines[i] == "---":
                close = i
                break
        if close < 0:
            return FrontMatter(False, [], -1)
        entries: list[Entry] = []
        i = 1
        while i < close:
            m = _KEY_LINE.fullmatch(lines[i])
            if not m:
                i += 1
                continue
            last = i
            # Indented or list continuation lines belong to this key.
            while last + 1 < close:
                nxt = lines[last + 1]
                if nxt == "" or nxt.startswith(" ") or nxt.startswith("\t") or nxt.startswith("- "):
                    last += 1
                else:
                    break
            inline = m.group(2) or ""
            value = OTHER if (last > i and inline == "") else parse_scalar(inline)
            entries.append(Entry(m.group(1), value, i, last))
            i = last + 1
        return FrontMatter(True, entries, close)

    # --- writing ------------------------------------------------------------------------------------

    @staticmethod
    def with_string(source: SourceText, key: str, value: str | None, order: list[str] | None = None) -> str:
        """`source`'s text with `key` set to the string `value` (or removed when
        None). Only that key's lines change. A new key goes before the first
        existing key that comes after it in `order`, or last. The file must
        already have front matter; otherwise the text is returned unchanged."""
        order = KEY_ORDER if order is None else order
        fm = FrontMatter.parse(source)
        if not fm.present:
            return source.text
        le = source.line_ending
        new_line = f"{key}: {quote(value)}" if value is not None else None
        existing = fm.entry(key)
        if existing is not None:
            start = source.offset_of(existing.first_line)
            end = source.offset_of(existing.last_line + 1)
            return source.before(start) + ((new_line + le) if new_line is not None else "") + source.after(end)
        if new_line is None:
            return source.text
        my_rank = order.index(key) if key in order else 1 << 30
        before = None
        for e in fm.entries:
            if e.key in order and order.index(e.key) > my_rank:
                before = e
                break
        at = source.offset_of(before.first_line if before else fm.closing_line)
        return source.before(at) + new_line + le + source.after(at)


def parse_scalar(raw: str) -> YamlValue:
    """One YAML 1.2 core-schema scalar."""
    s = raw.strip()
    if s in ("", "~", "null", "Null", "NULL"):
        return NULL
    if s.startswith('"'):
        return YamlValue.s(_unquote_double(s))
    if s.startswith("'"):
        end = s.rfind("'")
        inner = s[1:end] if end > 0 else s[1:]
        return YamlValue.s(inner.replace("''", "'"))
    plain = _strip_comment(s)
    if plain in ("true", "True", "TRUE"):
        return YamlValue("bool", True)
    if plain in ("false", "False", "FALSE"):
        return YamlValue("bool", False)
    if _NUMBER.fullmatch(plain):
        return YamlValue("num", plain)
    return YamlValue.s(plain)


def _strip_comment(s: str) -> str:
    k = s.find(" #")
    return s if k < 0 else s[:k].rstrip(" \t")


_ESCAPES = {"n": "\n", "t": "\t", "r": "\r", '"': '"', "\\": "\\", "/": "/"}


def _unquote_double(s: str) -> str:
    out = []
    i = 1
    n = len(s)
    while i < n:
        c = s[i]
        if c == '"':
            break
        if c == "\\" and i + 1 < n:
            nx = s[i + 1]
            if nx in _ESCAPES:
                out.append(_ESCAPES[nx])
            elif nx == "u":
                hexs = s[i + 2:i + 6]
                try:
                    if len(hexs) != 4:
                        raise ValueError
                    out.append(chr(int(hexs, 16)))
                    i += 4
                except ValueError:
                    out.append("\\u")
            else:
                out.append("\\" + nx)
            i += 2
            continue
        out.append(c)
        i += 1
    return "".join(out)


def quote(value: str) -> str:
    """A double-quoted YAML string: writers always quote strings (COMMON §3)."""
    out = ['"']
    for ch in value:
        if ch == '"':
            out.append('\\"')
        elif ch == "\\":
            out.append("\\\\")
        elif ch == "\n":
            out.append("\\n")
        elif ch == "\t":
            out.append("\\t")
        elif ch == "\r":
            out.append("\\r")
        elif ord(ch) < 0x20:
            out.append(f"\\u{ord(ch):04x}")
        else:
            out.append(ch)
    out.append('"')
    return "".join(out)
