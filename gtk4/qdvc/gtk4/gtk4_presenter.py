"""Presenting a glidedeck (GLIDEDECK §4, CONCEPT §3.2), a port of the macOS
Presenter: the deck full screen, with the deck's transition (glide or fade,
in its glide direction), the screen kept awake and the pointer hidden while
it rests. With a second display, the deck goes there and a presenter window
with the current and next card, the notes and a clock stays on this one.

Keys: Right, Down, Space, Page Down or Return go on; Left, Up, Page Up or
Backspace go back; Home and End; Escape stops. A click goes on; a click in
the left fifth goes back.
"""

from __future__ import annotations

import time

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
import cairo  # noqa: E402
from gi.repository import Adw, Gdk, GLib, Gtk  # noqa: E402

from .. import glidedeck as G  # noqa: E402
from .. import ui_prefs as U  # noqa: E402
from .gtk4_cards import CardArea, card_frame, paint_card  # noqa: E402
from .gtk4_render import RenderCtx, blocks_box  # noqa: E402
from .gtk4_widgets import button, clear, hbox, idle, is_dark, label, page_scroller, vbox  # noqa: E402

DH_OVER_DW = G.DESIGN_HEIGHT / G.DESIGN_WIDTH


class DeckArea(Gtk.DrawingArea):
    """The deck full screen: the card (bleeding into a frame taller than 9:16,
    centred with a black surround in a wider one) and the transition."""

    def __init__(self, presenter: "Presenter"):
        super().__init__(hexpand=True, vexpand=True)
        self.p = presenter
        self.progress = 1.0
        self.previous: int | None = None
        self.direction = 1
        self._cache: dict[tuple, cairo.ImageSurface] = {}
        self.set_draw_func(self._draw)

    def frame(self, w, h):
        if h / max(w, 1) >= DH_OVER_DW:
            return 0, 0, w, h
        return card_frame(w, h)

    def _surface(self, index: int, cw: int, ch: int) -> cairo.ImageSurface:
        p = self.p
        key = (id(p.doc), index, cw, ch, p.dark)
        surf = self._cache.get(key)
        if surf is None:
            if len(self._cache) > 12:
                self._cache.clear()
            surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, max(1, cw), max(1, ch))
            paint_card(cairo.Context(surf), cw, ch, p.doc, p.cards[index], index + 1, len(p.cards),
                       G.card_numbers(p.doc), p.session.images, p.cache, p.dark, 0)
            self._cache[key] = surf
        return surf

    def _draw(self, _a, cr, w, h):
        cr.set_source_rgb(0, 0, 0)
        cr.paint()
        p = self.p
        if not p.cards:
            return
        x, y, cw, ch = self.frame(w, h)
        cw, ch = int(round(cw)), int(round(ch))
        x, y = int(round(x)), int(round(y))
        cur = self._surface(p.index, cw, ch)
        t = self.progress
        if t >= 1.0 or self.previous is None or p.transition == "none":
            cr.set_source_surface(cur, x, y)
            cr.paint()
            return
        prev = self._surface(self.previous, cw, ch)
        if p.transition == "fade":
            cr.set_source_surface(prev, x, y)
            cr.paint()
            cr.set_source_surface(cur, x, y)
            cr.paint_with_alpha(t)
            return
        # Glide: the old card moves out as the new one moves in (horizontal or vertical, GLIDEDECK §1).
        cr.rectangle(x, y, cw, ch)
        cr.clip()
        d = self.direction
        if p.vertical:
            cr.set_source_surface(prev, x, y - d * t * ch)
            cr.paint()
            cr.set_source_surface(cur, x, y + d * (1 - t) * ch)
            cr.paint()
        else:
            cr.set_source_surface(prev, x - d * t * cw, y)
            cr.paint()
            cr.set_source_surface(cur, x + d * (1 - t) * cw, y)
            cr.paint()


