"""Toolkit-free helpers of the Markdown editor: what Return continues, and
line prefixes for headings, lists and quotes."""

from __future__ import annotations

import re

_ITEM = re.compile(r"^(\s*)([-+*]|(\d{1,9})([.)]))(\s+)(\[[ xX]\]\s+)?(.*)$")
_QUOTE = re.compile(r"^(\s*>\s?)(.*)$")
_HEADING = re.compile(r"^#{1,6}\s+")


def continue_list(line: str) -> tuple[str, bool] | None:
    """What Return inserts after `line` (the text before the cursor on its line).
    Returns (text to insert, clear_line): clear_line ends the list on an empty item."""
    m = _ITEM.match(line)
    if m:
        indent, number, delim, task, rest = m.group(1), m.group(3), m.group(4), m.group(6), m.group(7)
        if not rest.strip():
            return "", True
        marker = f"{int(number) + 1}{delim}" if number else m.group(2)
        return "\n" + indent + marker + " " + ("[ ] " if task else ""), False
    q = _QUOTE.match(line)
    if q:
        if not q.group(2).strip():
            return "", True
        return "\n" + q.group(1), False
    return None


def toggle_prefix(lines: list[str], prefix: str) -> list[str]:
    """Adds `prefix` to every line (numbering a numbered list), or removes it if all have it."""
    numbered = prefix == "1. "
    pattern = re.compile(r"^\d{1,9}[.)] ") if numbered else None

    def has(line):
        return bool(pattern.match(line)) if numbered else line.startswith(prefix)

    if lines and all(has(x) or not x.strip() for x in lines):
        return [(pattern.sub("", x, 1) if numbered else x[len(prefix):]) if has(x) else x for x in lines]
    out = []
    n = 1
    for x in lines:
        if not x.strip():
            out.append(x)
            continue
        x = _ITEM.sub(lambda m: m.group(7), x) if prefix in ("- ", "1. ", "- [ ] ") else x
        out.append(f"{n}. {x}" if numbered else prefix + x)
        n += 1
    return out


def set_heading(line: str, level: int) -> str:
    base = _HEADING.sub("", line)
    return ("#" * level + " " + base) if level else base
