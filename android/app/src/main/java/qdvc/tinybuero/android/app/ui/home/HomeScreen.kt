package qdvc.tinybuero.android.app.ui.home

import androidx.activity.compose.BackHandler
import androidx.compose.foundation.Image
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.LazyListState
import androidx.compose.foundation.lazy.items
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material.icons.filled.Add
import androidx.compose.material.icons.filled.CreateNewFolder
import androidx.compose.material.icons.filled.Folder
import androidx.compose.material.icons.filled.FolderOpen
import androidx.compose.material.icons.filled.MoreVert
import androidx.compose.material.icons.filled.Refresh
import androidx.compose.material.icons.filled.Settings
import androidx.compose.material.icons.outlined.FileOpen
import androidx.compose.material3.DropdownMenu
import androidx.compose.material3.DropdownMenuItem
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.ExtendedFloatingActionButton
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.material3.TopAppBar
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import qdvc.tinybuero.android.app.BrowseState
import qdvc.tinybuero.android.app.R
import qdvc.tinybuero.android.app.core.DocKind
import qdvc.tinybuero.android.app.data.FolderChild
import qdvc.tinybuero.android.app.data.Workspace
import qdvc.tinybuero.android.app.ui.components.DocIcon
import qdvc.tinybuero.android.app.ui.components.EmptyState
import qdvc.tinybuero.android.app.ui.components.Pill
import qdvc.tinybuero.android.app.ui.components.appBarColors
import qdvc.tinybuero.android.app.ui.components.rememberHaptics
import qdvc.tinybuero.android.app.ui.components.topOnlyInsets
import java.text.DateFormat
import java.util.Date

