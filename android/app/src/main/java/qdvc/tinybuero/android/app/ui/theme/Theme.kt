package qdvc.tinybuero.android.app.ui.theme

import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.material3.ColorScheme
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Typography
import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.runtime.Immutable
import androidx.compose.runtime.staticCompositionLocalOf
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.lerp
import qdvc.tinybuero.android.app.core.DocKind
import qdvc.tinybuero.android.app.data.ThemeMode

/** The brand palette (branding/palette.json). */
object Brand {
    val Ink = Color(0xFF180052)
    val InkLight = Color(0xFF4A2BA6)
    val InkOnDark = Color(0xFF9C86F0)
    val Paper = Color(0xFFFFFDF8)

    val Sky = Color(0xFF0B9BE0)
    val SkyLighter = Color(0xFFD6EFFC)
    val SkyOnDark = Color(0xFF4CC2FF)

    val Crimson = Color(0xFFDC143C)
    val CrimsonLighter = Color(0xFFFCDDE3)
    val CrimsonOnDark = Color(0xFFFF5C7A)

    val Sun = Color(0xFFFFC94D)
}

/** Colours that Material's scheme has no slot for. */
@Immutable
data class TinyColors(
    val dark: Boolean,
    val text: Color,
    val muted: Color,
    val codeBackground: Color,
    val tableHeader: Color,
    val rule: Color,
    /** Alerts (COMMON §4.1): note, tip, important, warning, caution. */
    val note: Color, val tip: Color, val important: Color, val warning: Color, val caution: Color,
) {
    /** The colour of a document type: sky blue, crimson or navy-violet. */
    fun typeColour(kind: DocKind): Color = when (kind.shownAs) {
        DocKind.GLIDEDECK -> if (dark) Brand.CrimsonOnDark else Brand.Crimson
        DocKind.FLIPFILE -> if (dark) Brand.InkOnDark else Brand.Ink
        else -> if (dark) Brand.SkyOnDark else Brand.Sky
    }

    /** The top bar colour while editing: the type's own colour, strong in both modes. */
    fun editBar(kind: DocKind): Color = when (kind.shownAs) {
        DocKind.GLIDEDECK -> Brand.Crimson
        DocKind.FLIPFILE -> Brand.InkLight
        else -> Color(0xFF0877B3)
    }
}

val LocalTinyColors = staticCompositionLocalOf {
    lightTiny()
}

private fun lightTiny() = TinyColors(
    dark = false,
    text = Color(0xFF1C1A2E),
    muted = Color(0xFF5E5A72),
    codeBackground = Color(0xFFF2EFE8),
    tableHeader = Color(0xFFF2EFE8),
    rule = Color(0xFFDDD7CC),
    note = Brand.Sky, tip = Color(0xFF1A8F5A), important = Brand.InkLight,
    warning = Color(0xFFB8860B), caution = Brand.Crimson,
)

private fun darkTiny() = TinyColors(
    dark = true,
    text = Color(0xFFECE9F5),
    muted = Color(0xFFB3AEC6),
    codeBackground = Color(0xFF221F2E),
    tableHeader = Color(0xFF221F2E),
    rule = Color(0xFF3A3650),
    note = Brand.SkyOnDark, tip = Color(0xFF4CC38A), important = Brand.InkOnDark,
    warning = Color(0xFFE6B84D), caution = Brand.CrimsonOnDark,
)

private fun scheme(dark: Boolean): ColorScheme {
    val base = if (dark) {
        darkColorScheme(
            primary = Brand.InkOnDark,
            onPrimary = Color(0xFF12003A),
            secondary = Brand.SkyOnDark,
            onSecondary = Color(0xFF00243A),
            background = Color(0xFF14121C),
            surface = Color(0xFF14121C),
            surfaceVariant = Color(0xFF2A2638),
            onBackground = Color(0xFFECE9F5),
            onSurface = Color(0xFFECE9F5),
            onSurfaceVariant = Color(0xFFB3AEC6),
            outline = Color(0xFF4A4560),
            error = Brand.CrimsonOnDark,
        )
    } else {
        lightColorScheme(
            primary = Brand.Ink,
            onPrimary = Color.White,
            secondary = Brand.Sky,
            onSecondary = Color.White,
            background = Brand.Paper,
            surface = Brand.Paper,
            surfaceVariant = Color(0xFFF1EDE6),
            onBackground = Color(0xFF1C1A2E),
            onSurface = Color(0xFF1C1A2E),
            onSurfaceVariant = Color(0xFF5E5A72),
            outline = Color(0xFFCFC9BE),
            error = Brand.Crimson,
        )
    }
    // Material 3 also reads the container roles (dialogs, menus, the bar's
    // selection pill); derive them from this palette so nothing falls back to
    // the baseline purple (as in QDVC Alias Queue).
    val s = base.surface
    val v = base.surfaceVariant
    return base.copy(
        surfaceTint = base.primary,
        surfaceContainerLowest = s,
        surfaceContainerLow = lerp(s, v, 0.25f),
        surfaceContainer = lerp(s, v, 0.45f),
        surfaceContainerHigh = lerp(s, v, 0.65f),
        surfaceContainerHighest = v,
        outlineVariant = lerp(s, base.outline, 0.6f),
        primaryContainer = lerp(s, base.primary, 0.18f),
        onPrimaryContainer = base.onSurface,
        secondaryContainer = lerp(s, base.primary, 0.16f),
        onSecondaryContainer = base.onSurface,
    )
}

@Composable
fun resolveDark(mode: ThemeMode): Boolean = when (mode) {
    ThemeMode.AUTOMATIC -> isSystemInDarkTheme()
    ThemeMode.LIGHT -> false
    ThemeMode.DARK -> true
}

/**
 * The app theme. System-bar handling is deliberately not here: from Android 15
 * the window colours are ignored, so MainActivity sets transparent bar styles
 * and the app's own bars supply the colour (Cursed Knowledge: "From Android 15,
 * match the navigation bar by turning its scrim off").
 */
@Composable
fun TinyBueroTheme(dark: Boolean, content: @Composable () -> Unit) {
    androidx.compose.runtime.CompositionLocalProvider(
        LocalTinyColors provides if (dark) darkTiny() else lightTiny(),
    ) {
        MaterialTheme(colorScheme = scheme(dark), typography = Typography(), content = content)
    }
}
