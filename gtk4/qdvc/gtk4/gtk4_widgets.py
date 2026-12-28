"""Shared widgets and helpers: CSS, small widget builders, alert and file
dialogs, opening links in other apps, and loading images (as textures for
widgets and as cairo surfaces for the cards)."""

from __future__ import annotations

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
gi.require_version("GdkPixbuf", "2.0")
import cairo  # noqa: E402
from gi.repository import Adw, Gdk, GdkPixbuf, Gio, GLib, Gtk, Pango  # noqa: E402

from .. import ui_prefs as U  # noqa: E402

CSS = """
.doc-page { background: @view_bg_color; }
.block { border-radius: 8px; padding: 6px 8px; margin: 0 -8px; border: 1px solid transparent; }
.block.editable:hover { background: alpha(@accent_bg_color, 0.06); }
.block.selected { background: alpha(@accent_bg_color, 0.10); border-color: alpha(@accent_bg_color, 0.55); }
.block.drop-target { border-color: @accent_bg_color; }
.block-editor { border-radius: 8px; border: 2px solid @accent_bg_color; padding: 6px; background: @view_bg_color; }
.md-editor, .md-editor text { background: transparent; }
.quote-bar { min-width: 3px; border-radius: 2px; background: alpha(currentColor, 0.35); }
.quote-text { opacity: 0.8; }
.codeblock { border-radius: 8px; background: alpha(currentColor, 0.07); }
.codeblock label { padding: 10px 12px; }
.callout { border-radius: 8px; padding: 10px 12px 10px 14px; }
.table-frame { border-radius: 8px; border: 1px solid alpha(currentColor, 0.15); }
.table-frame grid { padding: 8px 12px; }
.placeholder { border-radius: 8px; border: 1px dashed alpha(currentColor, 0.35); padding: 10px; opacity: 0.75; }
.figure-missing { border-radius: 8px; border: 1px dashed alpha(currentColor, 0.4); min-height: 110px; opacity: 0.7; }
.figure picture { border-radius: 8px; }
.stage { background: mix(@window_bg_color, @window_fg_color, 0.08); }
.card-nav { border-radius: 999px; padding: 2px 8px; background: alpha(@window_bg_color, 0.9);
            box-shadow: 0 1px 4px alpha(black, 0.18); }
.card-thumb { border-radius: 10px; }
.notes-panel { background: @view_bg_color; }
.monogram { border-radius: 999px; color: white; font-weight: 600; }
.record-title { font-weight: 700; }
.field-label { opacity: 0.6; }
.welcome-tile { padding: 8px 10px; border-radius: 10px; }
.welcome-tile:hover { background: alpha(currentColor, 0.06); }
.presenter { background: black; }
.presenter-window { background: #16141f; color: #f4f2fa; }
.clock { font-size: 28px; font-weight: 600; font-feature-settings: "tnum"; }
.numeric { font-feature-settings: "tnum"; }
"""


def _type_css() -> str:
    """Per type: the accent (links, selection) and, while editing, a header bar in the type's colour (CONCEPT §3.3)."""
    out = []
    for kind in ("longpage", "glidedeck", "flipfile"):
        light, strong = U.type_colour(kind), U.type_colour_strong(kind)
        out.append(f"""
window.type-{kind} .accent-text {{ color: {strong}; }}
window.type-{kind} .block.selected {{ background: alpha({light}, 0.10); border-color: alpha({light}, 0.6); }}
window.type-{kind} .block.editable:hover {{ background: alpha({light}, 0.06); }}
window.type-{kind} .block-editor {{ border-color: {light}; }}
window.type-{kind}.editing headerbar.doc-header {{ background: mix(@headerbar_bg_color, {light}, 0.22);
    box-shadow: inset 0 -2px {light}; }}
window.type-{kind} button.done {{ background: {strong}; color: white; }}
window.type-{kind} button.done:hover {{ background: mix({strong}, white, 0.1); }}
window.type-{kind} banner.editing-banner > revealer > widget {{ background-color: alpha({light}, 0.16); }}
window.type-{kind} .monogram {{ background: {strong}; }}
window.type-{kind} label link {{ color: {strong}; }}
""")
    for name, (colour, _icon, _label) in U.ALERTS.items():
        out.append(f".callout-{name.lower()} {{ background: alpha({colour}, 0.09); "
                   f"box-shadow: inset 4px 0 {colour}; }} .callout-{name.lower()} .callout-title {{ color: {colour}; }}")
    return "".join(out)


