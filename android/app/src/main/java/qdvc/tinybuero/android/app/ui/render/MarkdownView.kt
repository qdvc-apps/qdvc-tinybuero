package qdvc.tinybuero.android.app.ui.render

import android.graphics.BitmapFactory
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.aspectRatio
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.CheckBox
import androidx.compose.material.icons.filled.CheckBoxOutlineBlank
import androidx.compose.material.icons.filled.Error
import androidx.compose.material.icons.filled.Image
import androidx.compose.material.icons.filled.Info
import androidx.compose.material.icons.filled.Lightbulb
import androidx.compose.material.icons.filled.Warning
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.Immutable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.produceState
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.ImageBitmap
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.text.AnnotatedString
import androidx.compose.ui.text.LinkAnnotation
import androidx.compose.ui.text.SpanStyle
import androidx.compose.ui.text.TextLinkStyles
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.buildAnnotatedString
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontStyle
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextDecoration
import androidx.compose.ui.text.withLink
import androidx.compose.ui.text.withStyle
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.TextUnit
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import qdvc.tinybuero.android.app.R
import qdvc.tinybuero.android.app.core.Align
import qdvc.tinybuero.android.app.core.Inline
import qdvc.tinybuero.android.app.core.MarkdownInline
import qdvc.tinybuero.android.app.core.MdBlock
import qdvc.tinybuero.android.app.core.Sidecar
import qdvc.tinybuero.android.app.ui.theme.TinyColors

/**
 * How Markdown is drawn. [scale] multiplies every size: 1 for a longpage, and
 * for a glidedeck card the size of one design unit, so text keeps its
 * proportion to the card on every screen (GLIDEDECK.md §3.1).
 */
@Immutable
data class RenderStyle(
    val font: FontFamily,
    val text: Color,
    val muted: Color,
    val link: Color,
    val colors: TinyColors,
    val scale: Float = 1f,
    /** Text alignment for paragraphs and headings (glidedeck statement and title cards centre). */
    val align: TextAlign = TextAlign.Start,
) {
    fun sp(v: Float): TextUnit = (v * scale).sp
    fun dp(v: Float): Dp = (v * scale).dp
}

/** Decodes sidecar images on demand, scaled down to what a phone needs. */
class ImageCache(private val images: Map<String, ByteArray>) {
    private val decoded = HashMap<String, ImageBitmap?>()

    @Synchronized
    fun get(src: String): ImageBitmap? {
        val entry = Sidecar.entryOf(src) ?: return null
        if (decoded.containsKey(entry)) return decoded[entry]
        val bytes = images[entry]
        val bmp = bytes?.let { decode(it) }
        decoded[entry] = bmp
        return bmp
    }

    private fun decode(bytes: ByteArray): ImageBitmap? {
        val bounds = BitmapFactory.Options().apply { inJustDecodeBounds = true }
        BitmapFactory.decodeByteArray(bytes, 0, bytes.size, bounds)
        if (bounds.outWidth <= 0) return null // SVG and anything else Android can't decode
        var sample = 1
        while (maxOf(bounds.outWidth, bounds.outHeight) / sample > 2048) sample *= 2
        val opts = BitmapFactory.Options().apply { inSampleSize = sample }
        return BitmapFactory.decodeByteArray(bytes, 0, bytes.size, opts)?.asImageBitmap()
    }
}

/** What a renderer needs besides the blocks: style, images and what links do. */
class RenderContext(
    val style: RenderStyle,
    val images: ImageCache,
    val onLink: (String) -> Unit,
)

@Composable
fun rememberImage(images: ImageCache, src: String): ImageBitmap? {
    val bmp by produceState<ImageBitmap?>(null, images, src) {
        value = withContext(Dispatchers.Default) { images.get(src) }
    }
    return bmp
}

/** Inline Markdown as an AnnotatedString with clickable links. */
fun inlineText(inlines: List<Inline>, ctx: RenderContext): AnnotatedString = buildAnnotatedString {
    appendInlines(inlines, ctx)
}

