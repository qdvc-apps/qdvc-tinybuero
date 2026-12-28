"""Text primitives shared by the whole core (port of Text.swift).

Offsets in this core count Python code points. Swift counts grapheme
clusters, where "\\r\\n" is one Character; here it is two code points, so
line endings are always handled as "\\r\\n", "\\n" or a lone "\\r" explicitly.
Offsets never leave the core, so the difference never shows.
"""

from __future__ import annotations

LINE_BREAKS = ("\r\n", "\n", "\r")


def is_blank(s: str) -> bool:
    """Empty or only whitespace (Kotlin's isBlank)."""
    return s.strip() == ""


def rstrip_breaks(s: str) -> str:
    return s.rstrip("\r\n")


class SourceText:
    """A document's text, split into lines that remember where they start, so
    any range of whole lines can be reproduced exactly, line endings included
    (COMMON §6.2: untouched blocks keep their source).

    Lines are split on CR LF, LF or a lone CR. A final line ending does not
    produce an extra empty line.
    """

    __slots__ = ("text", "lines", "_starts", "line_ending")

    def __init__(self, text: str):
        self.text = text
        lines: list[str] = []
        starts: list[int] = []
        crlf = lf = cr = 0
        line_start = 0
        i = 0
        n = len(text)
        while i < n:
            c = text[i]
            if c == "\r" or c == "\n":
                lines.append(text[line_start:i])
                starts.append(line_start)
                if c == "\r" and i + 1 < n and text[i + 1] == "\n":
                    crlf += 1
                    i += 2
                else:
                    if c == "\n":
                        lf += 1
                    else:
                        cr += 1
                    i += 1
                line_start = i
                continue
            i += 1
        if line_start < n:
            lines.append(text[line_start:])
            starts.append(line_start)
        self.lines = lines
        self._starts = starts + [n]
        if crlf > lf and crlf >= cr:
            self.line_ending = "\r\n"
        elif cr > lf and cr > crlf:
            self.line_ending = "\r"
        else:
            self.line_ending = "\n"

    def offset_of(self, index: int) -> int:
        """Offset where line `index` starts (`len(lines)` gives the end)."""
        return self._starts[min(max(index, 0), len(self.lines))]

    def slice(self, start: int, end: int) -> str:
        """The exact text of lines `start` up to `end` (exclusive), with their endings."""
        a = self.offset_of(start)
        b = self.offset_of(end)
        return self.text[a:b] if b > a else ""

    def before(self, offset: int) -> str:
        return self.text[:max(0, offset)]

    def after(self, offset: int) -> str:
        return self.text[max(0, offset):]

    @property
    def ends_with_newline(self) -> bool:
        return bool(self.text) and self.text[-1] in "\r\n"

    @staticmethod
    def with_ending(s: str, line_ending: str) -> str:
        """Converts the editor's "\\n" line breaks to `line_ending`."""
        return s if line_ending == "\n" else s.replace("\n", line_ending)

    @staticmethod
    def to_lf(s: str) -> str:
        """Normalises any line endings to "\\n" (for showing text in an editor)."""
        return s.replace("\r\n", "\n").replace("\r", "\n")


def ends_with_break(s: str) -> bool:
    return bool(s) and s[-1] in "\r\n"


# --- bytes (COMMON §1) ------------------------------------------------------------------------------

BOM = b"\xef\xbb\xbf"


def decode(data: bytes) -> str:
    """UTF-8 bytes to text, dropping a byte-order mark if there is one.
    Invalid UTF-8 is replaced rather than refused, so a damaged file still opens."""
    if data.startswith(BOM):
        data = data[3:]
    return data.decode("utf-8", errors="replace")


def encode(text: str) -> bytes:
    """Text to UTF-8 bytes. Writers never add a byte-order mark."""
    return text.encode("utf-8")
