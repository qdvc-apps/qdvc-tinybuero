"""A document's images, kept in one ZIP file beside it (COMMON §9), port of
Sidecar.swift: `trip.longpage` → `trip.longpage-images`, flat, one
`<uuid>.<ext>` entry per image, written reproducibly so an unchanged set of
images always gives the same bytes.

Python's zipfile isn't used for writing: it adds extra fields and takes the
time stamp from each entry, and the format asks for neither (§9.4).
"""

from __future__ import annotations

import os
import re
import struct
import tempfile
import uuid
import zlib

_ENTRY = r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\.(?:jpg|png|webp|gif|svg)"
_ENTRY_RE = re.compile(_ENTRY)
_REFERENCE_RE = re.compile("image:(" + _ENTRY + ")")


class ZipError(Exception):
    pass


def is_entry_name(name: str) -> bool:
    return _ENTRY_RE.fullmatch(name) is not None


def entry_of(src: str) -> str | None:
    """The entry an `image:` reference names, or None for other sources."""
    return src[len("image:"):] if src.startswith("image:") else None


def references(text: str) -> set[str]:
    """Every sidecar entry a document's text refers to."""
    return set(_REFERENCE_RE.findall(text))


def new_entry_name(ext: str) -> str:
    return str(uuid.uuid4()) + "." + ext


def entries_to_remove(at_start: set[str], inserted: set[str], now: set[str], existing: set[str]) -> set[str]:
    """Which entries an editing session should remove when it is saved (COMMON
    §9.5): those referenced when the session began, or inserted during it, that
    are no longer referenced. Entries already unreferenced when the session
    began are kept."""
    return ((at_start | inserted) - now) & existing


# --- reading -----------------------------------------------------------------------------------------------

def read(data: bytes) -> dict[str, bytes]:
    """Entry name to bytes. Folders and anything nested are ignored."""
    b = data

    def u16(o):
        return b[o] | b[o + 1] << 8 if o + 1 < len(b) else 0

    def u32(o):
        return (b[o] | b[o + 1] << 8 | b[o + 2] << 16 | b[o + 3] << 24) if o + 3 < len(b) else 0

    if len(b) < 22:
        raise ZipError("not a ZIP file")
    eocd = -1
    p = len(b) - 22
    while p >= max(0, len(b) - 22 - 65535):
        if u32(p) == 0x06054B50:
            eocd = p
            break
        p -= 1
    if eocd < 0:
        raise ZipError("not a ZIP file")
    count = u16(eocd + 10)
    cd = u32(eocd + 16)
    out: dict[str, bytes] = {}
    for _ in range(count):
        if u32(cd) != 0x02014B50:
            raise ZipError("damaged ZIP file")
        method = u16(cd + 10)
        compressed = u32(cd + 20)
        size = u32(cd + 24)
        name_len = u16(cd + 28)
        extra_len = u16(cd + 30)
        comment_len = u16(cd + 32)
        local = u32(cd + 42)
        if cd + 46 + name_len > len(b):
            raise ZipError("damaged ZIP file")
        name = b[cd + 46:cd + 46 + name_len].decode("utf-8", errors="replace")
        cd += 46 + name_len + extra_len + comment_len
        if name.endswith("/") or "/" in name or u32(local) != 0x04034B50:
            continue
        start = local + 30 + u16(local + 26) + u16(local + 28)
        if start + compressed > len(b):
            raise ZipError("damaged ZIP file")
        raw = bytes(b[start:start + compressed])
        if method == 0:
            out[name] = raw
        elif method == 8:
            try:
                inflated = zlib.decompress(raw, -15)
            except zlib.error:
                continue
            if len(inflated) == size:
                out[name] = inflated
    return out


def read_file(path: str) -> dict[str, bytes]:
    with open(path, "rb") as f:
        return read(f.read())


# --- writing -----------------------------------------------------------------------------------------------

_DOS_TIME = 0
_DOS_DATE = (0 << 9) | (1 << 5) | 1  # 1980-01-01


def _deflate(data: bytes) -> bytes:
    c = zlib.compressobj(9, zlib.DEFLATED, -15, 9)
    return c.compress(data) + c.flush()


def write(entries: dict[str, bytes]) -> bytes:
    """A reproducible ZIP of `entries` (COMMON §9.4): entries in name order, a
    fixed 1980-01-01 timestamp, no extra fields and no comments. Photos are
    stored; SVG is deflated (level 9) when that makes it smaller."""
    out = bytearray()
    central = bytearray()
    for name in sorted(entries):
        data = entries[name]
        crc = zlib.crc32(data) & 0xFFFFFFFF
        method = 0
        payload = data
        if name.endswith(".svg"):
            deflated = _deflate(data)
            if len(deflated) < len(data):
                method = 8
                payload = deflated
        nb = name.encode("utf-8")
        offset = len(out)
        out += struct.pack("<IHHHHHIIIHH", 0x04034B50, 20, 0, method, _DOS_TIME, _DOS_DATE, crc, len(payload),
                           len(data), len(nb), 0)
        out += nb
        out += payload
        central += struct.pack("<IHHHHHHIIIHHHHHII", 0x02014B50, 20, 20, 0, method, _DOS_TIME, _DOS_DATE, crc,
                               len(payload), len(data), len(nb), 0, 0, 0, 0, 0, offset)
        central += nb
    cd_offset = len(out)
    out += central
    out += struct.pack("<IHHHHIIH", 0x06054B50, 0, 0, len(entries), len(entries), len(central), cd_offset, 0)
    return bytes(out)


def write_file(entries: dict[str, bytes], path: str) -> None:
    """Writes the sidecar (to a temporary file, then replacing the old one, so an
    interrupted write can't damage it), or deletes it when no images are left
    (COMMON §9.2)."""
    if not entries:
        if os.path.exists(path):
            os.remove(path)
        return
    folder = os.path.dirname(path) or "."
    fd, tmp = tempfile.mkstemp(prefix="." + os.path.basename(path) + ".", suffix=".tmp", dir=folder)
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(write(entries))
        try:
            os.chmod(tmp, os.stat(path).st_mode & 0o7777 if os.path.exists(path) else 0o644)
        except OSError:
            pass
        os.replace(tmp, path)
    except BaseException:
        if os.path.exists(tmp):
            os.remove(tmp)
        raise


def crc32(data: bytes) -> int:
    return zlib.crc32(data) & 0xFFFFFFFF
