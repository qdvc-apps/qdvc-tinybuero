"""Directive lines and attributes (COMMON §5), port of Directives.swift."""

from __future__ import annotations

import re
from dataclasses import dataclass, field


@dataclass(frozen=True)
class Attr:
    key: str
    value: str


@dataclass
class DirectiveLine:
    """`::name{…}` (leaf) or `:::name{…}` (container)."""
    colons: int
    name: str
    label: str | None = None
    attrs: list[Attr] = field(default_factory=list)

    @property
    def is_leaf(self) -> bool:
        return self.colons == 2

    @property
    def is_container(self) -> bool:
        return self.colons >= 3

    def attr(self, key: str) -> str | None:
        for a in self.attrs:
            if a.key == key:
                return a.value
        return None

    def int_attr(self, key: str) -> int | None:
        s = self.attr(key)
        if s is None:
            return None
        try:
            d = float(s)
        except ValueError:
            return None
        if d != d or abs(d) >= 1e9:
            return None
        return int(d)


_LINE = re.compile(r"(:{2,})([a-z][a-z0-9-]*)(\[([^\]]*)\])?(\{(.*)\})?[ \t]*")
_UNQUOTED = re.compile(r"[A-Za-z0-9_.\-+#%/:]+")


def parse(s: str) -> DirectiveLine | None:
    """Parses a directive opener line, or returns None if it isn't one."""
    m = _LINE.fullmatch(s)
    if not m:
        return None
    label = m.group(4) if m.group(3) is not None else None
    attrs = parse_attrs(m.group(6)) if m.group(5) is not None else []
    return DirectiveLine(len(m.group(1)), m.group(2), label, attrs)


def is_closing(line: str, colons: int) -> bool:
    """Whether `line` closes a container opened with `colons` colons."""
    t = line.rstrip(" \t")
    return len(t) >= colons and all(c == ":" for c in t)


def parse_attrs(text: str) -> list[Attr]:
    """Parses `key=value key="quoted value" .class #id flag`, as found between a
    directive's braces or after a flipfile field name."""
    s = text
    out: list[Attr] = []
    i = 0
    n = len(s)

    def space(c: str) -> bool:
        return c == " " or c == "\t"

    while i < n:
        while i < n and space(s[i]):
            i += 1
        if i >= n:
            break
        c = s[i]
        if c == "." or c == "#":
            i += 1
            start = i
            while i < n and not space(s[i]):
                i += 1
            out.append(Attr(c, s[start:i]))
            continue
        key_start = i
        while i < n and s[i] != "=" and not space(s[i]):
            i += 1
        key = s[key_start:i]
        if i < n and s[i] == "=":
            i += 1
            if i < n and s[i] in "\"'":
                q = s[i]
                i += 1
                value = []
                while i < n and s[i] != q:
                    if s[i] == "\\" and q == '"' and i + 1 < n:
                        value.append(s[i + 1])
                        i += 2
                        continue
                    value.append(s[i])
                    i += 1
                if i < n:
                    i += 1  # closing quote
                out.append(Attr(key, "".join(value)))
            else:
                vs = i
                while i < n and not space(s[i]):
                    i += 1
                out.append(Attr(key, s[vs:i]))
        elif key:
            out.append(Attr(key, "true"))
    return out


def format_value(v: str) -> str:
    """One attribute value, quoted exactly when COMMON §5.2 requires it."""
    if v and _UNQUOTED.fullmatch(v):
        return v
    return '"' + v.replace("\\", "\\\\").replace('"', '\\"') + '"'


def format_attrs(attrs: list[Attr]) -> str:
    return " ".join(a.key + a.value if a.key in (".", "#") else a.key + "=" + format_value(a.value) for a in attrs)


def format_line(d: DirectiveLine) -> str:
    s = ":" * d.colons + d.name
    if d.label is not None:
        s += "[" + d.label + "]"
    if d.attrs:
        s += "{" + format_attrs(d.attrs) + "}"
    return s


def with_attr(attrs: list[Attr], key: str, value: str | None) -> list[Attr]:
    """`attrs` with `key` set to `value` (or removed if None), keeping order."""
    out = list(attrs)
    idx = next((i for i, a in enumerate(attrs) if a.key == key), None)
    if value is None:
        if idx is not None:
            del out[idx]
    elif idx is not None:
        out[idx] = Attr(key, value)
    else:
        out.append(Attr(key, value))
    return out