def install_css() -> None:
    provider = Gtk.CssProvider()
    css = CSS + _type_css()
    if hasattr(provider, "load_from_string"):
        provider.load_from_string(css)
    else:
        provider.load_from_data(css.encode(), -1)
    Gtk.StyleContext.add_provider_for_display(Gdk.Display.get_default(), provider,
                                              Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)


def is_dark() -> bool:
    return Adw.StyleManager.get_default().get_dark()


def rgba(hexstr: str, alpha: float = 1.0) -> Gdk.RGBA:
    c = Gdk.RGBA()
    c.parse(hexstr)
    c.alpha = alpha
    return c


def idle(fn, *args) -> int:
    """Runs fn once on the main loop. The wrapper returns False, so the callback
    isn't re-armed even when fn returns True (Cursed Knowledge: grab_focus in
    idle_add spins a core forever)."""
    def run():
        fn(*args)
        return False
    return GLib.idle_add(run)


def timeout(ms: int, fn, *args) -> int:
    def run():
        fn(*args)
        return False
    return GLib.timeout_add(ms, run)


# --- small widgets ----------------------------------------------------------------------------------------

def label(text: str = "", *classes: str, xalign: float = 0.0, wrap: bool = False, ellipsize: bool = False,
          selectable: bool = False, markup: bool = False, **kw) -> Gtk.Label:
    lab = Gtk.Label(xalign=xalign, **kw)
    if markup:
        lab.set_markup(text)
    else:
        lab.set_text(text)
    for c in classes:
        if c:
            lab.add_css_class(c)
    if wrap:
        lab.set_wrap(True)
        lab.set_wrap_mode(Pango.WrapMode.WORD_CHAR)
    if ellipsize:
        lab.set_ellipsize(Pango.EllipsizeMode.END)
    if selectable:
        lab.set_selectable(True)
    return lab


def hbox(*children, spacing: int = 6, **kw) -> Gtk.Box:
    b = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=spacing, **kw)
    for c in children:
        if c is not None:
            b.append(c)
    return b


def vbox(*children, spacing: int = 6, **kw) -> Gtk.Box:
    b = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=spacing, **kw)
    for c in children:
        if c is not None:
            b.append(c)
    return b


def clear(box: Gtk.Widget) -> None:
    if isinstance(box, Gtk.ListBox):
        # A list box's headers are its children too, but not its rows: remove_all, not remove.
        box.remove_all()
        return
    child = box.get_first_child()
    while child is not None:
        nxt = child.get_next_sibling()
        box.remove(child)
        child = nxt


def button(text: str, callback, *classes: str, icon_name: str | None = None, tooltip: str | None = None,
           **kw) -> Gtk.Button:
    if icon_name and not text:
        b = Gtk.Button(icon_name=icon_name, **kw)
    elif icon_name:
        b = Gtk.Button(child=Adw.ButtonContent(label=text, icon_name=icon_name), **kw)
    else:
        b = Gtk.Button(label=text, **kw)
    for c in classes:
        b.add_css_class(c)
    if tooltip:
        b.set_tooltip_text(tooltip)
    if callback is not None:
        b.connect("clicked", lambda *_: callback())
    return b


def escape(text: str) -> str:
    """Row titles and subtitles in libadwaita are markup: escape any text that is not."""
    return GLib.markup_escape_text(text or "")


def page_scroller(child: Gtk.Widget, **kw) -> Gtk.ScrolledWindow:
    """A vertically scrolling page whose content gets its natural height. A
    scrolled window wraps its child in a Gtk.Viewport whose default scroll policy
    allocates the child at its *minimum* height, and inside that, anything whose
    minimum is smaller than its natural height collapses: a Gtk.Picture that can
    shrink gets 0 px, a nested scrolled window a few (docs/MAINTENANCE.md §3)."""
    sw = Gtk.ScrolledWindow(child=child, hscrollbar_policy=Gtk.PolicyType.NEVER, **kw)
    viewport = sw.get_child()
    if isinstance(viewport, Gtk.Viewport):
        viewport.set_vscroll_policy(Gtk.ScrollablePolicy.NATURAL)
    return sw


def resize_after_layout(view: Gtk.TextView) -> None:
    """A wrapped Gtk.TextView asks for its size before it has laid out its text
    (with a guess of one default-font line per paragraph, without its margins)
    and doesn't ask again once the layout is done: in a box it gets 0 px or a
    few lines and the rest is cut off. One queue_resize after the first layout
    gives it its real height (docs/MAINTENANCE.md §3)."""
    def again():
        view.queue_resize()
        return False

    def mapped(*_a):
        GLib.timeout_add(40, again)
        GLib.timeout_add(200, again)
    view.connect("map", mapped)


