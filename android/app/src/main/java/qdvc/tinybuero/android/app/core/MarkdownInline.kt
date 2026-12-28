package qdvc.tinybuero.android.app.core

/*
 * Inline Markdown: emphasis, strong, strikethrough, code spans, links,
 * images, autolinks and line breaks, following CommonMark's delimiter-run
 * rules for `*`, `_` and GFM's `~~`. Raw inline HTML is shown as text
 * (COMMON §4.2). Reference-style links aren't resolved (they show as text).
 */

sealed interface Inline {
    data class Text(val text: String) : Inline
    data class Code(val text: String) : Inline
    data class Emph(val children: List<Inline>) : Inline
    data class Strong(val children: List<Inline>) : Inline
    data class Strike(val children: List<Inline>) : Inline
    data class Link(val href: String, val title: String?, val children: List<Inline>) : Inline
    data class Image(val src: String, val alt: String, val title: String?) : Inline
    data object SoftBreak : Inline
    data object HardBreak : Inline
}

object MarkdownInline {

    private const val PUNCT = "!\"#$%&'()*+,-./:;<=>?@[\\]^_`{|}~"

    private fun isPunct(c: Char) = c in PUNCT || Character.getType(c).let {
        it == Character.CONNECTOR_PUNCTUATION.toInt() || it == Character.DASH_PUNCTUATION.toInt() ||
            it == Character.START_PUNCTUATION.toInt() || it == Character.END_PUNCTUATION.toInt() ||
            it == Character.INITIAL_QUOTE_PUNCTUATION.toInt() || it == Character.FINAL_QUOTE_PUNCTUATION.toInt() ||
            it == Character.OTHER_PUNCTUATION.toInt()
    }

    private sealed class Node {
        class Txt(val sb: StringBuilder) : Node()
        class Done(val inline: Inline) : Node()
        class Delim(val ch: Char, var count: Int, val canOpen: Boolean, val canClose: Boolean, val orig: Int) : Node()
        class Bracket(val image: Boolean, var active: Boolean = true) : Node()
    }

    /** Parses [text] (a paragraph's or heading's content) into inlines. */
    fun parse(text: String): List<Inline> {
        val nodes = ArrayList<Node>()
        fun appendText(s: String) {
            val last = nodes.lastOrNull()
            if (last is Node.Txt) last.sb.append(s) else nodes += Node.Txt(StringBuilder(s))
        }
        var i = 0
        val n = text.length
        while (i < n) {
            val c = text[i]
            when {
                c == '\\' && i + 1 < n && text[i + 1] == '\n' -> {
                    nodes += Node.Done(Inline.HardBreak); i += 2
                }
                c == '\\' && i + 1 < n && text[i + 1] in PUNCT -> {
                    appendText(text[i + 1].toString()); i += 2
                }
                c == '`' -> {
                    var run = 0
                    while (i + run < n && text[i + run] == '`') run++
                    val close = findBacktickRun(text, i + run, run)
                    if (close < 0) {
                        appendText("`".repeat(run)); i += run
                    } else {
                        var code = text.substring(i + run, close).replace('\n', ' ')
                        if (code.length >= 2 && code.startsWith(" ") && code.endsWith(" ") && code.isNotBlank()) {
                            code = code.substring(1, code.length - 1)
                        }
                        nodes += Node.Done(Inline.Code(code))
                        i = close + run
                    }
                }
                c == '<' -> {
                    val end = text.indexOf('>', i + 1)
                    val inner = if (end > 0) text.substring(i + 1, end) else ""
                    if (end > 0 && AUTOLINK.matches(inner)) {
                        nodes += Node.Done(Inline.Link(inner, null, listOf(Inline.Text(inner))))
                        i = end + 1
                    } else if (end > 0 && EMAIL.matches(inner)) {
                        nodes += Node.Done(Inline.Link("mailto:$inner", null, listOf(Inline.Text(inner))))
                        i = end + 1
                    } else {
                        appendText("<"); i++
                    }
                }
                c == '!' && i + 1 < n && text[i + 1] == '[' -> {
                    nodes += Node.Bracket(image = true); i += 2
                }
                c == '[' -> {
                    nodes += Node.Bracket(image = false); i++
                }
                c == ']' -> {
                    i = closeBracket(text, i, nodes)
                }
                c == '*' || c == '_' || c == '~' -> {
                    var run = 0
                    while (i + run < n && text[i + run] == c) run++
                    if (c == '~' && run > 2) {
                        appendText("~".repeat(run)); i += run
                    } else {
                        val before = if (i == 0) ' ' else text[i - 1]
                        val after = if (i + run >= n) ' ' else text[i + run]
                        val leftFlanking = !after.isWhitespace() &&
                            (!isPunct(after) || before.isWhitespace() || isPunct(before))
                        val rightFlanking = !before.isWhitespace() &&
                            (!isPunct(before) || after.isWhitespace() || isPunct(after))
                        val canOpen: Boolean
                        val canClose: Boolean
                        if (c == '_') {
                            canOpen = leftFlanking && (!rightFlanking || isPunct(before))
                            canClose = rightFlanking && (!leftFlanking || isPunct(after))
                        } else {
                            canOpen = leftFlanking
                            canClose = rightFlanking
                        }
                        nodes += Node.Delim(c, run, canOpen, canClose, run)
                        i += run
                    }
                }
                c == '\n' -> {
                    val last = nodes.lastOrNull()
                    var hard = false
                    if (last is Node.Txt) {
                        val sb = last.sb
                        var spaces = 0
                        while (spaces < sb.length && sb[sb.length - 1 - spaces] == ' ') spaces++
                        if (spaces >= 2) hard = true
                        sb.setLength(sb.length - spaces)
                    }
                    nodes += Node.Done(if (hard) Inline.HardBreak else Inline.SoftBreak)
                    i++
                    while (i < n && text[i] == ' ') i++
                }
                (c == 'h' || c == 'w') && startsBareUrl(text, i) -> {
                    var j = i
                    while (j < n && !text[j].isWhitespace() && text[j] != '<') j++
                    var url = text.substring(i, j)
                    while (url.isNotEmpty() && url.last() in ".,:;!?'\")*_~") {
                        if (url.last() == ')' && url.count { it == '(' } >= url.count { it == ')' }) break
                        url = url.dropLast(1)
                    }
                    val href = if (url.startsWith("www.")) "http://$url" else url
                    nodes += Node.Done(Inline.Link(href, null, listOf(Inline.Text(url))))
                    i += url.length
                }
                else -> {
                    val start = i
                    i++
                    while (i < n && text[i] !in SPECIAL && !(text[i] == 'h' || text[i] == 'w')) i++
                    appendText(text.substring(start, i))
                }
            }
        }
        processEmphasis(nodes, 0)
        return toInlines(nodes)
    }

