package qdvc.tinybuero.android.app.core

/*
 * The block structure of TinyBüro Markdown (COMMON §4, §5): CommonMark blocks,
 * GFM tables, task list items and alerts, plus top-level directives.
 *
 * This is a practical subset of CommonMark, written to be read in one sitting
 * rather than to pass every example in the specification. Known gaps, all of
 * which only affect how a block is *shown* (never what is saved, since
 * untouched blocks are written back from their source text):
 *  - link reference definitions and reference-style links,
 *  - HTML blocks are recognised only by their first line,
 *  - list items' lazy continuation is simplified.
 * The planned conformance corpus (docs/ROADMAP.md) is where these get pinned
 * down against the CommonMark examples.
 */

sealed interface MdBlock {
    data class Heading(val level: Int, val text: String) : MdBlock
    data class Paragraph(val text: String) : MdBlock
    data object ThematicBreak : MdBlock
    data class Code(val info: String, val code: String) : MdBlock
    /** [alert] is NOTE, TIP, IMPORTANT, WARNING or CAUTION for GitHub alerts. */
    data class Quote(val children: List<MdBlock>, val alert: String?) : MdBlock
    data class ListBlock(val ordered: Boolean, val start: Int, val items: List<ListItem>, val tight: Boolean) : MdBlock
    data class Table(val header: List<String>, val aligns: List<Align>, val rows: List<List<String>>) : MdBlock
    data class Html(val raw: String) : MdBlock
    data class Leaf(val directive: DirectiveLine) : MdBlock
    data class Container(val directive: DirectiveLine, val content: List<String>, val closed: Boolean) : MdBlock
}

/** [task] is null for an ordinary item, else whether its box is ticked. */
data class ListItem(val task: Boolean?, val children: List<MdBlock>)

enum class Align { NONE, LEFT, CENTER, RIGHT }

/** A block with the range of lines it came from ([endLine] exclusive). */
data class Located(val block: MdBlock, val startLine: Int, val endLine: Int)

object MarkdownBlocks {

    private val ATX = Regex("^ {0,3}(#{1,6})(?:[ \\t]+(.*?))?(?:[ \\t]+#+)?[ \\t]*$")
    private val FENCE = Regex("^( {0,3})(`{3,}|~{3,})(.*)$")
    private val THEMATIC = Regex("^ {0,3}(?:(?:\\*[ \\t]*){3,}|(?:-[ \\t]*){3,}|(?:_[ \\t]*){3,})$")
    private val QUOTE = Regex("^ {0,3}>")
    private val SETEXT1 = Regex("^ {0,3}=+[ \\t]*$")
    private val SETEXT2 = Regex("^ {0,3}-+[ \\t]*$")
    private val HTML_START = Regex("^ {0,3}<(?:!--|/?[A-Za-z][A-Za-z0-9-]*(?:[\\s/>]|$)|\\?|![A-Z])")
    private val BULLET = Regex("^( {0,3})([-+*])([ \\t]+|$)(.*)$")
    private val ORDERED = Regex("^( {0,3})([0-9]{1,9})([.)])([ \\t]+|$)(.*)$")
    private val DELIM_ROW = Regex("^ {0,3}\\|?[ \\t]*:?-+:?[ \\t]*(\\|[ \\t]*:?-+:?[ \\t]*)*\\|?[ \\t]*$")
    private val ALERT = Regex("^\\[!(NOTE|TIP|IMPORTANT|WARNING|CAUTION)\\][ \\t]*$", RegexOption.IGNORE_CASE)
    private val TASK = Regex("^\\[([ xX])\\](?:[ \\t]+|$)")

    fun isBlank(s: String) = s.isBlank()

    /** Columns of leading whitespace, tabs counting to the next multiple of 4. */
    fun indentOf(s: String): Int {
        var col = 0
        for (c in s) {
            when (c) {
                ' ' -> col++
                '\t' -> col += 4 - col % 4
                else -> return col
            }
        }
        return col
    }

