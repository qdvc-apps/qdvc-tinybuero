"""Flipfiles and CSV (FLIPFILE.md), port of Flipfile.swift, plus the record
list's sorting, grouping and search (from the macOS FlipfileView)."""

from __future__ import annotations

import locale
import re
import uuid
from dataclasses import dataclass, field, replace

from . import blocks as B
from . import directives as D
from .document import ParsedDoc
from .sourcetext import SourceText, ends_with_break, is_blank

# --- CSV (RFC 4180) ------------------------------------------------------------------------------------


@dataclass
class CsvRow:
    cells: list[str]
    raw: str  # the row's exact source text, line ending included


def csv_parse(source: str) -> list[CsvRow]:
    """Parses `source` into rows. Quoted values may contain commas, quotes and
    line breaks; each row keeps its source so untouched rows are written back
    as they were."""
    text = source
    rows: list[CsvRow] = []
    i = 0
    n = len(text)
    while i < n:
        row_start = i
        cells: list[str] = []
        cell: list[str] = []
        in_quotes = False
        at_cell_start = True
        while i < n:
            c = text[i]
            if in_quotes:
                if c == '"':
                    if i + 1 < n and text[i + 1] == '"':
                        cell.append('"')
                        i += 2
                        continue
                    in_quotes = False
                    i += 1
                    continue
                cell.append(c)  # a quoted line break is kept as written
                i += 1
                continue
            if c == '"' and at_cell_start:
                in_quotes = True
                at_cell_start = False
                i += 1
            elif c == ",":
                cells.append("".join(cell))
                cell = []
                at_cell_start = True
                i += 1
            elif c == "\r" or c == "\n":
                i += 2 if (c == "\r" and i + 1 < n and text[i + 1] == "\n") else 1
                break
            else:
                cell.append(c)
                at_cell_start = False
                i += 1
        cells.append("".join(cell))
        raw = text[row_start:i]
        # A row that is only a line ending is a blank line: skip it.
        if not (len(cells) == 1 and cells[0] == "" and is_blank(raw)):
            rows.append(CsvRow(cells, raw))
    return rows


def csv_format_cell(v: str) -> str:
    """One value, quoted when RFC 4180 needs it, or when it starts with `:` (FLIPFILE.md §4)."""
    needs = any(c in ',"\r\n' for c in v) or v.startswith(":")
    return '"' + v.replace('"', '""') + '"' if needs else v


def csv_format_row(cells: list[str], line_ending: str) -> str:
    """One row with its line ending. Line breaks inside values are written as LF."""
    return ",".join(csv_format_cell(SourceText.to_lf(c)) for c in cells) + line_ending


# --- fields and records -----------------------------------------------------------------------------------

TYPES = ["text", "longtext", "number", "currency", "date", "time", "boolean", "choice", "phone", "email", "url",
         "image"]


@dataclass
class Field:
    name: str
    type: str = "text"
    role: str | None = None
    options: list[str] = field(default_factory=list)
    currency: str | None = None


@dataclass
class FlipRecord:
    id: str | None
    values: list[str]
    raw: str | None = None  # its source row, while unchanged

    def value(self, column: int) -> str:
        return self.values[column] if 0 <= column < len(self.values) else ""


@dataclass
class ColumnPlan:
    """A column in a schema change: the new field, and the existing column its
    values come from (None for a new, empty column)."""
    field: Field
    source: int | None


def new_id() -> str:
    return str(uuid.uuid4())