    private const val SPECIAL = "\\`<![]*_~\n"
    private val AUTOLINK = Regex("[A-Za-z][A-Za-z0-9+.-]{1,31}:[^\\s<>]*")
    private val EMAIL = Regex("[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?(?:\\.[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?)*")

    private fun startsBareUrl(t: String, i: Int): Boolean {
        if (i > 0 && (t[i - 1].isLetterOrDigit() || t[i - 1] == '/')) return false
        return t.startsWith("https://", i) || t.startsWith("http://", i) ||
            (t.startsWith("www.", i) && i + 4 < t.length && t[i + 4].isLetterOrDigit())
    }

    private fun findBacktickRun(t: String, from: Int, len: Int): Int {
        var i = from
        while (i < t.length) {
            if (t[i] == '`') {
                var run = 0
                while (i + run < t.length && t[i + run] == '`') run++
                if (run == len) return i
                i += run
            } else i++
        }
        return -1
    }

    /** Handles a `]`: makes a link or image if a destination follows. Returns the next index. */
    private fun closeBracket(text: String, at: Int, nodes: ArrayList<Node>): Int {
        val openIdx = nodes.indexOfLast { it is Node.Bracket }
        if (openIdx < 0) {
            addText(nodes, "]"); return at + 1
        }
        val opener = nodes[openIdx] as Node.Bracket
        if (!opener.active) {
            nodes[openIdx] = Node.Txt(StringBuilder(if (opener.image) "![" else "["))
            addText(nodes, "]"); return at + 1
        }
        val dest = parseDestination(text, at + 1)
        if (dest == null) {
            nodes[openIdx] = Node.Txt(StringBuilder(if (opener.image) "![" else "["))
            addText(nodes, "]"); return at + 1
        }
        val inner = ArrayList(nodes.subList(openIdx + 1, nodes.size))
        processEmphasis(inner, 0)
        val children = toInlines(inner)
        while (nodes.size > openIdx) nodes.removeAt(nodes.size - 1)
        if (opener.image) {
            nodes += Node.Done(Inline.Image(dest.href, plainText(children), dest.title))
        } else {
            nodes += Node.Done(Inline.Link(dest.href, dest.title, children))
            // No links inside links: earlier openers can no longer make links.
            for (k in 0 until openIdx) {
                val b = nodes[k]
                if (b is Node.Bracket && !b.image) b.active = false
            }
        }
        return dest.end
    }

    private fun addText(nodes: ArrayList<Node>, s: String) {
        val last = nodes.lastOrNull()
        if (last is Node.Txt) last.sb.append(s) else nodes += Node.Txt(StringBuilder(s))
    }

    private class Dest(val href: String, val title: String?, val end: Int)

