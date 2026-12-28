"""Reading and writing documents and their sidecars, and where the app keeps
its own files.

Documents are read as bytes and decoded (COMMON §1); they are written as
UTF-8 without a byte-order mark, atomically (a temporary file beside the
document, then a rename) keeping the file's mode. The text already carries
the file's own line endings (edits are written in them), so nothing is
converted on the way out.
"""

from __future__ import annotations

import os
import shutil
import tempfile
from pathlib import Path

from . import PRGNAME
from .document import sidecar_path
from .sourcetext import decode, encode


def read_document(path: str) -> str:
    with open(path, "rb") as f:
        return decode(f.read())


def can_write(path: str) -> bool:
    """Whether this process may write the file (and so replace it)."""
    return os.access(path, os.W_OK)


def write_document(path: str, text: str) -> None:
    """Writes `text` atomically, keeping the file's mode. Where the folder
    can't hold a temporary file (a file shared through the document portal),
    the file is overwritten in place."""
    data = encode(text)
    folder = os.path.dirname(os.path.abspath(path)) or "."
    mode = None
    try:
        mode = os.stat(path).st_mode & 0o7777
    except OSError:
        pass
    try:
        fd, tmp = tempfile.mkstemp(prefix="." + os.path.basename(path) + ".", suffix=".tmp", dir=folder)
    except OSError:
        with open(path, "wb") as f:
            f.write(data)
        return
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        # mkstemp makes files mode 0600 (Cursed Knowledge): give the new file the old one's mode.
        os.chmod(tmp, mode if mode is not None else 0o644)
        os.replace(tmp, path)
    except BaseException:
        try:
            os.remove(tmp)
        except OSError:
            pass
        raise


def copy_sidecar(old_document: str, new_document: str) -> bool:
    """Saving a document under a new name takes its images along (COMMON §9.5):
    the sidecar is copied beside the new file, unless one is already there."""
    src, dst = sidecar_path(old_document), sidecar_path(new_document)
    if os.path.abspath(src) == os.path.abspath(dst) or not os.path.exists(src) or os.path.exists(dst):
        return False
    shutil.copy2(src, dst)
    return True


def is_portal_path(path: str | None) -> bool:
    """A file shared with the Flatpak through the document portal: the app can
    reach that one file, not the folder it is in (so not its sidecar or links)."""
    return bool(path) and (path.startswith("/run/user/") and "/doc/" in path or path.startswith("/run/flatpak/doc/"))


# --- the app's own folders ------------------------------------------------------------------------------
# In the Flatpak, XDG_CONFIG_HOME and XDG_STATE_HOME point into ~/.var/app/<app-id>/.

def config_dir() -> Path:
    base = os.environ.get("XDG_CONFIG_HOME") or os.path.join(os.path.expanduser("~"), ".config")
    return Path(base) / PRGNAME


def state_dir() -> Path:
    base = os.environ.get("XDG_STATE_HOME") or os.path.join(os.path.expanduser("~"), ".local", "state")
    return Path(base) / PRGNAME
