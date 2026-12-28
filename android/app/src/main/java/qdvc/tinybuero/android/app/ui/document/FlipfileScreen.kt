package qdvc.tinybuero.android.app.ui.document

import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.LazyListState
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.pager.HorizontalPager
import androidx.compose.foundation.pager.rememberPagerState
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Add
import androidx.compose.material.icons.filled.Delete
import androidx.compose.material.icons.filled.Search
import androidx.compose.material3.DropdownMenu
import androidx.compose.material3.DropdownMenuItem
import androidx.compose.material3.ExtendedFloatingActionButton
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Switch
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalUriHandler
import androidx.compose.ui.res.pluralStringResource
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.style.TextDecoration
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import qdvc.tinybuero.android.app.DocView
import qdvc.tinybuero.android.app.R
import qdvc.tinybuero.android.app.core.Field
import qdvc.tinybuero.android.app.core.FlipRecord
import qdvc.tinybuero.android.app.core.Flipfile
import qdvc.tinybuero.android.app.ui.components.ConfirmDialog
import qdvc.tinybuero.android.app.ui.components.SlideNavHost
import qdvc.tinybuero.android.app.ui.components.rememberHaptics
import qdvc.tinybuero.android.app.ui.render.MdBlocks
import qdvc.tinybuero.android.app.ui.render.RenderContext
import qdvc.tinybuero.android.app.ui.render.rememberImage
import java.time.LocalDate
import java.time.format.DateTimeFormatter
import java.time.format.FormatStyle

/**
 * A flipfile: the list of records, a card per record, or the table
 * underneath (FLIPFILE.md; CONCEPT §4.2). Opening a record is a step deeper
 * (horizontal slide); swiping between records in the card view flips through
 * them in list order.
 */
@Composable
fun FlipfileScreen(
    ff: Flipfile,
    editing: Boolean,
    view: DocView,
    onView: ((DocView) -> DocView) -> Unit,
    ctx: RenderContext,
    listState: LazyListState,
    onText: (String) -> Unit,
) {
    var query by remember { mutableStateOf("") }
    val order = remember(ff, query) { displayOrder(ff, query) }
    var lastRecord by remember { mutableIntStateOf(0) }
    if (view.recordIndex >= 0) lastRecord = view.recordIndex

    fun setRecords(records: List<FlipRecord>) = onText(Flipfile.withRecords(ff, records))

    SlideNavHost(target = view.recordIndex >= 0, depthOf = { if (it) 1 else 0 }) { showingRecord ->
        if (showingRecord) {
            RecordPager(
                ff = ff,
                order = if (lastRecord in order) order else displayOrder(ff, ""),
                start = lastRecord,
                editing = editing,
                ctx = ctx,
                onShow = { idx -> onView { it.copy(recordIndex = idx) } },
                onChange = { idx, rec -> setRecords(ff.records.mapIndexed { i, r -> if (i == idx) rec else r }) },
                onDelete = { idx ->
                    setRecords(ff.records.filterIndexed { i, _ -> i != idx })
                    onView { it.copy(recordIndex = -1) }
                },
            )
        } else {
            RecordList(
                ff = ff,
                order = order,
                query = query,
                onQuery = { query = it },
                table = view.table,
                editing = editing,
                ctx = ctx,
                listState = listState,
                onOpen = { idx -> onView { it.copy(recordIndex = idx) } },
                onAdd = {
                    val idx = ff.records.size
                    setRecords(ff.records + FlipRecord(Flipfile.newId(), List(ff.fields.size) { "" }, null))
                    query = ""
                    onView { it.copy(recordIndex = idx) }
                },
            )
        }
    }
}

/** Record indexes (file order) sorted by the sort field and filtered by [query]. */
private fun displayOrder(ff: Flipfile, query: String): List<Int> {
    val q = query.trim().lowercase()
    val sortCol = ff.sortColumn
    return ff.records.indices
        .filter { i -> q.isEmpty() || ff.records[i].values.any { it.lowercase().contains(q) } }
        .sortedWith(compareBy({ ff.records[it].value(sortCol).lowercase() }, { it }))
}