class Presenter:
    """One presentation. The app keeps at most one (Presenter.current)."""

    current: "Presenter | None" = None

    def __init__(self, window, session, index: int):
        self.window = window
        self.app = window.get_application()
        self.session = session
        self.cache = window.image_cache
        self.doc = session.doc
        self.cards = G.cards(self.doc)
        self.index = max(0, min(index, len(self.cards) - 1))
        self.transition = G.transition(self.doc)
        self.vertical = G.glide_vertical(self.doc)
        self.dark = is_dark()
        self.started = time.monotonic()
        self._inhibit = 0
        self._tick = 0
        self._hide_cursor = 0
        self._anim = None
        self.presenter_window: PresenterWindow | None = None

        self.area = DeckArea(self)
        self.deck_window = Gtk.Window(title=session.title, decorated=False)
        self.deck_window.set_default_size(540, 960)  # if the desktop doesn't grant full screen
        self.deck_window.add_css_class("presenter")
        self.deck_window.set_child(self.area)
        self.deck_window.set_application(self.app)
        self._controls(self.deck_window)
        click = Gtk.GestureClick()
        click.connect("released", self._clicked)
        self.area.add_controller(click)
        motion = Gtk.EventControllerMotion()
        motion.connect("motion", lambda *_a: self._show_pointer())
        self.area.add_controller(motion)

    # --- starting and stopping ------------------------------------------------------------------------

    @classmethod
    def start(cls, window, session, index: int) -> None:
        if Presenter.current is not None:
            Presenter.current.stop()
        if not G.cards(session.doc):
            return
        p = cls(window, session, index)
        Presenter.current = p
        p._show()

    def _show(self) -> None:
        display = self.window.get_display()
        monitors = display.get_monitors()
        here = display.get_monitor_at_surface(self.window.get_surface()) if self.window.get_surface() else None
        others = [monitors.get_item(i) for i in range(monitors.get_n_items())]
        others = [m for m in others if m != here]
        other = others[0] if here is not None and others else None
        use_presenter = other is not None and bool(self.window.config.get("presenter_window"))
        if use_presenter:
            self.deck_window.fullscreen_on_monitor(other)
            self.deck_window.present()
            self.presenter_window = PresenterWindow(self)
            self.presenter_window.present()
            self.presenter_window.maximize()
        else:
            self.deck_window.fullscreen()
            self.deck_window.present()
        self._inhibit = self.app.inhibit(self.deck_window, Gtk.ApplicationInhibitFlags.IDLE, "Presenting a deck")
        self._tick = GLib.timeout_add_seconds(1, self._every_second)
        self._show_pointer()
        self.deck_window.connect("close-request", lambda *_a: (self.stop(), False)[1])

    def stop(self) -> None:
        if Presenter.current is self:
            Presenter.current = None
        if self._inhibit:
            self.app.uninhibit(self._inhibit)
            self._inhibit = 0
        for src in (self._tick, self._hide_cursor):
            if src:
                GLib.source_remove(src)
        self._tick = self._hide_cursor = 0
        if self.presenter_window is not None:
            pw, self.presenter_window = self.presenter_window, None
            pw.destroy()
        dw, self.deck_window = self.deck_window, None
        if dw is not None:
            dw.destroy()
        # Back in the document window, on the card the presentation ended on.
        self.session.select_card(self.index)
        self.window.present()

    # --- moving ------------------------------------------------------------------------------------

    def go(self, delta: int) -> None:
        self.go_to(self.index + delta)

    def go_to(self, index: int) -> None:
        index = max(0, min(index, len(self.cards) - 1))
        if index == self.index:
            return
        self.area.previous = self.index
        self.area.direction = 1 if index > self.index else -1
        self.index = index
        if self.transition == "none":
            self.area.progress = 1.0
            self.area.queue_draw()
        else:
            if self._anim is not None:
                self._anim.skip()
            target = Adw.CallbackAnimationTarget.new(self._step)
            self._anim = Adw.TimedAnimation.new(self.area, 0.0, 1.0, 280, target)
            self._anim.set_easing(Adw.Easing.EASE_OUT_CUBIC)
            self._anim.play()
        if self.presenter_window is not None:
            self.presenter_window.refresh()

    def _step(self, value: float) -> None:
        self.area.progress = value
        self.area.queue_draw()

    def _every_second(self) -> bool:
        if self.presenter_window is not None:
            self.presenter_window.tick()
        return True  # re-armed on purpose; removed in stop()

    # --- input ---------------------------------------------------------------------------------------

    def _controls(self, win: Gtk.Window) -> None:
        keys = Gtk.EventControllerKey()
        keys.connect("key-pressed", self._key)
        win.add_controller(keys)

    def _key(self, _c, keyval, _code, _state) -> bool:
        if keyval in (Gdk.KEY_Right, Gdk.KEY_Down, Gdk.KEY_space, Gdk.KEY_Page_Down, Gdk.KEY_Return,
                      Gdk.KEY_KP_Enter, Gdk.KEY_n):
            self.go(1)
        elif keyval in (Gdk.KEY_Left, Gdk.KEY_Up, Gdk.KEY_Page_Up, Gdk.KEY_BackSpace, Gdk.KEY_p):
            self.go(-1)
        elif keyval == Gdk.KEY_Home:
            self.go_to(0)
        elif keyval == Gdk.KEY_End:
            self.go_to(len(self.cards) - 1)
        elif keyval in (Gdk.KEY_Escape, Gdk.KEY_q):
            idle(self.stop)
        else:
            return False
        return True

    def _clicked(self, gesture, _n, x, _y) -> None:
        w = self.area.get_width()
        self.go(-1 if x < w / 5 else 1)

    def _show_pointer(self) -> None:
        if self.deck_window is None:
            return
        self.deck_window.set_cursor(None)
        if self._hide_cursor:
            GLib.source_remove(self._hide_cursor)

        def hide():
            self._hide_cursor = 0
            if self.deck_window is not None:
                self.deck_window.set_cursor_from_name("none")
            return False
        self._hide_cursor = GLib.timeout_add(2000, hide)


