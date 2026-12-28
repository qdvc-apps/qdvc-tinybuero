# TinyBüro for Android

The Android app for [QDVC TinyBüro](../README.md): longpages, glidedecks and
flipfiles on the phone. Kotlin and Jetpack Compose, following the
[QDVC Android App Specification](https://github.com/qdvc-apps/qdvc-android-app-specification)
in the same way as [QDVC Checklists](https://github.com/qdvc-apps/qdvc-checklists-android)
and [QDVC Alias Queue](https://github.com/qdvc-apps/qdvc-alias-queue).

> **Status:** first version. It was written without access to Google's Maven
> repository, so the app itself has not been compiled yet; the format core
> (`core/`) has, and its unit tests pass. Expect a round of build fixes on the
> first `scripts/build-app.sh`.

## Using it

The bottom bar has four slots (spec A1):

| Slot | What it shows |
| --- | --- |
| **Home** | The folders you have added, and the folders and documents inside them. **New** creates a longpage, glidedeck or flipfile in the folder you're in. The ⋮ menu at the top level has **Add a folder** and **Settings**; the file icon opens a single file with the system picker. Tapping Home again goes back to the top. |
| **Document** | The document you're looking at, read-only. **Edit** (pencil) switches to edit mode: the top bar takes the document type's colour so it's always clear that taps change the file, and **Done** saves. |
| **Outline** | A longpage's headings, a deck's cards or a flipfile's groups. Tap one to go there. |
| **Open** | All open documents, to switch between them or close one. |

Viewing never writes anything. In edit mode:

- **Longpages** (and `.md` files): tap a block to edit its Markdown, move it
  or delete it; **Add** inserts a new paragraph, heading, list, checklist,
  quote, callout, table, code block or divider after the block you last
  tapped.
- **Glidedecks**: edit the current card's Markdown, change its layout or
  background, add a card after it, move it earlier or later, or delete it.
  Presenting (the screen icon in view mode) fills the screen, hides the
  system bars and keeps the screen on; tap the right of the screen for the
  next card and the left third for the previous one.
- **Flipfiles**: each record becomes a form, with a control that suits each
  field's type (a switch for yes/no, a menu for choices, the right keyboard
  for numbers, phone numbers, addresses and links). **Add record** and
  **Delete record** do what they say. New records get a UUID in the `_id`
  column (D26). In view mode, phone numbers, email addresses and links open
  the matching app, and the ⋮ menu switches between the list and the table.

The document's font (sans serif, serif or monospace; D24) is chosen in the ⋮
menu while editing. Every change is kept as a recovery draft, so if the app is
closed before **Done**, it offers the changes back the next time you open the
document. A failed save is never silent: the changes stay on screen and a
message says so (spec A8).

Plain `.csv` files open read-only as flipfiles. A file you can't write to (for
example one shared read-only by another app) opens read-only, with **Save a
copy…** in the ⋮ menu.

## Where documents live

In your own folders, never inside the app. **Add a folder** grants TinyBüro
access to one folder (through the Storage Access Framework), and documents are
read and saved in place, so they can be synced, backed up or kept in Git by
whatever you already use. The app keeps only its own settings, the list of
folders, and recovery drafts of unsaved edits.

**Images and "Open with".** A document's images live in a ZIP next to it
(`trip.longpage-images`, COMMON §9). When another app hands over a single
document with "Open with", Android grants access to that one file only, so the
images next to it can't be read. TinyBüro then shows a banner with **Choose
folder**: pick the folder the document is in, and it is added to Home and the
images appear. Documents opened from Home don't have this problem. Inserting
new images isn't in this first version.

Documents being viewed are read again when you come back to the app, so a
change made elsewhere (a sync, a `git pull`) shows up. Documents being edited
are left alone.

## How it follows the QDVC Android conventions

- **The bottom bar blends into the system navigation bar.** The system bars
  are fully transparent with the contrast scrim turned off (explicit
  `SystemBarStyle.light/dark` and `isNavigationBarContrastEnforced = false`,
  re-applied when the app's own light/dark setting changes), and the
  `NavigationBar` keeps its default insets with the plain `surface` colour and
  no tonal elevation, so the back/home/recents buttons sit on the app's own
  bar (spec B4; see `MainActivity` and `BottomBar`). The bar hides while the
  keyboard is up.
- **Transitions** are the same three as in Alias Queue (`ui/components/Motion.kt`):
  a lateral scale-and-fade between bottom-bar slots, a horizontal depth slide
  for going deeper (into a record, a Settings page) and back, and full-screen
  overlays (Settings, presenting) that slide in from the right.
- **Haptics** go through `View.performHapticFeedback`, so they follow the
  system's touch-feedback setting and need no permission
  (`ui/components/Haptics.kt`): a light tap for taps, a tick when a card or
  record settles after a swipe, a confirm for Done, Apply, Add and Create, and
  a reject for destructive confirmations. Disabled controls stay silent.
- The toolbar back arrow and system back share one handler everywhere.
- List positions are held above the tab switcher, one per open document, so
  they survive switching tabs.

## Translations

English only for now (D28), but every word the app shows is in
`app/src/main/res/values/strings.xml`. To add a language, copy that file to
`values-<lang>/strings.xml` (for example `values-de`), translate the text but
not the names, and add the language to `app/src/main/res/xml/locales_config.xml`
so Android offers it in the per-app language setting.

## Building

Open this folder (`android/`) in a current Android Studio and let it sync, or
use the script from this folder (from the top of the repository, it is
`scripts/build-app.sh android …`):

```sh
scripts/build-app.sh                   # build the personal APK
scripts/build-app.sh --install         # build, install on your phone over Wi-Fi, and open it
scripts/build-app.sh --install --debug # the debuggable build, only when you need the debugger
```

Toolchain: Gradle 9.9.4, Android Gradle Plugin 9.5.3 (with its built-in Kotlin
support), Kotlin 2.4.21; compileSdk and targetSdk 37, minSdk 26.

**Which build lands on the phone.** By default the script builds the
`personal` build type: the release code, not debuggable, signed with this
computer's automatic debug key (`~/.android/debug.keystore`, which the Android
Gradle Plugin creates by itself). That's deliberate. On GrapheneOS a debuggable
build runs interpreted, because the Android runtime gives debuggable apps no
ahead-of-time code and GrapheneOS turns the JIT off, so a debug build there is
noticeably slower than the app really is (Cursed Knowledge:
[On GrapheneOS, debug builds run interpreted](https://github.com/qdvc-apps/qdvc-cursed-knowledge/blob/357ac016271a2340edfcb3c25102f00296fa9cdc/reports/processed/2026-12-23-android-build-debug-builds-run-interpreted-on-grapheneos.md)).
Because both builds use the same key, either installs over the other and keeps
the app's data. The key belongs to the computer: installing from a second
computer fails with `INSTALL_FAILED_UPDATE_INCOMPATIBLE` unless you copy
`~/.android/debug.keystore` across. In Android Studio, pick `personal` in the
**Build Variants** panel for the same build (the debugger can't attach to it).

After opening the app, the script checks it's still running a few seconds
later. If it isn't, it prints the phone's crash log (cleared just before
launch), since an app that crashes while starting simply closes, with nothing
on the phone to say why. With `--debug` on a phone whose JIT is off, it warns
that the build will run interpreted there.

`--install` uses wireless debugging (Android 11 or later). The first time, it
walks you through pairing: on the phone, turn on Settings > Developer options >
Wireless debugging, tap "Pair device with pairing code", and type the code the
script asks for. After that, the phone is found on the network by itself
whenever wireless debugging is on and both are on the same Wi-Fi. Reinstalling
keeps the app's data. See `scripts/build-app.sh --help` for the other options
(`--debug`, `--serial` for a USB phone or emulator, `--java-home`, `--pair`,
`--no-launch`, `--clean`).

The script finds the Android SDK and a JDK 17 or later (a full JDK with
`javac`, not just a Java runtime): `JAVA_HOME` if that is one, otherwise
Android Studio's bundled JDK, otherwise the newest JDK installed. To choose
one yourself, pass `--java-home`; it takes priority over `JAVA_HOME`, and a
folder that isn't a JDK 17+ is refused with the reason rather than replaced:

```sh
scripts/build-app.sh --install --java-home ~/android-studio/jbr
```

It runs on macOS and Linux (including macOS's bash 3.2).

## Code layout

| Path (under `app/src/main/java/qdvc/tinybuero/android/app/`) | Contents |
| --- | --- |
| `core/` | The formats, in plain Kotlin with no Android dependencies: source text and line endings, YAML front matter, directives, Markdown blocks and inlines, block edits, glidedeck cards, CSV and flipfiles, image sidecars. Every edit produces new text, and untouched lines keep their exact bytes (COMMON §6.2). |
| `data/` | Settings (DataStore), folder and file access (Storage Access Framework), recovery drafts. |
| `AppViewModel.kt` | Open documents, edit mode, saving, browsing, prompts. |
| `ui/render/` | The Markdown renderer shared by all three viewers. |
| `ui/document/` | The Document tab and the three viewers and editors. |
| `ui/home`, `ui/outline`, `ui/switcher`, `ui/settings`, `ui/present` | The other screens. |

Launcher and document icons in `res/` are generated by
[`branding/tools/build_branding.py`](../branding/tools/build_branding.py);
don't edit them by hand.

Unit tests: `./gradlew test`. `CoreTest` covers the format core, including
line-ending preservation, single-key front matter edits, block and card
edits, flipfile record writing, and a no-op round trip of every file in
[`examples/`](../examples/).

## Cursed Knowledge

This project follows the
[QDVC Cursed Knowledge](https://github.com/qdvc-apps/qdvc-cursed-knowledge)
document. Reports of new platform gotchas met while building it go in
[`cursed-knowledge-reports/`](../cursed-knowledge-reports/).
