package qdvc.tinybuero.android.app.ui.components

import androidx.compose.foundation.layout.RowScope
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.List
import androidx.compose.material.icons.filled.Description
import androidx.compose.material.icons.filled.Home
import androidx.compose.material.icons.filled.Layers
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.NavigationBar
import androidx.compose.material3.NavigationBarItem
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.unit.dp
import qdvc.tinybuero.android.app.R
import qdvc.tinybuero.android.app.Tab

/**
 * The bottom navigation bar (spec A1): Home, the open Document, its Outline,
 * and Open (the switcher between open documents).
 *
 * It blends into the system navigation bar (back/home/recents) like this, as
 * in QDVC Alias Queue: the system bar is made fully transparent with its
 * contrast scrim off (see MainActivity), and this bar keeps its default
 * `windowInsets`, so it extends down behind the system buttons and its own
 * colour shows through. The colour is the plain `surface` with
 * `tonalElevation = 0.dp`, because Material 3 otherwise tints the bar, and the
 * top app bars use the same `surface`, so the top and bottom of the screen read
 * as one continuous surface (spec A6/B2/B4).
 */
@Composable
fun BottomBar(
    current: Tab,
    documentOpen: Boolean,
    onSelect: (Tab) -> Unit,
) {
    NavigationBar(
        containerColor = MaterialTheme.colorScheme.surface,
        tonalElevation = 0.dp,
    ) {
        NavItem(current, Tab.HOME, stringResource(R.string.tab_home), Icons.Filled.Home, true, onSelect)
        NavItem(current, Tab.DOCUMENT, stringResource(R.string.tab_document), Icons.Filled.Description, documentOpen, onSelect)
        NavItem(current, Tab.OUTLINE, stringResource(R.string.tab_outline), Icons.AutoMirrored.Filled.List, documentOpen, onSelect)
        NavItem(current, Tab.OPEN, stringResource(R.string.tab_open), Icons.Filled.Layers, true, onSelect)
    }
}

@Composable
private fun RowScope.NavItem(
    current: Tab,
    tab: Tab,
    label: String,
    icon: ImageVector,
    enabled: Boolean,
    onSelect: (Tab) -> Unit,
) {
    // Only a slot that can actually be entered gives feedback; a disabled one
    // buzzing would suggest something happened when nothing did (spec A9).
    val haptics = rememberHaptics()
    NavigationBarItem(
        selected = current == tab,
        enabled = enabled,
        onClick = { haptics.tap(); onSelect(tab) },
        icon = { Icon(icon, contentDescription = null) },
        label = { Text(label) },
    )
}