def grow_with_text(view: Gtk.TextView, min_height: int = 0) -> Gtk.TextView:
    """A wrapped text view as tall as its text, for a page that scrolls. Not in a
    scrolled window of its own: the page's viewport allocates its content at
    minimum height, and a nested scrolled window's minimum is a few pixels
    (docs/MAINTENANCE.md §3)."""
    resize_after_layout(view)
    if min_height:
        view.set_size_request(-1, min_height)
    return view


def unselect_initial_focus(window: Gtk.Window) -> None:
    """A window gives its first focusable widget the focus when it opens, and a
    selectable Gtk.Label that gets focus that way selects all its text: a
    document would open with its first heading highlighted."""
    def check():
        focus = window.get_focus()
        if isinstance(focus, Gtk.Label) and focus.get_selectable():
            focus.select_region(0, 0)
            window.set_focus(None)
    timeout(60, check)


def menu_label(text: str) -> str:
    """Gio menu labels treat `_` as a mnemonic: double it in names that aren't ours."""
    return text.replace("_", "__")


def attrs(family: str | None = None, size_px: float | None = None, bold: bool = False,
          semibold: bool = False) -> Pango.AttrList:
    """A label's base font: the document's family and an absolute size, merged with any markup."""
    al = Pango.AttrList()
    if family:
        al.insert(Pango.attr_family_new(family))
    if size_px:
        al.insert(Pango.attr_size_new_absolute(int(size_px * Pango.SCALE)))
    if bold:
        al.insert(Pango.attr_weight_new(Pango.Weight.BOLD))
    elif semibold:
        al.insert(Pango.attr_weight_new(Pango.Weight.SEMIBOLD))
    return al


# --- dialogs ----------------------------------------------------------------------------------------------

def alert(parent: Gtk.Widget, heading: str, body: str = "",
          responses: list[tuple[str, str, str | None]] | None = None, on_response=None,
          default: str | None = None, close: str | None = None) -> Adw.AlertDialog:
    """responses: (id, label, appearance: None | 'suggested' | 'destructive')."""
    d = Adw.AlertDialog(heading=heading, body=body)
    responses = responses or [("ok", "OK", None)]
    for rid, text, appearance in responses:
        d.add_response(rid, text)
        if appearance == "suggested":
            d.set_response_appearance(rid, Adw.ResponseAppearance.SUGGESTED)
        elif appearance == "destructive":
            d.set_response_appearance(rid, Adw.ResponseAppearance.DESTRUCTIVE)
    d.set_default_response(default or responses[-1][0])
    d.set_close_response(close or responses[0][0])
    if on_response is not None:
        d.connect("response", lambda _d, rid: on_response(rid))
    d.present(parent)
    return d


def _filter(name: str, patterns: list[str], mime: list[str] | None = None) -> Gtk.FileFilter:
    f = Gtk.FileFilter()
    f.set_name(name)
    for p in patterns:
        f.add_pattern(p)
        f.add_pattern(p.upper())
    for m in mime or []:
        f.add_mime_type(m)
    return f


def _filters(*filters: Gtk.FileFilter) -> Gio.ListStore:
    store = Gio.ListStore.new(Gtk.FileFilter)
    for f in filters:
        store.append(f)
    return store


def document_filters() -> Gio.ListStore:
    return _filters(
        _filter("TinyBüro documents, Markdown and CSV",
                ["*.longpage", "*.glidedeck", "*.flipfile", "*.md", "*.markdown", "*.csv"]),
        _filter("Longpages", ["*.longpage"]), _filter("Glidedecks", ["*.glidedeck"]),
        _filter("Flipfiles", ["*.flipfile"]), _filter("All files", ["*"]))


def image_filters() -> Gio.ListStore:
    return _filters(_filter("Images", ["*.jpg", "*.jpeg", "*.png", "*.webp", "*.gif", "*.svg", "*.heic", "*.tif",
                                       "*.tiff"], ["image/*"]))


def choose_files(parent: Gtk.Window, title: str, filters: Gio.ListStore, on_paths, multiple: bool = True) -> None:
    """The file chooser (the portal in the Flatpak)."""
    d = Gtk.FileDialog(title=title, modal=True)
    d.set_filters(filters)

    def done(dlg, res):
        try:
            if multiple:
                files = dlg.open_multiple_finish(res)
                paths = [files.get_item(i).get_path() for i in range(files.get_n_items())]
            else:
                f = dlg.open_finish(res)
                paths = [f.get_path()] if f else []
        except GLib.Error:
            return  # cancelled
        paths = [p for p in paths if p]
        if paths:
            on_paths(paths)
    if multiple:
        d.open_multiple(parent, None, done)
    else:
        d.open(parent, None, done)