private fun groupOf(ff: Flipfile, rec: FlipRecord): String {
    val g = ff.groupColumn
    if (g >= 0) return rec.value(g)
    val first = rec.value(ff.sortColumn).trim().firstOrNull() ?: return "#"
    return if (first.isLetter()) first.uppercaseChar().toString() else "#"
}

@Composable
private fun RecordList(
    ff: Flipfile,
    order: List<Int>,
    query: String,
    onQuery: (String) -> Unit,
    table: Boolean,
    editing: Boolean,
    ctx: RenderContext,
    listState: LazyListState,
    onOpen: (Int) -> Unit,
    onAdd: () -> Unit,
) {
    val haptics = rememberHaptics()
    Box(Modifier.fillMaxSize()) {
        if (table) {
            RecordTable(ff, order, onOpen)
        } else {
            val notes = remember(ff) { ff.noteBlocks() }
            LazyColumn(state = listState, modifier = Modifier.fillMaxSize(), contentPadding = PaddingValues(bottom = 96.dp)) {
                if (notes.isNotEmpty()) {
                    item { MdBlocks(notes, ctx, Modifier.padding(16.dp)) }
                }
                item {
                    OutlinedTextField(
                        value = query,
                        onValueChange = onQuery,
                        singleLine = true,
                        leadingIcon = { Icon(Icons.Filled.Search, contentDescription = null) },
                        placeholder = { Text(pluralStringResource(R.plurals.search_records, ff.records.size, ff.records.size)) },
                        modifier = Modifier.fillMaxWidth().padding(horizontal = 16.dp, vertical = 8.dp),
                    )
                }
                if (order.isEmpty()) {
                    item {
                        Text(
                            stringResource(if (ff.records.isEmpty()) R.string.records_empty else R.string.records_no_match),
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                            modifier = Modifier.padding(24.dp),
                        )
                    }
                }
                var lastGroup: String? = null
                for (idx in order) {
                    val rec = ff.records[idx]
                    val group = groupOf(ff, rec)
                    if (group != lastGroup) {
                        lastGroup = group
                        item(key = "g:$group:$idx") {
                            Text(
                                group.ifEmpty { "—" },
                                style = MaterialTheme.typography.labelLarge,
                                color = ctx.style.link,
                                modifier = Modifier.fillMaxWidth().padding(start = 16.dp, top = 12.dp, bottom = 4.dp),
                            )
                        }
                    }
                    item(key = "r:$idx") {
                        val title = rec.value(ff.titleColumn).ifBlank { stringResource(R.string.record_untitled) }
                        val sub = if (ff.subtitleColumn >= 0) rec.value(ff.subtitleColumn) else ""
                        Column(
                            Modifier.fillMaxWidth().clickable { haptics.tap(); onOpen(idx) }
                                .padding(horizontal = 16.dp, vertical = 10.dp),
                        ) {
                            Text(title, style = MaterialTheme.typography.bodyLarge, maxLines = 1, overflow = TextOverflow.Ellipsis)
                            if (sub.isNotBlank()) {
                                Text(sub, style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant, maxLines = 1)
                            }
                        }
                        HorizontalDivider(Modifier.padding(start = 16.dp), color = ctx.style.colors.rule)
                    }
                }
            }
        }
        if (editing) {
            ExtendedFloatingActionButton(
                onClick = { haptics.confirm(); onAdd() },
                icon = { Icon(Icons.Filled.Add, contentDescription = null) },
                text = { Text(stringResource(R.string.action_add_record)) },
                modifier = Modifier.align(Alignment.BottomEnd).padding(16.dp),
            )
        }
    }
}

