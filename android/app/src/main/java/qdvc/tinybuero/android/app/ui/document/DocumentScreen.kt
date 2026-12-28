package qdvc.tinybuero.android.app.ui.document

import androidx.activity.compose.BackHandler
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyListState
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material.icons.filled.Edit
import androidx.compose.material.icons.filled.Image
import androidx.compose.material.icons.filled.MoreVert
import androidx.compose.material.icons.filled.Slideshow
import androidx.compose.material3.DropdownMenu
import androidx.compose.material3.DropdownMenuItem
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.TopAppBar
import androidx.compose.material3.TopAppBarDefaults
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalUriHandler
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import qdvc.tinybuero.android.app.DocView
import qdvc.tinybuero.android.app.ImageState
import qdvc.tinybuero.android.app.OpenDoc
import qdvc.tinybuero.android.app.R
import qdvc.tinybuero.android.app.core.DocKind
import qdvc.tinybuero.android.app.core.Flipfile
import qdvc.tinybuero.android.app.core.FrontMatter
import qdvc.tinybuero.android.app.core.Glidedeck
import qdvc.tinybuero.android.app.core.MarkdownInline
import qdvc.tinybuero.android.app.core.MdBlock
import qdvc.tinybuero.android.app.core.ParsedDoc
import qdvc.tinybuero.android.app.core.Slugger
import qdvc.tinybuero.android.app.ui.components.Pill
import qdvc.tinybuero.android.app.ui.components.appBarColors
import qdvc.tinybuero.android.app.ui.components.rememberHaptics
import qdvc.tinybuero.android.app.ui.components.topOnlyInsets
import qdvc.tinybuero.android.app.ui.render.ImageCache
import qdvc.tinybuero.android.app.ui.render.RenderContext
import qdvc.tinybuero.android.app.ui.render.RenderStyle
import qdvc.tinybuero.android.app.ui.theme.Brand
import qdvc.tinybuero.android.app.ui.theme.LocalTinyColors

/** Front matter keys in the order writers keep them (COMMON §3). */
private val KEY_ORDER = listOf("tinybuero", "title", "lang", "font", "theme", "glide", "transition", "card-numbers", "sort", "group")

/** The `font` key as a Compose font family: the platform's own sans, serif or monospace. */
fun fontFamilyOf(font: String): FontFamily = when (font) {
    "serif" -> FontFamily.Serif
    "mono" -> FontFamily.Monospace
    else -> FontFamily.SansSerif
}

/** The parsed form of an open document, kept for as long as its text doesn't change. */
class Parsed(val doc: ParsedDoc, val flipfile: Flipfile?)

fun parseOpenDoc(d: OpenDoc): Parsed {
    val doc = ParsedDoc.parse(d.text)
    val ff = when (d.kind) {
        DocKind.FLIPFILE -> Flipfile.parse(doc)
        DocKind.CSV -> Flipfile.parseCsv(d.text)
        else -> null
    }
    return Parsed(doc, ff)
}