private fun AnnotatedString.Builder.appendInlines(list: List<Inline>, ctx: RenderContext) {
    val s = ctx.style
    for (x in list) {
        when (x) {
            is Inline.Text -> append(x.text)
            is Inline.Code -> withStyle(SpanStyle(fontFamily = FontFamily.Monospace, background = s.colors.codeBackground)) {
                append(x.text)
            }
            is Inline.Emph -> withStyle(SpanStyle(fontStyle = FontStyle.Italic)) { appendInlines(x.children, ctx) }
            is Inline.Strong -> withStyle(SpanStyle(fontWeight = FontWeight.Bold)) { appendInlines(x.children, ctx) }
            is Inline.Strike -> withStyle(SpanStyle(textDecoration = TextDecoration.LineThrough)) { appendInlines(x.children, ctx) }
            is Inline.Link -> {
                val href = x.href
                withLink(
                    LinkAnnotation.Clickable(
                        tag = href,
                        styles = TextLinkStyles(SpanStyle(color = s.link, textDecoration = TextDecoration.Underline)),
                        linkInteractionListener = { ctx.onLink(href) },
                    ),
                ) { appendInlines(x.children, ctx) }
            }
            is Inline.Image -> withStyle(SpanStyle(fontStyle = FontStyle.Italic, color = s.muted)) {
                append("[" + x.alt.ifEmpty { "image" } + "]")
            }
            Inline.SoftBreak -> append(' ')
            Inline.HardBreak -> append('\n')
        }
    }
}

private fun bodyStyle(s: RenderStyle) = TextStyle(
    fontFamily = s.font, fontSize = s.sp(16f), lineHeight = s.sp(24f), color = s.text, textAlign = s.align,
)

/** A column of blocks. */
@Composable
fun MdBlocks(blocks: List<MdBlock>, ctx: RenderContext, modifier: Modifier = Modifier, depth: Int = 0) {
    Column(modifier, verticalArrangement = Arrangement.spacedBy(ctx.style.dp(12f))) {
        for (b in blocks) MdBlockView(b, ctx, depth = depth)
    }
}

/** One block (COMMON §4; LONGPAGE.md §2). */
@Composable
fun MdBlockView(block: MdBlock, ctx: RenderContext, modifier: Modifier = Modifier, depth: Int = 0) {
    val s = ctx.style
    when (block) {
        is MdBlock.Heading -> {
            val size = when (block.level) { 1 -> 28f; 2 -> 23f; 3 -> 20f; 4 -> 17f; else -> 15f }
            Column(modifier) {
                Text(
                    inlineText(MarkdownInline.parse(block.text), ctx),
                    style = TextStyle(
                        fontFamily = s.font, fontSize = s.sp(size), lineHeight = s.sp(size * 1.25f),
                        fontWeight = if (block.level <= 2) FontWeight.Bold else FontWeight.SemiBold, color = s.text,
                        textAlign = s.align,
                    ),
                    modifier = Modifier.fillMaxWidth(),
                )
                if (block.level <= 2 && s.align == TextAlign.Start) {
                    HorizontalDivider(Modifier.padding(top = s.dp(6f)), color = s.colors.rule)
                }
            }
        }
        is MdBlock.Paragraph -> {
            val inl = MarkdownInline.parse(block.text)
            val figure = inl.singleOrNull() as? Inline.Image
            if (figure != null) Figure(figure, ctx, modifier)
            else Text(inlineText(inl, ctx), style = bodyStyle(s), modifier = modifier.fillMaxWidth())
        }
        MdBlock.ThematicBreak -> HorizontalDivider(modifier.padding(vertical = s.dp(8f)), color = s.colors.rule)
        is MdBlock.Code -> Box(
            modifier
                .fillMaxWidth()
                .clip(RoundedCornerShape(s.dp(8f)))
                .background(s.colors.codeBackground)
                .horizontalScroll(rememberScrollState())
                .padding(s.dp(12f)),
        ) {
            Text(
                block.code,
                softWrap = false,
                style = TextStyle(fontFamily = FontFamily.Monospace, fontSize = s.sp(14f), lineHeight = s.sp(20f), color = s.text),
            )
        }
        is MdBlock.Quote -> if (block.alert != null) Alert(block, ctx, modifier) else Row(modifier) {
            Box(Modifier.width(s.dp(4f)).height(s.dp(24f)).background(s.colors.rule))
            MdBlocks(block.children, ctx.copyWith(text = s.muted), Modifier.padding(start = s.dp(12f)), depth)
        }
        is MdBlock.ListBlock -> ListView(block, ctx, modifier, depth)
        is MdBlock.Table -> TableView(block, ctx, modifier)
        is MdBlock.Html -> Unsupported(stringResource(R.string.unsupported_html), block.raw, ctx, modifier)
        is MdBlock.Leaf -> Unsupported(stringResource(R.string.unsupported_block, block.directive.name), null, ctx, modifier)
        is MdBlock.Container -> Unsupported(
            stringResource(R.string.unsupported_block, block.directive.name),
            block.content.take(6).joinToString("\n"), ctx, modifier,
        )
    }
}

