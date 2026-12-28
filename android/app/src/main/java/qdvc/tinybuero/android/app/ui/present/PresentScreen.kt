package qdvc.tinybuero.android.app.ui.present

import androidx.activity.compose.BackHandler
import androidx.activity.compose.LocalActivity
import androidx.compose.foundation.background
import androidx.compose.foundation.gestures.detectTapGestures
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.pager.rememberPagerState
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.platform.LocalView
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.unit.dp
import androidx.core.view.WindowCompat
import androidx.core.view.WindowInsetsCompat
import androidx.core.view.WindowInsetsControllerCompat
import kotlinx.coroutines.launch
import qdvc.tinybuero.android.app.OpenDoc
import qdvc.tinybuero.android.app.R
import qdvc.tinybuero.android.app.core.Glidedeck
import qdvc.tinybuero.android.app.core.ParsedDoc
import qdvc.tinybuero.android.app.ui.components.rememberHaptics
import qdvc.tinybuero.android.app.ui.document.CardView
import qdvc.tinybuero.android.app.ui.document.DeckPager
import qdvc.tinybuero.android.app.ui.document.fontFamilyOf
import qdvc.tinybuero.android.app.ui.render.ImageCache
import qdvc.tinybuero.android.app.ui.theme.LocalTinyColors

/**
 * Presenting a glidedeck (GLIDEDECK.md §6): cards fill the screen on black,
 * the system bars are hidden, and the screen stays on. Tap the right of the
 * screen (or swipe) for the next card, the left third for the previous one;
 * back leaves.
 */
@Composable
fun PresentScreen(
    doc: OpenDoc,
    startPage: Int,
    onPage: (Int) -> Unit,
    onClose: () -> Unit,
) {
    val haptics = rememberHaptics()
    val colors = LocalTinyColors.current
    val parsed = remember(doc.text) { ParsedDoc.parse(doc.text) }
    val cards = remember(parsed) { Glidedeck.cards(parsed) }
    val images = remember(doc.images) { ImageCache(doc.images) }
    val font = fontFamilyOf(parsed.font())
    val numbers = Glidedeck.cardNumbers(parsed)
    val scope = rememberCoroutineScope()

    BackHandler { onClose() }
    ImmersiveWhileShown()

    Box(Modifier.fillMaxSize().background(Color.Black), contentAlignment = Alignment.Center) {
        if (cards.isEmpty()) {
            Text(stringResource(R.string.deck_empty), color = Color.White)
            return@Box
        }
        val pager = rememberPagerState(initialPage = startPage.coerceIn(0, cards.size - 1)) { cards.size }
        var settledOnce by remember { mutableStateOf(false) }
        LaunchedEffect(pager.settledPage) {
            // The step haptic marks arriving on a card, not opening the presentation.
            if (settledOnce) haptics.step() else settledOnce = true
            onPage(pager.settledPage)
        }
        DeckPager(pager, Glidedeck.glideVertical(parsed)) { i ->
            Box(
                Modifier.fillMaxSize().pointerInput(cards.size) {
                    detectTapGestures { offset ->
                        val target = if (offset.x < size.width / 3f) pager.currentPage - 1 else pager.currentPage + 1
                        if (target in cards.indices) scope.launch { pager.animateScrollToPage(target) }
                        else haptics.reject()
                    }
                },
                contentAlignment = Alignment.Center,
            ) {
                CardView(
                    parsed, cards[i], i + 1, cards.size, numbers, font, colors, images,
                    onLink = { },
                    modifier = Modifier.fillMaxSize().padding(0.dp),
                    rounded = false,
                )
            }
        }
    }
}

/** Hides the system bars and keeps the screen on until this leaves the composition. */
@Composable
private fun ImmersiveWhileShown() {
    val activity = LocalActivity.current
    val view = LocalView.current
    DisposableEffect(activity, view) {
        val window = activity?.window
        val controller = window?.let { WindowCompat.getInsetsController(it, view) }
        controller?.systemBarsBehavior = WindowInsetsControllerCompat.BEHAVIOR_SHOW_TRANSIENT_BARS_BY_SWIPE
        controller?.hide(WindowInsetsCompat.Type.systemBars())
        view.keepScreenOn = true
        onDispose {
            controller?.show(WindowInsetsCompat.Type.systemBars())
            view.keepScreenOn = false
        }
    }
}
