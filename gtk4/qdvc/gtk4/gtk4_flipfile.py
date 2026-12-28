"""A flipfile (or a CSV file), like GNOME Contacts: the records down the
sidebar, grouped and searchable, and the chosen record as a card, label on
the left and value on the right. The Table view shows the table underneath,
sortable by any column on this computer only (D30). A port of the macOS
FlipfileView (FLIPFILE.md; CONCEPT §4.2)."""

from __future__ import annotations

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gdk, Gio, GObject, Gtk, Pango  # noqa: E402

from .. import flipfile as F  # noqa: E402
from .. import ui_prefs as U  # noqa: E402
from ..markup import escape as mescape  # noqa: E402
from ..session import DocSession  # noqa: E402
from .gtk4_render import RenderCtx, blocks_box  # noqa: E402
from .gtk4_widgets import attrs, button, clear, grow_with_text, hbox, idle, label, page_scroller, vbox  # noqa: E402

PLACEHOLDERS = {"date": "YYYY-MM-DD", "time": "HH:MM", "number": "0.00", "currency": "0.00",
                "email": "name@example.org", "url": "https://", "image": "image:…", "phone": "+61 …"}


class RecordItem(GObject.Object):
    __gtype_name__ = "TinyBueroRecordItem"

    def __init__(self, index: int):
        super().__init__()
        self.index = index