/**
 * Home (spec A2): the workspace folders the user has granted, then the
 * folders and documents inside one. Documents stay where they are; TinyBüro
 * only reads and writes them in place.
 */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun HomeScreen(
    workspaces: List<Workspace>,
    browse: BrowseState,
    listState: LazyListState,
    onAddWorkspace: () -> Unit,
    onOpenFile: () -> Unit,
    onOpenWorkspace: (Workspace) -> Unit,
    onRemoveWorkspace: (Workspace) -> Unit,
    onOpenChild: (FolderChild) -> Unit,
    onUp: () -> Unit,
    onRefresh: () -> Unit,
    onNew: (DocKind) -> Unit,
    onSettings: () -> Unit,
) {
    val haptics = rememberHaptics()
    val ws = browse.workspace
    val atRoot = ws == null
    // Toolbar arrow and system back share one handler (spec A2).
    BackHandler(enabled = !atRoot) { onUp() }
    var newMenu by remember { mutableStateOf(false) }

    Scaffold(
        topBar = {
            TopAppBar(
                navigationIcon = {
                    if (!atRoot) {
                        IconButton(onClick = { haptics.tap(); onUp() }) {
                            Icon(Icons.AutoMirrored.Filled.ArrowBack, contentDescription = stringResource(R.string.action_back))
                        }
                    }
                },
                title = {
                    if (atRoot) {
                        Row(verticalAlignment = Alignment.CenterVertically) {
                            Image(painterResource(R.drawable.app_tinybuero), contentDescription = null, modifier = Modifier.size(32.dp))
                            Text(stringResource(R.string.app_name), modifier = Modifier.padding(start = 10.dp))
                        }
                    } else {
                        Column {
                            Text(browse.stack.lastOrNull()?.second ?: ws?.name.orEmpty(), maxLines = 1, overflow = TextOverflow.Ellipsis)
                            if (browse.stack.isNotEmpty()) {
                                Text(
                                    (listOf(ws?.name.orEmpty()) + browse.stack.dropLast(1).map { it.second }).joinToString(" › "),
                                    style = MaterialTheme.typography.labelMedium,
                                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                                    maxLines = 1,
                                    overflow = TextOverflow.Ellipsis,
                                )
                            }
                        }
                    }
                },
                actions = {
                    if (atRoot) {
                        IconButton(onClick = { haptics.tap(); onOpenFile() }) {
                            Icon(Icons.Outlined.FileOpen, contentDescription = stringResource(R.string.action_open_file))
                        }
                        // Settings live in the overflow at the home root (spec A1).
                        var overflow by remember { mutableStateOf(false) }
                        Box {
                            IconButton(onClick = { haptics.tap(); overflow = true }) {
                                Icon(Icons.Filled.MoreVert, contentDescription = stringResource(R.string.action_more))
                            }
                            DropdownMenu(expanded = overflow, onDismissRequest = { overflow = false }) {
                                DropdownMenuItem(
                                    text = { Text(stringResource(R.string.action_add_folder)) },
                                    leadingIcon = { Icon(Icons.Filled.CreateNewFolder, contentDescription = null) },
                                    onClick = { haptics.tap(); overflow = false; onAddWorkspace() },
                                )
                                DropdownMenuItem(
                                    text = { Text(stringResource(R.string.settings_title)) },
                                    leadingIcon = { Icon(Icons.Filled.Settings, contentDescription = null) },
                                    onClick = { haptics.tap(); overflow = false; onSettings() },
                                )
                            }
                        }
                    } else {
                        IconButton(onClick = { haptics.tap(); onRefresh() }) {
                            Icon(Icons.Filled.Refresh, contentDescription = stringResource(R.string.action_refresh))
                        }
                    }
                },
                colors = appBarColors(),
            )
        },
        floatingActionButton = {
            if (!atRoot) {
                Box {
                    ExtendedFloatingActionButton(
                        onClick = { haptics.tap(); newMenu = true },
                        icon = { Icon(Icons.Filled.Add, contentDescription = null) },
                        text = { Text(stringResource(R.string.action_new)) },
                    )
                    DropdownMenu(expanded = newMenu, onDismissRequest = { newMenu = false }) {
                        for (kind in listOf(DocKind.LONGPAGE, DocKind.GLIDEDECK, DocKind.FLIPFILE)) {
                            DropdownMenuItem(
                                text = { Text(stringResource(kindName(kind))) },
                                leadingIcon = { DocIcon(kind, 28.dp) },
                                onClick = { haptics.tap(); newMenu = false; onNew(kind) },
                            )
                        }
                    }
                }
            }
        },
        contentWindowInsets = topOnlyInsets,
    ) { padding ->
        Column(Modifier.fillMaxSize().padding(padding)) {
            if (browse.loading) LinearProgressIndicator(Modifier.fillMaxWidth())
            if (atRoot) {
                WorkspaceList(workspaces, listState, onAddWorkspace, onOpenFile, onOpenWorkspace, onRemoveWorkspace)
            } else if (!browse.loading && browse.children.isEmpty()) {
                EmptyState(
                    icon = Icons.Filled.FolderOpen,
                    title = stringResource(R.string.folder_empty_title),
                    body = stringResource(R.string.folder_empty_body),
                )
            } else {
                LazyColumn(Modifier.fillMaxSize(), contentPadding = PaddingValues(bottom = 96.dp)) {
                    items(browse.children, key = { it.docId }) { child ->
                        ChildRow(child) { haptics.tap(); onOpenChild(child) }
                    }
                }
            }
        }
    }
}