class PresenterWindow(Gtk.Window):
    """On this display while the deck is on the other: the current card, the
    next one, the notes, the time and the elapsed time."""

    def __init__(self, p: Presenter):
        super().__init__(title="Presenter", application=p.app)
        self.p = p
        self.add_css_class("presenter-window")
        self.current = CardArea(p.session.images, p.cache, margin=8, radius=8)
        self.current.set_hexpand(True)
        self.current.set_vexpand(True)
        self.next_card = CardArea(p.session.images, p.cache, margin=4, radius=6)
        self.next_card.set_size_request(-1, 240)
        self.end_label = label("End of deck", "dim-label", xalign=0.5)
        self.end_label.set_size_request(-1, 240)
        self.notes_box = vbox(spacing=8)
        notes = page_scroller(self.notes_box, vexpand=True)
        self.position = label("", "title-3", "numeric")
        self.clock = label("", "clock")
        self.elapsed = label("", "clock", "dim-label")
        right = vbox(label("Next", "heading"), self.next_card, self.end_label, label("Notes", "heading"), notes,
                     spacing=10)
        right.set_size_request(340, -1)
        # Wrapping notes ask for their whole text on one line as natural width: clamp the column.
        right = Adw.Clamp(child=right, maximum_size=420, tightening_threshold=420, hexpand=False,
                          halign=Gtk.Align.END)
        controls = hbox(button("", lambda: p.go(-1), "circular", icon_name="go-previous-symbolic",
                               tooltip="Previous card"),
                        self.position,
                        button("", lambda: p.go(1), "circular", icon_name="go-next-symbolic", tooltip="Next card"),
                        Gtk.Box(hexpand=True), self.elapsed, self.clock,
                        button("Stop", lambda: idle(p.stop), "destructive-action"), spacing=12)
        body = vbox(hbox(self.current, right, spacing=18, vexpand=True), controls, spacing=14, margin_top=18,
                    margin_bottom=18, margin_start=18, margin_end=18)
        self.set_child(body)
        p._controls(self)
        self.connect("close-request", lambda *_a: (idle(p.stop), True)[1])
        self.refresh()
        self.tick()

    def refresh(self) -> None:
        p = self.p
        self.current.show(p.doc, p.cards, p.index, p.dark)
        has_next = p.index + 1 < len(p.cards)
        self.next_card.set_visible(has_next)
        self.end_label.set_visible(not has_next)
        if has_next:
            self.next_card.show(p.doc, p.cards, p.index + 1, p.dark)
        self.position.set_text(f"Card {p.index + 1} of {len(p.cards)}")
        clear(self.notes_box)
        notes = p.cards[p.index].notes
        if notes:
            ctx = RenderCtx(family=U.FONT_FAMILIES.get(p.doc.font(), "Sans"), zoom=1.15, images=p.session.images,
                            cache=p.cache, clickable_links=False)
            self.notes_box.append(blocks_box(notes, ctx, 8))
        else:
            self.notes_box.append(label("No notes for this card.", "dim-label"))

    def tick(self) -> None:
        self.clock.set_text(time.strftime("%H:%M"))
        secs = int(time.monotonic() - self.p.started)
        self.elapsed.set_text(f"{secs // 60:d}:{secs % 60:02d}")