private fun RenderContext.copyWith(text: Color) = RenderContext(style.copy(text = text), images, onLink)

@Composable
private fun Figure(img: Inline.Image, ctx: RenderContext, modifier: Modifier) {
    val s = ctx.style
    val bmp = rememberImage(ctx.images, img.src)
    Column(modifier.fillMaxWidth(), horizontalAlignment = Alignment.CenterHorizontally) {
        if (bmp != null) {
            Image(
                bmp, contentDescription = img.alt,
                contentScale = ContentScale.FillWidth,
                modifier = Modifier.fillMaxWidth().aspectRatio(bmp.width.toFloat() / bmp.height.coerceAtLeast(1))
                    .clip(RoundedCornerShape(s.dp(6f))),
            )
        } else {
            Box(
                Modifier.fillMaxWidth().aspectRatio(16f / 9f).clip(RoundedCornerShape(s.dp(6f)))
                    .background(s.colors.codeBackground),
                contentAlignment = Alignment.Center,
            ) {
                Column(horizontalAlignment = Alignment.CenterHorizontally) {
                    Icon(Icons.Filled.Image, contentDescription = null, tint = s.muted)
                    Text(img.alt.ifEmpty { img.src }, style = TextStyle(fontSize = s.sp(13f), color = s.muted), textAlign = TextAlign.Center)
                }
            }
        }
        if (!img.title.isNullOrBlank()) {
            Text(
                img.title, textAlign = TextAlign.Center,
                style = TextStyle(fontFamily = s.font, fontSize = s.sp(13f), fontStyle = FontStyle.Italic, color = s.muted),
                modifier = Modifier.padding(top = s.dp(6f)),
            )
        }
    }
}

@Composable
private fun Alert(block: MdBlock.Quote, ctx: RenderContext, modifier: Modifier) {
    val s = ctx.style
    val (colour, icon, label) = when (block.alert) {
        "TIP" -> Triple(s.colors.tip, Icons.Filled.Lightbulb, R.string.alert_tip)
        "IMPORTANT" -> Triple(s.colors.important, Icons.Filled.Info, R.string.alert_important)
        "WARNING" -> Triple(s.colors.warning, Icons.Filled.Warning, R.string.alert_warning)
        "CAUTION" -> Triple(s.colors.caution, Icons.Filled.Error, R.string.alert_caution)
        else -> Triple(s.colors.note, Icons.Filled.Info, R.string.alert_note)
    }
    AlertBox(colour, icon, stringResource(label), modifier) {
        MdBlocks(block.children, ctx)
    }
}

