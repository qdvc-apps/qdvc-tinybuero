"""The inspector (F9), a port of the macOS InspectorView: the document's
settings, which live in its front matter and change only while editing
(title, font; for decks the glide direction, transition and card numbers,
and the current card's layout, background, number and link name; for
flipfiles the default sort and grouping, and the fields), and facts about
the file."""

from __future__ import annotations

import os
import re

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gtk  # noqa: E402

from .. import document as Doc  # noqa: E402
from .. import flipfile as F  # noqa: E402
from .. import glidedeck as G  # noqa: E402
from .. import outline as O  # noqa: E402
from .. import ui_prefs as U  # noqa: E402
from ..session import DocSession, background_name, layout_name, type_name  # noqa: E402
from .gtk4_widgets import escape, hbox, idle, label  # noqa: E402

FONTS = ["sans", "serif", "mono"]
GLIDES = [("horizontal", "Horizontal"), ("vertical", "Vertical")]
TRANSITIONS = [("glide", "Glide"), ("fade", "Fade"), ("none", "None")]
NUMBERS = [("none", "None"), ("number", "Number (3)"), ("number-of-total", "Number of Total (3 / 12)")]
CARD_NUMBER = [("auto", "Automatic"), ("true", "Show"), ("false", "Hide")]
ROLES = [("", "None"), ("title", "Title"), ("subtitle", "Subtitle")]
TYPE_NAMES = {"text": "Text", "longtext": "Long Text", "number": "Number", "currency": "Currency", "date": "Date",
              "time": "Time", "boolean": "Yes or No", "choice": "Choice", "phone": "Phone", "email": "Email",
              "url": "Web Address", "image": "Image"}
_ID = re.compile(r"[a-z0-9][a-z0-9-]*")


def combo(title: str, names: list[str], selected: int, on_change, sensitive: bool) -> Adw.ComboRow:
    """A combo row whose handler is connected after its initial value is set
    (Cursed Knowledge: live value handlers firing during setup)."""
    row = Adw.ComboRow(title=escape(title), model=Gtk.StringList.new(names))
    row.set_selected(max(0, selected))
    row.set_sensitive(sensitive)
    row.connect("notify::selected", lambda r, _p: idle(on_change, r.get_selected()))
    return row


def entry_row(title: str, text: str, on_apply, sensitive: bool) -> Adw.EntryRow:
    row = Adw.EntryRow(title=escape(title), show_apply_button=True)
    row.set_text(text)
    row.set_sensitive(sensitive)
    row.connect("apply", lambda r: idle(on_apply, r.get_text()))
    return row


def info_row(title: str, value: str) -> Adw.ActionRow:
    row = Adw.ActionRow(title=escape(title))
    row.add_suffix(label(value, "dim-label", selectable=True, wrap=True, xalign=1.0))
    return row


