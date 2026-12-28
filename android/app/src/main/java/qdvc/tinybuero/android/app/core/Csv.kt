package qdvc.tinybuero.android.app.core

/** One CSV row: its values and its exact source text (line ending included). */
data class CsvRow(val cells: List<String>, val raw: String)

/** RFC 4180 CSV, keeping each row's source so untouched rows are written back as they were. */
object Csv {

    /** Parses [text] into rows. Quoted values may contain commas, quotes and line breaks. */
    fun parse(text: String): List<CsvRow> {
        val rows = ArrayList<CsvRow>()
        var i = 0
        val n = text.length
        while (i < n) {
            val rowStart = i
            val cells = ArrayList<String>()
            val sb = StringBuilder()
            var inQuotes = false
            var atCellStart = true
            var ended = false
            while (i < n) {
                val c = text[i]
                if (inQuotes) {
                    if (c == '"') {
                        if (i + 1 < n && text[i + 1] == '"') { sb.append('"'); i += 2; continue }
                        inQuotes = false; i++; continue
                    }
                    sb.append(c); i++; continue
                }
                when {
                    c == '"' && atCellStart -> { inQuotes = true; atCellStart = false; i++ }
                    c == ',' -> { cells += sb.toString(); sb.clear(); atCellStart = true; i++ }
                    c == '\r' || c == '\n' -> {
                        i += if (c == '\r' && i + 1 < n && text[i + 1] == '\n') 2 else 1
                        ended = true
                    }
                    else -> { sb.append(c); atCellStart = false; i++ }
                }
                if (ended) break
            }
            cells += sb.toString()
            val raw = text.substring(rowStart, i)
            // A row that is only a line ending is a blank line: skip it.
            if (!(cells.size == 1 && cells[0].isEmpty() && raw.isBlank())) {
                rows += CsvRow(cells, raw)
            }
        }
        return rows
    }

    /** One value, quoted when RFC 4180 needs it, or when it starts with `:` (FLIPFILE.md §4). */
    fun formatCell(v: String): String {
        val needs = v.any { it == ',' || it == '"' || it == '\n' || it == '\r' } || v.startsWith(":")
        return if (needs) "\"" + v.replace("\"", "\"\"") + "\"" else v
    }

    /** One row with its line ending. Line breaks inside values are written as LF. */
    fun formatRow(cells: List<String>, lineEnding: String): String =
        cells.joinToString(",") { formatCell(SourceText.toLf(it)) } + lineEnding
}