    /** [s] with up to [n] columns of leading whitespace removed. */
    fun stripIndent(s: String, n: Int): String {
        var col = 0
        var i = 0
        while (i < s.length && col < n) {
            when (s[i]) {
                ' ' -> col++
                '\t' -> {
                    val w = 4 - col % 4
                    if (col + w > n) {
                        // Partially consumed tab: keep the rest as spaces.
                        return " ".repeat(col + w - n) + s.substring(i + 1)
                    }
                    col += w
                }
                else -> return s.substring(i)
            }
            i++
        }
        return s.substring(i)
    }

    private class Marker(
        val ordered: Boolean,
        val bulletOrDelim: Char,
        val number: Int,
        val contentIndent: Int,
        val firstContent: String,
    )

    private fun listMarker(line: String): Marker? {
        BULLET.matchEntire(line)?.let { m ->
            if (THEMATIC.matches(line)) return null
            return marker(false, m.groupValues[2][0], 0, m.groupValues[1].length + 1, m.groupValues[3], m.groupValues[4])
        }
        ORDERED.matchEntire(line)?.let { m ->
            val w = m.groupValues[1].length + m.groupValues[2].length + 1
            return marker(true, m.groupValues[3][0], m.groupValues[2].toInt(), w, m.groupValues[4], m.groupValues[5])
        }
        return null
    }

    private fun marker(ordered: Boolean, ch: Char, num: Int, markerEnd: Int, spaces: String, rest: String): Marker {
        val sp = indentOf(spaces + "x") // columns of the spaces after the marker
        return if (rest.isEmpty() && spaces.isEmpty()) {
            Marker(ordered, ch, num, markerEnd + 1, "")
        } else if (sp in 1..4) {
            Marker(ordered, ch, num, markerEnd + sp, rest)
        } else {
            // 5+ spaces: content starts one column after the marker (indented code).
            Marker(ordered, ch, num, markerEnd + 1, " ".repeat(sp - 1) + rest)
        }
    }

    /** Whether [line] can interrupt a paragraph. */
    private fun interrupts(line: String, directives: Boolean): Boolean {
        if (ATX.matches(line) || FENCE.matches(line) || QUOTE.containsMatchIn(line) || THEMATIC.matches(line)) return true
        if (HTML_START.containsMatchIn(line)) return true
        if (directives && Directives.parse(line) != null) return true
        val m = listMarker(line) ?: return false
        // A list can interrupt a paragraph only with content, and an ordered one only from 1.
        return m.firstContent.isNotBlank() && (!m.ordered || m.number == 1)
    }

