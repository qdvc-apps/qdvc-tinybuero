package qdvc.tinybuero.android.app

import android.app.Application
import android.net.Uri
import androidx.annotation.StringRes
import androidx.lifecycle.AndroidViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.Job
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.flow.stateIn
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import qdvc.tinybuero.android.app.core.DocKind
import qdvc.tinybuero.android.app.core.Sidecar
import qdvc.tinybuero.android.app.core.Templates
import qdvc.tinybuero.android.app.core.TextCodec
import qdvc.tinybuero.android.app.data.DocumentStorage
import qdvc.tinybuero.android.app.data.DraftStore
import qdvc.tinybuero.android.app.data.FolderChild
import qdvc.tinybuero.android.app.data.SettingsRepository
import qdvc.tinybuero.android.app.data.ThemeMode
import qdvc.tinybuero.android.app.data.Workspace

/** The four bottom-bar slots (spec A1): home, the open document, its outline, the switcher. */
enum class Tab { HOME, DOCUMENT, OUTLINE, OPEN }

/** Where a document sits inside a workspace, so its image sidecar can be found. */
data class FolderRef(val tree: Uri, val parentDocId: String)

enum class ImageState {
    /** The document refers to no sidecar images. */
    NONE,
    LOADED,
    /** Opened by itself ("Open with"), so the folder beside it can't be read. */
    NEEDS_FOLDER,
    /** The folder is readable but has no sidecar. */
    MISSING,
}

/**
 * A document that is open. [text] is what's shown (and, in edit mode, being
 * edited); [savedText] is what's in the file. Nothing is written until Done.
 */
data class OpenDoc(
    val key: String,
    val uri: Uri,
    val name: String,
    val kind: DocKind,
    val savedText: String,
    val text: String,
    val writable: Boolean,
    val editing: Boolean = false,
    val folder: FolderRef? = null,
    val images: Map<String, ByteArray> = emptyMap(),
    val imageState: ImageState = ImageState.NONE,
) {
    val dirty: Boolean get() = text != savedText
    /** Whether the Edit button is offered (else "Save a copy"). */
    val canEdit: Boolean get() = writable && kind.editable
}

/** View state per open document that is kept on this device and never written to the file. */
data class DocView(
    val page: Int = 0,
    val recordId: String? = null,
    val recordIndex: Int = -1,
    val table: Boolean = false,
    val scrollToBlock: Int? = null,
)

/** The home surface's hierarchy (spec A2): the workspace list, then folders. */
data class BrowseState(
    val workspace: Workspace? = null,
    /** Folders below the workspace root: (document ID, name). Empty = the root. */
    val stack: List<Pair<String, String>> = emptyList(),
    val children: List<FolderChild> = emptyList(),
    val loading: Boolean = false,
) {
    val depth: Int get() = if (workspace == null) 0 else 1 + stack.size
}

/** A message for the snackbar, as a string resource so it can be translated. */
data class UiMessage(@StringRes val res: Int, val args: List<String> = emptyList(), val id: Long = System.nanoTime())

sealed interface Prompt {
    data class RestoreDraft(val key: String) : Prompt
    data class CloseUnsaved(val key: String) : Prompt
    data class Discard(val key: String) : Prompt
    data class NewDocument(val kind: DocKind) : Prompt
    data class RemoveWorkspace(val workspace: Workspace) : Prompt
}

/** Full-screen views over the tabs. */
sealed interface Overlay {
    data object Settings : Overlay
    data class Present(val key: String, val startPage: Int) : Overlay
}

class AppViewModel(app: Application) : AndroidViewModel(app) {

    private val storage = DocumentStorage(app)
    private val settings = SettingsRepository(app)
    private val drafts = DraftStore(app)

    val themeMode: StateFlow<ThemeMode> =
        settings.themeMode.stateIn(viewModelScope, SharingStarted.Eagerly, ThemeMode.AUTOMATIC)
    val workspaces: StateFlow<List<Workspace>> =
        settings.workspaces.stateIn(viewModelScope, SharingStarted.Eagerly, emptyList())

