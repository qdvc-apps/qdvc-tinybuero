package qdvc.tinybuero.android.app

import android.net.Uri
import android.provider.DocumentsContract
import androidx.activity.compose.BackHandler
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.WindowInsets
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.isImeVisible
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyListState
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Description
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Scaffold
import androidx.compose.material3.SnackbarHost
import androidx.compose.material3.SnackbarHostState
import androidx.compose.material3.Surface
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.res.stringResource
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import qdvc.tinybuero.android.app.ui.components.BottomBar
import qdvc.tinybuero.android.app.ui.components.ConfirmDialog
import qdvc.tinybuero.android.app.ui.components.EmptyState
import qdvc.tinybuero.android.app.ui.components.OverlayHost
import qdvc.tinybuero.android.app.ui.components.SlotSwitchHost
import qdvc.tinybuero.android.app.ui.components.TextPromptDialog
import qdvc.tinybuero.android.app.ui.document.DocumentScreen
import qdvc.tinybuero.android.app.ui.home.HomeScreen
import qdvc.tinybuero.android.app.ui.home.kindName
import qdvc.tinybuero.android.app.ui.outline.OutlineScreen
import qdvc.tinybuero.android.app.ui.present.PresentScreen
import qdvc.tinybuero.android.app.ui.settings.SettingsScreen
import qdvc.tinybuero.android.app.ui.switcher.SwitcherScreen
import qdvc.tinybuero.android.app.ui.theme.TinyBueroTheme
import qdvc.tinybuero.android.app.ui.theme.resolveDark

@Composable
fun AppRoot(vm: AppViewModel, onDarkResolved: (Boolean) -> Unit) {
    val mode by vm.themeMode.collectAsStateWithLifecycle()
    val dark = resolveDark(mode)
    // Keep the system-bar icon contrast in step with the app's own light/dark mode.
    LaunchedEffect(dark) { onDarkResolved(dark) }
    TinyBueroTheme(dark = dark) {
        // The root Surface provides LocalContentColor, so no Text falls back to
        // black in dark mode (Cursed Knowledge).
        Surface(Modifier.fillMaxSize(), color = MaterialTheme.colorScheme.background) {
            AppContent(vm)
        }
    }
}