@Composable
private fun RecordTable(ff: Flipfile, order: List<Int>, onOpen: (Int) -> Unit) {
    val haptics = rememberHaptics()
    val widths = ff.fields.indices.map { c ->
        val longest = (listOf(ff.fields[c].name) + ff.records.take(200).map { it.value(c) }).maxOfOrNull { it.length } ?: 8
        (longest * 8 + 24).coerceIn(80, 240)
    }
    val total = widths.sum() + 8
    val header = MaterialTheme.colorScheme.surfaceVariant
    // A fixed width inside the horizontal scroll: the lazy column needs a bounded width.
    Box(Modifier.fillMaxSize().horizontalScroll(rememberScrollState())) {
        Column(Modifier.width(total.dp)) {
            Row(Modifier.background(header)) {
                ff.fields.forEachIndexed { c, f ->
                    Text(f.name, fontWeight = FontWeight.SemiBold, maxLines = 1, overflow = TextOverflow.Ellipsis,
                        modifier = Modifier.width(widths[c].dp).padding(10.dp))
                }
            }
            LazyColumn(Modifier.fillMaxWidth(), contentPadding = PaddingValues(bottom = 96.dp)) {
                items(order, key = { it }) { idx ->
                    val rec = ff.records[idx]
                    Row(Modifier.fillMaxWidth().clickable { haptics.tap(); onOpen(idx) }) {
                        ff.fields.indices.forEach { c ->
                            Text(rec.value(c).replace('\n', ' '), maxLines = 1, overflow = TextOverflow.Ellipsis,
                                modifier = Modifier.width(widths[c].dp).padding(10.dp))
                        }
                    }
                    HorizontalDivider()
                }
            }
        }
    }
}

@Composable
private fun RecordPager(
    ff: Flipfile,
    order: List<Int>,
    start: Int,
    editing: Boolean,
    ctx: RenderContext,
    onShow: (Int) -> Unit,
    onChange: (Int, FlipRecord) -> Unit,
    onDelete: (Int) -> Unit,
) {
    if (order.isEmpty()) return
    val haptics = rememberHaptics()
    val pager = rememberPagerState(initialPage = order.indexOf(start).coerceAtLeast(0)) { order.size }
    LaunchedEffect(pager.settledPage) {
        val idx = order.getOrNull(pager.settledPage) ?: return@LaunchedEffect
        if (idx != start) {
            haptics.step()
            onShow(idx)
        }
    }
    HorizontalPager(state = pager, modifier = Modifier.fillMaxSize(), userScrollEnabled = !editing) { page ->
        val idx = order[page]
        RecordCard(ff, idx, ff.records[idx], editing, ctx, onChange, onDelete)
    }
}