    private val _tab = MutableStateFlow(Tab.HOME)
    val tab: StateFlow<Tab> = _tab.asStateFlow()

    private val _browse = MutableStateFlow(BrowseState())
    val browse: StateFlow<BrowseState> = _browse.asStateFlow()

    private val _docs = MutableStateFlow<List<OpenDoc>>(emptyList())
    val docs: StateFlow<List<OpenDoc>> = _docs.asStateFlow()

    private val _currentKey = MutableStateFlow<String?>(null)
    val currentKey: StateFlow<String?> = _currentKey.asStateFlow()

    private val _views = MutableStateFlow<Map<String, DocView>>(emptyMap())
    val views: StateFlow<Map<String, DocView>> = _views.asStateFlow()

    private val _prompt = MutableStateFlow<Prompt?>(null)
    val prompt: StateFlow<Prompt?> = _prompt.asStateFlow()

    private val _overlay = MutableStateFlow<Overlay?>(null)
    val overlay: StateFlow<Overlay?> = _overlay.asStateFlow()

    private val _message = MutableStateFlow<UiMessage?>(null)
    val message: StateFlow<UiMessage?> = _message.asStateFlow()

    private var draftJob: Job? = null

    fun current(): OpenDoc? = _docs.value.firstOrNull { it.key == _currentKey.value }
    private fun doc(key: String) = _docs.value.firstOrNull { it.key == key }

    private fun updateDoc(key: String, change: (OpenDoc) -> OpenDoc) {
        _docs.update { list -> list.map { if (it.key == key) change(it) else it } }
    }

    fun show(@StringRes res: Int, vararg args: String) {
        _message.value = UiMessage(res, args.toList())
    }

    fun clearMessage(id: Long) {
        if (_message.value?.id == id) _message.value = null
    }

    // ---------------------------------------------------------------- tabs

    fun selectTab(t: Tab) {
        if (t == Tab.HOME && _tab.value == Tab.HOME) {
            // Re-tapping Home goes back to its root (spec A2).
            _browse.value = BrowseState()
        }
        _tab.value = t
    }

    fun setThemeMode(mode: ThemeMode) = viewModelScope.launch { settings.setThemeMode(mode) }

    fun openSettings() { _overlay.value = Overlay.Settings }
    fun closeOverlay() { _overlay.value = null }

    fun present(key: String) {
        _overlay.value = Overlay.Present(key, _views.value[key]?.page ?: 0)
    }

    fun dismissPrompt() { _prompt.value = null }

    // ------------------------------------------------------------- browsing

    fun addWorkspace(tree: Uri, name: String) = viewModelScope.launch {
        storage.takePersistable(tree, write = true)
        val list = workspaces.value
        if (list.none { it.treeUri == tree.toString() }) {
            settings.setWorkspaces(list + Workspace(tree.toString(), name))
        }
    }

    fun askRemoveWorkspace(w: Workspace) { _prompt.value = Prompt.RemoveWorkspace(w) }

    fun removeWorkspace(w: Workspace) = viewModelScope.launch {
        _prompt.value = null
        settings.setWorkspaces(workspaces.value.filter { it.treeUri != w.treeUri })
        storage.releasePersistable(Uri.parse(w.treeUri))
    }

    fun openWorkspace(w: Workspace) {
        _browse.value = BrowseState(workspace = w, loading = true)
        refreshFolder()
    }

    fun openFolder(child: FolderChild) {
        val b = _browse.value
        _browse.value = b.copy(stack = b.stack + (child.docId to child.name), children = emptyList(), loading = true)
        refreshFolder()
    }