class Inspector(Gtk.Box):
    def __init__(self, window, session: DocSession):
        super().__init__(orientation=Gtk.Orientation.VERTICAL)
        self.window = window
        self.session = session
        self.set_size_request(280, -1)
        self.page = None

    def rebuild(self) -> None:
        if self.page is not None:
            self.remove(self.page)
        s = self.session
        doc = s.doc
        ed = s.editing
        page = Adw.PreferencesPage()
        page.set_vexpand(True)
        hint = None if ed else ("Choose Edit to change these." if s.can_edit else (s.read_only_reason or ""))

        doc_group = Adw.PreferencesGroup(title="Document", description=escape(hint) if hint else None)
        if s.has_settings:
            doc_group.add(entry_row("Title", doc.front_matter.string("title") or "",
                                    lambda t: s.set_front_matter("title", t.strip() or None, "Change Title"), ed))
            font = doc.font()
            doc_group.add(combo("Font", [U.FONT_NAMES[f] for f in FONTS], FONTS.index(font),
                                lambda i: s.set_front_matter("font", None if FONTS[i] == "sans" and
                                                             doc.front_matter.entry("font") is None
                                                             else FONTS[i], "Change Font"), ed))
        else:
            doc_group.add(info_row("Settings", "This Markdown file has no front matter, so it has no settings."))
        page.add(doc_group)

        if s.shown_as == Doc.GLIDEDECK:
            self._deck(page, doc, ed)
        elif s.shown_as == Doc.FLIPFILE and s.kind != Doc.CSV:
            self._list(page, ed)
            self._fields(page, ed)
        self._info(page)
        self.page = page
        self.append(page)

    # --- decks ----------------------------------------------------------------------------------------

    def _deck(self, page, doc, ed) -> None:
        s = self.session
        g = Adw.PreferencesGroup(title="Deck")
        glide = "vertical" if G.glide_vertical(doc) else "horizontal"
        g.add(combo("Glide", [n for _k, n in GLIDES], [k for k, _n in GLIDES].index(glide),
                    lambda i: s.set_front_matter("glide", GLIDES[i][0], "Change Glide"), ed))
        tr = G.transition(doc)
        g.add(combo("Transition", [n for _k, n in TRANSITIONS], [k for k, _n in TRANSITIONS].index(tr),
                    lambda i: s.set_front_matter("transition", TRANSITIONS[i][0], "Change Transition"), ed))
        nums = G.card_numbers(doc)
        g.add(combo("Card Numbers", [n for _k, n in NUMBERS], [k for k, _n in NUMBERS].index(nums),
                    lambda i: s.set_front_matter("card-numbers", NUMBERS[i][0], "Change Card Numbers"), ed))
        page.add(g)
        cards = G.cards(doc)
        if not cards:
            return
        i = s.current_card_index
        card = cards[i]
        c = Adw.PreferencesGroup(title=f"Card {i + 1}")
        c.add(combo("Layout", [layout_name(x) for x in G.LAYOUTS],
                    G.LAYOUTS.index(card.layout) if card.layout in G.LAYOUTS else 1,
                    lambda k: s.set_card_attribute("layout", G.LAYOUTS[k]), ed))
        tokens = list(G.BACKGROUNDS)
        names = [background_name(t) for t in tokens]
        current = card.background
        if current not in tokens:
            tokens.append(current)
            names.append(background_name(current))
        c.add(combo("Background", names, tokens.index(current),
                    lambda k: s.set_card_attribute("background", None if tokens[k] == "surface" else tokens[k]), ed))
        pick = Adw.ActionRow(title="Background Image", activatable=ed)
        pick.set_sensitive(ed)
        pick.add_suffix(Gtk.Image(icon_name="image-x-generic-symbolic"))
        pick.connect("activated", lambda *_a: self.window.activate_action("win.card-background-image", None))
        c.add(pick)
        num = (card.directive.attr("number") if card.directive else None) or "auto"
        keys = [k for k, _n in CARD_NUMBER]
        c.add(combo("Number", [n for _k, n in CARD_NUMBER], keys.index(num) if num in keys else 0,
                    lambda k: s.set_card_attribute("number", None if keys[k] == "auto" else keys[k]), ed))

        def set_id(text: str) -> None:
            t = text.strip().lower()
            if t and not _ID.fullmatch(t):
                self.window.toast("A link name uses lowercase letters, digits and hyphens, and can't start "
                                  "with a hyphen.")
                return
            s.set_card_attribute("id", t or None)
        c.add(entry_row("Link Name", card.id or "", set_id, ed))
        page.add(c)

    # --- flipfiles ------------------------------------------------------------------------------------

    def _list(self, page, ed) -> None:
        s = self.session
        ff = s.flipfile
        names = [f.name for f in ff.fields]
        g = Adw.PreferencesGroup(title="List")
        sort = ff.doc.front_matter.string("sort") if ff.doc else None
        g.add(combo("Sort By", ["Title Field"] + names, names.index(sort) + 1 if sort in names else 0,
                    lambda k: s.set_front_matter("sort", None if k == 0 else names[k - 1], "Change Sort"), ed))
        group = ff.doc.front_matter.string("group") if ff.doc else None
        g.add(combo("Group By", ["Initial Letter"] + names, names.index(group) + 1 if group in names else 0,
                    lambda k: s.set_front_matter("group", None if k == 0 else names[k - 1], "Change Grouping"), ed))
        page.add(g)

    def _plan(self) -> list[F.ColumnPlan]:
        return [F.ColumnPlan(F.Field(f.name, f.type, f.role, list(f.options), f.currency), i)
                for i, f in enumerate(self.session.flipfile.fields)]

    def _apply(self, plan, action: str) -> None:
        self.session.set_schema(plan, action)

    def _fields(self, page, ed) -> None:
        ff = self.session.flipfile
        g = Adw.PreferencesGroup(title="Fields")
        add = Gtk.Button(icon_name="list-add-symbolic", tooltip_text="Add a field", valign=Gtk.Align.CENTER)
        add.add_css_class("flat")
        add.set_sensitive(ed)
        add.connect("clicked", lambda *_a: self._add_field())
        g.set_header_suffix(add)
        for i, f in enumerate(ff.fields):
            g.add(self._field_row(i, f, len(ff.fields), ed))
        page.add(g)

    def _add_field(self) -> None:
        plan = self._plan()
        names = {p.field.name for p in plan}
        n = 1
        while f"Field {n}" in names:
            n += 1
        plan.append(F.ColumnPlan(F.Field(f"Field {n}"), None))
        self._apply(plan, "Add Field")

    def _field_row(self, i: int, f: F.Field, count: int, ed: bool) -> Adw.ExpanderRow:
        row = Adw.ExpanderRow(title=escape(f.name), subtitle=escape(TYPE_NAMES.get(f.type, f.type)
                                                                     + (f" · {f.role}" if f.role else "")))
        if not ed:
            row.set_enable_expansion(False)
            return row

        def change(fn, action):
            plan = self._plan()
            fn(plan)
            self._apply(plan, action)

        def rename(text):
            name = text.strip()
            if not name or name.startswith("_"):
                self.window.toast("A field needs a name, and names can't start with “_”.")
                return
            if any(p.field.name == name for k, p in enumerate(self._plan()) if k != i):
                self.window.toast(f"There is already a field called “{name}”.")
                return
            change(lambda p: setattr(p[i].field, "name", name), "Rename Field")

        row.add_row(entry_row("Name", f.name, rename, True))
        types = list(F.TYPES)
        row.add_row(combo("Type", [TYPE_NAMES[t] for t in types], types.index(f.type) if f.type in types else 0,
                          lambda k: change(lambda p: setattr(p[i].field, "type", types[k]), "Change Type"), True))

        def set_role(k):
            role = ROLES[k][0] or None

            def fn(p):
                if role:
                    for other in p:
                        if other.field.role == role:
                            other.field.role = None
                p[i].field.role = role
            change(fn, "Change Role")
        roles = [k for k, _n in ROLES]
        row.add_row(combo("Role", [n for _k, n in ROLES], roles.index(f.role or ""), set_role, True))
        if f.type == "choice":
            row.add_row(entry_row("Options (comma-separated)", ",".join(f.options), lambda t: change(
                lambda p: setattr(p[i].field, "options", [o.strip() for o in t.split(",") if o.strip()]),
                "Change Options"), True))
        if f.type == "currency":
            row.add_row(entry_row("Currency (ISO code)", f.currency or "", lambda t: change(
                lambda p: setattr(p[i].field, "currency", t.strip().upper() or None), "Change Currency"), True))

        def move(delta):
            def fn(p):
                p[i], p[i + delta] = p[i + delta], p[i]
            change(fn, "Move Field")

        def remove():
            def fn(p):
                del p[i]
            change(fn, "Remove Field")

        up = Gtk.Button(icon_name="go-up-symbolic", tooltip_text="Move up", sensitive=i > 0)
        up.connect("clicked", lambda *_a: idle(move, -1))
        down = Gtk.Button(icon_name="go-down-symbolic", tooltip_text="Move down", sensitive=i < count - 1)
        down.connect("clicked", lambda *_a: idle(move, 1))
        rm = Gtk.Button(icon_name="user-trash-symbolic", tooltip_text="Remove this field and its values")
        rm.add_css_class("destructive-action")
        rm.connect("clicked", lambda *_a: self.window.confirm(
            f"Remove the field “{f.name}”?", "Its value in every record is removed too. Undo brings it back.",
            "Remove", remove))
        for b in (up, down, rm):
            b.add_css_class("flat")
        actions = Adw.ActionRow(title="Arrange")
        actions.add_suffix(hbox(up, down, rm, spacing=4, valign=Gtk.Align.CENTER))
        row.add_row(actions)
        return row

    # --- info ----------------------------------------------------------------------------------------

    def _info(self, page) -> None:
        s = self.session
        doc = s.doc
        g = Adw.PreferencesGroup(title="Info")
        g.add(info_row("Kind", type_name(s.kind)))
        if s.path:
            folder = U.display_folder(s.path)
            if folder:
                g.add(info_row("Folder", folder))
            try:
                g.add(info_row("Size", U.file_size(os.path.getsize(s.path))))
            except OSError:
                pass
        else:
            g.add(info_row("File", "Not saved yet"))
        if s.shown_as == Doc.GLIDEDECK:
            g.add(info_row("Cards", str(len(G.cards(doc)))))
        elif s.shown_as == Doc.FLIPFILE:
            ff = s.flipfile
            g.add(info_row("Records", str(len(ff.records))))
            g.add(info_row("Fields", str(len(ff.fields))))
        else:
            g.add(info_row("Words", f"{O.word_count(doc):,}"))
            g.add(info_row("Blocks", str(len(doc.blocks))))
        tv = doc.front_matter.type_and_version()
        if tv:
            g.add(info_row("Format", f"{tv[0]}/{tv[1]}"))
        g.add(info_row("Line Endings", {"\n": "LF (Linux, macOS)", "\r\n": "CRLF (Windows)", "\r": "CR"}[
            doc.source.line_ending]))
        n = len(s.images.entries)
        if n or s.images.state in ("unreadable", "unreachable"):
            state = {"unreadable": "Images file can’t be read", "unreachable": "Folder not reachable"}.get(
                s.images.state, U.plural(n, "image"))
            g.add(info_row("Images", state))
        page.add(g)
