package qdvc.tinybuero.android.app.core

import java.io.ByteArrayInputStream
import java.util.zip.ZipInputStream

/** GitHub-style heading anchors (COMMON §4.5). */
class Slugger {
    private val used = HashMap<String, Int>()

    fun slug(heading: String): String {
        val base = heading.lowercase()
            .filter { it.isLetterOrDigit() || it == ' ' || it == '-' || it == '_' }
            .replace(' ', '-')
        val n = used[base]
        used[base] = (n ?: 0) + 1
        return if (n == null) base else "$base-$n"
    }
}

/** An entry in a document's outline (headings of a longpage, cards of a deck). */
data class OutlineEntry(val level: Int, val title: String, val target: Int)

object Outline {
    /** Level 1 to 3 headings of a longpage, each pointing at its block index. */
    fun longpage(doc: ParsedDoc): List<OutlineEntry> = doc.blocks.mapIndexedNotNull { i, b ->
        val h = b.block as? MdBlock.Heading ?: return@mapIndexedNotNull null
        if (h.level > 3) null else OutlineEntry(h.level, MarkdownInline.plainText(MarkdownInline.parse(h.text)), i)
    }
}

/**
 * The images in a document's sidecar ZIP (COMMON §9), read into memory: one
 * document's images are a few megabytes at most once scaled on insertion.
 */
object Sidecar {
    private val ENTRY = Regex("^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\\.(jpg|png|webp|gif|svg)$")

    fun isEntryName(name: String) = ENTRY.matches(name)

    /** Entry name to bytes. Folders and anything nested are ignored. */
    fun read(bytes: ByteArray): Map<String, ByteArray> {
        val out = HashMap<String, ByteArray>()
        ZipInputStream(ByteArrayInputStream(bytes)).use { zip ->
            while (true) {
                val e = zip.nextEntry ?: break
                if (!e.isDirectory && !e.name.contains('/')) out[e.name] = zip.readBytes()
                zip.closeEntry()
            }
        }
        return out
    }

    /** The entry an `image:` reference names, or null for other sources. */
    fun entryOf(src: String): String? = if (src.startsWith("image:")) src.removePrefix("image:") else null
}

/** New documents (from the Home screen). */
object Templates {
    fun longpage(title: String): String =
        "---\ntinybuero: \"longpage/1\"\ntitle: ${FrontMatter.quote(title)}\n---\n\n# $title\n\nStart writing here.\n"

    fun glidedeck(title: String): String =
        "---\ntinybuero: \"glidedeck/1\"\ntitle: ${FrontMatter.quote(title)}\ncard-numbers: \"number-of-total\"\n---\n\n" +
            "::card{layout=title background=accent}\n\n# $title\n\nA subtitle\n\n" +
            "::card{layout=content}\n\n## A first point\n\n- One thing\n- Another thing\n"

    fun flipfile(title: String): String =
        "---\ntinybuero: \"flipfile/1\"\ntitle: ${FrontMatter.quote(title)}\n---\n\n" +
            ":::fields\nName type=text role=title\nNotes type=longtext\n:::\n\n" +
            ":::records\n_id,Name,Notes\n:::\n"
}
