package qdvc.tinybuero.android.app.ui.document

import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.offset
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.clipToBounds
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.luminance
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.sp
import qdvc.tinybuero.android.app.core.Card
import qdvc.tinybuero.android.app.core.CardBox
import qdvc.tinybuero.android.app.core.Glidedeck
import qdvc.tinybuero.android.app.core.ParsedDoc
import qdvc.tinybuero.android.app.core.Sidecar
import qdvc.tinybuero.android.app.ui.render.ImageCache
import qdvc.tinybuero.android.app.ui.render.MdBlocks
import qdvc.tinybuero.android.app.ui.render.RenderContext
import qdvc.tinybuero.android.app.ui.render.RenderStyle
import qdvc.tinybuero.android.app.ui.render.rememberImage
import qdvc.tinybuero.android.app.ui.theme.Brand
import qdvc.tinybuero.android.app.ui.theme.TinyColors

/** A background value (theme token, `#RRGGBB` or an image) as a colour, if it is one. */
private fun tokenColour(value: String, colors: TinyColors): Color? = when (value) {
    "surface" -> if (colors.dark) Color(0xFF1E1B29) else Color.White
    "surface-alt" -> if (colors.dark) Color(0xFF2A2638) else Color(0xFFF3F1F8)
    "accent" -> Brand.Crimson
    "accent-soft" -> if (colors.dark) Color(0xFF4A1622) else Brand.CrimsonLighter
    "inverse" -> if (colors.dark) Color(0xFFECE9F5) else Brand.Ink
    else -> if (value.length == 7 && value.startsWith("#")) {
        value.substring(1).toLongOrNull(16)?.let { Color(0xFF000000 or it) }
    } else null
}

private fun textOn(bg: Color): Color = if (bg.luminance() > 0.45f) Color(0xFF1C1A2E) else Color.White

/**
 * One glidedeck card (GLIDEDECK.md §3). The 360 × 640 design area is always
 * fully visible: on a taller box the extra height is bleed, and boxes move
 * with their anchor; on a wider box the design area is centred.
 */
@Composable
fun CardView(
    doc: ParsedDoc,
    card: Card,
    number: Int,
    total: Int,
    numbers: String,
    font: FontFamily,
    colors: TinyColors,
    images: ImageCache,
    onLink: (String) -> Unit,
    modifier: Modifier = Modifier,
    rounded: Boolean = true,
) {
    BoxWithConstraints(modifier.clipToBounds()) {
        val corner = if (rounded) maxOf(maxWidth, maxHeight) * 0.02f else maxWidth * 0f
        Box(Modifier.fillMaxSize().clip(RoundedCornerShape(corner))) {
        val w = maxWidth
        val h = maxHeight
        val unit: Dp = if (h / w >= 16f / 9f) w / Glidedeck.DESIGN_W.toFloat() else h / Glidedeck.DESIGN_H.toFloat()
        val designW = unit * Glidedeck.DESIGN_W.toFloat()
        val designH = unit * Glidedeck.DESIGN_H.toFloat()
        val offX = (w - designW) / 2
        val extraH = h - designH
        val fontScale = LocalDensity.current.fontScale
        // One design unit in sp, ignoring the user's font size so cards keep their layout.
        val scale = unit.value / fontScale

        val bgValue = card.background
        val bgColour = tokenColour(bgValue, colors)
        val imageSrc = if (bgColour == null && Sidecar.entryOf(bgValue) != null) bgValue else null
        val bgImage = imageSrc?.let { rememberImage(images, it) }
        val baseBg = bgColour ?: if (colors.dark) Color(0xFF1E1B29) else Color.White
        val hero = card.layout == "hero"
        val fg = if (hero && imageSrc != null) Color.White else textOn(baseBg)

        Box(Modifier.fillMaxSize().background(baseBg))
        if (bgImage != null) {
            Image(bgImage, contentDescription = null, contentScale = ContentScale.Crop, modifier = Modifier.fillMaxSize())
        }
        if (hero) {
            Box(
                Modifier.fillMaxSize().background(
                    Brush.verticalGradient(0.45f to Color.Transparent, 1f to Color.Black.copy(alpha = 0.65f)),
                ),
            )
        }

        val (layoutScale, align) = when (card.layout) {
            "title" -> 1.35f to TextAlign.Center
            "statement" -> 1.8f to TextAlign.Center
            "hero" -> 1.1f to TextAlign.Start
            else -> 1f to TextAlign.Start
        }
        val style = RenderStyle(
            font = font, text = fg, muted = fg.copy(alpha = 0.75f),
            link = if (fg == Color.White) Color.White else Brand.Crimson,
            colors = colors, scale = scale * layoutScale, align = align,
        )
        val ctx = RenderContext(style, images, onLink)
        val flow = card.flow.map { doc.blocks[it].block }
        val pad = unit * 28f
        val flowModifier = Modifier.fillMaxWidth().padding(start = offX + pad, end = offX + pad)
        when (card.layout) {
            "title", "statement" -> Column(
                Modifier.fillMaxSize(),
                verticalArrangement = Arrangement.Center,
            ) { MdBlocks(flow, ctx, flowModifier) }
            "hero" -> Column(
                Modifier.fillMaxSize().padding(bottom = unit * 48f),
                verticalArrangement = Arrangement.Bottom,
            ) { MdBlocks(flow, ctx, flowModifier) }
            else -> Column(Modifier.fillMaxSize().padding(top = unit * 40f)) { MdBlocks(flow, ctx, flowModifier) }
        }

        for (b in card.boxes) BoxView(b, unit, offX, extraH, scale, font, colors, images, onLink, fg)

        if (numbers != "none" && card.showsNumber) {
            Text(
                if (numbers == "number-of-total") "$number / $total" else "$number",
                style = TextStyle(fontSize = (11f * scale).sp, color = fg.copy(alpha = 0.7f), fontWeight = FontWeight.Medium),
                modifier = Modifier.align(Alignment.BottomEnd).padding(end = offX + unit * 18f, bottom = unit * 14f),
            )
        }
        }
    }
}

@Composable
private fun BoxView(
    b: CardBox, unit: Dp, offX: Dp, extraH: Dp, scale: Float, font: FontFamily,
    colors: TinyColors, images: ImageCache, onLink: (String) -> Unit, cardText: Color,
) {
    val shift = when (b.anchor) {
        "middle" -> extraH / 2
        "bottom" -> extraH
        else -> unit * 0f
    }
    val bg: Color? = when (b.style) {
        "card" -> if (colors.dark) Color(0xFF2A2638) else Color.White
        "accent" -> Brand.Crimson
        "inverse" -> if (colors.dark) Color(0xFFECE9F5) else Brand.Ink
        else -> null
    }
    val fg = bg?.let { textOn(it) } ?: cardText
    val align = when (b.align) { "center" -> TextAlign.Center; "right" -> TextAlign.End; else -> TextAlign.Start }
    val ctx = RenderContext(
        RenderStyle(font, fg, fg.copy(alpha = 0.75f), if (fg == Color.White) Color.White else Brand.Crimson, colors, scale, align),
        images, onLink,
    )
    Box(
        Modifier
            .offset(x = offX + unit * b.x.toFloat(), y = unit * b.y.toFloat() + shift)
            .size(unit * b.w.toFloat(), unit * b.h.toFloat())
            .clip(RoundedCornerShape(unit * 14f))
            .then(if (bg != null) Modifier.background(bg) else Modifier)
            .padding(unit * 14f),
        contentAlignment = Alignment.CenterStart,
    ) {
        MdBlocks(b.blocks, ctx, Modifier.fillMaxWidth())
    }
}
