"""Where a link in a document goes (COMMON §4.6, LONGPAGE §4)."""

from __future__ import annotations

import os
import re
from dataclasses import dataclass
from urllib.parse import unquote

from .document import kind_from_name

_SCHEME = re.compile(r"[A-Za-z][A-Za-z0-9+.-]*:")


@dataclass
class Target:
    """kind: "uri" (a web or mail address, for the desktop to open), "anchor"
    (a heading or card in this document), "document" (another TinyBüro
    document, opened in TinyBüro), "file" (any other file, for its own app),
    "missing" (a relative path that isn't there) or "unknown" (a relative link
    in a document that hasn't been saved)."""
    kind: str
    value: str
    anchor: str | None = None


def resolve(href: str, document_path: str | None) -> Target:
    href = href.strip()
    if href.startswith("#"):
        return Target("anchor", unquote(href[1:]))
    if _SCHEME.match(href) and not re.match(r"[A-Za-z]:[\\/]", href):
        return Target("uri", href)
    path, _, anchor = href.partition("#")
    path = unquote(path)
    if not document_path:
        return Target("unknown", path, anchor or None)
    target = os.path.normpath(os.path.join(os.path.dirname(document_path), path))
    if not os.path.exists(target):
        return Target("missing", target, anchor or None)
    if kind_from_name(target) is not None:
        return Target("document", target, anchor or None)
    return Target("file", target, anchor or None)
