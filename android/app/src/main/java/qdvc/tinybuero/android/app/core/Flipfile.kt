package qdvc.tinybuero.android.app.core

import java.util.UUID

/** A flipfile field (FLIPFILE.md §3). */
data class Field(
    val name: String,
    val type: String,
    val role: String?,
    val options: List<String>,
    val currency: String?,
) {
    companion object {
        val TYPES = listOf(
            "text", "longtext", "number", "currency", "date", "time", "boolean",
            "choice", "phone", "email", "url", "image",
        )
    }
}

/** A record: its `_id` and one value per column, plus its source row when unchanged. */
data class FlipRecord(val id: String?, val values: List<String>, val raw: String?) {
    fun value(column: Int): String = values.getOrElse(column) { "" }
}

/**
 * A flipfile (or a plain CSV file shown as one). [columns] are the data
 * columns in file order, excluding `_id`; each has a [Field], declared or
 * inferred.
 */
class Flipfile(
    val doc: ParsedDoc?,
    val fields: List<Field>,
    val hasIdColumn: Boolean,
    val records: List<FlipRecord>,
    /** Index into [ParsedDoc.blocks] of the `records` block, or -1. */
    val recordsBlock: Int,
    val readOnly: Boolean,
) {
    val titleColumn: Int get() = fields.indexOfFirst { it.role == "title" }.let { if (it < 0) 0 else it }
    val subtitleColumn: Int get() = fields.indexOfFirst { it.role == "subtitle" }

    fun columnOf(name: String?): Int = if (name == null) -1 else fields.indexOfFirst { it.name == name }

    /** Front-matter `sort`, else the title field. */
    val sortColumn: Int get() = columnOf(doc?.frontMatter?.string("sort")).let { if (it < 0) titleColumn else it }

    /** Front-matter `group`, or -1. */
    val groupColumn: Int get() = columnOf(doc?.frontMatter?.string("group"))

    /** Markdown blocks shown as notes above the list (before the `fields` block). */
    fun noteBlocks(): List<MdBlock> {
        val d = doc ?: return emptyList()
        val out = ArrayList<MdBlock>()
        for (b in d.blocks) {
            val blk = b.block
            if (blk is MdBlock.Container && (blk.directive.name == "fields" || blk.directive.name == "records")) break
            if (blk !is MdBlock.Container && blk !is MdBlock.Leaf) out += blk
        }
        return out
    }

    companion object {
        fun newId(): String = UUID.randomUUID().toString()

        /** Parses one `fields` line: a name, then attributes. */
        fun parseFieldLine(line: String): Field? {
            val t = line.trim()
            if (t.isEmpty() || t.startsWith("#")) return null
            val name: String
            val rest: String
            if (t.startsWith("\"")) {
                val sb = StringBuilder()
                var i = 1
                while (i < t.length && t[i] != '"') {
                    if (t[i] == '\\' && i + 1 < t.length) { sb.append(t[i + 1]); i += 2; continue }
                    sb.append(t[i]); i++
                }
                name = sb.toString()
                rest = if (i + 1 <= t.length) t.substring(minOf(i + 1, t.length)) else ""
            } else {
                val sp = t.indexOfFirst { it == ' ' || it == '\t' }
                name = if (sp < 0) t else t.substring(0, sp)
                rest = if (sp < 0) "" else t.substring(sp)
            }
            val attrs = Directives.parseAttrs(rest)
            fun a(k: String) = attrs.firstOrNull { it.key == k }?.value
            val type = a("type")?.takeIf { it in Field.TYPES } ?: "text"
            return Field(
                name = name,
                type = type,
                role = a("role")?.takeIf { it == "title" || it == "subtitle" },
                options = a("options")?.split(',')?.map { it.trim() }?.filter { it.isNotEmpty() } ?: emptyList(),
                currency = a("currency"),
            )
        }

        /** Reads a `.flipfile`. */
        fun parse(doc: ParsedDoc): Flipfile {
            var declared = emptyList<Field>()
            var recordsIdx = -1
            for ((i, b) in doc.blocks.withIndex()) {
                val blk = b.block as? MdBlock.Container ?: continue
                when (blk.directive.name) {
                    "fields" -> if (declared.isEmpty()) declared = blk.content.mapNotNull { parseFieldLine(it) }
                    "records" -> if (recordsIdx < 0) recordsIdx = i
                }
            }
            if (recordsIdx < 0) return Flipfile(doc, declared, true, emptyList(), -1, readOnly = false)
            val rows = Csv.parse(recordsContent(doc, recordsIdx))
            if (rows.isEmpty()) return Flipfile(doc, declared, true, emptyList(), recordsIdx, readOnly = false)
            val header = rows[0].cells
            val hasId = header.firstOrNull() == "_id"
            val names = if (hasId) header.drop(1) else header
            // Columns follow the header; declared fields supply types, others are text.
            val fields = names.map { nm -> declared.firstOrNull { it.name == nm } ?: Field(nm, "text", null, emptyList(), null) } +
                declared.filter { d -> d.name !in names }
            val records = rows.drop(1).map { r ->
                val cells = r.cells
                val id = if (hasId) cells.firstOrNull()?.takeIf { it.isNotBlank() } else null
                val vals = if (hasId) cells.drop(1) else cells
                FlipRecord(id, vals, r.raw)
            }
            return Flipfile(doc, fields, hasId, records, recordsIdx, readOnly = false)
        }

        /** Reads a plain `.csv` file, read-only (FLIPFILE.md §5). */
        fun parseCsv(text: String): Flipfile {
            val rows = Csv.parse(text)
            if (rows.isEmpty()) return Flipfile(null, emptyList(), false, emptyList(), -1, readOnly = true)
            val fields = rows[0].cells.mapIndexed { i, nm ->
                Field(nm.ifBlank { "Column ${i + 1}" }, "text", if (i == 0) "title" else null, emptyList(), null)
            }
            val records = rows.drop(1).map { FlipRecord(null, it.cells, it.raw) }
            return Flipfile(null, fields, false, records, -1, readOnly = true)
        }

        private fun recordsContent(doc: ParsedDoc, blockIdx: Int): String {
            val b = doc.blocks[blockIdx]
            val closed = (b.block as MdBlock.Container).closed
            val last = if (closed) b.endLine - 1 else b.endLine
            return doc.source.slice(b.startLine + 1, last)
        }

        /**
         * The flipfile's text with [records] in place of the current ones.
         * Unchanged records (with a source row and an id) keep their exact text;
         * records without an id, or with a repeated one, get a fresh UUID.
         */
        fun withRecords(ff: Flipfile, records: List<FlipRecord>, newId: () -> String = ::newId): String {
            val doc = ff.doc ?: error("plain CSV files are read-only")
            val src = doc.source
            val le = src.lineEnding
            val sb = StringBuilder()
            sb.append(Csv.formatRow(listOf("_id") + ff.fields.map { it.name }, le))
            val seen = HashSet<String>()
            for (r in records) {
                val keepRaw = r.raw != null && r.id != null && ff.hasIdColumn && seen.add(r.id)
                if (keepRaw) {
                    val raw = r.raw
                    sb.append(if (raw.endsWith("\n") || raw.endsWith("\r")) raw else raw + le)
                } else {
                    var id = r.id
                    if (id == null || id in seen) id = newId()
                    seen += id
                    val values = List(ff.fields.size) { r.value(it) }
                    sb.append(Csv.formatRow(listOf(id) + values, le))
                }
            }
            val content = sb.toString()
            val text = src.text
            if (ff.recordsBlock < 0) {
                val fieldsBlock = if (doc.blocks.none { (it.block as? MdBlock.Container)?.directive?.name == "fields" }) {
                    ":::fields" + le + ff.fields.joinToString("") { formatFieldLine(it) + le } + ":::" + le + le
                } else ""
                val base = text.trimEnd('\n', '\r')
                return base + le + le + fieldsBlock + ":::records" + le + content + ":::" + le
            }
            val b = doc.blocks[ff.recordsBlock]
            val closed = (b.block as MdBlock.Container).closed
            val from = src.offsetOf(b.startLine + 1)
            return if (closed) {
                text.substring(0, from) + content + text.substring(src.offsetOf(b.endLine - 1))
            } else {
                text.substring(0, from) + content + ":::" + le
            }
        }

        fun formatFieldLine(f: Field): String {
            val bare = f.name.isNotEmpty() && f.name.none { it == ' ' || it == '\t' || it == '"' || it == '{' || it == '}' || it == '=' } &&
                !f.name.startsWith("_")
            val name = if (bare) f.name else "\"" + f.name.replace("\\", "\\\\").replace("\"", "\\\"") + "\""
            val attrs = ArrayList<Attr>()
            attrs += Attr("type", f.type)
            f.role?.let { attrs += Attr("role", it) }
            if (f.options.isNotEmpty()) attrs += Attr("options", f.options.joinToString(","))
            f.currency?.let { attrs += Attr("currency", it) }
            return name + " " + Directives.formatAttrs(attrs)
        }
    }
}