/** A readable name for a folder the user picked: the last part of its tree path. */
private fun treeName(tree: Uri): String {
    val id = runCatching { DocumentsContract.getTreeDocumentId(tree) }.getOrNull() ?: return tree.toString()
    val path = id.substringAfter(':', id).trimEnd('/')
    return path.substringAfterLast('/').ifEmpty { id.substringBefore(':') }
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun AppContent(vm: AppViewModel) {
    val context = LocalContext.current

    val themeMode by vm.themeMode.collectAsStateWithLifecycle()
    val workspaces by vm.workspaces.collectAsStateWithLifecycle()
    val tab by vm.tab.collectAsStateWithLifecycle()
    val browse by vm.browse.collectAsStateWithLifecycle()
    val docs by vm.docs.collectAsStateWithLifecycle()
    val currentKey by vm.currentKey.collectAsStateWithLifecycle()
    val views by vm.views.collectAsStateWithLifecycle()
    val prompt by vm.prompt.collectAsStateWithLifecycle()
    val overlay by vm.overlay.collectAsStateWithLifecycle()
    val message by vm.message.collectAsStateWithLifecycle()

    val current = docs.firstOrNull { it.key == currentKey }

    // List positions live here, above the AnimatedContent that swaps tabs,
    // because that discards the outgoing tab's composition (spec B2). Each open
    // document keeps its own position.
    val homeListState = rememberLazyListState()
    val docListStates = remember { HashMap<String, LazyListState>() }
    fun listStateFor(key: String) = docListStates.getOrPut(key) { LazyListState() }

    val snackbarHost = remember { SnackbarHostState() }
    LaunchedEffect(message) {
        val m = message ?: return@LaunchedEffect
        snackbarHost.showSnackbar(context.getString(m.res, *m.args.toTypedArray()))
        vm.clearMessage(m.id)
    }

    // The system pickers. Which document a picker is for is kept across the
    // activity being recreated while the picker is up.
    var pendingImageKey by rememberSaveable { mutableStateOf<String?>(null) }
    var pendingCopyKey by rememberSaveable { mutableStateOf<String?>(null) }
    val addFolder = rememberLauncherForActivityResult(ActivityResultContracts.OpenDocumentTree()) { uri ->
        if (uri != null) vm.addWorkspace(uri, treeName(uri))
    }
    val imageFolder = rememberLauncherForActivityResult(ActivityResultContracts.OpenDocumentTree()) { uri ->
        val key = pendingImageKey
        pendingImageKey = null
        if (uri != null && key != null) vm.grantImageFolder(key, uri, treeName(uri))
    }
    val openFile = rememberLauncherForActivityResult(ActivityResultContracts.OpenDocument()) { uri ->
        if (uri != null) vm.openUri(uri, persist = true)
    }
    val saveCopy = rememberLauncherForActivityResult(ActivityResultContracts.CreateDocument("application/octet-stream")) { uri ->
        val key = pendingCopyKey
        pendingCopyKey = null
        if (uri != null && key != null) vm.saveCopyTo(key, uri)
    }

    // System back on another slot returns to Home (spec A2). Screens that have
    // their own step back (a folder, a record, edit mode, an overlay) register
    // later handlers, which take precedence.
    BackHandler(enabled = overlay == null && tab != Tab.HOME) { vm.selectTab(Tab.HOME) }

    Box(Modifier.fillMaxSize()) {
        Scaffold(
            bottomBar = {
                // Hidden while the keyboard is up (spec B2; Cursed Knowledge
                // "The keyboard leaves a huge gap").
                if (!WindowInsets.isImeVisible) {
                    BottomBar(current = tab, documentOpen = current != null, onSelect = vm::selectTab)
                }
            },
            snackbarHost = { SnackbarHost(snackbarHost) },
            // The bottom bar owns the bottom edge, each screen's top bar the top.
            contentWindowInsets = WindowInsets(0, 0, 0, 0),
        ) { padding ->
            Box(Modifier.fillMaxSize().padding(bottom = padding.calculateBottomPadding())) {
                SlotSwitchHost(target = tab) { shownTab ->
                    when (shownTab) {
                        Tab.HOME -> HomeScreen(
                            workspaces = workspaces,
                            browse = browse,
                            listState = homeListState,
                            onAddWorkspace = { addFolder.launch(null) },
                            onOpenFile = { openFile.launch(arrayOf("*/*")) },
                            onOpenWorkspace = vm::openWorkspace,
                            onRemoveWorkspace = vm::askRemoveWorkspace,
                            onOpenChild = { vm.openChild(it) },
                            onUp = { vm.browseUp() },
                            onRefresh = { vm.refreshFolder() },
                            onNew = vm::askNewDocument,
                            onSettings = vm::openSettings,
                        )
                        Tab.DOCUMENT -> if (current == null) NoDocument() else DocumentScreen(
                            doc = current,
                            view = views[current.key] ?: DocView(),
                            listState = listStateFor(current.key),
                            onView = { change -> vm.setView(current.key, change) },
                            onEdit = { vm.startEditing(current.key) },
                            onDone = { vm.finishEditing(current.key) },
                            onDiscard = { vm.askDiscard(current.key) },
                            onText = { vm.updateText(current.key, it) },
                            onSaveCopy = {
                                pendingCopyKey = current.key
                                saveCopy.launch(current.name)
                            },
                            onPresent = { vm.present(current.key) },
                            onClose = { vm.askClose(current.key) },
                            onChooseImageFolder = {
                                pendingImageKey = current.key
                                imageFolder.launch(current.uri)
                            },
                            onMessage = { res, arg -> vm.show(res, arg) },
                        )
                        Tab.OUTLINE -> if (current == null) NoDocument() else OutlineScreen(
                            doc = current,
                            view = views[current.key] ?: DocView(),
                            onJump = { target, isCard -> vm.jumpTo(current.key, target, isCard) },
                            onRecord = { idx ->
                                vm.setView(current.key) { it.copy(recordIndex = idx, table = false) }
                                vm.selectTab(Tab.DOCUMENT)
                            },
                        )
                        Tab.OPEN -> SwitcherScreen(
                            docs = docs,
                            currentKey = currentKey,
                            onSelect = vm::select,
                            onClose = vm::askClose,
                        )
                    }
                }
            }
        }

        OverlayHost(target = overlay) { shown ->
            when (shown) {
                null -> Unit
                Overlay.Settings -> SettingsScreen(
                    themeMode = themeMode,
                    workspaces = workspaces,
                    onSetMode = { vm.setThemeMode(it) },
                    onRemoveWorkspace = vm::askRemoveWorkspace,
                    onClose = vm::closeOverlay,
                )
                is Overlay.Present -> {
                    val d = docs.firstOrNull { it.key == shown.key }
                    if (d == null) {
                        LaunchedEffect(shown) { vm.closeOverlay() }
                    } else {
                        PresentScreen(
                            doc = d,
                            startPage = shown.startPage,
                            onPage = { p -> vm.setView(d.key) { it.copy(page = p) } },
                            onClose = vm::closeOverlay,
                        )
                    }
                }
            }
        }
    }

    Prompts(prompt, docs, vm)
}

@Composable
private fun NoDocument() {
    EmptyState(
        icon = Icons.Filled.Description,
        title = stringResource(R.string.no_document_title),
        body = stringResource(R.string.no_document_body),
    )
}

/** The current dialog, if any. Dialogs are their own windows, so they sit above everything. */
@Composable
private fun Prompts(prompt: Prompt?, docs: List<OpenDoc>, vm: AppViewModel) {
    fun name(key: String) = docs.firstOrNull { it.key == key }?.name ?: ""
    when (prompt) {
        null -> Unit
        is Prompt.RestoreDraft -> ConfirmDialog(
            title = stringResource(R.string.restore_title),
            body = stringResource(R.string.restore_body, name(prompt.key)),
            confirm = stringResource(R.string.action_restore),
            onConfirm = { vm.restoreDraft(prompt.key) },
            // Dismissing keeps the draft, so it is offered again next time.
            onDismiss = vm::dismissPrompt,
            dismiss = stringResource(R.string.action_not_now),
            neutral = stringResource(R.string.action_discard_draft),
            onNeutral = { vm.dropDraft(prompt.key) },
        )
        is Prompt.CloseUnsaved -> ConfirmDialog(
            title = stringResource(R.string.close_unsaved_title),
            body = stringResource(R.string.close_unsaved_body, name(prompt.key)),
            confirm = stringResource(R.string.action_save),
            onConfirm = { vm.close(prompt.key, save = true) },
            onDismiss = vm::dismissPrompt,
            neutral = stringResource(R.string.action_dont_save),
            onNeutral = { vm.close(prompt.key, save = false) },
        )
        is Prompt.Discard -> ConfirmDialog(
            title = stringResource(R.string.discard_title),
            body = stringResource(R.string.discard_body, name(prompt.key)),
            confirm = stringResource(R.string.action_discard),
            destructive = true,
            onConfirm = { vm.discardEdits(prompt.key) },
            onDismiss = vm::dismissPrompt,
        )
        is Prompt.NewDocument -> TextPromptDialog(
            title = stringResource(R.string.new_document_title, stringResource(kindName(prompt.kind))),
            label = stringResource(R.string.new_document_label),
            confirm = stringResource(R.string.action_create),
            onConfirm = { vm.createDocument(prompt.kind, it) },
            onDismiss = vm::dismissPrompt,
        )
        is Prompt.RemoveWorkspace -> ConfirmDialog(
            title = stringResource(R.string.remove_folder_title),
            body = stringResource(R.string.remove_folder_body, prompt.workspace.name),
            confirm = stringResource(R.string.action_remove),
            destructive = true,
            onConfirm = { vm.removeWorkspace(prompt.workspace) },
            onDismiss = vm::dismissPrompt,
        )
    }
}
