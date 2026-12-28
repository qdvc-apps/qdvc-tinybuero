package qdvc.tinybuero.android.app.core

/** A free-placed box on a card (GLIDEDECK.md §3.3). */
data class CardBox(
    val x: Int, val y: Int, val w: Int, val h: Int,
    val anchor: String, val align: String, val style: String,
    val blocks: List<MdBlock>,
)

/**
 * One card of a glidedeck (GLIDEDECK.md §2): from its `::card` line up to the
 * next one. [directive] is null for content before the first `::card`.
 */
data class Card(
    val index: Int,
    val directive: DirectiveLine?,
    /** Document lines [startLine, endLine) of the whole card, including its `::card` line. */
    val startLine: Int,
    val endLine: Int,
    /** Indexes into [ParsedDoc.blocks] of the card's flow content. */
    val flow: List<Int>,
    val boxes: List<CardBox>,
    val notes: List<MdBlock>?,
) {
    val layout: String get() = directive?.attr("layout") ?: "content"
    val background: String get() = directive?.attr("background") ?: "surface"
    val id: String? get() = directive?.attr("id")

    /** Whether this card shows its number, when the deck shows numbers. */
    val showsNumber: Boolean
        get() = when (directive?.attr("number")) {
            "true" -> true
            "false" -> false
            else -> layout != "title"
        }
}

object Glidedeck {

    const val DESIGN_W = 360
    const val DESIGN_H = 640
    val LAYOUTS = listOf("title", "content", "statement", "hero", "blank")

    /** The deck's cards. */
    fun cards(doc: ParsedDoc): List<Card> {
        val cards = ArrayList<Card>()
        val body = doc.frontMatter.bodyStartLine
        val bodyEnd = doc.source.lines.size
        // Positions of the card lines, as indexes into doc.blocks.
        val starts = doc.blocks.indices.filter { i ->
            (doc.blocks[i].block as? MdBlock.Leaf)?.directive?.name == "card"
        }
        val hasLeadingContent = doc.blocks.isNotEmpty() && (starts.isEmpty() || starts[0] > 0)
        val groups = ArrayList<Pair<Int?, IntRange>>() // (card line block index, block index range of content)
        if (hasLeadingContent) {
            val end = if (starts.isEmpty()) doc.blocks.size else starts[0]
            groups += null to (0 until end)
        }
        starts.forEachIndexed { k, s ->
            val end = if (k + 1 < starts.size) starts[k + 1] else doc.blocks.size
            groups += s to (s + 1 until end)
        }
        groups.forEachIndexed { k, (cardIdx, range) ->
            val directive = cardIdx?.let { (doc.blocks[it].block as MdBlock.Leaf).directive }
            val startLine = if (cardIdx != null) doc.blocks[cardIdx].startLine else body
            val endLine = if (k + 1 < groups.size) {
                val next = groups[k + 1].first!!
                doc.blocks[next].startLine
            } else bodyEnd
            val flow = ArrayList<Int>()
            val boxes = ArrayList<CardBox>()
            var notes: List<MdBlock>? = null
            for (bi in range) {
                val blk = doc.blocks[bi].block
                if (blk is MdBlock.Container && blk.directive.name == "box") {
                    val d = blk.directive
                    boxes += CardBox(
                        x = d.intAttr("x") ?: 0, y = d.intAttr("y") ?: 0,
                        w = d.intAttr("w") ?: DESIGN_W, h = d.intAttr("h") ?: 100,
                        anchor = d.attr("anchor") ?: "top",
                        align = d.attr("align") ?: "left",
                        style = d.attr("style") ?: "plain",
                        blocks = MarkdownBlocks.parse(blk.content).map { it.block },
                    )
                } else if (blk is MdBlock.Container && blk.directive.name == "notes") {
                    notes = MarkdownBlocks.parse(blk.content).map { it.block }
                } else if (blk is MdBlock.Container && blk.directive.name == "attachment") {
                    // Not part of this format any more; preserved, not shown.
                } else {
                    flow += bi
                }
            }
            cards += Card(k, directive, startLine, endLine, flow, boxes, notes)
        }
        return cards
    }

    /** A card's title for outlines: its first heading, else its first line of text. */
    fun cardTitle(doc: ParsedDoc, card: Card): String? {
        for (i in card.flow) {
            when (val b = doc.blocks[i].block) {
                is MdBlock.Heading -> return MarkdownInline.plainText(MarkdownInline.parse(b.text))
                is MdBlock.Paragraph -> return MarkdownInline.plainText(MarkdownInline.parse(b.text)).take(80)
                else -> Unit
            }
        }
        return null
    }

    /** `card-numbers`: none, number or number-of-total. */
    fun cardNumbers(doc: ParsedDoc): String = when (doc.frontMatter.string("card-numbers")) {
        "number" -> "number"
        "number-of-total" -> "number-of-total"
        else -> "none"
    }

    /** `glide`: horizontal (default) or vertical. */
    fun glideVertical(doc: ParsedDoc): Boolean = doc.frontMatter.string("glide") == "vertical"

