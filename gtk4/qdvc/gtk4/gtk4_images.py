"""Getting an image ready for the sidecar (COMMON §9.4), the GNOME
counterpart of the macOS ImageImport: turned upright (EXIF orientation),
stripped of its metadata, including GPS location, by re-encoding, and scaled
to 2048 pixels on its long side. GIFs (which may be animated) and SVGs are
kept as they are. The colour profile is kept, so a photo's colours don't
shift; it identifies a colour space, not a person or place."""

from __future__ import annotations

import os

import gi

gi.require_version("GdkPixbuf", "2.0")
from gi.repository import GdkPixbuf, GLib  # noqa: E402

MAX_PIXELS = 2048


class ImageError(Exception):
    pass


def prepare(path: str, max_pixels: int = MAX_PIXELS) -> tuple[bytes, str]:
    """(bytes, extension) for the sidecar."""
    ext = os.path.splitext(path)[1].lower().lstrip(".")
    if ext == "svg":
        with open(path, "rb") as f:
            return f.read(), "svg"
    try:
        fmt, _w, _h = GdkPixbuf.Pixbuf.get_file_info(path)
        source = GdkPixbuf.Pixbuf.new_from_file(path)
    except GLib.Error as e:
        raise ImageError("The file isn’t an image TinyBüro can read.") from e
    fname = fmt.get_name() if fmt is not None else ""
    if fname == "gif":
        with open(path, "rb") as f:
            return f.read(), "gif"
    icc = source.get_option("icc-profile")
    pb = source.apply_embedded_orientation() or source
    w, h = pb.get_width(), pb.get_height()
    scale = min(1.0, max_pixels / max(w, h, 1))
    if scale < 1.0:
        pb = pb.scale_simple(max(1, round(w * scale)), max(1, round(h * scale)), GdkPixbuf.InterpType.HYPER)
    png = fname == "png" or pb.get_has_alpha()
    keys, values = [], []
    if icc:
        keys.append("icc-profile")
        values.append(icc)
    if png:
        keys.append("compression")
        values.append("9")
        ok, data = pb.save_to_bufferv("png", keys, values)
        return bytes(data), "png"
    keys.append("quality")
    values.append("85")
    ok, data = pb.save_to_bufferv("jpeg", keys, values)
    return bytes(data), "jpg"
