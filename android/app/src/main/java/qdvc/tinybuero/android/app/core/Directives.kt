package qdvc.tinybuero.android.app.core

/** One attribute of a directive or of a flipfile field line (COMMON §5.2). */
data class Attr(val key: String, val value: String)

/** A parsed directive line: `::name{…}` (leaf) or `:::name{…}` (container). */
data class DirectiveLine(
    val colons: Int,
    val name: String,
    val label: String?,
    val attrs: List<Attr>,
) {
    val isLeaf: Boolean get() = colons == 2
    val isContainer: Boolean get() = colons >= 3

    fun attr(key: String): String? = attrs.firstOrNull { it.key == key }?.value
    fun intAttr(key: String): Int? = attr(key)?.toDoubleOrNull()?.toInt()
}

object Directives {
    private val LINE = Regex("^(:{2,})([a-z][a-z0-9-]*)(\\[([^\\]]*)\\])?(\\{(.*)\\})?[ \\t]*$")
    private val UNQUOTED = Regex("[A-Za-z0-9_.\\-+#%/:]+")

    /** Parses a directive opener line, or returns null if it isn't one. */
    fun parse(line: String): DirectiveLine? {
        val m = LINE.matchEntire(line) ?: return null
        val label = if (m.groups[3] != null) m.groupValues[4] else null
        val attrs = if (m.groups[5] != null) parseAttrs(m.groupValues[6]) else emptyList()
        return DirectiveLine(m.groupValues[1].length, m.groupValues[2], label, attrs)
    }

    /** Whether [line] closes a container opened with [colons] colons. */
    fun isClosing(line: String, colons: Int): Boolean {
        val t = line.trimEnd(' ', '\t')
        return t.length >= colons && t.all { it == ':' }
    }

    /**
     * Parses `key=value key="quoted value" .class #id flag`, as found between a
     * directive's braces or after a flipfile field name.
     */
    fun parseAttrs(s: String): List<Attr> {
        val out = ArrayList<Attr>()
        var i = 0
        val n = s.length
        while (i < n) {
            while (i < n && (s[i] == ' ' || s[i] == '\t')) i++
            if (i >= n) break
            val c = s[i]
            if (c == '.' || c == '#') {
                val start = ++i
                while (i < n && s[i] != ' ' && s[i] != '\t') i++
                out += Attr(c.toString(), s.substring(start, i))
                continue
            }
            val keyStart = i
            while (i < n && s[i] != '=' && s[i] != ' ' && s[i] != '\t') i++
            val key = s.substring(keyStart, i)
            if (i < n && s[i] == '=') {
                i++
                if (i < n && (s[i] == '"' || s[i] == '\'')) {
                    val q = s[i++]
                    val sb = StringBuilder()
                    while (i < n && s[i] != q) {
                        if (s[i] == '\\' && q == '"' && i + 1 < n) { sb.append(s[i + 1]); i += 2; continue }
                        sb.append(s[i++])
                    }
                    if (i < n) i++ // closing quote
                    out += Attr(key, sb.toString())
                } else {
                    val vs = i
                    while (i < n && s[i] != ' ' && s[i] != '\t') i++
                    out += Attr(key, s.substring(vs, i))
                }
            } else if (key.isNotEmpty()) {
                out += Attr(key, "true")
            }
        }
        return out
    }

    /** One attribute value, quoted exactly when COMMON §5.2 requires it. */
    fun formatValue(v: String): String =
        if (v.isNotEmpty() && UNQUOTED.matches(v)) v
        else "\"" + v.replace("\\", "\\\\").replace("\"", "\\\"") + "\""

    /** Attributes as written inside braces, in the given order. */
    fun formatAttrs(attrs: List<Attr>): String = attrs.joinToString(" ") { a ->
        when (a.key) {
            ".", "#" -> a.key + a.value
            else -> a.key + "=" + formatValue(a.value)
        }
    }

    /** A whole directive line. */
    fun format(d: DirectiveLine): String {
        val sb = StringBuilder(":".repeat(d.colons)).append(d.name)
        if (d.label != null) sb.append('[').append(d.label).append(']')
        if (d.attrs.isNotEmpty()) sb.append('{').append(formatAttrs(d.attrs)).append('}')
        return sb.toString()
    }

    /** [attrs] with [key] set to [value] (or removed if null), keeping order. */
    fun withAttr(attrs: List<Attr>, key: String, value: String?): List<Attr> {
        val idx = attrs.indexOfFirst { it.key == key }
        val out = attrs.toMutableList()
        when {
            value == null && idx >= 0 -> out.removeAt(idx)
            value == null -> Unit
            idx >= 0 -> out[idx] = Attr(key, value)
            else -> out += Attr(key, value)
        }
        return out
    }
}
