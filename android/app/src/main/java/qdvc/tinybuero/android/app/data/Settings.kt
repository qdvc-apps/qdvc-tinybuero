package qdvc.tinybuero.android.app.data

import android.content.Context
import androidx.datastore.preferences.core.edit
import androidx.datastore.preferences.core.stringPreferencesKey
import androidx.datastore.preferences.preferencesDataStore
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.map

enum class ThemeMode { AUTOMATIC, LIGHT, DARK }

/** A folder the user has granted TinyBüro access to (spec A8: files stay put). */
data class Workspace(val treeUri: String, val name: String)

private val Context.dataStore by preferencesDataStore(name = "settings")

/** The app's own settings, kept on this device (spec B9). */
class SettingsRepository(private val context: Context) {

    private object Keys {
        val THEME = stringPreferencesKey("theme_mode")
        /** One workspace per line: tree URI, a tab, its display name. */
        val WORKSPACES = stringPreferencesKey("workspaces")
    }

    val themeMode: Flow<ThemeMode> = context.dataStore.data.map { p ->
        p[Keys.THEME]?.let { v -> ThemeMode.entries.firstOrNull { it.name == v } } ?: ThemeMode.AUTOMATIC
    }

    val workspaces: Flow<List<Workspace>> = context.dataStore.data.map { p ->
        (p[Keys.WORKSPACES] ?: "").lines().mapNotNull { line ->
            val tab = line.indexOf('\t')
            if (tab <= 0) null else Workspace(line.substring(0, tab), line.substring(tab + 1))
        }
    }

    suspend fun setThemeMode(mode: ThemeMode) {
        context.dataStore.edit { it[Keys.THEME] = mode.name }
    }

    suspend fun setWorkspaces(list: List<Workspace>) {
        context.dataStore.edit { p ->
            p[Keys.WORKSPACES] = list.joinToString("\n") { w ->
                w.treeUri + "\t" + w.name.replace('\t', ' ').replace('\n', ' ')
            }
        }
    }
}
