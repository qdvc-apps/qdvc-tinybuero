package qdvc.tinybuero.android.app.ui.settings

import androidx.activity.compose.BackHandler
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.selection.selectable
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material.icons.filled.Folder
import androidx.compose.material.icons.filled.Info
import androidx.compose.material.icons.filled.Palette
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.RadioButton
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.TopAppBar
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.res.pluralStringResource
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.unit.dp
import qdvc.tinybuero.android.app.R
import qdvc.tinybuero.android.app.data.ThemeMode
import qdvc.tinybuero.android.app.data.Workspace
import qdvc.tinybuero.android.app.ui.components.SlideNavHost
import qdvc.tinybuero.android.app.ui.components.appBarColors
import qdvc.tinybuero.android.app.ui.components.rememberHaptics

private enum class SettingsPage(val depth: Int) { ROOT(0), APPEARANCE(1), FOLDERS(1) }

/**
 * Menu-based Settings (spec A5) as a full-screen overlay, moved through with
 * the depth slide. The toolbar arrow and system back share [goBack].
 */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun SettingsScreen(
    themeMode: ThemeMode,
    workspaces: List<Workspace>,
    onSetMode: (ThemeMode) -> Unit,
    onRemoveWorkspace: (Workspace) -> Unit,
    onClose: () -> Unit,
) {
    val haptics = rememberHaptics()
    var page by rememberSaveable { mutableStateOf(SettingsPage.ROOT) }
    val goBack: () -> Unit = { if (page == SettingsPage.ROOT) onClose() else page = SettingsPage.ROOT }
    BackHandler { goBack() }

    val title = stringResource(
        when (page) {
            SettingsPage.ROOT -> R.string.settings_title
            SettingsPage.APPEARANCE -> R.string.settings_appearance
            SettingsPage.FOLDERS -> R.string.settings_folders
        },
    )
    val context = LocalContext.current
    val version = remember(context) {
        runCatching { context.packageManager.getPackageInfo(context.packageName, 0).versionName }.getOrNull() ?: "?"
    }

    Scaffold(
        topBar = {
            TopAppBar(
                title = { Text(title) },
                navigationIcon = {
                    IconButton(onClick = { haptics.tap(); goBack() }) {
                        Icon(Icons.AutoMirrored.Filled.ArrowBack, contentDescription = stringResource(R.string.action_back))
                    }
                },
                colors = appBarColors(),
            )
        },
    ) { padding ->
        SlideNavHost(target = page, depthOf = { it.depth }, modifier = Modifier.padding(padding).fillMaxSize()) { p ->
            val open: (SettingsPage) -> Unit = { haptics.tap(); page = it }
            when (p) {
                SettingsPage.ROOT -> LazyColumn(Modifier.fillMaxSize()) {
                    item {
                        SettingRow(stringResource(R.string.settings_appearance), stringResource(modeLabel(themeMode)), Icons.Filled.Palette) {
                            open(SettingsPage.APPEARANCE)
                        }
                    }
                    item {
                        SettingRow(
                            stringResource(R.string.settings_folders),
                            pluralStringResource(R.plurals.settings_folders_summary, workspaces.size, workspaces.size),
                            Icons.Filled.Folder,
                        ) { open(SettingsPage.FOLDERS) }
                    }
                    item {
                        SettingRow(stringResource(R.string.settings_about), stringResource(R.string.settings_about_body, version), Icons.Filled.Info, null)
                    }
                }
                SettingsPage.APPEARANCE -> Column(Modifier.fillMaxSize()) {
                    for (m in ThemeMode.entries) {
                        Row(
                            Modifier
                                .fillMaxWidth()
                                .selectable(selected = m == themeMode, role = Role.RadioButton) { haptics.tap(); onSetMode(m) }
                                .padding(horizontal = 16.dp, vertical = 12.dp),
                            verticalAlignment = Alignment.CenterVertically,
                        ) {
                            RadioButton(selected = m == themeMode, onClick = null)
                            Text(stringResource(modeLabel(m)), modifier = Modifier.padding(start = 16.dp))
                        }
                    }
                }
                SettingsPage.FOLDERS -> LazyColumn(Modifier.fillMaxSize()) {
                    item {
                        Text(
                            stringResource(R.string.settings_folders_body),
                            style = MaterialTheme.typography.bodyMedium,
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                            modifier = Modifier.padding(16.dp),
                        )
                    }
                    for (w in workspaces) {
                        item(key = w.treeUri) {
                            Row(Modifier.fillMaxWidth().padding(start = 16.dp), verticalAlignment = Alignment.CenterVertically) {
                                Icon(Icons.Filled.Folder, contentDescription = null, tint = MaterialTheme.colorScheme.primary)
                                Text(w.name, modifier = Modifier.weight(1f).padding(horizontal = 16.dp))
                                TextButton(onClick = { haptics.tap(); onRemoveWorkspace(w) }) {
                                    Text(stringResource(R.string.action_remove_folder))
                                }
                            }
                        }
                    }
                }
            }
        }
    }
}

@Composable
private fun SettingRow(title: String, subtitle: String, icon: ImageVector, onClick: (() -> Unit)?) {
    Row(
        Modifier
            .fillMaxWidth()
            .then(if (onClick != null) Modifier.clickable(onClick = onClick) else Modifier)
            .padding(horizontal = 16.dp, vertical = 14.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Icon(icon, contentDescription = null, tint = MaterialTheme.colorScheme.onSurfaceVariant)
        Column(Modifier.padding(start = 20.dp)) {
            Text(title, style = MaterialTheme.typography.bodyLarge)
            Text(subtitle, style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
        }
    }
}

private fun modeLabel(m: ThemeMode): Int = when (m) {
    ThemeMode.AUTOMATIC -> R.string.theme_automatic
    ThemeMode.LIGHT -> R.string.theme_light
    ThemeMode.DARK -> R.string.theme_dark
}