/**
 * The Document tab: the open document in its viewer, read-only until Edit
 * (CONCEPT §2). In edit mode the top bar takes the type's colour, so it is
 * always obvious that taps change the file; Done writes it.
 */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun DocumentScreen(
    doc: OpenDoc,
    view: DocView,
    listState: LazyListState,
    onView: ((DocView) -> DocView) -> Unit,
    onEdit: () -> Unit,
    onDone: () -> Unit,
    onDiscard: () -> Unit,
    onText: (String) -> Unit,
    onSaveCopy: () -> Unit,
    onPresent: () -> Unit,
    onClose: () -> Unit,
    onChooseImageFolder: () -> Unit,
    onMessage: (Int, String) -> Unit,
) {
    val haptics = rememberHaptics()
    val colors = LocalTinyColors.current
    val parsed = remember(doc.text) { parseOpenDoc(doc) }
    val images = remember(doc.images) { ImageCache(doc.images) }
    val font = fontFamilyOf(parsed.doc.font())
    val shownAs = doc.kind.shownAs
    val uriHandler = LocalUriHandler.current
    var menu by remember { mutableStateOf(false) }

    val recordOpen = shownAs == DocKind.FLIPFILE && view.recordIndex >= 0
    val closeRecord = { onView { it.copy(recordIndex = -1, recordId = null) } }
    // One handler for the toolbar arrow and system back (spec A2): a record
    // goes back to the list; otherwise, while editing, back means Done.
    BackHandler(enabled = recordOpen || doc.editing) {
        if (recordOpen) closeRecord() else onDone()
    }

    val onLink: (String) -> Unit = { href ->
        when {
            href.startsWith("#") -> {
                val anchor = href.drop(1)
                if (shownAs == DocKind.GLIDEDECK) {
                    val page = cardFor(parsed.doc, anchor)
                    if (page != null) onView { it.copy(page = page) } else onMessage(R.string.msg_anchor_missing, href)
                } else {
                    val block = headingFor(parsed.doc, anchor)
                    if (block != null) onView { it.copy(scrollToBlock = block) } else onMessage(R.string.msg_anchor_missing, href)
                }
            }
            Regex("^[A-Za-z][A-Za-z0-9+.-]*:").containsMatchIn(href) ->
                runCatching { uriHandler.openUri(href) }.onFailure { onMessage(R.string.msg_link_failed, href) }
            else -> onMessage(R.string.msg_relative_link, href)
        }
    }

    val editBar = colors.editBar(doc.kind)
    Scaffold(
        topBar = {
            TopAppBar(
                navigationIcon = {
                    if (recordOpen) {
                        IconButton(onClick = { haptics.tap(); closeRecord() }) {
                            Icon(Icons.AutoMirrored.Filled.ArrowBack, contentDescription = stringResource(R.string.action_back))
                        }
                    }
                },
                title = {
                    Column {
                        Text(
                            parsed.doc.title() ?: doc.name,
                            maxLines = 1,
                            overflow = TextOverflow.Ellipsis,
                        )
                        Row(verticalAlignment = Alignment.CenterVertically) {
                            Text(
                                if (doc.editing) stringResource(R.string.status_editing) else doc.name,
                                style = MaterialTheme.typography.labelMedium,
                                color = if (doc.editing) Color.White.copy(alpha = 0.85f) else MaterialTheme.colorScheme.onSurfaceVariant,
                                maxLines = 1,
                                overflow = TextOverflow.Ellipsis,
                                modifier = Modifier.weight(1f, fill = false),
                            )
                            if (!doc.editing && !doc.canEdit) {
                                Spacer(Modifier.width(6.dp))
                                Pill(stringResource(R.string.status_read_only))
                            }
                        }
                    }
                },
                actions = {
                    if (doc.editing) {
                        TextButton(onClick = { haptics.confirm(); onDone() }) {
                            Text(stringResource(R.string.action_done), color = Color.White)
                        }
                    } else if (doc.canEdit) {
                        IconButton(onClick = { haptics.tap(); onEdit() }) {
                            Icon(Icons.Filled.Edit, contentDescription = stringResource(R.string.action_edit))
                        }
                    }
                    if (!doc.editing && shownAs == DocKind.GLIDEDECK) {
                        IconButton(onClick = { haptics.tap(); onPresent() }) {
                            Icon(Icons.Filled.Slideshow, contentDescription = stringResource(R.string.action_present))
                        }
                    }
                    Box {
                        IconButton(onClick = { haptics.tap(); menu = true }) {
                            Icon(
                                Icons.Filled.MoreVert,
                                contentDescription = stringResource(R.string.action_more),
                                tint = if (doc.editing) Color.White else MaterialTheme.colorScheme.onSurface,
                            )
                        }
                        DocumentMenu(
                            expanded = menu,
                            doc = doc,
                            parsed = parsed,
                            view = view,
                            onDismiss = { menu = false },
                            onView = onView,
                            onText = onText,
                            onDiscard = onDiscard,
                            onSaveCopy = onSaveCopy,
                            onClose = onClose,
                        )
                    }
                },
                colors = if (doc.editing) {
                    TopAppBarDefaults.topAppBarColors(
                        containerColor = editBar,
                        scrolledContainerColor = editBar,
                        titleContentColor = Color.White,
                        navigationIconContentColor = Color.White,
                        actionIconContentColor = Color.White,
                    )
                } else appBarColors(),
            )
        },
        contentWindowInsets = topOnlyInsets,
    ) { padding ->
        Column(Modifier.fillMaxSize().padding(padding)) {
            ImageBanner(doc, onChooseImageFolder)
            val style = RenderStyle(
                font = font,
                text = colors.text,
                muted = colors.muted,
                link = colors.typeColour(doc.kind),
                colors = colors,
            )
            val ctx = RenderContext(style, images, onLink)
            Box(Modifier.weight(1f).fillMaxWidth()) {
                when (shownAs) {
                    DocKind.GLIDEDECK -> GlidedeckScreen(
                        doc = parsed.doc,
                        editing = doc.editing,
                        page = view.page,
                        onPage = { p -> onView { it.copy(page = p) } },
                        font = font,
                        colors = colors,
                        images = images,
                        onLink = onLink,
                        onText = onText,
                    )
                    DocKind.FLIPFILE -> FlipfileScreen(
                        ff = parsed.flipfile ?: Flipfile.parseCsv(""),
                        editing = doc.editing,
                        view = view,
                        onView = onView,
                        ctx = ctx,
                        listState = listState,
                        onText = onText,
                    )
                    else -> LongpageScreen(
                        doc = parsed.doc,
                        editing = doc.editing,
                        ctx = ctx,
                        listState = listState,
                        scrollToBlock = view.scrollToBlock,
                        onScrolled = { onView { it.copy(scrollToBlock = null) } },
                        onText = onText,
                    )
                }
            }
        }
    }
}

