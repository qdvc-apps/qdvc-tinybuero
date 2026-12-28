"""A document window's state, without GTK: the document's text, edit mode,
undo, view state and every action of the menus (port of the macOS
DocSession.swift and Actions.swift).

Every action produces new text through the core (the text is the model), as
one undoable change, and only while editing. Viewing never writes (COMMON
§6.1): the file is written by `save()`, which the window calls on Done, on
closing and on quitting, and only when the text has changed.
"""

from __future__ import annotations

import os
import re
from dataclasses import dataclass, field

from . import directives as D
from . import document as Doc
from . import flipfile as F
from . import glidedeck as G
from . import sidecar as S
from .document import ParsedDoc
from .fileio import can_write, copy_sidecar, is_portal_path, read_document, write_document
from .frontmatter import FrontMatter

MAX_UNDO = 200
_ITEM = re.compile(r"( *)([-+*]|[0-9]{1,9}[.)])[ \t]")
_TASK_ITEM = re.compile(r"( *)([-+*]|[0-9]{1,9}[.)])[ \t]+\[([ xX])\]")


# --- images ---------------------------------------------------------------------------------------------

class ImageStore:
    """A document's images: the entries of its sidecar ZIP (COMMON §9), loaded
    into memory (one document's images are a few megabytes once scaled).

    state: "none" (no document file yet), "loaded", "missing" (no sidecar:
    the document has no images), "unreadable" (a damaged sidecar) or
    "unreachable" (the document came through the document portal, so its
    folder can't be read)."""

    def __init__(self):
        self.entries: dict[str, bytes] = {}
        self.state = "none"
        self.revision = 0

    def load(self, document_path: str | None) -> None:
        self.entries = {}
        if not document_path:
            self.state = "none"
        else:
            p = Doc.sidecar_path(document_path)
            try:
                self.entries = S.read_file(p)
                self.state = "loaded"
            except FileNotFoundError:
                self.state = "unreachable" if is_portal_path(document_path) else "missing"
            except (OSError, S.ZipError):
                self.state = "unreadable"
        self.revision += 1

    def data(self, src: str) -> bytes | None:
        entry = S.entry_of(src)
        return self.entries.get(entry) if entry else None

    def add(self, name: str, data: bytes, document_path: str) -> None:
        nxt = dict(self.entries)
        nxt[name] = data
        self._write(nxt, document_path)

    def remove(self, names: set[str], document_path: str) -> None:
        nxt = {k: v for k, v in self.entries.items() if k not in names}
        self._write(nxt, document_path)

    def _write(self, nxt: dict[str, bytes], document_path: str) -> None:
        S.write_file(nxt, Doc.sidecar_path(document_path))
        self.entries = nxt
        self.state = "loaded" if nxt else "missing"
        self.revision += 1


# --- block templates (LONGPAGE §2) ----------------------------------------------------------------------

@dataclass(frozen=True)
class BlockTemplate:
    key: str
    title: str
    icon: str
    markdown: str
    opens_editor: bool = True


BLOCK_TEMPLATES = [
    BlockTemplate("paragraph", "Paragraph", "format-justify-left-symbolic", "New paragraph"),
    BlockTemplate("heading1", "Heading 1", "format-text-larger-symbolic", "# Heading"),
    BlockTemplate("heading2", "Heading 2", "format-text-larger-symbolic", "## Heading"),
    BlockTemplate("heading3", "Heading 3", "format-text-larger-symbolic", "### Heading"),
    BlockTemplate("bullets", "Bulleted List", "view-list-bullet-symbolic", "- Item\n- Item"),
    BlockTemplate("numbers", "Numbered List", "view-list-ordered-symbolic", "1. Item\n2. Item"),
    BlockTemplate("checklist", "Checklist", "checkbox-checked-symbolic", "- [ ] Item\n- [ ] Item"),
    BlockTemplate("quote", "Quote", "format-indent-more-symbolic", "> Quotation"),
    BlockTemplate("note", "Note Callout", "dialog-information-symbolic", "> [!NOTE]\n> Something worth knowing."),
    BlockTemplate("tip", "Tip Callout", "emblem-favorite-symbolic", "> [!TIP]\n> A helpful suggestion."),
    BlockTemplate("warning", "Warning Callout", "dialog-warning-symbolic",
                  "> [!WARNING]\n> Something to be careful about."),
    BlockTemplate("table", "Table", "view-grid-symbolic", "| Column | Column |\n| --- | --- |\n|  |  |"),
    BlockTemplate("code", "Code Block", "text-x-generic-symbolic", "```\ncode\n```"),
    BlockTemplate("divider", "Divider", "list-remove-symbolic", "---", opens_editor=False),
]
#: Where the Insert menu puts its separators (after these templates).
TEMPLATE_BREAKS = {"heading3", "checklist", "warning"}
TEMPLATE_TEXTS = {t.markdown for t in BLOCK_TEMPLATES}