@dataclass
class Flipfile:
    """A flipfile (or a plain CSV file shown as one). `fields` are the data
    columns in file order, excluding `_id`; each has a Field, declared or inferred."""
    doc: ParsedDoc | None
    fields: list[Field]
    has_id_column: bool
    records: list[FlipRecord]
    records_block: int  # index into ParsedDoc.blocks of the `records` block, or -1
    read_only: bool

    @property
    def title_column(self) -> int:
        return next((i for i, f in enumerate(self.fields) if f.role == "title"), 0)

    @property
    def subtitle_column(self) -> int:
        return next((i for i, f in enumerate(self.fields) if f.role == "subtitle"), -1)

    def column_of(self, name: str | None) -> int:
        if name is None:
            return -1
        return next((i for i, f in enumerate(self.fields) if f.name == name), -1)

    @property
    def sort_column(self) -> int:
        """Front-matter `sort`, else the title field."""
        c = self.column_of(self.doc.front_matter.string("sort") if self.doc else None)
        return self.title_column if c < 0 else c

    @property
    def group_column(self) -> int:
        """Front-matter `group`, or -1."""
        return self.column_of(self.doc.front_matter.string("group") if self.doc else None)

    def note_blocks(self) -> list:
        """Markdown blocks shown as notes above the list (before the `fields` block)."""
        if self.doc is None:
            return []
        out = []
        for b in self.doc.blocks:
            if B.container_name(b.block) in ("fields", "records"):
                break
            if B.directive_of(b.block) is None:
                out.append(b.block)
        return out


def parse_field_line(line: str) -> Field | None:
    """Parses one `fields` line: a name, then attributes."""
    t = line.strip()
    if not t or t.startswith("#"):
        return None
    if t.startswith('"'):
        s = []
        i = 1
        while i < len(t) and t[i] != '"':
            if t[i] == "\\" and i + 1 < len(t):
                s.append(t[i + 1])
                i += 2
                continue
            s.append(t[i])
            i += 1
        name = "".join(s)
        rest = t[min(i + 1, len(t)):]
    else:
        m = re.search(r"[ \t]", t)
        if m:
            name, rest = t[:m.start()], t[m.start():]
        else:
            name, rest = t, ""
    attrs = D.parse_attrs(rest)

    def a(k):
        return next((x.value for x in attrs if x.key == k), None)

    typ = a("type")
    typ = typ if typ in TYPES else "text"
    role = a("role")
    role = role if role in ("title", "subtitle") else None
    options = [o.strip() for o in (a("options") or "").split(",") if o.strip()]
    return Field(name, typ, role, options, a("currency"))


def parse(doc: ParsedDoc) -> Flipfile:
    """Reads a `.flipfile`."""
    declared: list[Field] = []
    records_idx = -1
    for i, b in enumerate(doc.blocks):
        if not isinstance(b.block, B.Container):
            continue
        name = b.block.directive.name
        if name == "fields" and not declared:
            declared = [f for f in (parse_field_line(x) for x in b.block.content) if f is not None]
        elif name == "records" and records_idx < 0:
            records_idx = i
    if records_idx < 0:
        return Flipfile(doc, declared, True, [], -1, False)
    rows = csv_parse(_records_content(doc, records_idx))
    if not rows:
        return Flipfile(doc, declared, True, [], records_idx, False)
    header = rows[0].cells
    has_id = bool(header) and header[0] == "_id"
    names = header[1:] if has_id else header
    # Columns follow the header; declared fields supply types, others are text.
    by_name = {}
    for f in declared:
        by_name.setdefault(f.name, f)
    fields = [by_name.get(nm, Field(nm)) for nm in names] + [d for d in declared if d.name not in names]
    records = []
    for r in rows[1:]:
        cells = r.cells
        rid = (cells[0] if cells and not is_blank(cells[0]) else None) if has_id else None
        vals = cells[1:] if has_id else cells
        records.append(FlipRecord(rid, vals, r.raw))
    return Flipfile(doc, fields, has_id, records, records_idx, False)


def parse_csv(text: str) -> Flipfile:
    """Reads a plain `.csv` file, read-only (FLIPFILE.md §5)."""
    rows = csv_parse(text)
    if not rows:
        return Flipfile(None, [], False, [], -1, True)
    fields = [Field(f"Column {i + 1}" if is_blank(nm) else nm, "text", "title" if i == 0 else None)
              for i, nm in enumerate(rows[0].cells)]
    records = [FlipRecord(None, r.cells, r.raw) for r in rows[1:]]
    return Flipfile(None, fields, False, records, -1, True)


def _records_content(doc: ParsedDoc, block_idx: int) -> str:
    b = doc.blocks[block_idx]
    closed = b.block.closed if isinstance(b.block, B.Container) else False
    last = b.end_line - 1 if closed else b.end_line
    return doc.source.slice(b.start_line + 1, last)


