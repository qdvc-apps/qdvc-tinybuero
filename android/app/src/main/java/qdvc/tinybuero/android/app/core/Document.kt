package qdvc.tinybuero.android.app.core

/** The kinds of file TinyBüro opens, by extension. */
enum class DocKind(val extension: String, val editable: Boolean) {
    LONGPAGE("longpage", true),
    GLIDEDECK("glidedeck", true),
    FLIPFILE("flipfile", true),
    /** A plain Markdown file, shown as a longpage (LONGPAGE.md §1). */
    MARKDOWN("md", true),
    /** A plain CSV file, shown read-only as a flipfile (FLIPFILE.md §5). */
    CSV("csv", false);

    /** The type whose viewer shows this kind. */
    val shownAs: DocKind
        get() = when (this) {
            MARKDOWN -> LONGPAGE
            CSV -> FLIPFILE
            else -> this
        }

    companion object {
        fun fromName(name: String): DocKind? {
            val lower = name.lowercase()
            return when {
                lower.endsWith(".longpage") -> LONGPAGE
                lower.endsWith(".glidedeck") -> GLIDEDECK
                lower.endsWith(".flipfile") -> FLIPFILE
                lower.endsWith(".md") || lower.endsWith(".markdown") -> MARKDOWN
                lower.endsWith(".csv") -> CSV
                else -> null
            }
        }

        /** The image sidecar's file name for a document (COMMON §9.2). */
        fun sidecarName(documentName: String): String = "$documentName-images"
    }
}

/** A top-level block of a document body, with its line range in the whole file. */
data class TopBlock(val block: MdBlock, val startLine: Int, val endLine: Int)

/**
 * A parsed document: its source text, front matter and top-level blocks. The
 * text is the model: every edit produces new text, which is parsed again, so
 * anything the user didn't touch keeps its exact bytes (COMMON §6.2).
 */
class ParsedDoc(val source: SourceText, val frontMatter: FrontMatter, val blocks: List<TopBlock>) {

    val text: String get() = source.text

    /** The document's title: front matter, else the first level-1 heading. */
    fun title(): String? = frontMatter.string("title")
        ?: blocks.firstNotNullOfOrNull { (it.block as? MdBlock.Heading)?.takeIf { h -> h.level == 1 }?.text }
            ?.let { MarkdownInline.plainText(MarkdownInline.parse(it)) }

    /** The `font` key: sans (default), serif or mono (COMMON §3). */
    fun font(): String = when (frontMatter.string("font")) {
        "serif" -> "serif"
        "mono" -> "mono"
        else -> "sans"
    }

    /** The exact source of a block, line endings included. */
    fun blockSource(index: Int): String = blocks[index].let { source.slice(it.startLine, it.endLine) }

    /** A block's source as the editor shows it: `\n` line breaks, no trailing break. */
    fun blockEditText(index: Int): String = SourceText.toLf(blockSource(index)).trimEnd('\n')

    companion object {
        fun parse(text: String): ParsedDoc {
            val src = SourceText(text)
            val fm = FrontMatter.parse(src)
            val start = fm.bodyStartLine
            val body = src.lines.subList(start, src.lines.size)
            val blocks = MarkdownBlocks.parse(body, directives = true).map {
                TopBlock(it.block, it.startLine + start, it.endLine + start)
            }
            return ParsedDoc(src, fm, blocks)
        }
    }
}

/**
 * Edits on a document's text, block by block. Each returns the new text.
 * Blocks the edit doesn't touch, and the blank lines between them, are
 * carried over unchanged.
 */
object BlockEdits {

    /** Editor text (`\n` breaks) ready to go into the file: file line endings, one trailing break. */
    private fun prepare(markdown: String, le: String): String {
        val t = SourceText.toLf(markdown).trimEnd('\n', ' ', '\t').trimStart('\n')
        return SourceText.withEnding(t, le) + le
    }

    /** Replaces block [index] with [markdown]; blank [markdown] deletes it. */
    fun replace(doc: ParsedDoc, index: Int, markdown: String): String {
        if (markdown.isBlank()) return delete(doc, index)
        val b = doc.blocks[index]
        val src = doc.source
        val le = src.lineEnding
        val from = src.offsetOf(b.startLine)
        val to = src.offsetOf(b.endLine)
        return src.text.substring(0, from) + prepare(markdown, le) + src.text.substring(to)
    }

    /**
     * Inserts [markdown] as a new block after block [index] (-1: before the
     * first block), separated from its neighbours by blank lines.
     */
    fun insertAfter(doc: ParsedDoc, index: Int, markdown: String): String {
        val src = doc.source
        val le = src.lineEnding
        val text = src.text
        val block = prepare(markdown, le)
        if (doc.blocks.isEmpty()) {
            // Only front matter (or nothing) so far: one blank line, then the block.
            val base = (if (text.isEmpty() || src.endsWithNewline) text else text + le).trimEnd('\n', '\r')
            return if (base.isEmpty()) block else base + le + le + block
        }
        if (index < 0) {
            val at = src.offsetOf(doc.blocks[0].startLine)
            return text.substring(0, at) + block + le + text.substring(at)
        }
        val b = doc.blocks[index]
        var at = src.offsetOf(b.endLine)
        var prefix = le
        if (b.endLine == src.lines.size && !src.endsWithNewline) {
            // The block ends the file without a line ending.
            at = text.length
            prefix = le + le
        }
        val nextLineBlank = b.endLine >= src.lines.size || src.lines[b.endLine].isBlank()
        val suffix = if (nextLineBlank) "" else le
        return text.substring(0, at) + prefix + block + suffix + text.substring(at)
    }

    /** Deletes block [index] and the blank lines that separated it. */
    fun delete(doc: ParsedDoc, index: Int): String {
        val src = doc.source
        val text = src.text
        val b = doc.blocks[index]
        return if (index + 1 < doc.blocks.size) {
            text.substring(0, src.offsetOf(b.startLine)) + text.substring(src.offsetOf(doc.blocks[index + 1].startLine))
        } else if (index > 0) {
            val prev = doc.blocks[index - 1]
            text.substring(0, src.offsetOf(prev.endLine)) + text.substring(src.offsetOf(b.endLine))
        } else {
            text.substring(0, src.offsetOf(b.startLine)) + text.substring(src.offsetOf(b.endLine))
        }
    }

    /** Swaps block [index] with its neighbour ([delta] = -1 up, +1 down). */
    fun move(doc: ParsedDoc, index: Int, delta: Int): String {
        val other = index + delta
        if (other < 0 || other >= doc.blocks.size) return doc.text
        val (a, b) = if (delta < 0) other to index else index to other
        val src = doc.source
        val le = src.lineEnding
        val text = src.text
        fun body(i: Int): String {
            val s = doc.blockSource(i)
            return if (s.endsWith("\n") || s.endsWith("\r")) s else s + le
        }
        val ba = doc.blocks[a]
        val bb = doc.blocks[b]
        val result = text.substring(0, src.offsetOf(ba.startLine)) + body(b) +
            text.substring(src.offsetOf(ba.endLine), src.offsetOf(bb.startLine)) + body(a) +
            text.substring(src.offsetOf(bb.endLine))
        return result
    }
}
