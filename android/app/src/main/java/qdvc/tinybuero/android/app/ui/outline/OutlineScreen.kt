package qdvc.tinybuero.android.app.ui.outline

import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.itemsIndexed
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.List
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.material3.TopAppBar
import androidx.compose.runtime.Composable
import androidx.compose.runtime.remember
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import qdvc.tinybuero.android.app.DocView
import qdvc.tinybuero.android.app.OpenDoc
import qdvc.tinybuero.android.app.R
import qdvc.tinybuero.android.app.core.DocKind
import qdvc.tinybuero.android.app.core.Flipfile
import qdvc.tinybuero.android.app.core.Glidedeck
import qdvc.tinybuero.android.app.core.Outline
import qdvc.tinybuero.android.app.core.ParsedDoc
import qdvc.tinybuero.android.app.ui.components.EmptyState
import qdvc.tinybuero.android.app.ui.components.appBarColors
import qdvc.tinybuero.android.app.ui.components.rememberHaptics
import qdvc.tinybuero.android.app.ui.components.topOnlyInsets
import qdvc.tinybuero.android.app.ui.theme.LocalTinyColors

/** One row of the outline: what it says, how deep it sits, and where it goes. */
private data class OutlineRow(val level: Int, val title: String, val target: Int, val current: Boolean)

/**
 * The Outline tab: a longpage's headings, a deck's cards, or a flipfile's
 * groups. Tapping a row shows that place in the Document tab.
 */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun OutlineScreen(
    doc: OpenDoc,
    view: DocView,
    onJump: (target: Int, isCard: Boolean) -> Unit,
    onRecord: (Int) -> Unit,
) {
    val haptics = rememberHaptics()
    val colors = LocalTinyColors.current
    val shownAs = doc.kind.shownAs
    val rows = remember(doc.text, view.page) { rowsFor(doc, view) }
    Scaffold(
        topBar = {
            TopAppBar(
                title = {
                    Column {
                        Text(stringResource(R.string.tab_outline))
                        Text(
                            doc.name,
                            style = MaterialTheme.typography.labelMedium,
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                            maxLines = 1,
                            overflow = TextOverflow.Ellipsis,
                        )
                    }
                },
                colors = appBarColors(),
            )
        },
        contentWindowInsets = topOnlyInsets,
    ) { padding ->
        if (rows.isEmpty()) {
            EmptyState(
                icon = Icons.AutoMirrored.Filled.List,
                title = stringResource(R.string.outline_empty_title),
                body = stringResource(
                    when (shownAs) {
                        DocKind.GLIDEDECK -> R.string.outline_empty_deck
                        DocKind.FLIPFILE -> R.string.outline_empty_flipfile
                        else -> R.string.outline_empty_longpage
                    },
                ),
                modifier = Modifier.padding(padding),
            )
            return@Scaffold
        }
        LazyColumn(Modifier.fillMaxSize().padding(padding), contentPadding = PaddingValues(vertical = 8.dp)) {
            itemsIndexed(rows) { _, r ->
                Row(
                    Modifier
                        .fillMaxWidth()
                        .clickable {
                            haptics.tap()
                            when (shownAs) {
                                DocKind.GLIDEDECK -> onJump(r.target, true)
                                DocKind.FLIPFILE -> onRecord(r.target)
                                else -> onJump(r.target, false)
                            }
                        }
                        .padding(start = 16.dp + (r.level - 1).coerceAtLeast(0) * 20.dp, end = 16.dp, top = 12.dp, bottom = 12.dp),
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    if (shownAs == DocKind.GLIDEDECK) {
                        Text(
                            "${r.target + 1}",
                            style = MaterialTheme.typography.labelLarge,
                            color = colors.typeColour(doc.kind),
                            modifier = Modifier.width(32.dp),
                        )
                    }
                    Text(
                        r.title,
                        style = if (r.level <= 1) MaterialTheme.typography.titleMedium else MaterialTheme.typography.bodyLarge,
                        fontWeight = if (r.current) FontWeight.Bold else null,
                        maxLines = 2,
                        overflow = TextOverflow.Ellipsis,
                    )
                }
            }
        }
    }
}

private fun rowsFor(doc: OpenDoc, view: DocView): List<OutlineRow> {
    val parsed = ParsedDoc.parse(doc.text)
    return when (doc.kind.shownAs) {
        DocKind.GLIDEDECK -> Glidedeck.cards(parsed).mapIndexed { i, c ->
            OutlineRow(1, Glidedeck.cardTitle(parsed, c) ?: "—", i, i == view.page)
        }
        DocKind.FLIPFILE -> {
            // The first record of each group (or initial letter), as a jump list.
            val ff = if (doc.kind == DocKind.CSV) Flipfile.parseCsv(doc.text) else Flipfile.parse(parsed)
            val g = ff.groupColumn
            val sort = ff.sortColumn
            val order = ff.records.indices.sortedWith(compareBy({ ff.records[it].value(sort).lowercase() }, { it }))
            val seen = LinkedHashMap<String, Int>()
            for (i in order) {
                val rec = ff.records[i]
                val key = if (g >= 0) rec.value(g).ifEmpty { "—" } else {
                    rec.value(sort).trim().firstOrNull()?.let { if (it.isLetter()) it.uppercaseChar().toString() else "#" } ?: "#"
                }
                seen.putIfAbsent(key, i)
            }
            seen.map { (k, i) -> OutlineRow(1, k, i, false) }
        }
        else -> Outline.longpage(parsed).map { OutlineRow(it.level, it.title, it.target, false) }
    }
}