    /** One step up the home hierarchy. Returns whether there was a step to take. */
    fun browseUp(): Boolean {
        val b = _browse.value
        return when {
            b.workspace == null -> false
            b.stack.isEmpty() -> { _browse.value = BrowseState(); true }
            else -> {
                _browse.value = b.copy(stack = b.stack.dropLast(1), children = emptyList(), loading = true)
                refreshFolder()
                true
            }
        }
    }

    private fun folderDocId(b: BrowseState): String? {
        val w = b.workspace ?: return null
        return b.stack.lastOrNull()?.first ?: storage.rootDocId(Uri.parse(w.treeUri))
    }

    fun refreshFolder() = viewModelScope.launch {
        val b = _browse.value
        val w = b.workspace ?: return@launch
        val tree = Uri.parse(w.treeUri)
        val parent = folderDocId(b) ?: return@launch
        val children = runCatching { storage.listChildren(tree, parent) }.getOrElse {
            show(R.string.msg_folder_unreadable, w.name)
            emptyList()
        }
        // Only folders and files TinyBüro opens; sidecars and anything else are left out.
        val shown = children
            .filter { it.isFolder || DocKind.fromName(it.name) != null }
            .sortedWith(compareBy<FolderChild>({ !it.isFolder }, { it.name.lowercase() }))
        // Ignore a stale result if the user has moved on meanwhile.
        if (_browse.value.workspace == w && folderDocId(_browse.value) == parent) {
            _browse.value = _browse.value.copy(children = shown, loading = false)
        }
    }

    // -------------------------------------------------------------- opening

    /** Opens a file from the current workspace folder. */
    fun openChild(child: FolderChild) = viewModelScope.launch {
        val b = _browse.value
        val w = b.workspace ?: return@launch
        val parent = folderDocId(b) ?: return@launch
        val kind = DocKind.fromName(child.name) ?: return@launch
        openDocument(child.uri, child.name, kind, child.writable, FolderRef(Uri.parse(w.treeUri), parent))
    }

    /** Opens a file handed over by another app ("Open with") or picked with the file picker. */
    fun openUri(uri: Uri, persist: Boolean) = viewModelScope.launch {
        if (persist) storage.takePersistable(uri, write = true)
        val name = storage.displayName(uri) ?: uri.toString()
        val kind = DocKind.fromName(name)
        if (kind == null) {
            show(R.string.msg_unsupported_file, name)
            return@launch
        }
        openDocument(uri, name, kind, storage.isWritable(uri), null)
    }

    private suspend fun openDocument(uri: Uri, name: String, kind: DocKind, writable: Boolean, folder: FolderRef?) {
        val key = uri.toString()
        if (doc(key) != null) {
            focus(key)
            return
        }
        val text = runCatching { TextCodec.decode(storage.readBytes(uri)) }.getOrElse {
            show(R.string.msg_open_failed, name)
            return
        }
        val doc = OpenDoc(key, uri, name, kind, text, text, writable, folder = folder)
        _docs.update { it + doc }
        focus(key)
        loadImages(key)
        val draft = drafts.load(key)
        if (draft != null && draft != text) _prompt.value = Prompt.RestoreDraft(key) else if (draft != null) drafts.delete(key)
    }

    private fun focus(key: String) {
        _currentKey.value = key
        _tab.value = Tab.DOCUMENT
    }

    /** Creates a new document in the current workspace folder and opens it for editing. */
    fun askNewDocument(kind: DocKind) { _prompt.value = Prompt.NewDocument(kind) }