def choose_save_path(parent: Gtk.Window, title: str, suggested: str, on_path, folder: str | None = None) -> None:
    d = Gtk.FileDialog(title=title, modal=True, initial_name=suggested)
    if folder:
        d.set_initial_folder(Gio.File.new_for_path(folder))

    def done(dlg, res):
        try:
            f = dlg.save_finish(res)
        except GLib.Error:
            return
        if f is not None and f.get_path():
            on_path(f.get_path())
    d.save(parent, None, done)


def open_uri(parent: Gtk.Window | None, uri: str) -> None:
    """A web or mail address, in the desktop's own app (the OpenURI portal in the Flatpak)."""
    Gtk.UriLauncher.new(uri).launch(parent, None, None, None)


def open_file(parent: Gtk.Window | None, path: str) -> None:
    Gtk.FileLauncher.new(Gio.File.new_for_path(path)).launch(parent, None, None, None)


def show_in_folder(parent: Gtk.Window | None, path: str) -> None:
    Gtk.FileLauncher.new(Gio.File.new_for_path(path)).open_containing_folder(parent, None, None, None)


# --- images -------------------------------------------------------------------------------------------------

def pixbuf_from_bytes(data: bytes) -> GdkPixbuf.Pixbuf | None:
    loader = GdkPixbuf.PixbufLoader()
    try:
        loader.write(data)
        loader.close()
    except GLib.Error:
        try:
            loader.close()
        except GLib.Error:
            pass
        return None
    pb = loader.get_pixbuf()
    if pb is None:
        return None
    return pb.apply_embedded_orientation() or pb


class ImageCache:
    """Decoded images per sidecar entry: a pixbuf, scaled textures for widgets
    (Cursed Knowledge: a Gtk.Picture's natural size is its texture's, so it is
    scaled to the slot first) and cairo surfaces for drawing cards."""

    def __init__(self):
        self._pix: dict[str, GdkPixbuf.Pixbuf | None] = {}
        self._tex: dict[tuple[str, int], Gdk.Texture] = {}
        self._surf: dict[tuple[str, int], cairo.ImageSurface] = {}
        self.revision = -1

    def sync(self, store) -> None:
        if store.revision != self.revision:
            self._pix.clear()
            self._tex.clear()
            self._surf.clear()
            self.revision = store.revision

    def pixbuf(self, store, src: str) -> GdkPixbuf.Pixbuf | None:
        self.sync(store)
        if src not in self._pix:
            data = store.data(src)
            self._pix[src] = pixbuf_from_bytes(data) if data else None
        return self._pix[src]

    def texture(self, store, src: str, max_px: int = 1600) -> Gdk.Texture | None:
        pb = self.pixbuf(store, src)
        if pb is None:
            return None
        key = (src, max_px)
        if key not in self._tex:
            self._tex[key] = texture_from_pixbuf(_fit(pb, max_px))
        return self._tex[key]

    def surface(self, store, src: str, max_px: int = 1400) -> cairo.ImageSurface | None:
        pb = self.pixbuf(store, src)
        if pb is None:
            return None
        key = (src, max_px)
        if key not in self._surf:
            self._surf[key] = surface_from_pixbuf(_fit(pb, max_px))
        return self._surf[key]


def _fit(pb: GdkPixbuf.Pixbuf, max_px: int) -> GdkPixbuf.Pixbuf:
    w, h = pb.get_width(), pb.get_height()
    scale = min(1.0, max_px / max(w, h, 1))
    if scale >= 1.0:
        return pb
    return pb.scale_simple(max(1, int(w * scale)), max(1, int(h * scale)), GdkPixbuf.InterpType.BILINEAR)


def _png(pb: GdkPixbuf.Pixbuf) -> bytes:
    ok, buf = pb.save_to_bufferv("png", ["compression"], ["1"])
    return bytes(buf)


def texture_from_pixbuf(pb: GdkPixbuf.Pixbuf) -> Gdk.Texture:
    """A texture through a PNG in memory: Gdk.Texture.new_for_pixbuf is
    deprecated from GTK 4.20, and new_from_bytes reads PNG in every GTK 4."""
    return Gdk.Texture.new_from_bytes(GLib.Bytes.new(_png(pb)))


def surface_from_pixbuf(pb: GdkPixbuf.Pixbuf) -> cairo.ImageSurface:
    """A cairo surface from a pixbuf, through a PNG in memory (pycairo reads PNG
    itself, which avoids pixel-format conversions in Python)."""
    import io
    return cairo.ImageSurface.create_from_png(io.BytesIO(_png(pb)))