@Composable
private fun RecordCard(
    ff: Flipfile,
    idx: Int,
    rec: FlipRecord,
    editing: Boolean,
    ctx: RenderContext,
    onChange: (Int, FlipRecord) -> Unit,
    onDelete: (Int) -> Unit,
) {
    var confirmDelete by remember { mutableStateOf(false) }
    Column(
        Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(20.dp),
        verticalArrangement = Arrangement.spacedBy(14.dp),
    ) {
        Text(
            rec.value(ff.titleColumn).ifBlank { stringResource(R.string.record_untitled) },
            style = MaterialTheme.typography.headlineSmall,
        )
        ff.fields.forEachIndexed { c, f ->
            val v = rec.value(c)
            if (editing) {
                FieldEditor(f, v) { nv ->
                    val vals = List(maxOf(ff.fields.size, rec.values.size)) { k -> if (k == c) nv else rec.value(k) }
                    onChange(idx, FlipRecord(rec.id, vals, null))
                }
            } else if (v.isNotBlank()) {
                Column {
                    Text(f.name, style = MaterialTheme.typography.labelMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
                    FieldValue(f, v, ctx)
                }
            }
        }
        if (editing) {
            TextButton(onClick = { confirmDelete = true }) {
                Icon(Icons.Filled.Delete, contentDescription = null, tint = MaterialTheme.colorScheme.error)
                Text(stringResource(R.string.action_delete_record), color = MaterialTheme.colorScheme.error,
                    modifier = Modifier.padding(start = 4.dp))
            }
        }
    }
    if (confirmDelete) {
        ConfirmDialog(
            title = stringResource(R.string.delete_record_title),
            body = stringResource(R.string.delete_record_body, rec.value(ff.titleColumn).ifBlank { "—" }),
            confirm = stringResource(R.string.action_delete),
            destructive = true,
            onConfirm = { confirmDelete = false; onDelete(idx) },
            onDismiss = { confirmDelete = false },
        )
    }
}

/** A value shown by its field type: phone numbers dial, addresses write, links open. */
@Composable
private fun FieldValue(f: Field, v: String, ctx: RenderContext) {
    val uri = LocalUriHandler.current
    val haptics = rememberHaptics()
    fun open(target: String) {
        haptics.tap()
        runCatching { uri.openUri(target) }
    }
    when (f.type) {
        "boolean" -> Text(stringResource(if (v == "true") R.string.value_yes else if (v == "false") R.string.value_no else R.string.value_raw, v))
        "date" -> Text(formatDate(v))
        "currency" -> Text(if (f.currency != null) "$v ${f.currency}" else v)
        "phone" -> LinkText(v) { open("tel:" + v.filter { it.isDigit() || it == '+' }) }
        "email" -> LinkText(v) { open("mailto:$v") }
        "url" -> LinkText(v) { open(if (v.contains("://")) v else "https://$v") }
        "image" -> {
            val bmp = rememberImage(ctx.images, v)
            if (bmp != null) {
                Image(bmp, contentDescription = f.name, contentScale = ContentScale.FillWidth,
                    modifier = Modifier.fillMaxWidth().heightIn(max = 320.dp))
            } else Text(v, color = MaterialTheme.colorScheme.onSurfaceVariant)
        }
        else -> Text(v, style = MaterialTheme.typography.bodyLarge)
    }
}

@Composable
private fun LinkText(text: String, onClick: () -> Unit) {
    Text(
        text,
        color = MaterialTheme.colorScheme.primary,
        textDecoration = TextDecoration.Underline,
        style = MaterialTheme.typography.bodyLarge,
        modifier = Modifier.clickable(onClick = onClick),
    )
}

private fun formatDate(v: String): String = runCatching {
    LocalDate.parse(v).format(DateTimeFormatter.ofLocalizedDate(FormatStyle.MEDIUM))
}.getOrDefault(v)

/** The form control for one field while editing. */
@Composable
private fun FieldEditor(f: Field, v: String, onValue: (String) -> Unit) {
    when (f.type) {
        "boolean" -> Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
            Text(f.name, modifier = Modifier.weight(1f))
            Switch(checked = v == "true", onCheckedChange = { onValue(if (it) "true" else "false") })
        }
        "choice" -> {
            var open by remember { mutableStateOf(false) }
            Column {
                Text(f.name, style = MaterialTheme.typography.labelMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
                Box {
                    OutlinedButton(onClick = { open = true }) { Text(v.ifBlank { "—" }) }
                    DropdownMenu(expanded = open, onDismissRequest = { open = false }) {
                        for (o in listOf("") + f.options) {
                            DropdownMenuItem(text = { Text(o.ifBlank { "—" }) }, onClick = { open = false; onValue(o) })
                        }
                    }
                }
            }
        }
        else -> OutlinedTextField(
            value = v,
            onValueChange = onValue,
            label = { Text(f.name) },
            singleLine = f.type != "longtext",
            minLines = if (f.type == "longtext") 3 else 1,
            placeholder = when (f.type) {
                "date" -> ({ Text("YYYY-MM-DD") })
                "time" -> ({ Text("HH:MM") })
                "image" -> ({ Text("image:…") })
                else -> null
            },
            keyboardOptions = KeyboardOptions(
                keyboardType = when (f.type) {
                    "number", "currency" -> KeyboardType.Decimal
                    "phone" -> KeyboardType.Phone
                    "email" -> KeyboardType.Email
                    "url" -> KeyboardType.Uri
                    else -> KeyboardType.Text
                },
            ),
            modifier = Modifier.fillMaxWidth(),
        )
    }
}
