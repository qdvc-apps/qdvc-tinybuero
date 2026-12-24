# Stacksheet format (`.stacksheet`)

Status: **draft 0**, and the name itself is a working name (see
[CONCEPT.md §4.5](../CONCEPT.md#45-naming)). Builds on
[COMMON.md](COMMON.md); read that first.

A stacksheet is a vertical stack of **grids** (small named tables with
formulas), **calc blocks** (one calculation per line), **charts** and
ordinary Markdown **notes**.

## 1. Front matter

| Order | Key | Type | Default | Meaning |
| --- | --- | --- | --- | --- |
| 1 | `tinybuero` | string | (required) | `"stacksheet/1"` |
| 2 | `title` | string | first `#` heading, else file name | |
| 3 | `lang` | string | device language | Also decides how numbers and dates are **displayed** (never how they're stored, §4) |
| 4 | `theme` | string | `"default"` | |
| 5 | `currency` | string | none | ISO 4217 code (`"EUR"`, `"AUD"`) used by the `currency` number format when a range doesn't name one |

## 2. Blocks

| Block | Written as | Content |
| --- | --- | --- |
| Note | Any TinyBüro Markdown block | Markdown |
| Grid | `:::grid{…}` … `:::` | Raw: CSV (§3) |
| Linked grid | `::grid{… src="file.csv"}` | None (leaf); cells come from a CSV file beside the stacksheet, read-only |
| Grid format | `:::format{grid=<name>}` … `:::` | Raw: format lines (§5) |
| Calc | `:::calc` … `:::` | Raw: calculation lines (§6) |
| Chart | `::chart{…}` | None (leaf) (§7) |

The order of blocks in the file is the order on screen. Computation doesn't
depend on order: a grid can refer to a grid further down.

## 3. Grids

```text
:::grid{name=Costs title="Monthly costs" header=1 freeze-cols=1}
Item,Monthly,Yearly
Rent,1450,=B2*12
Power,95.50,=B3*12
Phone,39,=B4*12
Total,=SUM(B2:B4),=SUM(C2:C4)
:::
```

### 3.1 Attributes

| Order | Attribute | Values | Default | Meaning |
| --- | --- | --- | --- | --- |
| 1 | `name` | `[A-Za-z_][A-Za-z0-9_]*`, unique in the file | (required) | Used in references (`Costs!B5`). Deliberately identifier-like so references never need quoting. |
| 2 | `title` | string | the name | Display title above the grid |
| 3 | `header` | `0` or `1` | `0` | Whether row 1 is a header row (shown styled, frozen, and used as field labels in records view) |
| 4 | `freeze-cols` | integer | `0` | Number of leading columns that stay put while scrolling sideways |
| 5 | `view` | `grid`, `records` | `grid` | How the grid opens. `records` needs `header=1`. |
| 6 | `src` | relative path | none | Leaf form only: a CSV file to read cells from (§3.4) |

### 3.2 Cells: CSV content

- The content is CSV following [RFC 4180](https://www.rfc-editor.org/rfc/rfc4180):
  comma separator; a field is enclosed in double quotes if it contains a
  comma, a double quote or a line break, with quotes doubled inside.
- Line 1 is row 1, field 1 is column A (A1 addressing, columns A–Z, then
  AA, AB …).
- Rows may have different lengths; missing cells are empty. Writers drop
  trailing empty cells from each row and trailing empty rows from the grid.
- A line consisting only of `:::` ends the grid, so a cell whose text is
  exactly `:::` must be quoted. Writers quote any field that starts with
  `:`.
- Multi-line cell text is allowed (quoted, per RFC 4180) but discouraged,
  as it breaks the one-row-per-line property.

### 3.3 Cell values

Each field is interpreted, in this order:

| Field | Value |
| --- | --- |
| empty | Empty cell |
| starts with `=` | Formula (§4) |
| starts with `'` | Text: the rest of the field, verbatim (escape for text that would otherwise be read as a number, date or formula, as in other spreadsheets) |
| matches `-?[0-9]+(\.[0-9]+)?([eE][+-]?[0-9]+)?` | Number |
| matches `YYYY-MM-DD` and is a valid date | Date |
| matches `HH:MM` or `HH:MM:SS` | Time |
| `TRUE` or `FALSE` | Boolean |
| anything else | Text |

**Stored values are locale-independent.** Numbers are stored with a `.`
decimal point and no thousands separators, dates as ISO 8601. A German
user sees and types `1.450,00 €`; the file says `1450`. Percentages and
currency are number formats (§5), not part of the stored value: `0.15`
displayed as `15%`.

Computed results are **not stored**. They are recalculated on opening, so
a change to one input doesn't cascade into a diff of every dependent cell.

### 3.4 Linked grids

```text
::grid{name=Readings title="Meter readings" header=1 src="readings.csv"}
```

For data sets too big to keep inside the document, or ones another tool
writes. The CSV file is read (UTF-8, with or without a byte-order mark,
comma-separated) and shown read-only; formulas elsewhere can refer to it.
TinyBüro never writes to it.

## 4. Formulas

The formula language is a conservative subset of the one spreadsheets
share, so formulas look familiar and can be exported to `.xlsx` and `.ods`.

- **Stored syntax is fixed**: function names in upper case, `,` between
  arguments, `.` as the decimal point. The app may display and accept `;`
  and `,` in locales that use them (as German spreadsheets do), but always
  stores the canonical form.
- References: `B2`, `$B$2`, `B$2`, ranges `B2:B9`, whole columns `B:B`,
  references into other grids `Costs!B5`, `Costs!B2:B4`, and names defined
  in calc blocks (`surplus`).
- Operators: `+ - * / ^`, unary `-`, `%` (postfix, divides by 100), `&`
  (text join), `= <> < <= > >=`.
- Functions in v1: `SUM`, `AVERAGE`, `MIN`, `MAX`, `COUNT`, `COUNTA`,
  `ROUND`, `ROUNDUP`, `ROUNDDOWN`, `ABS`, `IF`, `IFERROR`, `AND`, `OR`, `NOT`,
  `SUMIF`, `COUNTIF`, `TODAY`, `DATE`, `YEAR`, `MONTH`, `DAY`, `DAYS`, `TEXT`,
  `CONCAT`, `LEN`, `UPPER`, `LOWER`, `PMT`.
- Errors: `#DIV/0!`, `#REF!`, `#NAME?`, `#VALUE!`, `#NUM!`, `#CIRC!`
  (circular reference).
- Dates are numbers of days since 1899-12-30, as in other spreadsheets, so
  date arithmetic and export behave as users expect.
- Unknown function names evaluate to `#NAME?` and are preserved.

## 5. Grid formats

```text
:::format{grid=Costs}
B2:C5 number=currency decimals=2
A5:C5 bold=true
A:A width=120
:::
```

- Each line is a **range** followed by attributes in the same syntax as
  directive attributes (COMMON.md §5.2).
- Ranges: `B2`, `B2:C5`, columns `A:A` / `B:D`, rows `5:5`.
- Lines apply in order; later lines win where they overlap.
- A `format` block refers to its grid by name and is written directly after
  it.

| Attribute | Values | Meaning |
| --- | --- | --- |
| `number` | `general`, `integer`, `decimal`, `percent`, `currency`, `date`, `time`, `text` | Display format |
| `decimals` | integer | Decimal places for `decimal`, `percent`, `currency` |
| `currency` | ISO 4217 code | Overrides the document's `currency` |
| `bold`, `italic` | `true`/`false` | Text style |
| `align` | `left`, `center`, `right` | Alignment (numbers default to right) |
| `tone` | `accent`, `positive`, `negative`, `muted` | Theme colour for text, adapting to dark mode |
| `width` | integer (logical pixels) | Column width (column ranges only) |

## 6. Calc blocks

```text
:::calc
# Everything per year
yearly_costs = Costs!C5
income = 52000
surplus = income - yearly_costs
Savings rate = surplus / income
:::
```

- Each non-blank line is `label = expression`. The label ends at the first
  ` = ` (an equals sign with a space on each side), so the expression itself
  may compare with `=`. The expression has no leading `=`.
- If the label is an identifier (`[A-Za-z_][A-Za-z0-9_]*`), it defines a
  **name** usable in any formula in the file. Otherwise it is only a label.
  Names must be unique in the file and must not look like a cell reference
  (`AB12` can't be a name).
- Lines starting with `#` are comments, shown as small headings in the
  block.
- The result appears to the right of each line; it is not stored.
- A calc line's format can be given by a trailing attribute set:
  `Savings rate = surplus / income {number=percent decimals=1}`.

## 7. Charts

```text
::chart{type=bar data="Costs!A2:B4" title="Where the money goes"}
```

| Order | Attribute | Values | Meaning |
| --- | --- | --- | --- |
| 1 | `type` | `bar`, `column`, `line`, `pie` | Chart type |
| 2 | `data` | a range | First column: labels; following columns: series. If the range's grid has a header row and the range starts on row 1, the header supplies series names |
| 3 | `title` | string | Chart title |

Charts take their colours from the theme and are sized to the screen width.

## 8. Example

See [`examples/household-budget.stacksheet`](../../examples/household-budget.stacksheet).