    /**
     * Parses [lines] into blocks. With [directives], `::name` and `:::name`
     * lines at this level become directive blocks (COMMON §5.1: only at the top
     * level of the body).
     */
    fun parse(lines: List<String>, directives: Boolean = false): List<Located> {
        val out = ArrayList<Located>()
        var i = 0
        val n = lines.size
        while (i < n) {
            val line = lines[i]
            if (isBlank(line)) { i++; continue }

            if (directives) {
                val d = Directives.parse(line)
                if (d != null) {
                    if (d.isLeaf) {
                        out += Located(MdBlock.Leaf(d), i, i + 1)
                        i++
                        continue
                    }
                    var j = i + 1
                    var closed = false
                    while (j < n) {
                        if (Directives.isClosing(lines[j], d.colons)) { closed = true; break }
                        j++
                    }
                    val content = lines.subList(i + 1, minOf(j, n)).toList()
                    val end = if (closed) j + 1 else n
                    out += Located(MdBlock.Container(d, content, closed), i, end)
                    i = end
                    continue
                }
            }

            val fm = FENCE.matchEntire(line)
            if (fm != null && !(fm.groupValues[2][0] == '`' && fm.groupValues[3].contains('`'))) {
                val indent = fm.groupValues[1].length
                val fence = fm.groupValues[2]
                val info = fm.groupValues[3].trim()
                val close = Regex("^ {0,3}[" + fence[0] + "]{" + fence.length + ",}[ \\t]*$")
                val body = ArrayList<String>()
                var j = i + 1
                var closed = false
                while (j < n) {
                    val t = lines[j]
                    if (close.matches(t)) { closed = true; break }
                    body += stripIndent(t, indent)
                    j++
                }
                val end = if (closed) j + 1 else n
                out += Located(MdBlock.Code(info.substringBefore(' '), body.joinToString("\n")), i, end)
                i = end
                continue
            }

            val am = ATX.matchEntire(line)
            if (am != null) {
                out += Located(MdBlock.Heading(am.groupValues[1].length, am.groupValues[2].trim()), i, i + 1)
                i++
                continue
            }

            if (THEMATIC.matches(line)) {
                out += Located(MdBlock.ThematicBreak, i, i + 1)
                i++
                continue
            }

            if (QUOTE.containsMatchIn(line)) {
                val inner = ArrayList<String>()
                var j = i
                var lastWasText = false
                while (j < n) {
                    val t = lines[j]
                    if (QUOTE.containsMatchIn(t)) {
                        var s = t.substring(t.indexOf('>') + 1)
                        if (s.startsWith(" ")) s = s.substring(1) else if (s.startsWith("\t")) s = stripIndent(s, 1)
                        inner += s
                        lastWasText = !isBlank(s) && !FENCE.matches(s)
                        j++
                    } else if (lastWasText && !isBlank(t) && !interrupts(t, false)) {
                        inner += t // lazy continuation
                        j++
                    } else break
                }
                var alert: String? = null
                val firstText = inner.indexOfFirst { !isBlank(it) }
                if (firstText >= 0) {
                    ALERT.matchEntire(inner[firstText].trim())?.let {
                        alert = it.groupValues[1].uppercase()
                        inner.removeAt(firstText)
                    }
                }
                out += Located(MdBlock.Quote(parse(inner).map { it.block }, alert), i, j)
                i = j
                continue
            }

            if (HTML_START.containsMatchIn(line)) {
                var j = i
                val comment = line.trimStart().startsWith("<!--")
                if (comment) {
                    while (j < n && !lines[j].contains("-->")) j++
                    j = minOf(j + 1, n)
                } else {
                    while (j < n && !isBlank(lines[j])) j++
                }
                out += Located(MdBlock.Html(lines.subList(i, j).joinToString("\n")), i, j)
                i = j
                continue
            }

            val marker = listMarker(line)
            if (marker != null) {
                val (block, end) = parseList(lines, i)
                out += Located(block, i, end)
                i = end
                continue
            }

            if (indentOf(line) >= 4) {
                var j = i
                var lastText = i
                while (j < n && (isBlank(lines[j]) || indentOf(lines[j]) >= 4)) {
                    if (!isBlank(lines[j])) lastText = j
                    j++
                }
                val code = lines.subList(i, lastText + 1).joinToString("\n") { stripIndent(it, 4) }
                out += Located(MdBlock.Code("", code), i, lastText + 1)
                i = lastText + 1
                continue
            }

            // Table: a header row and a delimiter row with the same cell count.
            if (i + 1 < n && line.contains('|') && DELIM_ROW.matches(lines[i + 1])) {
                val header = splitRow(line)
                val delims = splitRow(lines[i + 1])
                if (header.size == delims.size) {
                    val aligns = delims.map { d ->
                        val t = d.trim()
                        when {
                            t.startsWith(":") && t.endsWith(":") -> Align.CENTER
                            t.endsWith(":") -> Align.RIGHT
                            t.startsWith(":") -> Align.LEFT
                            else -> Align.NONE
                        }
                    }
                    val rows = ArrayList<List<String>>()
                    var j = i + 2
                    while (j < n && !isBlank(lines[j]) && !interrupts(lines[j], directives)) {
                        val cells = splitRow(lines[j])
                        rows += List(header.size) { k -> cells.getOrElse(k) { "" } }
                        j++
                    }
                    out += Located(MdBlock.Table(header, aligns, rows), i, j)
                    i = j
                    continue
                }
            }

            // Paragraph, possibly turned into a setext heading.
            val para = ArrayList<String>()
            var j = i
            var setext = 0
            while (j < n) {
                val t = lines[j]
                if (isBlank(t)) break
                if (para.isNotEmpty()) {
                    if (SETEXT1.matches(t)) { setext = 1; break }
                    if (SETEXT2.matches(t)) { setext = 2; break }
                    if (interrupts(t, directives)) break
                }
                para += t.trim()
                j++
            }
            if (setext > 0) {
                out += Located(MdBlock.Heading(setext, para.joinToString(" ")), i, j + 1)
                i = j + 1
            } else {
                out += Located(MdBlock.Paragraph(para.joinToString("\n")), i, j)
                i = j
            }
        }
        return out
    }

