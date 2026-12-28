package qdvc.tinybuero.android.app.ui.document

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.aspectRatio
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.pager.HorizontalPager
import androidx.compose.foundation.pager.PagerState
import androidx.compose.foundation.pager.VerticalPager
import androidx.compose.foundation.pager.rememberPagerState
import androidx.compose.foundation.rememberScrollState
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.KeyboardArrowLeft
import androidx.compose.material.icons.automirrored.filled.KeyboardArrowRight
import androidx.compose.material.icons.filled.Add
import androidx.compose.material.icons.filled.Delete
import androidx.compose.material.icons.filled.Edit
import androidx.compose.material.icons.filled.Palette
import androidx.compose.material.icons.filled.Dashboard
import androidx.compose.material3.DropdownMenu
import androidx.compose.material3.DropdownMenuItem
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.unit.dp
import qdvc.tinybuero.android.app.R
import qdvc.tinybuero.android.app.core.Card
import qdvc.tinybuero.android.app.core.Directives
import qdvc.tinybuero.android.app.core.Glidedeck
import qdvc.tinybuero.android.app.core.ParsedDoc
import qdvc.tinybuero.android.app.ui.components.ConfirmDialog
import qdvc.tinybuero.android.app.ui.components.rememberHaptics
import qdvc.tinybuero.android.app.ui.render.ImageCache
import qdvc.tinybuero.android.app.ui.theme.TinyColors

/** The cards of a deck in a pager, with card controls in edit mode. */
@Composable
fun GlidedeckScreen(
    doc: ParsedDoc,
    editing: Boolean,
    page: Int,
    onPage: (Int) -> Unit,
    font: FontFamily,
    colors: TinyColors,
    images: ImageCache,
    onLink: (String) -> Unit,
    onText: (String) -> Unit,
) {
    val cards = remember(doc) { Glidedeck.cards(doc) }
    val haptics = rememberHaptics()
    if (cards.isEmpty()) {
        val firstTitle = "# " + stringResource(R.string.template_heading)
        Box(Modifier.fillMaxSize(), contentAlignment = Alignment.Center) {
            Column(horizontalAlignment = Alignment.CenterHorizontally) {
                Text(stringResource(R.string.deck_empty), color = MaterialTheme.colorScheme.onSurfaceVariant)
                if (editing) {
                    TextButton(onClick = {
                        haptics.confirm()
                        onText(Glidedeck.insertAfter(doc, cards, -1, "title", firstTitle))
                    }) { Text(stringResource(R.string.action_add_card)) }
                }
            }
        }
        return
    }
    val pager = rememberPagerState(initialPage = page.coerceIn(0, cards.size - 1)) { cards.size }
    LaunchedEffect(pager.settledPage) {
        if (pager.settledPage != page) {
            haptics.step()
            onPage(pager.settledPage)
        }
    }
    LaunchedEffect(page) {
        if (page in cards.indices && page != pager.currentPage) pager.animateScrollToPage(page)
    }
    val numbers = Glidedeck.cardNumbers(doc)
    val vertical = Glidedeck.glideVertical(doc)

    Column(Modifier.fillMaxSize()) {
        Box(Modifier.weight(1f).fillMaxWidth().padding(16.dp), contentAlignment = Alignment.Center) {
            DeckPager(pager, vertical) { i ->
                Box(Modifier.fillMaxSize(), contentAlignment = Alignment.Center) {
                    CardView(
                        doc, cards[i], i + 1, cards.size, numbers, font, colors, images, onLink,
                        Modifier.aspectRatio(9f / 16f),
                    )
                }
            }
        }
        Text(
            stringResource(R.string.card_position, pager.currentPage + 1, cards.size),
            style = MaterialTheme.typography.labelMedium,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
            modifier = Modifier.align(Alignment.CenterHorizontally).padding(bottom = 8.dp),
        )
        if (editing) {
            CardControls(doc, cards, pager.currentPage.coerceIn(0, cards.size - 1), onText, onPage)
        }
    }
}

@Composable
fun DeckPager(pager: PagerState, vertical: Boolean, content: @Composable (Int) -> Unit) {
    if (vertical) {
        VerticalPager(state = pager, modifier = Modifier.fillMaxSize(), pageSpacing = 16.dp) { content(it) }
    } else {
        HorizontalPager(state = pager, modifier = Modifier.fillMaxSize(), pageSpacing = 16.dp) { content(it) }
    }
}

