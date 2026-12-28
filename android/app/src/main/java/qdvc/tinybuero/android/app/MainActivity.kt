package qdvc.tinybuero.android.app

import android.content.Intent
import android.content.res.Configuration
import android.graphics.Color
import android.os.Build
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.SystemBarStyle
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.activity.viewModels

class MainActivity : ComponentActivity() {

    private val vm: AppViewModel by viewModels()

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        // Edge to edge from the first frame, following the system's mode until the
        // app's own theme setting has been read; AppRoot re-applies it after that.
        applySystemBars(dark = systemIsDark())
        setContent { AppRoot(vm, onDarkResolved = ::applySystemBars) }
        // A document handed over by another app ("Open with"). Only on a fresh
        // start: after a rotation the view model still has it open.
        if (savedInstanceState == null) handleIntent(intent)
    }

    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        setIntent(intent)
        handleIntent(intent)
    }

    override fun onResume() {
        super.onResume()
        // Documents being viewed are re-read, so changes made elsewhere show up.
        vm.onResume()
    }

    private fun handleIntent(intent: Intent?) {
        if (intent?.action != Intent.ACTION_VIEW) return
        val uri = intent.data ?: return
        // A one-off grant for this file only: it can't be kept, so it isn't persisted.
        vm.openUri(uri, persist = false)
    }

    private fun systemIsDark(): Boolean =
        (resources.configuration.uiMode and Configuration.UI_MODE_NIGHT_MASK) ==
            Configuration.UI_MODE_NIGHT_YES

    /**
     * Makes both system bars fully transparent, with icons that contrast with the
     * app's theme, so the app's own top and bottom bars show through and the
     * system's back/home/recents buttons sit directly on the app's bottom bar —
     * as in QDVC Alias Queue and QDVC Checklists (spec B4).
     *
     * This app targets SDK 37, and from Android 15 (SDK 35) `window.statusBarColor`
     * and `window.navigationBarColor` are ignored. Two further traps (Cursed
     * Knowledge, "From Android 15, match the navigation bar by turning its scrim
     * off"):
     *  - `enableEdgeToEdge()` with no arguments isn't transparent: its default
     *    navigation style is `SystemBarStyle.auto(…)`, which leaves a translucent
     *    contrast scrim over the three-button navigation bar. Only explicit
     *    `light(…)`/`dark(…)` styles turn it off.
     *  - `isNavigationBarContrastEnforced = false` makes the same intent explicit.
     * Called again whenever the resolved light/dark mode changes, so the icon
     * contrast follows the app's own setting rather than the system's.
     */
    private fun applySystemBars(dark: Boolean) {
        val style = if (dark) {
            SystemBarStyle.dark(Color.TRANSPARENT)
        } else {
            SystemBarStyle.light(Color.TRANSPARENT, Color.TRANSPARENT)
        }
        enableEdgeToEdge(statusBarStyle = style, navigationBarStyle = style)
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
            window.isNavigationBarContrastEnforced = false
        }
    }
}