def template(key: str) -> BlockTemplate:
    return next(t for t in BLOCK_TEMPLATES if t.key == key)


LAYOUT_NAMES = {"title": "Title", "content": "Content", "statement": "Statement", "hero": "Hero Image",
                "blank": "Blank"}
BACKGROUND_NAMES = {"surface": "Plain", "surface-alt": "Tinted", "accent": "Accent", "accent-soft": "Soft Accent",
                    "inverse": "Dark"}


def layout_name(layout: str) -> str:
    return LAYOUT_NAMES.get(layout, "Content")


def background_name(token: str) -> str:
    if token in BACKGROUND_NAMES:
        return BACKGROUND_NAMES[token]
    return "Image" if token.startswith("image:") else token


TYPE_NAMES = {"longpage": "Longpage", "glidedeck": "Glidedeck", "flipfile": "Flipfile", "md": "Markdown file",
              "csv": "CSV file"}


def type_name(kind: str) -> str:
    return TYPE_NAMES.get(kind, kind)


# --- the session ----------------------------------------------------------------------------------------

@dataclass
class _Undo:
    text: str
    action: str
    view: dict = field(default_factory=dict)


class DocSession:
    def __init__(self, kind: str, text: str, path: str | None = None, writable: bool = True,
                 saved_text: str | None = None):
        self.kind = kind
        self.path = path
        self._text = text
        #: The text as the file holds it (to tell whether there is anything to save).
        self.saved_text = text if saved_text is None else saved_text
        self._writable = writable
        self.can_write = True
        self.read_only_reason: str | None = None

        self.editing = False
        self.text_at_edit_start = ""
        self.refs_at_edit_start: set[str] = set()
        self.inserted_images: set[str] = set()
        self._undo: list[_Undo] = []
        self._redo: list[_Undo] = []
        #: Commits the block or card editor that is open, if any (set by that editor).
        self.pending_commit = None
        #: The draft's key while editing (drafts.py).
        self.draft_key: str | None = None

        # View state: kept on this computer, never in the file (D30).
        self.selected_block: int | None = None
        self.active_block: int | None = None
        self.scroll_target: int | None = None
        self.selected_card = 0
        self.selected_record: str | None = None
        self.record_mode = "cards"
        self.search = ""
        self.table_sort: int | None = None
        self.table_ascending = True
        self.zoom = 1.0
        self.show_inspector = False
        self.show_source = False
        self.show_notes = False

        self.images = ImageStore()
        self._listeners = []
        self._cache_text: str | None = None
        self._cache_doc: ParsedDoc | None = None
        self._cache_ff: F.Flipfile | None = None
        self._cache_ff_doc: ParsedDoc | None = None
        self.configure(path, writable)

    # --- opening -------------------------------------------------------------------------------------

    @classmethod
    def open(cls, path: str) -> "DocSession":
        kind = Doc.kind_from_name(path) or Doc.LONGPAGE
        text = read_document(path)
        return cls(kind, text, path, can_write(path))

    @classmethod
    def new(cls, kind: str, title: str | None = None) -> "DocSession":
        from .outline import template
        s = cls(kind, template(kind, title or f"Untitled {type_name(kind).lower()}"), None, True, saved_text="")
        s.initial_text = s.text
        return s

    @property
    def untouched_new(self) -> bool:
        """A new document nobody has typed into (closing it needn't ask)."""
        return self.path is None and self._text == getattr(self, "initial_text", None)

    def configure(self, path: str | None, writable: bool = True) -> None:
        """Works out whether the document can be changed, and loads its images."""
        self.path = path
        self._writable = writable
        doc = self.doc
        tv = doc.front_matter.type_and_version()
        if not Doc.editable(self.kind):
            self.can_write = False
            self.read_only_reason = ("CSV files open read-only. Choose Save as Flipfile… to keep a copy you can "
                                     "edit.")
        elif tv is not None and tv[1] > 1:
            self.can_write = False
            self.read_only_reason = (f"This document uses a newer format ({tv[0]}/{tv[1]}) than this version of "
                                     "TinyBüro understands, so it opens read-only.")
        elif not writable:
            self.can_write = False
            self.read_only_reason = ("You don't have permission to change this file. Choose Save a Copy… to "
                                     "make a copy you can edit.")
        else:
            self.can_write = True
            self.read_only_reason = None
        self.images.load(path)

    # --- listeners -----------------------------------------------------------------------------------

    def connect(self, fn) -> None:
        """fn(what): what is "text", "mode", "view" or "images"."""
        self._listeners.append(fn)

    def notify(self, what: str) -> None:
        for fn in list(self._listeners):
            fn(what)

    # --- the document --------------------------------------------------------------------------------

    @property
    def text(self) -> str:
        return self._text

    @property
    def doc(self) -> ParsedDoc:
        """The parsed document, cached until the text changes."""
        if self._cache_doc is None or self._cache_text != self._text:
            self._cache_doc = ParsedDoc.parse(self._text)
            self._cache_text = self._text
        return self._cache_doc

    @property
    def flipfile(self) -> F.Flipfile:
        d = self.doc
        if self._cache_ff is None or self._cache_ff_doc is not d:
            self._cache_ff = F.flipfile_for(self.kind, d)
            self._cache_ff_doc = d
        return self._cache_ff

    @property
    def shown_as(self) -> str:
        return Doc.shown_as(self.kind)

    @property
    def can_edit(self) -> bool:
        return self.can_write and Doc.editable(self.kind)

    @property
    def modified(self) -> bool:
        return self._text != self.saved_text

    @property
    def title(self) -> str:
        if self.path:
            return os.path.basename(self.path)
        return self.doc.title() or f"Untitled {type_name(self.shown_as).lower()}"

    def suggested_name(self) -> str:
        if self.path:
            return os.path.basename(self.path)
        base = (self.doc.title() or "Untitled").strip()
        base = "".join(c for c in base if c not in '/\\:*?"<>|').strip() or "Untitled"
        return base + "." + Doc.extension(self.kind)

    # --- changing the text -----------------------------------------------------------------------------

    def _view_state(self) -> dict:
        return {"block": self.selected_block, "card": self.selected_card, "record": self.selected_record}

    def set_text(self, new: str | None, action: str) -> bool:
        """Replaces the document's text (an undoable change). Only while editing."""
        if not self.editing or new is None or new == self._text:
            return False
        self._undo.append(_Undo(self._text, action, self._view_state()))
        del self._undo[:-MAX_UNDO]
        self._redo.clear()
        self._text = new
        self.notify("text")
        return True

    def can_undo(self) -> bool:
        return self.editing and bool(self._undo)

    def can_redo(self) -> bool:
        return self.editing and bool(self._redo)

    def undo_action(self) -> str | None:
        return self._undo[-1].action if self._undo else None

    def redo_action(self) -> str | None:
        return self._redo[-1].action if self._redo else None

    def undo(self) -> bool:
        if not self.can_undo():
            return False
        self.pending_commit = None
        self.active_block = None
        u = self._undo.pop()
        self._redo.append(_Undo(self._text, u.action, self._view_state()))
        self._text = u.text
        self._restore_view(u.view)
        self.notify("text")
        return True

    def redo(self) -> bool:
        if not self.can_redo():
            return False
        self.pending_commit = None
        self.active_block = None
        r = self._redo.pop()
        self._undo.append(_Undo(self._text, r.action, self._view_state()))
        self._text = r.text
        self._restore_view(r.view)
        self.notify("text")
        return True

    def _restore_view(self, v: dict) -> None:
        self.selected_block = v.get("block")
        self.selected_card = v.get("card") or 0
        self.selected_record = v.get("record")

    def reload(self, text: str) -> None:
        """The file changed on disk (sync, git pull) while viewing: show the new text."""
        self.saved_text = text
        if not self.editing:
            self._text = text
            self.notify("text")

    def replace_with_disk(self, text: str) -> None:
        """While editing, the user chose the version on disk: start over from it."""
        self.saved_text = text
        self._text = text
        self.text_at_edit_start = text
        self._undo.clear()
        self._redo.clear()
        self.active_block = None
        self.pending_commit = None
        self.notify("text")

    # --- edit mode (CONCEPT §3.3) ----------------------------------------------------------------------

    def start_editing(self) -> bool:
        if not self.can_edit or self.editing:
            return False
        self.text_at_edit_start = self._text
        self.refs_at_edit_start = S.references(self._text)
        self.inserted_images = set()
        self._undo.clear()
        self._redo.clear()
        self.editing = True
        self.notify("mode")
        return True

    def commit_open_editor(self) -> None:
        commit, self.pending_commit = self.pending_commit, None
        if commit is not None:
            commit()

    def save(self) -> bool:
        """Writes the file if the text changed since it was read or saved.
        Returns whether it wrote. The document must have a path."""
        if not self.path:
            raise ValueError("the document has no file yet")
        if self._text == self.saved_text:
            return False
        write_document(self.path, self._text)
        self.saved_text = self._text
        return True

    def save_as(self, path: str) -> None:
        """Saves the document under a new name (a new document's first save, or
        Save a Copy…). The images go along (COMMON §9.5)."""
        old = self.path
        write_document(path, self._text)
        if old:
            copy_sidecar(old, path)
        self.saved_text = self._text
        new_kind = Doc.kind_from_name(path) or self.kind
        self.kind = new_kind
        self.configure(path, True)
        self.notify("view")

    def end_editing(self) -> None:
        """After Done has saved: tidies the image sidecar and returns to viewing."""
        if not self.editing:
            return
        self.active_block = None
        self.pending_commit = None
        self._clean_up_session_images()
        self.editing = False
        self._undo.clear()
        self._redo.clear()
        self.notify("mode")

    def discard_changes(self) -> None:
        """Back to the text as it was when Edit was chosen. The file was never
        written while editing, so nothing needs writing now."""
        if not self.editing:
            return
        self.pending_commit = None
        self.active_block = None
        self._text = self.text_at_edit_start
        self._clean_up_session_images()
        self.editing = False
        self._undo.clear()
        self._redo.clear()
        self.notify("text")
        self.notify("mode")

    def _clean_up_session_images(self) -> None:
        """Removes images this session stopped using (COMMON §9.5)."""
        if not self.path:
            return
        remove = S.entries_to_remove(self.refs_at_edit_start, self.inserted_images, S.references(self._text),
                                     set(self.images.entries))
        if remove:
            try:
                self.images.remove(remove, self.path)
                self.notify("images")
            except OSError:
                pass
        self.inserted_images = set()

    def unused_images(self) -> set[str]:
        """Clean Up Images…: every image the document doesn't use."""
        return set(self.images.entries) - S.references(self._text)

    def remove_images(self, names: set[str]) -> None:
        if self.path and names:
            self.images.remove(names, self.path)
            self.notify("images")

    # --- front matter --------------------------------------------------------------------------------

    @property
    def has_settings(self) -> bool:
        """Whether the document has front matter to hold settings (plain Markdown may not)."""
        return self.doc.front_matter.present

    def set_front_matter(self, key: str, value: str | None, action: str = "Change Setting") -> None:
        if not self.doc.front_matter.present:
            return
        self.set_text(FrontMatter.with_string(self.doc.source, key, value), action)

    # --- longpage blocks -------------------------------------------------------------------------------

    @property
    def insertion_block(self) -> int:
        """The block new blocks go after: the one being edited or selected, else the last."""
        count = len(self.doc.blocks)
        b = self.active_block if self.active_block is not None else self.selected_block
        if b is not None and b < count:
            return b
        return count - 1

    def begin_block_edit(self, index: int) -> int | None:
        """Opens block `index` in the inline editor, closing (and keeping) the one
        that was open. Returns the index it opened (blocks may have shifted)."""
        if not self.editing:
            return None
        target = index
        if self.active_block is not None:
            open_block = self.active_block
            before = len(self.doc.blocks)
            self.commit_open_editor()
            after = len(self.doc.blocks)
            if index > open_block:
                target += after - before
        self.active_block = target
        self.selected_block = target
        self.notify("view")
        return target

    def finish_block_edit(self) -> None:
        self.commit_open_editor()
        self.active_block = None
        self.notify("view")

    def insert_block(self, markdown: str, select: bool = True) -> int | None:
        """Inserts a block after the insertion point (and opens it for editing)."""
        if not self.editing:
            return None
        self.commit_open_editor()
        after = self.insertion_block
        index = after + 1
        self.active_block = None
        self.selected_block = index
        self.scroll_target = index
        if select:
            self.active_block = index
        self.set_text(Doc.insert_after(self.doc, after, markdown), "Insert")
        return index

    def move_block(self, delta: int) -> None:
        b = self.active_block if self.active_block is not None else self.selected_block
        if not self.editing or b is None:
            return
        self.commit_open_editor()
        doc = self.doc
        if not (0 <= b < len(doc.blocks) and 0 <= b + delta < len(doc.blocks)):
            return
        self.active_block = None
        self.selected_block = b + delta
        self.scroll_target = b + delta
        self.set_text(Doc.move_block(doc, b, delta), "Move Up" if delta < 0 else "Move Down")

    def move_block_to(self, start: int, to: int) -> None:
        if not self.editing:
            return
        self.commit_open_editor()
        self.active_block = None
        self.selected_block = to
        self.set_text(Doc.move_block_to(self.doc, start, to), "Move")

    def delete_block(self, index: int | None = None) -> None:
        b = index if index is not None else (self.active_block if self.active_block is not None
                                             else self.selected_block)
        if not self.editing or b is None:
            return
        self.pending_commit = None
        self.active_block = None
        doc = self.doc
        if not 0 <= b < len(doc.blocks):
            return
        new = Doc.delete_block(doc, b)
        count = len(ParsedDoc.parse(new).blocks)
        self.selected_block = None if count == 0 else min(b, count - 1)
        self.set_text(new, "Delete")

    def replace_block(self, index: int, markdown: str) -> None:
        doc = self.doc
        if not 0 <= index < len(doc.blocks) or markdown == doc.block_edit_text(index):
            return
        self.set_text(Doc.replace_block(doc, index, markdown), "Typing")

    def toggle_task(self, block_index: int, item_index: int) -> None:
        """Ticks or unticks item `item_index` (counting the list's top-level items)
        of a checklist block. Ticking is an edit, so only while editing (LONGPAGE §2)."""
        if not self.editing or not 0 <= block_index < len(self.doc.blocks):
            return
        lines = self.doc.block_edit_text(block_index).split("\n")
        base = len(lines[0]) - len(lines[0].lstrip()) if lines else 0
        seen = -1
        for k, line in enumerate(lines):
            m = _TASK_ITEM.match(line)
            if not m or len(m.group(1)) != base:
                if _ITEM.match(line) and len(line) - len(line.lstrip()) == base:
                    seen += 1
                continue
            seen += 1
            if seen == item_index:
                mark = " " if m.group(3) in "xX" else "x"
                lines[k] = line[:m.start(3)] + mark + line[m.end(3):]
                self.commit_open_editor()
                self.set_text(Doc.replace_block(self.doc, block_index, "\n".join(lines)), "Tick")
                return

    # --- glidedeck cards -------------------------------------------------------------------------------

    @property
    def cards(self) -> list[G.Card]:
        return G.cards(self.doc)

    @property
    def current_card_index(self) -> int:
        count = len(self.cards)
        return min(max(self.selected_card or 0, 0), max(count - 1, 0))

    def select_card(self, index: int) -> None:
        self.commit_open_editor()
        count = len(self.cards)
        self.selected_card = min(max(index, 0), max(count - 1, 0))
        self.notify("view")

    def show_card(self, delta: int) -> None:
        if self.cards:
            self.select_card(self.current_card_index + delta)

    def add_card(self, layout: str = "content") -> None:
        if not self.editing:
            return
        self.commit_open_editor()
        doc = self.doc
        cs = G.cards(doc)
        at = -1 if not cs else self.current_card_index
        self.selected_card = at + 1
        self.set_text(G.insert_after(doc, cs, at, layout, "# Title" if layout == "title" else "## Title"),
                      "New Card")

    def duplicate_card(self) -> None:
        if not self.editing:
            return
        self.commit_open_editor()
        doc = self.doc
        cs = G.cards(doc)
        i = self.current_card_index
        if not 0 <= i < len(cs):
            return
        card = cs[i]
        body = G.body_edit_text(doc, card)
        # A duplicate must not repeat the card's id.
        attrs = D.with_attr(card.directive.attrs if card.directive else [D.Attr("layout", card.layout)], "id", None)
        inserted = ParsedDoc.parse(G.insert_after(doc, cs, i, card.layout, body))
        text = G.replace_directive(inserted, G.cards(inserted)[i + 1], attrs)
        self.selected_card = i + 1
        self.set_text(text, "Duplicate Card")

    def delete_card(self) -> None:
        if not self.editing:
            return
        self.pending_commit = None
        doc = self.doc
        cs = G.cards(doc)
        i = self.current_card_index
        if not 0 <= i < len(cs):
            return
        self.selected_card = max(0, i - 1)
        self.set_text(G.delete(doc, cs, i), "Delete Card")

    def move_card(self, delta: int) -> None:
        if not self.editing:
            return
        self.commit_open_editor()
        doc = self.doc
        cs = G.cards(doc)
        i = self.current_card_index
        nxt = G.move(doc, cs, i, delta)
        if nxt == doc.text:
            return
        self.selected_card = i + delta
        self.set_text(nxt, "Move Card Up" if delta < 0 else "Move Card Down")

    def move_card_to(self, start: int, to: int) -> None:
        if not self.editing:
            return
        self.commit_open_editor()
        self.selected_card = to
        self.set_text(G.move_to(self.doc, start, to), "Move Card")

    def set_card_attribute(self, key: str, value: str | None) -> None:
        """Sets one attribute of the current card's `::card` line (None removes it)."""
        if not self.editing:
            return
        self.commit_open_editor()
        doc = self.doc
        cs = G.cards(doc)
        i = self.current_card_index
        if not 0 <= i < len(cs):
            return
        card = cs[i]
        # Keep `layout` first, as writers do (GLIDEDECK §2.1).
        attrs = list(card.directive.attrs) if card.directive else [D.Attr("layout", card.layout)]
        attrs = D.with_attr(attrs, key, value)
        self.set_text(G.replace_directive(doc, card, attrs), "Change Card")

    def replace_card_body(self, index: int, body: str) -> None:
        doc = self.doc
        cs = G.cards(doc)
        if not 0 <= index < len(cs):
            return
        if body == G.body_edit_text(doc, cs[index]):
            return
        self.set_text(G.replace_body(doc, cs[index], body), "Typing")

    # --- flipfile records ------------------------------------------------------------------------------

    def add_record(self) -> str | None:
        if not self.editing:
            return None
        self.commit_open_editor()
        ff = self.flipfile
        rid = F.new_id()
        empty = F.FlipRecord(rid, [""] * len(ff.fields))
        self.record_mode = "cards"
        self.search = ""
        self.selected_record = rid
        self.set_text(F.with_records(ff, ff.records + [empty]), "New Record")
        return rid

    def delete_record(self, key: str | None = None) -> None:
        if not self.editing:
            return
        self.pending_commit = None
        ff = self.flipfile
        i = F.record_index(ff, key if key is not None else self.selected_record)
        if i is None:
            return
        records = list(ff.records)
        del records[i]
        self.set_text(F.with_records(ff, records), "Delete Record")
        after = self.flipfile
        self.selected_record = None if not after.records else F.record_key(after, min(i, len(after.records) - 1))
        self.notify("view")

    def set_value(self, key: str, column: int, value: str) -> None:
        if not self.editing:
            return
        ff = self.flipfile
        i = F.record_index(ff, key)
        if i is None:
            return
        r = ff.records[i]
        if r.value(column) == value:
            return
        values = [r.value(c) for c in range(max(len(ff.fields), len(r.values)))]
        values[column] = value
        records = list(ff.records)
        records[i] = F.FlipRecord(r.id, values)
        self.set_text(F.with_records(ff, records), f"Change {ff.fields[column].name}")

    def set_schema(self, plan: list[F.ColumnPlan], action: str = "Change Fields") -> None:
        if not self.editing:
            return
        self.commit_open_editor()
        self.set_text(F.with_schema(self.flipfile, plan), action)

    # --- images ----------------------------------------------------------------------------------------

    def add_image(self, data: bytes, ext: str) -> str:
        """Adds a prepared image to the sidecar; returns its entry name. Needs a saved document."""
        if not self.path:
            raise ValueError("save the document before adding images")
        name = S.new_entry_name(ext)
        self.images.add(name, data, self.path)
        self.inserted_images.add(name)
        self.notify("images")
        return name

    def insert_image_refs(self, names: list[str]) -> None:
        """Insert › Image…: into the longpage after the insertion point, or into the current card."""
        if not names or not self.editing:
            return
        md = "\n\n".join(f"![](image:{n})" for n in names)
        if self.shown_as == Doc.GLIDEDECK:
            self.commit_open_editor()
            doc = self.doc
            cs = G.cards(doc)
            i = self.current_card_index
            if not 0 <= i < len(cs):
                return
            body = G.body_edit_text(doc, cs[i])
            self.set_text(G.replace_body(doc, cs[i], md if not body else body + "\n\n" + md), "Insert Image")
        else:
            self.insert_block(md, select=False)