    /** The card's content (everything after its `::card` line) as the editor shows it. */
    fun bodyEditText(doc: ParsedDoc, card: Card): String {
        val from = if (card.directive != null) card.startLine + 1 else card.startLine
        return SourceText.toLf(doc.source.slice(from, card.endLine)).trim('\n')
    }

    private fun chunk(directiveLine: String?, body: String, le: String): String {
        val b = SourceText.withEnding(SourceText.toLf(body).trim('\n'), le)
        val sb = StringBuilder()
        if (directiveLine != null) sb.append(directiveLine).append(le)
        if (b.isNotEmpty()) {
            if (directiveLine != null) sb.append(le)
            sb.append(b).append(le)
        }
        sb.append(le)
        return sb.toString()
    }

    private fun originalDirectiveLine(doc: ParsedDoc, card: Card): String? =
        if (card.directive != null) doc.source.lines[card.startLine] else null

    /** Replaces a card's content, keeping its `::card` line exactly as it was. */
    fun replaceBody(doc: ParsedDoc, card: Card, body: String): String {
        val src = doc.source
        val le = src.lineEnding
        val c = chunk(originalDirectiveLine(doc, card), body, le)
        return spliceCard(doc, card, c)
    }

    /** Rewrites a card's `::card` line with [attrs] (adding one to an implicit first card). */
    fun replaceDirective(doc: ParsedDoc, card: Card, attrs: List<Attr>): String {
        val line = Directives.format(DirectiveLine(2, "card", null, attrs))
        val src = doc.source
        val text = src.text
        return if (card.directive != null) {
            val from = src.offsetOf(card.startLine)
            val to = src.offsetOf(card.startLine + 1)
            val hadEnding = to > from + src.lines[card.startLine].length
            text.substring(0, from) + line + (if (hadEnding) src.lineEnding else "") + text.substring(to)
        } else {
            val at = src.offsetOf(card.startLine)
            text.substring(0, at) + line + src.lineEnding + src.lineEnding + text.substring(at)
        }
    }

    private fun spliceCard(doc: ParsedDoc, card: Card, chunk: String): String {
        val src = doc.source
        var text = src.text
        val from = src.offsetOf(card.startLine)
        val to = src.offsetOf(card.endLine)
        var c = chunk
        // The last card ends the file: end with exactly one line ending.
        if (card.endLine >= src.lines.size) c = c.trimEnd('\n', '\r') + src.lineEnding
        text = text.substring(0, from) + c + text.substring(to)
        return text
    }

    /** Inserts a new card after card [index] (-1: first). */
    fun insertAfter(doc: ParsedDoc, cards: List<Card>, index: Int, layout: String, body: String): String {
        val src = doc.source
        val le = src.lineEnding
        val text = src.text
        val c = chunk(Directives.format(DirectiveLine(2, "card", null, listOf(Attr("layout", layout)))), body, le)
        if (cards.isEmpty()) {
            val base = text.trimEnd('\n', '\r')
            return if (base.isEmpty()) c.trimEnd('\n', '\r') + le else base + le + le + c.trimEnd('\n', '\r') + le
        }
        if (index < 0) {
            val at = src.offsetOf(cards[0].startLine)
            return text.substring(0, at) + c + text.substring(at)
        }
        val card = cards[index]
        val at = src.offsetOf(card.endLine)
        return if (card.endLine >= src.lines.size) {
            text.trimEnd('\n', '\r') + le + le + c.trimEnd('\n', '\r') + le
        } else {
            text.substring(0, at) + c + text.substring(at)
        }
    }

    /** Deletes card [index]. */
    fun delete(doc: ParsedDoc, cards: List<Card>, index: Int): String {
        val src = doc.source
        val card = cards[index]
        val text = src.text
        val result = text.substring(0, src.offsetOf(card.startLine)) + text.substring(src.offsetOf(card.endLine))
        return if (index == cards.size - 1) result.trimEnd('\n', '\r') + src.lineEnding else result
    }

    /** Swaps card [index] with its neighbour ([delta] -1 or +1). */
    fun move(doc: ParsedDoc, cards: List<Card>, index: Int, delta: Int): String {
        val other = index + delta
        if (other < 0 || other >= cards.size) return doc.text
        val (a, b) = if (delta < 0) other to index else index to other
        val ca = cards[a]
        val cb = cards[b]
        if (ca.directive == null || cb.directive == null) return doc.text // an implicit first card stays first
        val src = doc.source
        val le = src.lineEnding
        fun chunkOf(c: Card) = src.slice(c.startLine, c.endLine).trimEnd('\n', '\r') + le + le
        val text = src.text
        val result = text.substring(0, src.offsetOf(ca.startLine)) + chunkOf(cb) + chunkOf(ca) +
            text.substring(src.offsetOf(cb.endLine))
        return if (cb.endLine >= src.lines.size) result.trimEnd('\n', '\r') + le else result
    }
}