@Composable
private fun AlertBox(colour: Color, icon: ImageVector, label: String, modifier: Modifier, content: @Composable () -> Unit) {
    Row(modifier.fillMaxWidth().clip(RoundedCornerShape(6.dp)).background(colour.copy(alpha = 0.10f))) {
        Box(Modifier.width(4.dp).height(56.dp).background(colour))
        Column(Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Icon(icon, contentDescription = null, tint = colour, modifier = Modifier.size(18.dp))
                Text(label, color = colour, fontWeight = FontWeight.SemiBold, modifier = Modifier.padding(start = 6.dp))
            }
            content()
        }
    }
}

@Composable
private fun ListView(block: MdBlock.ListBlock, ctx: RenderContext, modifier: Modifier, depth: Int) {
    val s = ctx.style
    Column(modifier, verticalArrangement = Arrangement.spacedBy(s.dp(if (block.tight) 4f else 10f))) {
        block.items.forEachIndexed { i, item ->
            Row {
                Box(Modifier.width(s.dp(if (block.ordered) 30f else 22f)).padding(top = s.dp(2f))) {
                    when {
                        item.task != null -> Icon(
                            if (item.task) Icons.Filled.CheckBox else Icons.Filled.CheckBoxOutlineBlank,
                            contentDescription = null,
                            tint = if (item.task) s.link else s.muted,
                            modifier = Modifier.size(s.dp(18f)),
                        )
                        block.ordered -> Text("${block.start + i}.", style = bodyStyle(s))
                        else -> Text(listOf("•", "◦", "▪")[depth % 3], style = bodyStyle(s))
                    }
                }
                MdBlocks(item.children, ctx, Modifier.weight(1f), depth + 1)
            }
        }
    }
}

@Composable
private fun TableView(block: MdBlock.Table, ctx: RenderContext, modifier: Modifier) {
    val s = ctx.style
    // Column widths from the longest cell, within limits: no intrinsic
    // measurement inside a horizontal scroll (Cursed Knowledge).
    val widths = block.header.indices.map { c ->
        val longest = (listOf(block.header[c]) + block.rows.map { it.getOrElse(c) { "" } }).maxOf { it.length }
        (longest * 8 + 24).coerceIn(72, 260).toFloat()
    }
    Box(modifier.fillMaxWidth().horizontalScroll(rememberScrollState())) {
        Column(Modifier.border(1.dp, s.colors.rule)) {
            Row(Modifier.background(s.colors.tableHeader)) {
                block.header.forEachIndexed { c, h -> Cell(h, widths[c], block.aligns.getOrElse(c) { Align.NONE }, ctx, header = true) }
            }
            for (row in block.rows) {
                HorizontalDivider(color = s.colors.rule)
                Row {
                    row.forEachIndexed { c, v -> Cell(v, widths[c], block.aligns.getOrElse(c) { Align.NONE }, ctx, header = false) }
                }
            }
        }
    }
}

@Composable
private fun Cell(text: String, width: Float, align: Align, ctx: RenderContext, header: Boolean) {
    val s = ctx.style
    Text(
        inlineText(MarkdownInline.parse(text), ctx),
        modifier = Modifier.width(s.dp(width)).padding(horizontal = s.dp(10f), vertical = s.dp(8f)),
        textAlign = when (align) { Align.RIGHT -> TextAlign.End; Align.CENTER -> TextAlign.Center; else -> TextAlign.Start },
        style = bodyStyle(s).copy(fontSize = s.sp(15f), fontWeight = if (header) FontWeight.SemiBold else FontWeight.Normal),
    )
}

@Composable
private fun Unsupported(label: String, raw: String?, ctx: RenderContext, modifier: Modifier) {
    val s = ctx.style
    Column(
        modifier.fillMaxWidth().clip(RoundedCornerShape(6.dp)).background(s.colors.codeBackground).padding(10.dp),
    ) {
        Text(label, style = TextStyle(fontSize = s.sp(13f), color = s.muted, fontWeight = FontWeight.SemiBold))
        if (!raw.isNullOrBlank()) {
            Text(raw, style = TextStyle(fontFamily = FontFamily.Monospace, fontSize = s.sp(12f), color = s.muted), maxLines = 6)
        }
    }
}
