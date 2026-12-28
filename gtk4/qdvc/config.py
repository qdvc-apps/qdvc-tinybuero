"""Preferences and per-device view state, in JSON.

$XDG_CONFIG_HOME/qdvc-tinybuero/config.json (in the Flatpak,
~/.var/app/qdvc.tinybuero.gtk4app/config/). View state (the last card shown
in a deck, whether a flipfile showed its table, a column it was sorted by)
is kept here per document and never written into the document (D30).
"""

from __future__ import annotations

import json
import os
from pathlib import Path

from .fileio import config_dir

MAX_RECENT = 12
MAX_VIEW_STATES = 200

DEFAULTS = {
    "show_welcome": True,
    "presenter_window": True,
    "default_zoom": 1.0,
    "recent": [],
    "window": {"width": 1100, "height": 760},
    "views": {},
}


class Config:
    def __init__(self, directory: Path | None = None):
        self.directory = Path(directory) if directory else config_dir()
        self.file = self.directory / "config.json"
        self.data = json.loads(json.dumps(DEFAULTS))
        self.load()

    def load(self) -> None:
        try:
            with open(self.file, encoding="utf-8") as f:
                d = json.load(f)
            if isinstance(d, dict):
                self.data.update(d)
        except (OSError, ValueError):
            pass

    def save(self) -> None:
        try:
            self.directory.mkdir(parents=True, exist_ok=True)
            tmp = self.file.with_suffix(".tmp")
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(self.data, f, indent=2, ensure_ascii=False)
            os.replace(tmp, self.file)
        except OSError:
            pass

    def get(self, key: str):
        return self.data.get(key, DEFAULTS.get(key))

    def set(self, key: str, value) -> None:
        self.data[key] = value
        self.save()

    # --- recent documents ---------------------------------------------------------------------------

    def recent(self) -> list[str]:
        return [p for p in self.data.get("recent", []) if isinstance(p, str)]

    def add_recent(self, path: str) -> None:
        path = os.path.abspath(path)
        rec = [p for p in self.recent() if p != path]
        self.data["recent"] = [path] + rec[:MAX_RECENT - 1]
        self.save()

    def remove_recent(self, path: str) -> None:
        self.data["recent"] = [p for p in self.recent() if p != path]
        self.save()

    def clear_recent(self) -> None:
        self.data["recent"] = []
        self.save()

    # --- view state (D30) ---------------------------------------------------------------------------

    def view(self, path: str | None) -> dict:
        if not path:
            return {}
        v = self.data.get("views", {}).get(os.path.abspath(path))
        return dict(v) if isinstance(v, dict) else {}

    def set_view(self, path: str | None, **values) -> None:
        if not path:
            return
        views = self.data.setdefault("views", {})
        key = os.path.abspath(path)
        merged = {**views.pop(key, {}), **values}
        views[key] = merged  # most recent last
        while len(views) > MAX_VIEW_STATES:
            views.pop(next(iter(views)))
        self.save()
