"""Toolkit-independent UI tables: keyboard shortcuts (registered by the app
and listed in Keyboard Shortcuts), the brand palette, card colours and small
formatting helpers. Ports of the macOS Style.swift and CardView.swift tables."""

from __future__ import annotations

import os

#: (section, title, action, accelerators). An action of None is handled by the
#: widget itself (shown in the list, not registered). The macOS edition's ⌘ is
#: Ctrl; where its keys clash with GTK or GNOME, see docs/DESIGN.md.
SHORTCUTS: list[tuple[str, str, str | None, list[str]]] = [
    ("Documents", "New document (choose the type)", "app.new", ["<Control>n"]),
    ("Documents", "Open", "app.open", ["<Control>o"]),
    ("Documents", "Save a copy", "win.save-copy", ["<Control><Shift>s"]),
    ("Documents", "Close window", "win.close", ["<Control>w"]),
    ("Editing", "Edit, or Done", "win.edit", ["<Control>e"]),
    ("Editing", "Undo", None, ["<Control>z"]),
    ("Editing", "Redo", None, ["<Control><Shift>z"]),
    ("Editing", "New paragraph, card or record", "win.insert-new", ["<Control><Shift>n"]),
    ("Editing", "Move block or card up", "win.item-up", ["<Alt>Up"]),
    ("Editing", "Move block or card down", "win.item-down", ["<Alt>Down"]),
    ("Editing", "Delete block, card or record", "win.item-delete", ["<Alt>Delete"]),
    ("Editing", "Finish editing a block", None, ["Escape"]),
    ("Markdown", "Bold", None, ["<Control>b"]),
    ("Markdown", "Italic", None, ["<Control>i"]),
    ("Markdown", "Strikethrough", None, ["<Control><Shift>x"]),
    ("Markdown", "Link", None, ["<Control>k"]),
    ("Markdown", "Heading 1, 2, 3", None, ["<Control><Alt>1"]),
    ("Markdown", "Body text", None, ["<Control><Alt>0"]),
    ("View", "Show or hide the inspector", "win.inspector", ["F9"]),
    ("View", "Show or hide the Markdown source", "win.source", ["<Control>u"]),
    ("View", "Show or hide presenter notes", "win.notes", ["<Control><Alt>n"]),
    ("View", "Records as cards", "win.view-cards", ["<Control>1"]),
    ("View", "Records as a table", "win.view-table", ["<Control>2"]),
    ("View", "Search records", "win.find", ["<Control>f"]),
    ("View", "Zoom in", "win.zoom-in", ["<Control>plus", "<Control>equal"]),
    ("View", "Zoom out", "win.zoom-out", ["<Control>minus"]),
    ("View", "Actual size", "win.zoom-reset", ["<Control>0"]),
    ("Glidedecks", "Play from the first card", "win.play", ["F5"]),
    ("Glidedecks", "Play from this card", "win.play-current", ["<Shift>F5"]),
    ("Glidedecks", "Previous card", "win.previous-card", ["<Alt>Page_Up"]),
    ("Glidedecks", "Next card", "win.next-card", ["<Alt>Page_Down"]),
    ("Presenting", "Next card", None, ["Right"]),
    ("Presenting", "Previous card", None, ["Left"]),
    ("Presenting", "Stop", None, ["Escape"]),
    ("Application", "Preferences", "app.preferences", ["<Control>comma"]),
    ("Application", "Keyboard shortcuts", "app.shortcuts", ["<Control>question"]),
    ("Application", "Quit", "app.quit", ["<Control>q"]),
]

# --- the brand palette (branding/palette.json) ----------------------------------------------------------

INK = "#180052"
INK_LIGHT = "#4A2BA6"
INK_ON_DARK = "#9C86F0"
SKY = "#0B9BE0"
SKY_DARK = "#0877B3"
SKY_ON_DARK = "#4CC2FF"
CRIMSON = "#DC143C"
CRIMSON_DARK = "#A80E2D"
CRIMSON_LIGHTER = "#FCDDE3"
CRIMSON_ON_DARK = "#FF5C7A"


def type_colour(shown_as: str, dark: bool = False) -> str:
    """The type's colour: sky blue, crimson or navy-violet (D1)."""
    if shown_as == "glidedeck":
        return CRIMSON_ON_DARK if dark else CRIMSON
    if shown_as == "flipfile":
        return INK_ON_DARK if dark else INK_LIGHT
    return SKY_ON_DARK if dark else SKY


