package qdvc.tinybuero.android.app.ui.switcher

import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Close
import androidx.compose.material.icons.filled.Layers
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.material3.TopAppBar
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import qdvc.tinybuero.android.app.OpenDoc
import qdvc.tinybuero.android.app.R
import qdvc.tinybuero.android.app.ui.components.DocIcon
import qdvc.tinybuero.android.app.ui.components.EmptyState
import qdvc.tinybuero.android.app.ui.components.Pill
import qdvc.tinybuero.android.app.ui.components.appBarColors
import qdvc.tinybuero.android.app.ui.components.rememberHaptics
import qdvc.tinybuero.android.app.ui.components.topOnlyInsets
import qdvc.tinybuero.android.app.ui.home.kindName

/** The Open tab: every open document, to switch between them or close one. */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun SwitcherScreen(
    docs: List<OpenDoc>,
    currentKey: String?,
    onSelect: (String) -> Unit,
    onClose: (String) -> Unit,
) {
    val haptics = rememberHaptics()
    Scaffold(
        topBar = { TopAppBar(title = { Text(stringResource(R.string.open_title)) }, colors = appBarColors()) },
        contentWindowInsets = topOnlyInsets,
    ) { padding ->
        if (docs.isEmpty()) {
            EmptyState(
                icon = Icons.Filled.Layers,
                title = stringResource(R.string.open_empty_title),
                body = stringResource(R.string.open_empty_body),
                modifier = Modifier.padding(padding),
            )
            return@Scaffold
        }
        LazyColumn(Modifier.fillMaxSize().padding(padding), contentPadding = PaddingValues(vertical = 8.dp)) {
            items(docs, key = { it.key }) { d ->
                val current = d.key == currentKey
                Row(
                    Modifier
                        .fillMaxWidth()
                        .then(if (current) Modifier.background(MaterialTheme.colorScheme.secondaryContainer) else Modifier)
                        .clickable { haptics.tap(); onSelect(d.key) }
                        .padding(start = 16.dp, top = 8.dp, bottom = 8.dp),
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    DocIcon(d.kind)
                    Column(Modifier.weight(1f).padding(horizontal = 16.dp)) {
                        Text(d.name, style = MaterialTheme.typography.bodyLarge, maxLines = 1, overflow = TextOverflow.Ellipsis)
                        Row(verticalAlignment = Alignment.CenterVertically) {
                            Text(
                                stringResource(kindName(d.kind)),
                                style = MaterialTheme.typography.bodySmall,
                                color = MaterialTheme.colorScheme.onSurfaceVariant,
                            )
                            if (d.editing) {
                                Spacer(Modifier.width(8.dp))
                                Pill(stringResource(if (d.dirty) R.string.status_unsaved else R.string.status_editing))
                            }
                        }
                    }
                    IconButton(onClick = { haptics.tap(); onClose(d.key) }) {
                        Icon(Icons.Filled.Close, contentDescription = stringResource(R.string.action_close_document))
                    }
                }
            }
        }
    }
}