def with_records(ff: Flipfile, records: list[FlipRecord], make_id=new_id) -> str | None:
    """The flipfile's text with `records` in place of the current ones.
    Unchanged records (with a source row and an id) keep their exact text;
    records without an id, or with a repeated one, get a fresh UUID.
    Returns None for a plain CSV file, which is read-only."""
    doc = ff.doc
    if doc is None:
        return None
    src = doc.source
    le = src.line_ending
    content = [csv_format_row(["_id"] + [f.name for f in ff.fields], le)]
    seen: set[str] = set()
    for r in records:
        if r.raw is not None and r.id is not None and ff.has_id_column and r.id not in seen:
            seen.add(r.id)
            content.append(r.raw if ends_with_break(r.raw) else r.raw + le)
        else:
            rid = r.id if r.id is not None else make_id()
            if rid in seen:
                rid = make_id()
            seen.add(rid)
            content.append(csv_format_row([rid] + [r.value(c) for c in range(len(ff.fields))], le))
    body = "".join(content)
    if ff.records_block < 0:
        has_fields = any(B.container_name(b.block) == "fields" for b in doc.blocks)
        fields_block = "" if has_fields else (
            ":::fields" + le + "".join(format_field_line(f) + le for f in ff.fields) + ":::" + le + le)
        base = src.text.rstrip("\r\n")
        return base + le + le + fields_block + ":::records" + le + body + ":::" + le
    b = doc.blocks[ff.records_block]
    closed = b.block.closed if isinstance(b.block, B.Container) else False
    start = src.offset_of(b.start_line + 1)
    if closed:
        return src.before(start) + body + src.after(src.offset_of(b.end_line - 1))
    return src.before(start) + body + ":::" + le


def with_schema(ff: Flipfile, plan: list[ColumnPlan]) -> str | None:
    """The flipfile's text with a new set of columns (FLIPFILE.md §3): the
    `fields` block is rewritten from `plan`, and, if the columns themselves
    changed (added, removed, renamed or reordered), so is every record row. If
    only types or roles changed, the records keep their exact text."""
    if ff.doc is None:
        return None
    new_fields = [p.field for p in plan]
    same_columns = len(plan) == len(ff.fields) and all(
        p.source == i and p.field.name == ff.fields[i].name for i, p in enumerate(plan))
    if same_columns and ff.records_block >= 0:
        with_rows = ff.doc.text
    else:
        remapped = [FlipRecord(r.id, [r.value(p.source) if p.source is not None else "" for p in plan], None)
                    for r in ff.records]
        changed = replace(ff, fields=new_fields, records=remapped, read_only=False)
        t = with_records(changed, remapped)
        if t is None:
            return None
        with_rows = t
    # Now replace (or add) the fields block in that text.
    doc = ParsedDoc.parse(with_rows)
    src = doc.source
    le = src.line_ending
    lines = "".join(format_field_line(f) + le for f in new_fields)
    fi = next((i for i, b in enumerate(doc.blocks) if B.container_name(b.block) == "fields"), None)
    if fi is not None:
        b = doc.blocks[fi]
        start = src.offset_of(b.start_line + 1)
        if b.block.closed:
            return src.before(start) + lines + src.after(src.offset_of(b.end_line - 1))
        return src.before(start) + lines + ":::" + le
    block = ":::fields" + le + lines + ":::" + le + le
    ri = next((i for i, b in enumerate(doc.blocks) if B.container_name(b.block) == "records"), None)
    if ri is not None:
        at = src.offset_of(doc.blocks[ri].start_line)
        return src.before(at) + block + src.after(at)
    return with_rows.rstrip("\r\n") + le + le + block


def format_field_line(f: Field) -> str:
    bare = bool(f.name) and not any(c in ' \t"{}=' for c in f.name) and not f.name.startswith("_")
    name = f.name if bare else '"' + f.name.replace("\\", "\\\\").replace('"', '\\"') + '"'
    attrs = [D.Attr("type", f.type)]
    if f.role:
        attrs.append(D.Attr("role", f.role))
    if f.options:
        attrs.append(D.Attr("options", ",".join(f.options)))
    if f.currency:
        attrs.append(D.Attr("currency", f.currency))
    return name + " " + D.format_attrs(attrs)


