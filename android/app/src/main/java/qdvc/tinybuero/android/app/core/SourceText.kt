package qdvc.tinybuero.android.app.core

/**
 * A document's text, split into lines that remember where they start, so any
 * range of whole lines can be reproduced byte for byte, line endings included
 * (COMMON §6.2: untouched blocks keep their source).
 *
 * Lines are split on CRLF, LF or a lone CR. A final line ending does not
 * produce an extra empty line.
 */
class SourceText(val text: String) {

    /** Each line's content, without its line ending. */
    val lines: List<String>

    /** Offset of each line's first character; `starts[lines.size] == text.length`. */
    private val starts: IntArray

    /** The file's own line ending, used for anything written into it. */
    val lineEnding: String

    init {
        val content = ArrayList<String>()
        val begin = ArrayList<Int>()
        var crlf = 0
        var lf = 0
        var cr = 0
        var i = 0
        var lineStart = 0
        while (i < text.length) {
            val c = text[i]
            if (c == '\r' || c == '\n') {
                content += text.substring(lineStart, i)
                begin += lineStart
                if (c == '\r' && i + 1 < text.length && text[i + 1] == '\n') {
                    crlf++
                    i += 2
                } else {
                    if (c == '\n') lf++ else cr++
                    i += 1
                }
                lineStart = i
            } else {
                i++
            }
        }
        if (lineStart < text.length) {
            content += text.substring(lineStart)
            begin += lineStart
        }
        lines = content
        starts = IntArray(begin.size + 1)
        begin.forEachIndexed { k, v -> starts[k] = v }
        starts[begin.size] = text.length
        lineEnding = when {
            crlf > lf && crlf >= cr -> "\r\n"
            cr > lf && cr > crlf -> "\r"
            else -> "\n"
        }
    }

    /** Character offset where line [index] starts (`lines.size` gives the end). */
    fun offsetOf(index: Int): Int = starts[index.coerceIn(0, lines.size)]

    /** The exact text of lines [from] until [to] (exclusive), with their endings. */
    fun slice(from: Int, to: Int): String = text.substring(offsetOf(from), offsetOf(to))

    /** Whether the text ends with a line ending. */
    val endsWithNewline: Boolean
        get() = text.endsWith("\n") || text.endsWith("\r")

    companion object {
        /** Converts the editor's `\n` line breaks to [lineEnding]. */
        fun withEnding(s: String, lineEnding: String): String =
            if (lineEnding == "\n") s else s.replace("\n", lineEnding)

        /** Normalises any line endings to `\n` (for showing text in an editor). */
        fun toLf(s: String): String = s.replace("\r\n", "\n").replace('\r', '\n')
    }
}

/** Decoding and encoding of document bytes (COMMON §1). */
object TextCodec {
    private const val BOM = '\uFEFF'

    /** UTF-8 bytes to text, dropping a byte-order mark if there is one. */
    fun decode(bytes: ByteArray): String {
        val s = String(bytes, Charsets.UTF_8)
        return if (s.isNotEmpty() && s[0] == BOM) s.substring(1) else s
    }

    /** Text to UTF-8 bytes. Writers never add a byte-order mark. */
    fun encode(text: String): ByteArray = text.toByteArray(Charsets.UTF_8)
}