def type_colour_strong(shown_as: str) -> str:
    """A darker shade for a filled button with white text (contrast 4.5:1 or more)."""
    return {"glidedeck": CRIMSON_DARK, "flipfile": INK_LIGHT}.get(shown_as, SKY_DARK)


# --- card colours (GLIDEDECK §2.1), light and dark ----------------------------------------------------------

def hex_rgb(s: str) -> tuple[float, float, float] | None:
    """`#RRGGBB` as 0..1 floats, or None."""
    if len(s) != 7 or not s.startswith("#"):
        return None
    try:
        v = int(s[1:], 16)
    except ValueError:
        return None
    return ((v >> 16) & 0xFF) / 255, ((v >> 8) & 0xFF) / 255, (v & 0xFF) / 255


def luminance(rgb: tuple[float, float, float]) -> float:
    """Relative luminance (WCAG)."""
    def lin(c):
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = rgb
    return 0.2126 * lin(r) + 0.7152 * lin(g) + 0.0722 * lin(b)


def text_on(rgb: tuple[float, float, float]) -> str:
    """Text colour for this background: near-black or white."""
    return "#1C1A2E" if luminance(rgb) > 0.40 else "#FFFFFF"


def card_background(token: str, dark: bool) -> str | None:
    table = {
        "surface": "#1E1B29" if dark else "#FFFFFF",
        "surface-alt": "#2A2638" if dark else "#F3F1F8",
        "accent": CRIMSON,
        "accent-soft": "#4A1622" if dark else CRIMSON_LIGHTER,
        "inverse": "#ECE9F5" if dark else INK,
    }
    if token in table:
        return table[token]
    return token if hex_rgb(token) else None


def box_background(style: str, dark: bool) -> str | None:
    return {
        "card": "#2A2638" if dark else "#FFFFFF",
        "accent": CRIMSON,
        "inverse": "#ECE9F5" if dark else INK,
    }.get(style)


def layout_scale(layout: str) -> float:
    """How much larger than on a content card the text is (GLIDEDECK §3.2)."""
    return {"title": 1.35, "statement": 1.8, "hero": 1.1}.get(layout, 1.0)


#: Call-outs (GitHub alerts): colour, icon and label. GNOME palette, as the macOS system colours.
ALERTS = {
    "NOTE": (SKY, "dialog-information-symbolic", "Note"),
    "TIP": ("#26a269", "starred-symbolic", "Tip"),
    "IMPORTANT": (INK_LIGHT, "emblem-important-symbolic", "Important"),
    "WARNING": ("#e66100", "dialog-warning-symbolic", "Warning"),
    "CAUTION": (CRIMSON, "dialog-error-symbolic", "Caution"),
}

BODY_SIZE = 16
HEADING_SIZES = [30, 24, 20, 17, 16, 15]
FONT_FAMILIES = {"sans": "Sans", "serif": "Serif", "mono": "Monospace"}
FONT_NAMES = {"sans": "Sans-serif", "serif": "Serif", "mono": "Monospaced"}

# --- formatting -------------------------------------------------------------------------------------------


def plural(n: int, word: str, words: str | None = None) -> str:
    return f"{n} {word if n == 1 else (words or word + 's')}"


def display_folder(path: str | None) -> str:
    """A folder for display: ~ for the home folder; nothing for document-portal paths."""
    if not path:
        return ""
    folder = os.path.dirname(path)
    if folder.startswith("/run/user/") or folder.startswith("/run/flatpak/doc"):
        return ""
    home = os.path.expanduser("~")
    return "~" + folder[len(home):] if folder == home or folder.startswith(home + os.sep) else folder


def file_size(n: int) -> str:
    size = float(n)
    for unit in ("bytes", "KB", "MB", "GB"):
        if size < 1000 or unit == "GB":
            return f"{size:.0f} {unit}" if unit == "bytes" else f"{size:.1f} {unit}"
        size /= 1000.0
    return ""


def monogram(text: str) -> str:
    letters = "".join(w[0].upper() for w in text.split()[:2] if w)
    return letters or "?"


def tel_href(value: str) -> str:
    return "tel:" + "".join(c for c in value if c.isdigit() or c == "+")


def url_href(value: str) -> str:
    return value if "://" in value else "https://" + value


def display_date(value: str) -> str:
    """An ISO date in the reader's own format (D15); the value if it isn't one."""
    import datetime
    try:
        d = datetime.date.fromisoformat(value)
    except ValueError:
        return value
    try:
        return d.strftime("%x")
    except ValueError:
        return value