def flipfile_for(kind: str, doc: ParsedDoc) -> Flipfile:
    return parse_csv(doc.text) if kind == "csv" else parse(doc)


# --- the record list: sorting, grouping, search (macOS RecordGroups) ---------------------------------------

def record_key(ff: Flipfile, index: int) -> str:
    """A record's key: its `_id`, or its position for files without one."""
    return ff.records[index].id or f"#{index}"


def record_index(ff: Flipfile, key: str | None) -> int | None:
    if key is None:
        return None
    for i in range(len(ff.records)):
        if record_key(ff, i) == key:
            return i
    return None


_NUM_CHUNKS = re.compile(r"(\d+)")


def natural_key(s: str):
    """A sort key like Finder's localizedStandardCompare: case-insensitive, numbers by value."""
    parts = _NUM_CHUNKS.split(s.casefold())
    out = []
    for k, p in enumerate(parts):
        if k % 2:
            out.append((1, int(p), ""))
        else:
            try:
                out.append((0, 0, locale.strxfrm(p)))
            except Exception:  # noqa: BLE001 (a broken locale must not stop the list)
                out.append((0, 0, p))
    return out


@dataclass
class RecordGroup:
    title: str
    indices: list[int]


def record_groups(ff: Flipfile, search: str = "", sort_column: int | None = None,
                  ascending: bool = True) -> list[RecordGroup]:
    """Records in display order: sorted by the chosen field (the file's
    `sort`, else the title), grouped by the file's `group` field or the
    initial letter, filtered by the search text."""
    q = search.strip().lower()
    sort = ff.sort_column if sort_column is None else sort_column
    order = [i for i in range(len(ff.records))
             if not q or any(q in v.lower() for v in ff.records[i].values)]
    order.sort(key=lambda i: (natural_key(ff.records[i].value(sort)), i), reverse=not ascending)
    if not ascending:
        # Keep equal values in file order even when descending.
        order = _stable_reverse(order, lambda i: natural_key(ff.records[i].value(sort)))
    groups: list[RecordGroup] = []
    for i in order:
        title = _group_title(ff, ff.records[i], sort)
        g = next((g for g in groups if g.title == title), None)
        if g is None:
            groups.append(RecordGroup(title, [i]))
        else:
            g.indices.append(i)
    return groups


def _stable_reverse(order: list[int], key) -> list[int]:
    out: list[int] = []
    run: list[int] = []
    last = object()
    for i in order:
        k = key(i)
        if run and k != last:
            out.extend(sorted(run))
            run = []
        run.append(i)
        last = k
    out.extend(sorted(run))
    return out


def _group_title(ff: Flipfile, r: FlipRecord, sort: int) -> str:
    if ff.group_column >= 0:
        g = r.value(ff.group_column)
        return g if g else "—"
    v = r.value(sort).strip()
    if not v:
        return "#"
    return v[0].upper() if v[0].isalpha() else "#"


def flat(groups: list[RecordGroup]) -> list[int]:
    return [i for g in groups for i in g.indices]


def csv_to_flipfile(csv_text: str, title: str) -> str:
    """A plain CSV file as a new flipfile (FLIPFILE §5, "Save as records file"):
    every field is text, the first is the title, and every record gets an `_id`."""
    from .frontmatter import quote
    ff = parse_csv(csv_text)
    head = f'---\ntinybuero: "flipfile/1"\ntitle: {quote(title)}\n---\n\n'
    fields = "".join(format_field_line(f) + "\n" for f in ff.fields)
    rows = csv_format_row(["_id"] + [f.name for f in ff.fields], "\n")
    for r in ff.records:
        rows += csv_format_row([new_id()] + [r.value(c) for c in range(len(ff.fields))], "\n")
    return head + ":::fields\n" + fields + ":::\n\n:::records\n" + rows + ":::\n"