@Composable
private fun CardControls(
    doc: ParsedDoc,
    cards: List<Card>,
    index: Int,
    onText: (String) -> Unit,
    onPage: (Int) -> Unit,
) {
    val haptics = rememberHaptics()
    val card = cards[index]
    var editingBody by remember { mutableStateOf(false) }
    var layoutMenu by remember { mutableStateOf(false) }
    var backgroundMenu by remember { mutableStateOf(false) }
    var confirmDelete by remember { mutableStateOf(false) }
    val newCardBody = "## " + stringResource(R.string.template_heading)

    Row(
        Modifier.fillMaxWidth().horizontalScroll(rememberScrollState()).padding(horizontal = 8.dp, vertical = 4.dp),
        horizontalArrangement = Arrangement.spacedBy(2.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        ControlButton(stringResource(R.string.action_edit_card), Icons.Filled.Edit) { haptics.tap(); editingBody = true }
        Box {
            ControlButton(stringResource(R.string.action_layout), Icons.Filled.Dashboard) { layoutMenu = true }
            DropdownMenu(expanded = layoutMenu, onDismissRequest = { layoutMenu = false }) {
                for (l in Glidedeck.LAYOUTS) {
                    DropdownMenuItem(text = { Text(layoutLabel(l)) }, onClick = {
                        haptics.tap()
                        layoutMenu = false
                        val attrs = Directives.withAttr(card.directive?.attrs ?: emptyList(), "layout", l)
                        onText(Glidedeck.replaceDirective(doc, card, attrs))
                    })
                }
            }
        }
        Box {
            ControlButton(stringResource(R.string.action_background), Icons.Filled.Palette) { backgroundMenu = true }
            DropdownMenu(expanded = backgroundMenu, onDismissRequest = { backgroundMenu = false }) {
                for (t in listOf("surface", "surface-alt", "accent", "accent-soft", "inverse")) {
                    DropdownMenuItem(text = { Text(backgroundLabel(t)) }, onClick = {
                        haptics.tap()
                        backgroundMenu = false
                        val attrs = Directives.withAttr(card.directive?.attrs ?: emptyList(), "background", t)
                        onText(Glidedeck.replaceDirective(doc, card, attrs))
                    })
                }
            }
        }
        ControlButton(stringResource(R.string.action_add_card), Icons.Filled.Add) {
            haptics.confirm()
            onText(Glidedeck.insertAfter(doc, cards, index, "content", newCardBody))
            onPage(index + 1)
        }
        if (index > 0 && card.directive != null && cards[index - 1].directive != null) {
            ControlButton(stringResource(R.string.action_move_earlier), Icons.AutoMirrored.Filled.KeyboardArrowLeft) {
                haptics.tap(); onText(Glidedeck.move(doc, cards, index, -1)); onPage(index - 1)
            }
        }
        if (index < cards.size - 1 && card.directive != null) {
            ControlButton(stringResource(R.string.action_move_later), Icons.AutoMirrored.Filled.KeyboardArrowRight) {
                haptics.tap(); onText(Glidedeck.move(doc, cards, index, 1)); onPage(index + 1)
            }
        }
        ControlButton(stringResource(R.string.action_delete), Icons.Filled.Delete) { haptics.tap(); confirmDelete = true }
    }

    if (editingBody) {
        SourceEditorDialog(
            title = stringResource(R.string.edit_card_title, index + 1),
            initial = Glidedeck.bodyEditText(doc, card),
            hint = stringResource(R.string.edit_card_hint),
            onApply = { onText(Glidedeck.replaceBody(doc, card, it)); editingBody = false },
            onDismiss = { editingBody = false },
        )
    }
    if (confirmDelete) {
        ConfirmDialog(
            title = stringResource(R.string.delete_card_title),
            body = stringResource(R.string.delete_card_body, index + 1),
            confirm = stringResource(R.string.action_delete),
            destructive = true,
            onConfirm = {
                confirmDelete = false
                onText(Glidedeck.delete(doc, cards, index))
                onPage((index - 1).coerceAtLeast(0))
            },
            onDismiss = { confirmDelete = false },
        )
    }
}

@Composable
private fun ControlButton(label: String, icon: ImageVector, onClick: () -> Unit) {
    TextButton(onClick = onClick) {
        Icon(icon, contentDescription = null)
        Text(label, modifier = Modifier.padding(start = 4.dp))
    }
}

@Composable
private fun layoutLabel(l: String): String = stringResource(
    when (l) {
        "title" -> R.string.layout_title
        "statement" -> R.string.layout_statement
        "hero" -> R.string.layout_hero
        "blank" -> R.string.layout_blank
        else -> R.string.layout_content
    },
)

@Composable
private fun backgroundLabel(t: String): String = stringResource(
    when (t) {
        "surface-alt" -> R.string.background_surface_alt
        "accent" -> R.string.background_accent
        "accent-soft" -> R.string.background_accent_soft
        "inverse" -> R.string.background_inverse
        else -> R.string.background_surface
    },
)
