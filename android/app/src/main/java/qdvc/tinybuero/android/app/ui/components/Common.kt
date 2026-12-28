package qdvc.tinybuero.android.app.ui.components

import androidx.compose.foundation.Image
import androidx.compose.foundation.border
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.WindowInsets
import androidx.compose.foundation.layout.WindowInsetsSides
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.only
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.systemBars
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.TopAppBarColors
import androidx.compose.material3.TopAppBarDefaults
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import qdvc.tinybuero.android.app.R
import qdvc.tinybuero.android.app.core.DocKind

/** Inner screens sit inside the app's bottom bar, which owns the bottom edge (spec B2). */
val topOnlyInsets: WindowInsets
    @Composable get() = WindowInsets.systemBars.only(WindowInsetsSides.Top)

/** Top bars use the plain surface, scrolled or not, so they match the bottom bar (spec B4). */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun appBarColors(): TopAppBarColors = TopAppBarDefaults.topAppBarColors(
    containerColor = MaterialTheme.colorScheme.surface,
    scrolledContainerColor = MaterialTheme.colorScheme.surface,
)

/** A friendly empty state (spec A8): what's missing, and what to do next. */
@Composable
fun EmptyState(icon: ImageVector, title: String, body: String, modifier: Modifier = Modifier) {
    Box(modifier.fillMaxSize().padding(32.dp), contentAlignment = Alignment.Center) {
        Column(horizontalAlignment = Alignment.CenterHorizontally, verticalArrangement = Arrangement.spacedBy(12.dp)) {
            Icon(icon, contentDescription = null, tint = MaterialTheme.colorScheme.onSurfaceVariant, modifier = Modifier.size(48.dp))
            Text(title, style = MaterialTheme.typography.titleMedium, textAlign = TextAlign.Center)
            Text(body, style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant, textAlign = TextAlign.Center)
        }
    }
}

/** The shared outlined status pill (spec A8). */
@Composable
fun Pill(text: String) {
    val c = MaterialTheme.colorScheme.onSurface
    Text(
        text,
        style = MaterialTheme.typography.labelSmall,
        color = c,
        modifier = Modifier
            .border(1.dp, c, RoundedCornerShape(50))
            .padding(horizontal = 8.dp, vertical = 2.dp),
    )
}

/** A document type's icon (the page with the app's emblem). */
@Composable
fun DocIcon(kind: DocKind, size: Dp = 40.dp) {
    val res = when (kind.shownAs) {
        DocKind.GLIDEDECK -> R.drawable.doc_glidedeck
        DocKind.FLIPFILE -> R.drawable.doc_flipfile
        else -> R.drawable.doc_longpage
    }
    Image(painterResource(res), contentDescription = null, modifier = Modifier.size(size))
}

/** A yes/no confirmation. [destructive] commits take the Reject haptic (spec A9). */
@Composable
fun ConfirmDialog(
    title: String,
    body: String,
    confirm: String,
    onConfirm: () -> Unit,
    onDismiss: () -> Unit,
    destructive: Boolean = false,
    dismiss: String? = null,
    neutral: String? = null,
    onNeutral: (() -> Unit)? = null,
) {
    val haptics = rememberHaptics()
    AlertDialog(
        onDismissRequest = onDismiss,
        title = { Text(title) },
        text = { Text(body) },
        confirmButton = {
            TextButton(onClick = {
                if (destructive) haptics.reject() else haptics.confirm()
                onConfirm()
            }) { Text(confirm) }
        },
        dismissButton = {
            Column(horizontalAlignment = Alignment.End) {
                if (neutral != null && onNeutral != null) {
                    TextButton(onClick = { haptics.reject(); onNeutral() }) { Text(neutral) }
                }
                TextButton(onClick = onDismiss) { Text(dismiss ?: androidx.compose.ui.res.stringResource(R.string.action_cancel)) }
            }
        },
    )
}

/** Asks for one line of text (a new document's title). */
@Composable
fun TextPromptDialog(
    title: String,
    label: String,
    confirm: String,
    onConfirm: (String) -> Unit,
    onDismiss: () -> Unit,
) {
    var value by remember { mutableStateOf("") }
    val haptics = rememberHaptics()
    AlertDialog(
        onDismissRequest = onDismiss,
        title = { Text(title) },
        text = {
            OutlinedTextField(
                value = value,
                onValueChange = { value = it },
                label = { Text(label) },
                singleLine = true,
                modifier = Modifier.fillMaxWidth(),
            )
        },
        confirmButton = {
            TextButton(enabled = value.isNotBlank(), onClick = { haptics.confirm(); onConfirm(value) }) { Text(confirm) }
        },
        dismissButton = {
            TextButton(onClick = onDismiss) { Text(androidx.compose.ui.res.stringResource(R.string.action_cancel)) }
        },
    )
}
