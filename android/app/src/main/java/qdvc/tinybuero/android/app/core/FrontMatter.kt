package qdvc.tinybuero.android.app.core

/**
 * The YAML front matter of a document (COMMON §3): a safe subset of YAML,
 * read with the YAML 1.2 core schema, so `yes`, `no`, `on` and `off` stay
 * strings. Only top-level `key: value` lines are interpreted; anything more
 * complex (nested mappings, lists) is kept as raw text and written back as it
 * was.
 */
class FrontMatter private constructor(
    /** Whether the file starts with front matter at all. */
    val present: Boolean,
    /** Entries in file order, with the document lines they occupy. */
    val entries: List<Entry>,
    /** Index of the closing `---` line, or -1. */
    val closingLine: Int,
) {
    /** First line of the body (after the front matter). */
    val bodyStartLine: Int get() = if (present) closingLine + 1 else 0

    class Entry(
        val key: String,
        val value: YamlValue,
        /** Document line of `key:`. */
        val firstLine: Int,
        /** Last document line belonging to this key (inclusive). */
        val lastLine: Int,
    )

    fun entry(key: String): Entry? = entries.firstOrNull { it.key == key }

    /** A string value, or null if absent, null or not a scalar. */
    fun string(key: String): String? = when (val v = entry(key)?.value) {
        is YamlValue.Str -> v.value
        is YamlValue.Num -> v.raw
        is YamlValue.Bool -> v.value.toString()
        else -> null
    }

    /** The `tinybuero` key split into type and major version, e.g. ("longpage", 1). */
    fun typeAndVersion(): Pair<String, Int>? {
        val v = string("tinybuero") ?: return null
        val slash = v.indexOf('/')
        if (slash <= 0) return null
        val major = v.substring(slash + 1).toIntOrNull() ?: return null
        return v.substring(0, slash) to major
    }

    companion object {
        private val KEY_LINE = Regex("^([A-Za-z0-9_][A-Za-z0-9_-]*)[ \\t]*:(?:[ \\t]+(.*))?[ \\t]*$")

        /** Reads the front matter at the top of [source], if any. */
        fun parse(source: SourceText): FrontMatter {
            val lines = source.lines
            if (lines.isEmpty() || lines[0] != "---") return FrontMatter(false, emptyList(), -1)
            var close = -1
            for (i in 1 until lines.size) {
                if (lines[i] == "---") { close = i; break }
            }
            if (close < 0) return FrontMatter(false, emptyList(), -1)
            val entries = ArrayList<Entry>()
            var i = 1
            while (i < close) {
                val m = KEY_LINE.matchEntire(lines[i])
                if (m == null) { i++; continue }
                var last = i
                // Indented or list continuation lines belong to this key.
                while (last + 1 < close && lines[last + 1].let { it.isEmpty() || it[0] == ' ' || it[0] == '\t' || it.startsWith("- ") }) {
                    last++
                }
                val inline = m.groupValues[2]
                val value = if (last > i && inline.isEmpty()) YamlValue.Other else parseScalar(inline)
                entries += Entry(m.groupValues[1], value, i, last)
                i = last + 1
            }
            return FrontMatter(true, entries, close)
        }

        /** One YAML 1.2 core-schema scalar. */
        fun parseScalar(raw: String): YamlValue {
            val s = raw.trim()
            if (s.isEmpty() || s == "~" || s == "null" || s == "Null" || s == "NULL") return YamlValue.Null
            if (s.startsWith("\"")) return YamlValue.Str(unquoteDouble(s))
            if (s.startsWith("'")) {
                val end = s.lastIndexOf('\'')
                val inner = if (end > 0) s.substring(1, end) else s.substring(1)
                return YamlValue.Str(inner.replace("''", "'"))
            }
            val plain = stripComment(s)
            if (plain == "true" || plain == "True" || plain == "TRUE") return YamlValue.Bool(true)
            if (plain == "false" || plain == "False" || plain == "FALSE") return YamlValue.Bool(false)
            if (NUMBER.matches(plain)) return YamlValue.Num(plain)
            return YamlValue.Str(plain)
        }

        private val NUMBER = Regex("[-+]?(\\.[0-9]+|[0-9]+(\\.[0-9]*)?)([eE][-+]?[0-9]+)?")

        private fun stripComment(s: String): String {
            val k = s.indexOf(" #")
            return if (k >= 0) s.substring(0, k).trimEnd() else s
        }

        private fun unquoteDouble(s: String): String {
            val sb = StringBuilder()
            var i = 1
            while (i < s.length) {
                val c = s[i]
                if (c == '"') break
                if (c == '\\' && i + 1 < s.length) {
                    val n = s[i + 1]
                    when (n) {
                        'n' -> sb.append('\n')
                        't' -> sb.append('\t')
                        'r' -> sb.append('\r')
                        '"' -> sb.append('"')
                        '\\' -> sb.append('\\')
                        '/' -> sb.append('/')
                        'u' -> {
                            val hex = s.substring(i + 2, minOf(i + 6, s.length))
                            val cp = hex.toIntOrNull(16)
                            if (cp != null && hex.length == 4) { sb.append(cp.toChar()); i += 4 } else sb.append("\\u")
                        }
                        else -> { sb.append('\\'); sb.append(n) }
                    }
                    i += 2
                    continue
                }
                sb.append(c)
                i++
            }
            return sb.toString()
        }

        /** A double-quoted YAML string: writers always quote strings (COMMON §3). */
        fun quote(value: String): String {
            val sb = StringBuilder("\"")
            for (c in value) {
                when (c) {
                    '"' -> sb.append("\\\"")
                    '\\' -> sb.append("\\\\")
                    '\n' -> sb.append("\\n")
                    '\t' -> sb.append("\\t")
                    '\r' -> sb.append("\\r")
                    else -> if (c < ' ') sb.append(String.format("\\u%04x", c.code)) else sb.append(c)
                }
            }
            return sb.append('"').toString()
        }

        /**
         * Returns [source]'s text with [key] set to the string [value] (or
         * removed when [value] is null). Only that key's lines change. A new key
         * goes before the first existing key that comes after it in [order], or
         * last. The file must already have front matter.
         */
        fun withString(source: SourceText, key: String, value: String?, order: List<String>): String {
            val fm = parse(source)
            require(fm.present) { "no front matter" }
            val le = source.lineEnding
            val existing = fm.entry(key)
            val newLine = if (value == null) null else "$key: ${quote(value)}"
            val text = source.text
            if (existing != null) {
                val from = source.offsetOf(existing.firstLine)
                val to = source.offsetOf(existing.lastLine + 1)
                return text.substring(0, from) + (newLine?.let { it + le } ?: "") + text.substring(to)
            }
            if (newLine == null) return text
            val myRank = order.indexOf(key).let { if (it < 0) Int.MAX_VALUE else it }
            val before = fm.entries.firstOrNull { e ->
                val r = order.indexOf(e.key)
                r >= 0 && r > myRank
            }
            val at = source.offsetOf(before?.firstLine ?: fm.closingLine)
            return text.substring(0, at) + newLine + le + text.substring(at)
        }
    }
}

sealed interface YamlValue {
    data class Str(val value: String) : YamlValue
    data class Num(val raw: String) : YamlValue
    data class Bool(val value: Boolean) : YamlValue
    data object Null : YamlValue
    /** Anything this subset doesn't interpret (nested mappings, lists). */
    data object Other : YamlValue
}