class FlipfileView(Gtk.Box):
    def __init__(self, window, session: DocSession):
        super().__init__(orientation=Gtk.Orientation.VERTICAL)
        self.window = window
        self.session = session
        self._filling = False
        self._own_change = False
        self._fields_sig = None

        # --- cards: list and record --------------------------------------------------------------
        self.search = Gtk.SearchEntry(placeholder_text="Search records", margin_start=8, margin_end=8,
                                      margin_top=8, margin_bottom=4)
        self.search.connect("search-changed", self._search_changed)
        self.list = Gtk.ListBox(selection_mode=Gtk.SelectionMode.SINGLE)
        self.list.add_css_class("navigation-sidebar")
        self.list.set_header_func(self._header)
        self.list.connect("row-selected", self._row_selected)
        self.list_status = Adw.StatusPage(icon_name="system-search-symbolic", vexpand=True)
        self.list_status.add_css_class("compact")
        self.notes_box = vbox(spacing=6, margin_start=12, margin_end=12, margin_top=6)
        list_scroll = Gtk.ScrolledWindow(child=self.list, hscrollbar_policy=Gtk.PolicyType.NEVER, vexpand=True)
        self.list_stack = Gtk.Stack()
        self.list_stack.add_named(list_scroll, "list")
        self.list_stack.add_named(self.list_status, "status")
        side = vbox(self.search, self.notes_box, self.list_stack, spacing=0)

        self.detail = vbox(spacing=22, margin_top=32, margin_bottom=32, margin_start=32, margin_end=32)
        self.detail_clamp = Adw.Clamp(child=self.detail, maximum_size=680)
        detail_scroll = page_scroller(self.detail_clamp, vexpand=True, hexpand=True)
        detail_scroll.add_css_class("doc-page")
        self.cards = Adw.OverlaySplitView(sidebar=side, content=detail_scroll, min_sidebar_width=200,
                                          max_sidebar_width=360, sidebar_width_fraction=0.26)

        # --- table ----------------------------------------------------------------------------------
        self.table_search = Gtk.SearchEntry(placeholder_text="Search records", margin_start=8, margin_end=8,
                                            margin_top=8, margin_bottom=8)
        self.table_search.connect("search-changed", self._search_changed)
        self.store = Gio.ListStore.new(RecordItem)
        self.filter = Gtk.CustomFilter.new(self._filter)
        self.filtered = Gtk.FilterListModel.new(self.store, self.filter)
        self.columns = Gtk.ColumnView(show_row_separators=True, show_column_separators=True, reorderable=False)
        self.columns.add_css_class("data-table")
        self.sorted = Gtk.SortListModel.new(self.filtered, self.columns.get_sorter())
        self.selection = Gtk.SingleSelection.new(self.sorted)
        self.selection.set_autoselect(False)
        self.selection.set_can_unselect(True)
        self.columns.set_model(self.selection)
        self.columns.connect("activate", self._table_activated)
        self.selection.connect("notify::selected", self._table_selected)
        table_scroll = Gtk.ScrolledWindow(child=self.columns, vexpand=True, hexpand=True)
        table = vbox(self.table_search, table_scroll, spacing=0)
        table.add_css_class("doc-page")

        self.stack = Gtk.Stack(transition_type=Gtk.StackTransitionType.CROSSFADE, vexpand=True)
        self.stack.add_named(self.cards, "cards")
        self.stack.add_named(table, "table")
        self.append(self.stack)

    @property
    def ff(self) -> F.Flipfile:
        return self.session.flipfile

    # --- building ----------------------------------------------------------------------------------

    def rebuild(self) -> None:
        s = self.session
        self.stack.set_visible_child_name(s.record_mode)
        for entry in (self.search, self.table_search):
            if entry.get_text() != s.search:
                entry.set_text(s.search)
        own = self._own_change
        self._own_change = False
        self._fill_notes()
        if s.record_mode == "table":
            self._fill_table()
        # A value typed on the card is committed when the field loses focus, which
        # happens as the button goes down on another record in the list. Rebuilding
        # the list then would destroy that row before the button comes up, and the
        # click would be lost: update the rows in place instead.
        if not (own and self._refresh_rows()):
            self._fill_list()
        if not own:
            self._fill_detail()

    def focus_search(self) -> None:
        (self.table_search if self.session.record_mode == "table" else self.search).grab_focus()

    def _search_changed(self, entry) -> None:
        if self._filling:
            return
        text = entry.get_text()
        if text == self.session.search:
            return
        self.session.search = text
        self._fill_list()
        self.filter.changed(Gtk.FilterChange.DIFFERENT)

    def _fill_notes(self) -> None:
        clear(self.notes_box)
        notes = self.ff.note_blocks()
        self.notes_box.set_visible(bool(notes))
        if notes:
            ctx = RenderCtx(family=U.FONT_FAMILIES.get(self.session.doc.font(), "Sans"), zoom=0.85,
                            images=self.session.images, cache=self.window.image_cache,
                            on_link=self.window.follow_link)
            self.notes_box.append(blocks_box(notes, ctx, 6))

    def _fill_list(self) -> None:
        s = self.session
        ff = self.ff
        self._filling = True
        clear(self.list)
        groups = F.record_groups(ff, s.search)
        order = F.flat(groups)
        group_of = {i: g.title for g in groups for i in g.indices}
        if s.selected_record is None and order:
            s.selected_record = F.record_key(ff, order[0])
        selected_row = None
        for i in order:
            r = ff.records[i]
            title = r.value(ff.title_column)
            sub = r.value(ff.subtitle_column) if ff.subtitle_column >= 0 else ""
            t = label(title or "Untitled", ellipsize=True)
            if not title:
                t.add_css_class("dim-label")
            box = vbox(t, spacing=1, margin_top=4, margin_bottom=4, margin_start=4)
            if sub:
                box.append(label(sub, "dim-label", "caption", ellipsize=True))
            row = Gtk.ListBoxRow(child=box)
            row.key = F.record_key(ff, i)
            row.group = group_of[i]
            row.title_label = t
            row.subtitle = sub
            if s.editing:
                g = Gtk.GestureClick(button=Gdk.BUTTON_SECONDARY)
                g.connect("pressed", lambda gg, n, x, y, r=row: self._row_menu(r, x, y))
                row.add_controller(g)
            self.list.append(row)
            if row.key == s.selected_record:
                selected_row = row
        if selected_row is not None:
            self.list.select_row(selected_row)
        if not ff.records:
            self.list_status.set_icon_name("x-office-address-book-symbolic")
            self.list_status.set_title("No Records")
            self.list_status.set_description("Choose New Record to add one." if s.editing
                                             else "This flipfile has no records yet.")
            self.list_stack.set_visible_child_name("status")
        elif not order:
            self.list_status.set_icon_name("system-search-symbolic")
            self.list_status.set_title("No Results")
            self.list_status.set_description(f"No record contains “{s.search}”.")
            self.list_stack.set_visible_child_name("status")
        else:
            self.list_stack.set_visible_child_name("list")
        self.search.set_placeholder_text(f"Search {U.plural(len(ff.records), 'record')}")
        self.table_search.set_placeholder_text(f"Search {U.plural(len(ff.records), 'record')}")
        self._filling = False

    def _refresh_rows(self) -> bool:
        """Updates the rows' titles where the records' order and groups are
        unchanged; returns False when the list has to be rebuilt."""
        ff = self.ff
        groups = F.record_groups(ff, self.session.search)
        wanted = [(F.record_key(ff, i), g.title, i) for g in groups for i in g.indices]
        rows = []
        child = self.list.get_first_child()
        while child is not None:
            if isinstance(child, Gtk.ListBoxRow):
                rows.append(child)
            child = child.get_next_sibling()
        if [(r.key, r.group) for r in rows] != [(k, g) for k, g, _i in wanted]:
            return False
        for row, (_k, _g, i) in zip(rows, wanted):
            r = ff.records[i]
            sub = r.value(ff.subtitle_column) if ff.subtitle_column >= 0 else ""
            if sub != row.subtitle:
                return False
            title = r.value(ff.title_column)
            row.title_label.set_text(title or "Untitled")
        return True

    @staticmethod
    def _header(row, before) -> None:
        if before is None or getattr(before, "group", None) != row.group:
            h = label(row.group, "heading", margin_start=10, margin_top=10 if before else 4, margin_bottom=2)
            row.set_header(h)
        else:
            row.set_header(None)

    def _row_selected(self, _lb, row) -> None:
        if self._filling or row is None:
            return
        if row.key != self.session.selected_record:
            # Leaving a value field commits it; let that happen (and the list
            # refresh it causes) before the card changes.
            self.window.set_focus(None)
            idle(self._select, row.key)

    def _select(self, key: str) -> None:
        self.session.selected_record = key
        self._fill_detail()

    def _row_menu(self, row, x, y) -> None:
        menu = Gio.Menu()
        menu.append("Delete Record", "win.item-delete")
        self.session.selected_record = row.key
        pop = Gtk.PopoverMenu.new_from_model(menu)
        pop.set_parent(row)
        pop.set_has_arrow(False)
        r = Gdk.Rectangle()
        r.x, r.y, r.width, r.height = int(x), int(y), 1, 1
        pop.set_pointing_to(r)
        pop.connect("closed", lambda p: idle(p.unparent))
        pop.popup()

    # --- the record card ---------------------------------------------------------------------------

    def _fill_detail(self) -> None:
        s = self.session
        ff = self.ff
        clear(self.detail)
        self.detail_clamp.set_maximum_size(int(680 * s.zoom))
        i = F.record_index(ff, s.selected_record)
        if i is None:
            st = Adw.StatusPage(icon_name="contact-new-symbolic", title="No Record Selected",
                                description="Choose a record in the list.", vexpand=True)
            self.detail.append(st)
            return
        r = ff.records[i]
        key = F.record_key(ff, i)
        family = U.FONT_FAMILIES.get(s.doc.font(), "Sans")
        title = r.value(ff.title_column)
        z = s.zoom
        mono = label(U.monogram(title), "monogram", xalign=0.5, valign=Gtk.Align.CENTER)
        mono.set_size_request(int(64 * z), int(64 * z))
        mono.set_attributes(attrs(None, 24 * z, semibold=True))
        t = label(title or "Untitled", "record-title", selectable=True, wrap=True)
        t.set_attributes(attrs(family, 26 * z, bold=True))
        head = vbox(t, spacing=2, valign=Gtk.Align.CENTER)
        if ff.subtitle_column >= 0 and r.value(ff.subtitle_column):
            sub = label(r.value(ff.subtitle_column), "dim-label", selectable=True)
            sub.set_attributes(attrs(family, 15 * z))
            head.append(sub)
        self.detail.append(hbox(mono, head, spacing=16))

        grid = Gtk.Grid(column_spacing=16, row_spacing=int(12 * z))
        row_n = 0
        for c, field in enumerate(ff.fields):
            value = r.value(c)
            if not s.editing and not value:
                continue
            lab = label(field.name, "field-label", xalign=1.0, valign=Gtk.Align.START)
            lab.set_attributes(attrs(None, 13 * z))
            lab.set_margin_top(6 if s.editing else 2)
            grid.attach(lab, 0, row_n, 1, 1)
            w = self._editor(field, value, key, c) if s.editing else self._value(field, value, family)
            w.set_hexpand(True)
            grid.attach(w, 1, row_n, 1, 1)
            row_n += 1
        if row_n == 0:
            grid.attach(label("This record has no values.", "dim-label"), 1, 0, 1, 1)
        self.detail.append(grid)
        if s.editing:
            self.detail.append(button("Delete Record", lambda: s.delete_record(key), "destructive-action",
                                      icon_name="user-trash-symbolic", halign=Gtk.Align.START))

    def _value(self, field: F.Field, value: str, family: str) -> Gtk.Widget:
        z = self.session.zoom
        size = 15 * z
        t = field.type
        if t == "boolean":
            yes = value == "true"
            icon = Gtk.Image(icon_name="object-select-symbolic" if yes else "window-close-symbolic")
            icon.add_css_class("success" if yes else "dim-label")
            return hbox(icon, label("Yes" if yes else ("No" if value == "false" else value)), spacing=6)
        if t in ("phone", "email", "url"):
            href = {"phone": U.tel_href, "email": lambda v: "mailto:" + v, "url": U.url_href}[t](value)
            lab = label(f'<a href="{mescape(href)}">{mescape(value)}</a>', markup=True, selectable=True)
            lab.set_attributes(attrs(family, size))
            lab.connect("activate-link", lambda _l, uri: bool(self.window.follow_link(uri)))
            return lab
        if t == "image":
            tex = self.window.image_cache.texture(self.session.images, value, 480)
            if tex is not None:
                pic = Gtk.Picture(paintable=tex, can_shrink=True, content_fit=Gtk.ContentFit.CONTAIN,
                                  halign=Gtk.Align.START)
                pic.set_size_request(-1, 200)
                return pic
            return label(value, "dim-label", selectable=True)
        text = value
        if t == "date":
            text = U.display_date(value)
        elif t == "currency" and field.currency:
            text = f"{value} {field.currency}"
        lab = label(text, selectable=True, wrap=True)
        lab.set_attributes(attrs(family, size))
        if t in ("number", "currency"):
            lab.add_css_class("numeric")
        return lab

    def _commit(self, key: str, column: int, value: str) -> None:
        """A value typed on the card: the card already shows it, so only the list is refreshed."""
        before = self.session.text
        self._own_change = True
        self.session.set_value(key, column, value)
        if self.session.text == before:
            self._own_change = False

    def _editor(self, field: F.Field, value: str, key: str, column: int) -> Gtk.Widget:
        t = field.type
        if t == "boolean":
            sw = Gtk.Switch(active=value == "true", halign=Gtk.Align.START, valign=Gtk.Align.CENTER)
            sw.connect("notify::active", lambda w, _p: self._commit(key, column, "true" if w.get_active() else
                                                                      "false"))
            return sw
        if t == "choice":
            opts = [""] + list(field.options)
            if value and value not in opts:
                opts.append(value)
            dd = Gtk.DropDown.new_from_strings(["—" if o == "" else o for o in opts])
            dd.set_selected(opts.index(value) if value in opts else 0)
            dd.set_halign(Gtk.Align.START)
            dd.connect("notify::selected", lambda w, _p: self._commit(key, column, opts[w.get_selected()]))
            return dd
        if t == "longtext":
            tv = Gtk.TextView(wrap_mode=Gtk.WrapMode.WORD_CHAR, top_margin=6, bottom_margin=6, left_margin=8,
                              right_margin=8)
            tv.get_buffer().set_text(value)
            frame = Gtk.Frame(child=grow_with_text(tv, 80))
            focus = Gtk.EventControllerFocus()

            def leave(*_a):
                b = tv.get_buffer()
                self._commit(key, column, b.get_text(b.get_start_iter(), b.get_end_iter(), True))
            focus.connect("leave", leave)
            tv.add_controller(focus)
            return frame
        entry = Gtk.Entry(text=value, placeholder_text=PLACEHOLDERS.get(t, ""))
        entry.set_max_width_chars(48)
        if t in ("number", "currency"):
            entry.set_input_purpose(Gtk.InputPurpose.NUMBER)
        elif t == "phone":
            entry.set_input_purpose(Gtk.InputPurpose.PHONE)
        elif t == "email":
            entry.set_input_purpose(Gtk.InputPurpose.EMAIL)
        elif t == "url":
            entry.set_input_purpose(Gtk.InputPurpose.URL)
        entry.connect("activate", lambda e: self._commit(key, column, e.get_text()))
        focus = Gtk.EventControllerFocus()
        focus.connect("leave", lambda *_a: self._commit(key, column, entry.get_text()))
        entry.add_controller(focus)
        if t == "image":
            pick = button("Choose…", lambda: self.window.choose_images(
                lambda names: names and self._commit(key, column, "image:" + names[0])), "flat")
            return hbox(entry, pick)
        if t == "currency" and field.currency:
            return hbox(entry, label(field.currency, "dim-label"))
        return entry

    # --- the table ---------------------------------------------------------------------------------

    def _filter(self, item) -> bool:
        q = self.session.search.strip().lower()
        if not q:
            return True
        r = self.ff.records[item.index] if item.index < len(self.ff.records) else None
        return r is not None and any(q in v.lower() for v in r.values)

    def _fill_table(self) -> None:
        ff = self.ff
        sig = tuple((f.name, f.type) for f in ff.fields)
        if sig != self._fields_sig:
            for col in list(self.columns.get_columns()):
                self.columns.remove_column(col)
            for c, field in enumerate(ff.fields):
                self.columns.append_column(self._column(c, field))
            self._fields_sig = sig
        self.store.remove_all()
        self.store.splice(0, 0, [RecordItem(i) for i in range(len(ff.records))])
        self.filter.changed(Gtk.FilterChange.DIFFERENT)
        key = self.session.selected_record
        for pos in range(self.sorted.get_n_items()):
            item = self.sorted.get_item(pos)
            if F.record_key(ff, item.index) == key:
                self.selection.set_selected(pos)
                break

    def _column(self, c: int, field: F.Field) -> Gtk.ColumnViewColumn:
        factory = Gtk.SignalListItemFactory()
        right = field.type in ("number", "currency")

        def setup(_f, item):
            lab = Gtk.Label(xalign=1.0 if right else 0.0, ellipsize=Pango.EllipsizeMode.END, margin_start=4,
                            margin_end=4)
            if right:
                lab.add_css_class("numeric")
            item.set_child(lab)

        def bind(_f, item):
            idx = item.get_item().index
            ff = self.ff
            v = ff.records[idx].value(c) if idx < len(ff.records) else ""
            item.get_child().set_text(v.replace("\n", " "))

        factory.connect("setup", setup)
        factory.connect("bind", bind)
        col = Gtk.ColumnViewColumn(title=field.name, factory=factory, resizable=True)
        longest = max([len(field.name)] + [len(r.value(c)) for r in self.ff.records[:200]] + [6])
        col.set_fixed_width(min(max(longest * 8 + 24, 80), 300))

        def compare(a, b, _data=None):
            ka = F.natural_key(self.ff.records[a.index].value(c)) if a.index < len(self.ff.records) else []
            kb = F.natural_key(self.ff.records[b.index].value(c)) if b.index < len(self.ff.records) else []
            if ka == kb:
                return Gtk.Ordering.SMALLER if a.index < b.index else (
                    Gtk.Ordering.LARGER if a.index > b.index else Gtk.Ordering.EQUAL)
            return Gtk.Ordering.SMALLER if ka < kb else Gtk.Ordering.LARGER

        col.set_sorter(Gtk.CustomSorter.new(compare, None))
        return col

    def _table_selected(self, *_a) -> None:
        item = self.selection.get_selected_item()
        if item is not None:
            self.session.selected_record = F.record_key(self.ff, item.index)

    def _table_activated(self, _cv, pos: int) -> None:
        item = self.sorted.get_item(pos)
        if item is None:
            return
        self.session.selected_record = F.record_key(self.ff, item.index)
        self.window.set_record_mode("cards")
