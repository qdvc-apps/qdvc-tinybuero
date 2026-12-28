"""Crash-recovery drafts (CONCEPT §3.3, item 5).

While a document is being edited, its text is kept as a draft in the app's
own storage a moment after each change, and the document file itself is
written only on Done (or when the window closes, or the app quits). If the
app ends without either (a crash, a power cut), the draft is still there at
the next launch and the document opens again with it, ready to finish.

Drafts live in $XDG_STATE_HOME/qdvc-tinybuero/drafts/ (in the Flatpak,
~/.var/app/qdvc.tinybuero.gtk4app/.local/state/), one JSON file each.
"""

from __future__ import annotations

import hashlib
import json
import os
import uuid
from dataclasses import dataclass
from pathlib import Path

from .fileio import state_dir


@dataclass
class Draft:
    key: str
    path: str | None   # the document's file, or None for an untitled document
    kind: str
    text: str
    base_text: str     # the file's text when editing began (to tell whether the file changed since)


def key_for(path: str | None) -> str:
    if path:
        return hashlib.sha1(os.path.abspath(path).encode("utf-8")).hexdigest()
    return "untitled-" + uuid.uuid4().hex


class DraftStore:
    def __init__(self, directory: Path | None = None):
        self.directory = Path(directory) if directory else state_dir() / "drafts"

    def _file(self, key: str) -> Path:
        return self.directory / f"{key}.json"

    def save(self, draft: Draft) -> None:
        try:
            self.directory.mkdir(parents=True, exist_ok=True)
            tmp = self._file(draft.key).with_suffix(".tmp")
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump({"path": draft.path, "kind": draft.kind, "text": draft.text,
                           "base_text": draft.base_text}, f, ensure_ascii=False)
            os.replace(tmp, self._file(draft.key))
        except OSError:
            pass  # a draft is a safety net; failing to write one must not stop editing

    def remove(self, key: str | None) -> None:
        if not key:
            return
        try:
            self._file(key).unlink()
        except OSError:
            pass

    def load_all(self) -> list[Draft]:
        out = []
        if not self.directory.is_dir():
            return out
        for p in sorted(self.directory.glob("*.json")):
            try:
                with open(p, encoding="utf-8") as f:
                    d = json.load(f)
                out.append(Draft(p.stem, d.get("path"), d.get("kind") or "longpage", d.get("text") or "",
                                 d.get("base_text") or ""))
            except (OSError, ValueError):
                continue
        return out
