package qdvc.tinybuero.android.app.ui.document

import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.LazyListState
import androidx.compose.foundation.lazy.itemsIndexed
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Add
import androidx.compose.material.icons.filled.ArrowDownward
import androidx.compose.material.icons.filled.ArrowUpward
import androidx.compose.material.icons.filled.Delete
import androidx.compose.material3.DropdownMenu
import androidx.compose.material3.DropdownMenuItem
import androidx.compose.material3.ExtendedFloatingActionButton
import androidx.compose.material3.Icon
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.unit.dp
import qdvc.tinybuero.android.app.R
import qdvc.tinybuero.android.app.core.BlockEdits
import qdvc.tinybuero.android.app.core.ParsedDoc
import qdvc.tinybuero.android.app.ui.components.rememberHaptics
import qdvc.tinybuero.android.app.ui.render.MdBlockView
import qdvc.tinybuero.android.app.ui.render.RenderContext

/** What the block editor is working on. */
private sealed interface BlockEdit {
    data class Existing(val index: Int) : BlockEdit
    data class New(val after: Int, val template: String) : BlockEdit
}

/**
 * A longpage: one column of blocks (LONGPAGE.md §4). In edit mode, tapping a
 * block opens its Markdown in the editor, and "Add" inserts a new block after
 * the one last tapped.
 */
@Composable
fun LongpageScreen(
    doc: ParsedDoc,
    editing: Boolean,
    ctx: RenderContext,
    listState: LazyListState,
    scrollToBlock: Int?,
    onScrolled: () -> Unit,
    onText: (String) -> Unit,
) {
    val haptics = rememberHaptics()
    var edit by remember { mutableStateOf<BlockEdit?>(null) }
    var anchor by remember { mutableStateOf(-1) }
    var addMenu by remember { mutableStateOf(false) }

    LaunchedEffect(scrollToBlock) {
        if (scrollToBlock != null && scrollToBlock < doc.blocks.size) {
            listState.animateScrollToItem(scrollToBlock)
            onScrolled()
        }
    }

    Box(Modifier.fillMaxSize()) {
        LazyColumn(
            state = listState,
            modifier = Modifier.fillMaxSize(),
            contentPadding = PaddingValues(start = 20.dp, end = 20.dp, top = 16.dp, bottom = 96.dp),
        ) {
            itemsIndexed(doc.blocks, key = { i, b -> "$i:${b.startLine}" }) { i, b ->
                val mod = if (editing) {
                    Modifier
                        .fillMaxWidth()
                        .padding(vertical = 4.dp)
                        .border(1.dp, ctx.style.colors.rule, RoundedCornerShape(6.dp))
                        .clickable { haptics.tap(); anchor = i; edit = BlockEdit.Existing(i) }
                        .padding(8.dp)
                } else {
                    Modifier.fillMaxWidth().padding(vertical = 6.dp)
                }
                // Readable line length on wide screens (LONGPAGE.md §4).
                Box(Modifier.fillMaxWidth(), contentAlignment = Alignment.TopCenter) {
                    Box(mod.widthIn(max = 720.dp)) { MdBlockView(b.block, ctx) }
                }
            }
        }
        if (editing) {
            Box(Modifier.align(Alignment.BottomEnd).padding(16.dp)) {
                ExtendedFloatingActionButton(
                    onClick = { haptics.tap(); addMenu = true },
                    icon = { Icon(Icons.Filled.Add, contentDescription = null) },
                    text = { Text(stringResource(R.string.action_add_block)) },
                )
                DropdownMenu(expanded = addMenu, onDismissRequest = { addMenu = false }) {
                    val after = if (anchor in doc.blocks.indices) anchor else doc.blocks.size - 1
                    for ((label, template) in blockTemplates()) {
                        DropdownMenuItem(
                            text = { Text(label) },
                            onClick = {
                                haptics.tap()
                                addMenu = false
                                edit = BlockEdit.New(after, template)
                            },
                        )
                    }
                }
            }
        }
    }

    when (val e = edit) {
        null -> Unit
        is BlockEdit.Existing -> if (e.index < doc.blocks.size) {
            val i = e.index
            SourceEditorDialog(
                title = stringResource(R.string.edit_block_title),
                initial = doc.blockEditText(i),
                hint = stringResource(R.string.edit_block_hint),
                onApply = { onText(BlockEdits.replace(doc, i, it)); edit = null },
                onDismiss = { edit = null },
                actions = listOfNotNull(
                    if (i > 0) EditorAction(stringResource(R.string.action_move_up), Icons.Filled.ArrowUpward) {
                        onText(BlockEdits.move(doc, i, -1)); anchor = i - 1; edit = null
                    } else null,
                    if (i < doc.blocks.size - 1) EditorAction(stringResource(R.string.action_move_down), Icons.Filled.ArrowDownward) {
                        onText(BlockEdits.move(doc, i, 1)); anchor = i + 1; edit = null
                    } else null,
                    EditorAction(stringResource(R.string.action_delete), Icons.Filled.Delete, destructive = true) {
                        onText(BlockEdits.delete(doc, i)); anchor = i - 1; edit = null
                    },
                ),
            )
        }
        is BlockEdit.New -> SourceEditorDialog(
            title = stringResource(R.string.add_block_title),
            initial = e.template,
            hint = stringResource(R.string.edit_block_hint),
            onApply = { text ->
                if (text.isNotBlank()) {
                    onText(BlockEdits.insertAfter(doc, e.after, text))
                    anchor = e.after + 1
                }
                edit = null
            },
            onDismiss = { edit = null },
        )
    }
}

/** The "Add" menu: a label and the Markdown the new block starts with. */
@Composable
private fun blockTemplates(): List<Pair<String, String>> = listOf(
    stringResource(R.string.block_paragraph) to stringResource(R.string.template_paragraph),
    stringResource(R.string.block_heading) to "## " + stringResource(R.string.template_heading),
    stringResource(R.string.block_list) to "- " + stringResource(R.string.template_item) + "\n- " + stringResource(R.string.template_item),
    stringResource(R.string.block_tasks) to "- [ ] " + stringResource(R.string.template_item),
    stringResource(R.string.block_quote) to "> " + stringResource(R.string.template_paragraph),
    stringResource(R.string.block_callout) to "> [!NOTE]\n> " + stringResource(R.string.template_paragraph),
    stringResource(R.string.block_table) to "| A | B |\n| --- | --- |\n|  |  |",
    stringResource(R.string.block_code) to "```\n\n```",
    stringResource(R.string.block_divider) to "---",
)