@Composable
private fun DocumentMenu(
    expanded: Boolean,
    doc: OpenDoc,
    parsed: Parsed,
    view: DocView,
    onDismiss: () -> Unit,
    onView: ((DocView) -> DocView) -> Unit,
    onText: (String) -> Unit,
    onDiscard: () -> Unit,
    onSaveCopy: () -> Unit,
    onClose: () -> Unit,
) {
    val haptics = rememberHaptics()
    fun item(label: String, action: () -> Unit): @Composable () -> Unit = {
        DropdownMenuItem(text = { Text(label) }, onClick = { haptics.tap(); onDismiss(); action() })
    }
    DropdownMenu(expanded = expanded, onDismissRequest = onDismiss) {
        if (doc.kind.shownAs == DocKind.FLIPFILE) {
            item(stringResource(if (view.table) R.string.action_show_list else R.string.action_show_table)) {
                onView { it.copy(table = !it.table, recordIndex = -1) }
            }()
        }
        // The font is a document setting (D24), so it changes only while editing,
        // and only in TinyBüro's own files, which have front matter to hold it.
        if (doc.editing && doc.kind != DocKind.MARKDOWN && parsed.doc.frontMatter.present) {
            HorizontalDivider()
            Text(
                stringResource(R.string.menu_font),
                style = MaterialTheme.typography.labelMedium,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
                modifier = Modifier.padding(horizontal = 16.dp, vertical = 6.dp),
            )
            val current = parsed.doc.font()
            for ((value, res) in listOf("sans" to R.string.font_sans, "serif" to R.string.font_serif, "mono" to R.string.font_mono)) {
                item((if (value == current) "✓ " else "    ") + stringResource(res)) {
                    if (value != current) {
                        // "sans" is the default, so choosing it removes the key.
                        onText(FrontMatter.withString(parsed.doc.source, "font", value.takeIf { it != "sans" }, KEY_ORDER))
                    }
                }()
            }
            HorizontalDivider()
        }
        if (doc.editing && doc.dirty) item(stringResource(R.string.action_discard_changes), onDiscard)()
        if (!doc.editing) item(stringResource(R.string.action_save_copy), onSaveCopy)()
        item(stringResource(R.string.action_close_document), onClose)()
    }
}

/** Shown when the document has images that can't be read yet (COMMON §9.4). */
@Composable
private fun ImageBanner(doc: OpenDoc, onChooseFolder: () -> Unit) {
    val text = when (doc.imageState) {
        ImageState.NEEDS_FOLDER -> stringResource(R.string.images_need_folder)
        ImageState.MISSING -> stringResource(R.string.images_missing, DocKind.sidecarName(doc.name))
        else -> return
    }
    Row(
        Modifier.fillMaxWidth().background(MaterialTheme.colorScheme.surfaceVariant).padding(horizontal = 16.dp, vertical = 8.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Icon(Icons.Filled.Image, contentDescription = null, tint = Brand.Sky)
        Text(text, style = MaterialTheme.typography.bodySmall, modifier = Modifier.weight(1f).padding(horizontal = 12.dp))
        if (doc.imageState == ImageState.NEEDS_FOLDER) {
            TextButton(onClick = onChooseFolder) { Text(stringResource(R.string.action_choose_folder)) }
        }
    }
}

/** The block index of the heading whose GitHub-style anchor is [anchor] (COMMON §4.5). */
fun headingFor(doc: ParsedDoc, anchor: String): Int? {
    val slugger = Slugger()
    doc.blocks.forEachIndexed { i, b ->
        val h = b.block as? MdBlock.Heading ?: return@forEachIndexed
        if (slugger.slug(MarkdownInline.plainText(MarkdownInline.parse(h.text))) == anchor) return i
    }
    return null
}

/** The card a `#id` link points to: a card's `id`, else the card holding that heading. */
fun cardFor(doc: ParsedDoc, anchor: String): Int? {
    val cards = Glidedeck.cards(doc)
    cards.indexOfFirst { it.id == anchor }.takeIf { it >= 0 }?.let { return it }
    val block = headingFor(doc, anchor) ?: return null
    return cards.indexOfFirst { block in it.flow }.takeIf { it >= 0 }
}