@Composable
private fun WorkspaceList(
    workspaces: List<Workspace>,
    listState: LazyListState,
    onAdd: () -> Unit,
    onOpenFile: () -> Unit,
    onOpen: (Workspace) -> Unit,
    onRemove: (Workspace) -> Unit,
) {
    val haptics = rememberHaptics()
    if (workspaces.isEmpty()) {
        Column(
            Modifier.fillMaxSize().padding(32.dp),
            verticalArrangement = Arrangement.spacedBy(16.dp, Alignment.CenterVertically),
            horizontalAlignment = Alignment.CenterHorizontally,
        ) {
            Image(painterResource(R.drawable.app_tinybuero), contentDescription = null, modifier = Modifier.size(96.dp))
            Text(stringResource(R.string.welcome_title), style = MaterialTheme.typography.titleLarge)
            Text(
                stringResource(R.string.welcome_body),
                style = MaterialTheme.typography.bodyMedium,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
            )
            OutlinedButton(onClick = { haptics.tap(); onAdd() }) {
                Icon(Icons.Filled.CreateNewFolder, contentDescription = null)
                Text(stringResource(R.string.action_add_folder), modifier = Modifier.padding(start = 8.dp))
            }
            OutlinedButton(onClick = { haptics.tap(); onOpenFile() }) {
                Icon(Icons.Outlined.FileOpen, contentDescription = null)
                Text(stringResource(R.string.action_open_file), modifier = Modifier.padding(start = 8.dp))
            }
        }
        return
    }
    LazyColumn(state = listState, modifier = Modifier.fillMaxSize()) {
        item {
            Text(
                stringResource(R.string.home_folders),
                style = MaterialTheme.typography.labelLarge,
                color = MaterialTheme.colorScheme.primary,
                modifier = Modifier.padding(start = 16.dp, top = 12.dp, bottom = 4.dp),
            )
        }
        items(workspaces, key = { it.treeUri }) { w ->
            var menu by remember { mutableStateOf(false) }
            Row(
                Modifier.fillMaxWidth().clickable { haptics.tap(); onOpen(w) }.padding(start = 16.dp, top = 4.dp, bottom = 4.dp),
                verticalAlignment = Alignment.CenterVertically,
            ) {
                Icon(Icons.Filled.Folder, contentDescription = null, tint = MaterialTheme.colorScheme.primary)
                Text(w.name, style = MaterialTheme.typography.bodyLarge, modifier = Modifier.weight(1f).padding(horizontal = 16.dp))
                Box {
                    IconButton(onClick = { haptics.tap(); menu = true }) {
                        Icon(Icons.Filled.MoreVert, contentDescription = stringResource(R.string.action_more))
                    }
                    DropdownMenu(expanded = menu, onDismissRequest = { menu = false }) {
                        DropdownMenuItem(
                            text = { Text(stringResource(R.string.action_remove_folder)) },
                            onClick = { haptics.tap(); menu = false; onRemove(w) },
                        )
                    }
                }
            }
            HorizontalDivider(Modifier.padding(start = 56.dp))
        }
        item {
            Row(
                Modifier.fillMaxWidth().clickable { haptics.tap(); onAdd() }.padding(16.dp),
                verticalAlignment = Alignment.CenterVertically,
            ) {
                Icon(Icons.Filled.CreateNewFolder, contentDescription = null, tint = MaterialTheme.colorScheme.onSurfaceVariant)
                Text(
                    stringResource(R.string.action_add_folder),
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                    modifier = Modifier.padding(start = 16.dp),
                )
            }
        }
    }
}

@Composable
private fun ChildRow(child: FolderChild, onClick: () -> Unit) {
    val kind = DocKind.fromName(child.name)
    Row(
        Modifier.fillMaxWidth().clickable(onClick = onClick).padding(horizontal = 16.dp, vertical = 10.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        if (child.isFolder || kind == null) {
            Box(Modifier.size(40.dp), contentAlignment = Alignment.Center) {
                Icon(Icons.Filled.Folder, contentDescription = null, tint = MaterialTheme.colorScheme.primary)
            }
        } else {
            DocIcon(kind)
        }
        Column(Modifier.weight(1f).padding(horizontal = 16.dp)) {
            Text(child.name, style = MaterialTheme.typography.bodyLarge, maxLines = 1, overflow = TextOverflow.Ellipsis)
            if (!child.isFolder && child.lastModified > 0) {
                Text(
                    DateFormat.getDateTimeInstance(DateFormat.MEDIUM, DateFormat.SHORT).format(Date(child.lastModified)),
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
            }
        }
        if (!child.isFolder && (kind?.editable == false || !child.writable)) Pill(stringResource(R.string.status_read_only))
    }
}

fun kindName(kind: DocKind): Int = when (kind.shownAs) {
    DocKind.GLIDEDECK -> R.string.kind_glidedeck
    DocKind.FLIPFILE -> R.string.kind_flipfile
    else -> R.string.kind_longpage
}
