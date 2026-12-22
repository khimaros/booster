# <img src="docs/media/icon.svg" alt="" width="40"> booster

lightweight Android launcher where every app and folder icon and name is customizable.

![booster 3-up dark OLED Android launcher](docs/media/hero.png)

status: active | tags: android

most Android launchers bury apps under feeds and rigid themes while making per-icon overrides tedious. booster keeps a pure black OLED home grid, a bottom-reachable drawer, and instant icon pack overrides inside a ~110 KB Kotlin APK built on plain Android views.

## features

- **paged home grid and dock**: 4-column home pages (auto-fit or fixed 3 to 12 rows) with a 3 to 6 slot dock and a page line that appears only while swiping.
- **plain app drawer**: single grid with bottom search, manual drag order or alphabetical reset, hidden apps that stay searchable, and an optional "folder stacks" paging mode.
- **folders everywhere**: create folders on home, in the dock, and in the drawer (with linked drawer folders); open folders display as a centered near-square card.
- **custom icons and names**: override any app or folder from installed ADW / Nova / Go icon packs (including Arcticons) or any other installed app ("System"), layered over one global icon pack; apps missing from a themed pack automatically fall back to their Android 13+ `<monochrome>` layer tinted to match the pack.
- **PWA and pinned shortcuts**: "add to home" from browsers installs shortcuts into the drawer where they behave like regular apps (move, rename, re-icon, folder, or uninstall).
- **uniform gestures and menus**: consistent drag-and-drop (swap, insert, drop into folder, or drop on edit / info / remove targets) with every action also reachable via long press.
- **dark OLED and dynamic color**: pure black background (system wallpaper opt-in) with Android 12+ Material dynamic accents and a neutral dark fallback.
- **portable JSON layouts**: export and import the full layout as JSON, or reset from bundled defaults.

| | | |
|---|---|---|
| ![open folder card](docs/screenshots/2-folder.png)<br>open folder card | ![edit icon and name sheet](docs/screenshots/4-edit.png)<br>edit icon and name | ![launcher settings sheet](docs/screenshots/6-settings.png)<br>launcher settings |

## quick start

install signed releases via [Obtainium](https://obtainium.imranr.dev/) by adding `https://github.com/khimaros/booster`, or download the latest signed `.apk` and `SHA256SUMS` from [GitHub Releases](https://github.com/khimaros/booster/releases):

```sh
sha256sum -c SHA256SUMS --ignore-missing
adb install booster-vX.Y.Z.apk
```

open booster from its own app icon to try it first, or set it as your default home app in Android settings. swipe up for the drawer, and long press empty home space for `launcher settings` to select an icon pack such as Arcticons.

## usage

| gesture | where | action |
|---|---|---|
| tap | app / folder | launch app or open folder |
| long press | app / folder | action menu; keep moving to drag |
| long press | empty home space | background, settings, add or remove page |
| swipe up | anywhere on home | open drawer (follows finger) |
| swipe down | top of drawer or any sheet | close drawer or sheet |
| drag within | home, dock, drawer, open folder | swap, insert, or drop into folder |
| drag to search bar | drawer | close drawer to drop onto home or dock |
| swipe sideways | home | switch pages |
| back or home | anywhere | close top sheet, menu, folder, or drawer |

- **customizing icons**: long press an item -> `edit icon & name` -> tap the icon to pick from an installed pack or `System`; `reset` restores the default. long press empty home space -> `launcher settings` -> `icon pack` applies a pack globally.
- **drawer and folders**: dragging an app out of a drawer folder places a shortcut on home or the dock without removing it from the folder. `drawer order` returns the drawer to alphabetical sorting, and `hide home apps from drawer` hides items already placed on home or the dock.
- **folder stacks and drawer state**: enabling `folder stacks` turns each drawer folder into one vertical reel stepped by swiping up (turn it off to rearrange drawer folders). enabling `remember drawer` preserves the current page, drawer, and open folder when returning from an app.
- **pinned shortcuts**: while booster is the default home app, "add to home" from another app adds the shortcut to the drawer; uninstall it from its long-press menu to unpin it everywhere.

## architecture

```text
LauncherActivity  ->  Model.kt (pure Layout -> Layout)  ->  HomeView / DrawerView / Overlays
        |                                                           |
   PinActivity                                          Icons.kt + IconPacks.kt (LRU + worker pool)
        |                                                           |
     Apps.kt (LauncherApps + shortcuts)                     Store.kt + Json.kt (AtomicFile JSON)
```

booster is one activity built directly on Android `View` primitives with only the Kotlin standard library (zero AndroidX or Compose). all state lives in an immutable `Layout` transformed by pure functions in `Model.kt` and persisted atomically as JSON. sizing derives from a single golden-ratio ladder (`Scale.kt`), and surfaces follow `Palette.kt` (Android 12+ system tonal colors with dark OLED fallbacks).

caveats:
- requires Android 8.0+ (API 26); dynamic wallpaper colors require Android 12+ (API 31).
- widgets and news feeds are intentionally omitted to keep startup fast and layout predictable.
- accepting pinned shortcuts ("add to home") requires booster to be the active default home app.
- `folder stacks` is read-only for layout edits; turn it off before rearranging the drawer or its folders.

## development

toolchains (Java, Android SDK, Python, ruff) are pinned in [mise.toml](mise.toml):

```sh
mise install
make                 # debug apks (app, testpack, testpin)
make lint            # android lint, ruff check, ruff format check
make test            # unit and workflow validation tests
make test-e2e        # end-to-end suite on the dedicated emulator
make precommit       # build, lint, and test
make release         # minified release apk + dist/SHA256SUMS
make bump            # file-only version bump (LEVEL=patch|minor|major)
make media           # compose deterministic docs/media/hero.png
make screenshots     # recapture docs/screenshots/ on the emulator
make clean-intermediates
```

install a local debug build with `adb install app/build/outputs/apk/debug/app-debug.apk`.

see [REQUIREMENTS.md](REQUIREMENTS.md), [DESIGN.md](DESIGN.md), [ROADMAP.md](ROADMAP.md), and [CONTRIBUTING.md](CONTRIBUTING.md).