    fun createDocument(kind: DocKind, title: String) = viewModelScope.launch {
        _prompt.value = null
        val b = _browse.value
        val w = b.workspace ?: return@launch
        val parent = folderDocId(b) ?: return@launch
        val tree = Uri.parse(w.treeUri)
        val clean = title.trim().ifEmpty { "Untitled" }
        val fileName = clean.replace(Regex("[\\\\/:*?\"<>|]"), " ").trim() + "." + kind.extension
        val text = when (kind) {
            DocKind.GLIDEDECK -> Templates.glidedeck(clean)
            DocKind.FLIPFILE -> Templates.flipfile(clean)
            else -> Templates.longpage(clean)
        }
        val uri = runCatching { storage.createFile(tree, parent, fileName) }.getOrNull()
        if (uri == null) {
            show(R.string.msg_create_failed, fileName)
            return@launch
        }
        runCatching { storage.writeBytes(uri, TextCodec.encode(text)) }.onFailure {
            show(R.string.msg_create_failed, fileName)
            return@launch
        }
        refreshFolder()
        openDocument(uri, fileName, kind, true, FolderRef(tree, parent))
        updateDoc(uri.toString()) { it.copy(editing = true) }
    }

    // --------------------------------------------------------------- images

    private fun needsImages(text: String) = text.contains("image:")

    /** Loads the document's image sidecar, if it has one and its folder is readable. */
    private fun loadImages(key: String) = viewModelScope.launch {
        val d = doc(key) ?: return@launch
        if (!needsImages(d.text)) {
            updateDoc(key) { it.copy(imageState = ImageState.NONE) }
            return@launch
        }
        val f = d.folder
        if (f == null) {
            updateDoc(key) { it.copy(imageState = ImageState.NEEDS_FOLDER) }
            return@launch
        }
        val sidecar = runCatching { storage.listChildren(f.tree, f.parentDocId) }.getOrDefault(emptyList())
            .firstOrNull { it.name == DocKind.sidecarName(d.name) }
        if (sidecar == null) {
            updateDoc(key) { it.copy(imageState = ImageState.MISSING) }
            return@launch
        }
        val images = runCatching { Sidecar.read(storage.readBytes(sidecar.uri)) }.getOrNull()
        updateDoc(key) {
            if (images == null) it.copy(imageState = ImageState.MISSING)
            else it.copy(images = images, imageState = ImageState.LOADED)
        }
    }

    /**
     * The user picked the folder that holds a document opened by itself, so
     * its images can be shown. The folder becomes a workspace (A8: the user's
     * files stay put; TinyBüro only reads them where they are).
     */
    fun grantImageFolder(key: String, tree: Uri, name: String) = viewModelScope.launch {
        storage.takePersistable(tree, write = true)
        if (workspaces.value.none { it.treeUri == tree.toString() }) {
            settings.setWorkspaces(workspaces.value + Workspace(tree.toString(), name))
        }
        val d = doc(key) ?: return@launch
        val root = storage.rootDocId(tree)
        val children = runCatching { storage.listChildren(tree, root) }.getOrDefault(emptyList())
        if (children.none { it.name == d.name }) {
            show(R.string.msg_folder_lacks_document, d.name)
            return@launch
        }
        updateDoc(key) { it.copy(folder = FolderRef(tree, root)) }
        loadImages(key)
    }

    // -------------------------------------------------------------- editing

    fun startEditing(key: String) {
        val d = doc(key) ?: return
        if (!d.canEdit) return
        updateDoc(key) { it.copy(editing = true) }
    }

    /** Replaces the document's text while editing, and keeps a recovery draft. */
    fun updateText(key: String, text: String) {
        val d = doc(key) ?: return
        if (!d.editing || d.text == text) return
        updateDoc(key) { it.copy(text = text) }
        draftJob?.cancel()
        draftJob = viewModelScope.launch {
            delay(600)
            drafts.save(key, text)
        }
    }

    /** Done: writes the file if anything changed, then returns to view mode. */
    fun finishEditing(key: String, then: (() -> Unit)? = null) = viewModelScope.launch {
        val d = doc(key) ?: return@launch
        if (!d.dirty) {
            updateDoc(key) { it.copy(editing = false) }
            drafts.delete(key)
            then?.invoke()
            return@launch
        }
        val ok = runCatching { storage.writeBytes(d.uri, TextCodec.encode(d.text)) }.isSuccess
        if (ok) {
            draftJob?.cancel()
            drafts.delete(key)
            updateDoc(key) { it.copy(savedText = it.text, editing = false) }
            if (needsImages(d.text) != needsImages(d.savedText)) loadImages(key)
            then?.invoke()
        } else {
            // Spec A8: a failed write is never silent, and nothing pretends to be saved.
            show(R.string.msg_save_failed, d.name)
        }
    }