    private fun parseList(lines: List<String>, start: Int): Pair<MdBlock, Int> {
        val first = listMarker(lines[start])!!
        val items = ArrayList<ListItem>()
        var i = start
        val n = lines.size
        var tight = true
        var end = start
        while (i < n) {
            val m = listMarker(lines[i]) ?: break
            if (m.ordered != first.ordered || m.bulletOrDelim != first.bulletOrDelim) break
            val content = ArrayList<String>()
            content += m.firstContent
            var j = i + 1
            var lastText = i
            var prevText = m.firstContent.isNotBlank()
            while (j < n) {
                val t = lines[j]
                if (isBlank(t)) { content += ""; prevText = false; j++; continue }
                if (indentOf(t) >= m.contentIndent) {
                    content += stripIndent(t, m.contentIndent)
                    lastText = j
                    prevText = true
                    j++
                    continue
                }
                if (prevText && listMarker(t) == null && !interrupts(t, false)) {
                    content += t.trim() // lazy paragraph continuation
                    lastText = j
                    j++
                    continue
                }
                break
            }
            // Blank lines after the item's last text belong between items.
            val keep = lastText - i + 1
            val itemLines = content.subList(0, minOf(keep, content.size))
            if (itemLines.drop(1).any { isBlank(it) }) {
                // A blank line between this item's own blocks makes the list loose.
                val inner = parse(itemLines.toList())
                if (inner.size > 1) tight = false
            }
            var task: Boolean? = null
            var body = itemLines.toMutableList()
            if (body.isNotEmpty()) {
                TASK.find(body[0])?.let { t ->
                    task = t.groupValues[1] != " "
                    body[0] = body[0].substring(t.range.last + 1)
                }
            }
            items += ListItem(task, parse(body).map { it.block })
            end = lastText + 1
            // Look past blank lines for the next item of the same list.
            var k = lastText + 1
            while (k < n && isBlank(lines[k])) k++
            if (k < n && k > lastText + 1) {
                val next = listMarker(lines[k])
                if (next != null && next.ordered == first.ordered && next.bulletOrDelim == first.bulletOrDelim) {
                    tight = false
                }
            }
            i = k
        }
        return MdBlock.ListBlock(first.ordered, first.number, items, tight) to end
    }

    /** The cells of a table row, without the outer pipes, `\|` unescaped. */
    fun splitRow(line: String): List<String> {
        var s = line.trim()
        if (s.startsWith("|")) s = s.substring(1)
        if (s.endsWith("|") && !s.endsWith("\\|")) s = s.substring(0, s.length - 1)
        val cells = ArrayList<String>()
        val sb = StringBuilder()
        var i = 0
        while (i < s.length) {
            val c = s[i]
            if (c == '\\' && i + 1 < s.length && s[i + 1] == '|') { sb.append('|'); i += 2; continue }
            if (c == '|') { cells += sb.toString().trim(); sb.clear(); i++; continue }
            sb.append(c)
            i++
        }
        cells += sb.toString().trim()
        return cells
    }
}