    /** Parses `(destination "title")` starting at [from]; null if there isn't one. */
    private fun parseDestination(t: String, from: Int): Dest? {
        if (from >= t.length || t[from] != '(') return null
        var i = from + 1
        while (i < t.length && t[i].isWhitespace()) i++
        val href: String
        if (i < t.length && t[i] == '<') {
            val end = t.indexOf('>', i + 1)
            if (end < 0 || t.substring(i + 1, end).contains('\n')) return null
            href = t.substring(i + 1, end)
            i = end + 1
        } else {
            val start = i
            var depth = 0
            while (i < t.length) {
                val c = t[i]
                if (c == '\\' && i + 1 < t.length) { i += 2; continue }
                if (c.isWhitespace()) break
                if (c == '(') depth++
                if (c == ')') { if (depth == 0) break; depth-- }
                i++
            }
            href = unescape(t.substring(start, i))
        }
        while (i < t.length && t[i].isWhitespace()) i++
        var title: String? = null
        if (i < t.length && (t[i] == '"' || t[i] == '\'' || t[i] == '(')) {
            val close = if (t[i] == '(') ')' else t[i]
            val start = i + 1
            var j = start
            while (j < t.length && t[j] != close) { if (t[j] == '\\') j++; j++ }
            if (j >= t.length) return null
            title = unescape(t.substring(start, j))
            i = j + 1
            while (i < t.length && t[i].isWhitespace()) i++
        }
        if (i >= t.length || t[i] != ')') return null
        return Dest(href, title, i + 1)
    }

    private fun unescape(s: String): String {
        val sb = StringBuilder()
        var i = 0
        while (i < s.length) {
            if (s[i] == '\\' && i + 1 < s.length && s[i + 1] in PUNCT) { sb.append(s[i + 1]); i += 2 } else sb.append(s[i++])
        }
        return sb.toString()
    }

    /** CommonMark's "process emphasis", on [nodes] from index [bottom]. */
    private fun processEmphasis(nodes: ArrayList<Node>, bottom: Int) {
        var c = bottom
        while (c < nodes.size) {
            val closer = nodes[c]
            if (closer !is Node.Delim || !closer.canClose) { c++; continue }
            var o = c - 1
            var found = -1
            while (o >= bottom) {
                val op = nodes[o]
                if (op is Node.Delim && op.ch == closer.ch && op.canOpen && op.count > 0) {
                    val ok = when (closer.ch) {
                        '~' -> op.count == closer.count
                        else -> !((op.canClose || closer.canOpen) &&
                            (op.orig + closer.orig) % 3 == 0 &&
                            !(op.orig % 3 == 0 && closer.orig % 3 == 0))
                    }
                    if (ok) { found = o; break }
                }
                o--
            }
            if (found < 0) { c++; continue }
            val opener = nodes[found] as Node.Delim
            val use = when {
                closer.ch == '~' -> closer.count
                opener.count >= 2 && closer.count >= 2 -> 2
                else -> 1
            }
            val inner = ArrayList(nodes.subList(found + 1, c))
            val children = toInlines(inner)
            val wrapped: Inline = when {
                closer.ch == '~' -> Inline.Strike(children)
                use == 2 -> Inline.Strong(children)
                else -> Inline.Emph(children)
            }
            // Replace everything between opener and closer with the new node.
            for (k in c - 1 downTo found + 1) nodes.removeAt(k)
            nodes.add(found + 1, Node.Done(wrapped))
            opener.count -= use
            val closerIdx = found + 2
            closer.count -= use
            if (opener.count == 0) {
                nodes.removeAt(found)
                c = closerIdx - 1
            } else {
                c = closerIdx
            }
            if (closer.count == 0) {
                nodes.removeAt(c)
            }
            // Continue looking for closers from the current position.
        }
    }

    private fun toInlines(nodes: List<Node>): List<Inline> {
        val out = ArrayList<Inline>()
        val sb = StringBuilder()
        fun flush() { if (sb.isNotEmpty()) { out += Inline.Text(sb.toString()); sb.clear() } }
        for (nd in nodes) {
            when (nd) {
                is Node.Txt -> sb.append(nd.sb)
                is Node.Delim -> sb.append(nd.ch.toString().repeat(nd.count))
                is Node.Bracket -> sb.append(if (nd.image) "![" else "[")
                is Node.Done -> { flush(); out += nd.inline }
            }
        }
        flush()
        return out
    }

    /** The plain text of [inlines] (for image alt text, outlines and search). */
    fun plainText(inlines: List<Inline>): String = buildString {
        for (x in inlines) when (x) {
            is Inline.Text -> append(x.text)
            is Inline.Code -> append(x.text)
            is Inline.Emph -> append(plainText(x.children))
            is Inline.Strong -> append(plainText(x.children))
            is Inline.Strike -> append(plainText(x.children))
            is Inline.Link -> append(plainText(x.children))
            is Inline.Image -> append(x.alt)
            Inline.SoftBreak -> append(' ')
            Inline.HardBreak -> append(' ')
        }
    }
}
