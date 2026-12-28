package qdvc.tinybuero.android.app.data

import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.net.Uri
import android.os.Process
import android.provider.DocumentsContract
import android.provider.OpenableColumns
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import java.io.File
import java.security.MessageDigest

/** A file or folder inside a workspace. */
data class FolderChild(
    val docId: String,
    val uri: Uri,
    val name: String,
    val isFolder: Boolean,
    val lastModified: Long,
    val writable: Boolean,
)

/**
 * Reading and writing the user's files through the Storage Access Framework
 * (spec B3). Every call runs off the main thread. Document addresses are only
 * ever built from IDs the provider handed out, never pieced together from
 * paths (Cursed Knowledge: "SAF document IDs leak folder paths").
 */
class DocumentStorage(private val context: Context) {

    private val resolver get() = context.contentResolver

    fun rootDocId(tree: Uri): String = DocumentsContract.getTreeDocumentId(tree)

    suspend fun listChildren(tree: Uri, parentDocId: String): List<FolderChild> = withContext(Dispatchers.IO) {
        val children = DocumentsContract.buildChildDocumentsUriUsingTree(tree, parentDocId)
        val projection = arrayOf(
            DocumentsContract.Document.COLUMN_DOCUMENT_ID,
            DocumentsContract.Document.COLUMN_DISPLAY_NAME,
            DocumentsContract.Document.COLUMN_MIME_TYPE,
            DocumentsContract.Document.COLUMN_LAST_MODIFIED,
            DocumentsContract.Document.COLUMN_FLAGS,
        )
        val out = ArrayList<FolderChild>()
        resolver.query(children, projection, null, null, null)?.use { c ->
            while (c.moveToNext()) {
                val id = c.getString(0) ?: continue
                val name = c.getString(1) ?: continue
                val mime = c.getString(2) ?: ""
                val modified = if (c.isNull(3)) 0L else c.getLong(3)
                val flags = if (c.isNull(4)) 0 else c.getInt(4)
                out += FolderChild(
                    docId = id,
                    uri = DocumentsContract.buildDocumentUriUsingTree(tree, id),
                    name = name,
                    isFolder = mime == DocumentsContract.Document.MIME_TYPE_DIR,
                    lastModified = modified,
                    writable = flags and DocumentsContract.Document.FLAG_SUPPORTS_WRITE != 0,
                )
            }
        }
        out
    }

    suspend fun readBytes(uri: Uri): ByteArray = withContext(Dispatchers.IO) {
        resolver.openInputStream(uri)?.use { it.readBytes() } ?: error("Can't open $uri")
    }

    /** Replaces a file's contents. "wt" truncates; plain "w" may not (spec B3). */
    suspend fun writeBytes(uri: Uri, bytes: ByteArray) = withContext(Dispatchers.IO) {
        resolver.openOutputStream(uri, "wt")?.use { it.write(bytes) } ?: error("Can't write $uri")
    }

    suspend fun displayName(uri: Uri): String? = withContext(Dispatchers.IO) {
        runCatching {
            resolver.query(uri, arrayOf(OpenableColumns.DISPLAY_NAME), null, null, null)?.use { c ->
                if (c.moveToFirst()) c.getString(0) else null
            }
        }.getOrNull() ?: uri.lastPathSegment?.substringAfterLast('/')
    }

    /**
     * Whether this app may write [uri]: the provider must support writing it,
     * and this app must hold a write grant (files handed over by "Open with"
     * often come read-only).
     */
    suspend fun isWritable(uri: Uri): Boolean = withContext(Dispatchers.IO) {
        val granted = context.checkUriPermission(
            uri, Process.myPid(), Process.myUid(), Intent.FLAG_GRANT_WRITE_URI_PERMISSION,
        ) == PackageManager.PERMISSION_GRANTED
        if (!granted) return@withContext false
        val flags = runCatching {
            resolver.query(uri, arrayOf(DocumentsContract.Document.COLUMN_FLAGS), null, null, null)?.use { c ->
                if (c.moveToFirst() && !c.isNull(0)) c.getInt(0) else null
            }
        }.getOrNull()
        // Not a documents-provider file (no flags column): trust the grant.
        flags == null || flags and DocumentsContract.Document.FLAG_SUPPORTS_WRITE != 0
    }

    /** Creates an empty file in a workspace folder; returns its address. */
    suspend fun createFile(tree: Uri, parentDocId: String, name: String): Uri? = withContext(Dispatchers.IO) {
        val parent = DocumentsContract.buildDocumentUriUsingTree(tree, parentDocId)
        // application/octet-stream, so providers don't append an extension of their own.
        DocumentsContract.createDocument(resolver, parent, "application/octet-stream", name)
    }

    fun takePersistable(uri: Uri, write: Boolean) {
        val flags = Intent.FLAG_GRANT_READ_URI_PERMISSION or
            (if (write) Intent.FLAG_GRANT_WRITE_URI_PERMISSION else 0)
        runCatching { resolver.takePersistableUriPermission(uri, flags) }
    }

    fun releasePersistable(uri: Uri) {
        val flags = Intent.FLAG_GRANT_READ_URI_PERMISSION or Intent.FLAG_GRANT_WRITE_URI_PERMISSION
        runCatching { resolver.releasePersistableUriPermission(uri, flags) }
    }
}

/**
 * Crash-recovery drafts (CONCEPT §3.3): while a document is being edited, the
 * edited text is kept in the app's own storage. The document file itself is
 * only written on Done, so a Git working tree sees one change per editing
 * session. A draft left behind by a crash is offered back the next time the
 * document is opened.
 */
class DraftStore(context: Context) {
    private val dir = File(context.filesDir, "drafts").apply { mkdirs() }

    private fun file(key: String): File {
        val hash = MessageDigest.getInstance("SHA-256").digest(key.toByteArray())
            .joinToString("") { "%02x".format(it) }
        return File(dir, "$hash.txt")
    }

    suspend fun save(key: String, text: String) = withContext(Dispatchers.IO) {
        runCatching { file(key).writeText(text) }
        Unit
    }

    suspend fun load(key: String): String? = withContext(Dispatchers.IO) {
        file(key).takeIf { it.exists() }?.readText()
    }

    suspend fun delete(key: String) = withContext(Dispatchers.IO) {
        file(key).delete()
        Unit
    }
}