    fun askDiscard(key: String) { _prompt.value = Prompt.Discard(key) }

    fun discardEdits(key: String) = viewModelScope.launch {
        _prompt.value = null
        draftJob?.cancel()
        drafts.delete(key)
        updateDoc(key) { it.copy(text = it.savedText, editing = false) }
    }

    fun restoreDraft(key: String) = viewModelScope.launch {
        _prompt.value = null
        val draft = drafts.load(key) ?: return@launch
        updateDoc(key) { if (it.canEdit) it.copy(text = draft, editing = true) else it }
    }

    fun dropDraft(key: String) = viewModelScope.launch {
        _prompt.value = null
        drafts.delete(key)
    }

    /** Writes the document (as shown) to a new file the user picked, and opens that. */
    fun saveCopyTo(key: String, target: Uri) = viewModelScope.launch {
        val d = doc(key) ?: return@launch
        val ok = runCatching { storage.writeBytes(target, TextCodec.encode(d.text)) }.isSuccess
        if (!ok) {
            show(R.string.msg_save_failed, d.name)
            return@launch
        }
        storage.takePersistable(target, write = true)
        openUri(target, persist = false).join()
    }

    // ------------------------------------------------------ open documents

    fun select(key: String) = focus(key)

    fun askClose(key: String) {
        val d = doc(key) ?: return
        if (d.editing && d.dirty) _prompt.value = Prompt.CloseUnsaved(key) else close(key)
    }

    /** Closes a document; with [save], finishes editing first. */
    fun close(key: String, save: Boolean = false) {
        _prompt.value = null
        if (save) {
            finishEditing(key) { removeDoc(key) }
        } else {
            viewModelScope.launch { drafts.delete(key) }
            removeDoc(key)
        }
    }

    private fun removeDoc(key: String) {
        val list = _docs.value
        val idx = list.indexOfFirst { it.key == key }
        if (idx < 0) return
        val rest = list.filter { it.key != key }
        _docs.value = rest
        _views.update { it - key }
        if (_currentKey.value == key) {
            _currentKey.value = rest.getOrNull(idx.coerceAtMost(rest.size - 1))?.key
        }
        if (_currentKey.value == null && _tab.value != Tab.HOME && _tab.value != Tab.OPEN) _tab.value = Tab.HOME
    }

    fun view(key: String): DocView = _views.value[key] ?: DocView()

    fun setView(key: String, change: (DocView) -> DocView) {
        _views.update { it + (key to change(it[key] ?: DocView())) }
    }

    /** From the outline: show a block or card in the Document tab. */
    fun jumpTo(key: String, target: Int, isCard: Boolean) {
        setView(key) { if (isCard) it.copy(page = target) else it.copy(scrollToBlock = target) }
        _tab.value = Tab.DOCUMENT
    }

    /**
     * Back in the app: documents being viewed are re-read, so a change made
     * elsewhere (a sync, a `git pull`) shows up. Documents being edited are
     * left alone.
     */
    fun onResume() = viewModelScope.launch {
        for (d in _docs.value) {
            if (d.editing) continue
            val fresh = runCatching { TextCodec.decode(storage.readBytes(d.uri)) }.getOrNull() ?: continue
            if (fresh != d.savedText) {
                updateDoc(d.key) { if (it.editing) it else it.copy(text = fresh, savedText = fresh) }
                loadImages(d.key)
            }
        }
    }

    /** Waits until settings have been read once (for the first frame's theme). */
    suspend fun awaitSettings() { settings.themeMode.first() }
}
