# Compose UI: performance, insets, adaptive layouts

Read with the `Layout and text` and `Compose performance` sections of `SKILL.md`.

## Recomposition and stability

- Since Kotlin 2.0.20, strong skipping is on by default: unstable parameters are compared by
  instance (`===`). A new list or object built on every recomposition defeats skipping.
- Build UI models once (in the ViewModel), pass the same instance while nothing changed.
- Classes from modules without the Compose compiler are unstable; use a stability
  configuration file, or `@Immutable`/`@Stable` only when `equals()` is cheap.
- Do not annotate large collections `@Immutable` or swap in immutable collections by reflex:
  element-wise `equals()` on every pass can cost more than the recomposition.
- Use compiler reports to see inferred stability before optimizing; measure first.

## State reads

- `remember(keys) { … }` for expensive work (sorting, formatters, paths); better, do it outside
  composition.
- `derivedStateOf` (or `computedStateOf` from Compose Runtime 1.13) when a fast-changing state
  feeds a rarely-changing result, such as scroll position to "show the button".
- Never pass the states read inside `derivedStateOf` as `remember` keys: it rebuilds on each
  change and never skips.
- Defer reads: pass `() -> T` lambdas down, use lambda modifiers (`offset { }`, `drawBehind { }`,
  `graphicsLayer { }`) so frequent changes skip composition and layout.
- Never write state that was already read in the same composition (backwards write): it loops
  forever.
- Collect flows with `collectAsStateWithLifecycle()` so collection stops in the background.

## Lazy lists

- Give every item a stable unique `key` (id, never index or `hashCode()`), saveable in a
  `Bundle`.
- Set `contentType` in mixed lists so only same-shaped items reuse slots.
- `itemsIndexed` instead of `indexOf` inside `items` (O(n^2)).
- Read `CompositionLocal`s and collect shared flows once above the list, pass values down.
- A small bounded list (about 10 items or fewer) is a plain `Column`/`Row`.

## Insets and keyboard

- Targeting API 35 enforces edge-to-edge on Android 15+; targeting 36 removes the
  `windowOptOutEdgeToEdgeEnforcement` opt-out. Handle insets on every screen.
- Call `enableEdgeToEdge()` in `onCreate` so older versions behave the same.
- Material 3 `Scaffold` applies system-bar insets to its content padding; pass that padding on.
- Outside a scaffold, pad with `WindowInsets.safeDrawing`; for gestures, `safeGestures`.
- Keyboard: `android:windowSoftInputMode="adjustResize"` in the manifest, then `imePadding()`
  or `WindowInsets.ime` in Compose; never pad for the keyboard twice.
- Consume insets once (`consumeWindowInsets`) when a parent already applied them.

## Adaptive layouts

- Size classes from `currentWindowAdaptiveInfo().windowSizeClass`
  (`androidx.compose.material3.adaptive`), recomputed when the window changes.
- Width: compact < 600 dp, medium 600-840, expanded 840-1200, large 1200-1600, extra-large
  >= 1600 (the last two need `supportLargeAndXLargeWidth = true`). Height: compact < 480,
  medium 480-900, expanded >= 900.
- Decide on width first; check height for landscape phones (medium width, compact height: no
  two-pane).
- Never `isTablet` logic: split screen, freeform windows and foldables change the window, not
  the device.
- List-detail: `NavigableListDetailPaneScaffold` (`adaptive-navigation`) gives one or two panes
  by window size and handles back between panes; the selected item key is `Parcelable` so it
  survives configuration changes.
- Navigation: `NavigationSuiteScaffold` switches bar, rail and drawer by size class.
- Targeting API 36: on displays with smallest width >= 600 dp, `screenOrientation`,
  `resizeableActivity=false` and aspect-ratio limits are ignored; the temporary opt-out
  property is gone when targeting 37. Every screen must work in both orientations there.
- Rotation and resizing recreate the activity: keep UI state in the ViewModel or
  `rememberSaveable`.

## Predictive back

- Targeting API 36 on Android 16+: predictive back animations are on, `onBackPressed` is not
  called and `KEYCODE_BACK` is not dispatched.
- Handle back with `BackHandler`/`PredictiveBackHandler` (Compose) or `OnBackPressedCallback`;
  enable the callback only while there is something to intercept.
- Below 36, opt in with `android:enableOnBackInvokedCallback="true"` to test the same path.

## Performance tooling

- Measure on a release-like build (R8 on, not debuggable): debug Compose is much slower and
  misleads.
- Ship a Baseline Profile (Baseline Profile Gradle plugin, Macrobenchmark journeys): about 30%
  faster code paths from first launch. Generate it from a non-obfuscated variant; R8 rewrites
  it for release.
- Add a startup profile for DEX layout; it needs R8 with full optimization in release.
- Track jank with Macrobenchmark `FrameTimingMetric` on the oldest target device.

## Sources

- https://developer.android.com/develop/ui/compose/performance/bestpractices
- https://developer.android.com/develop/ui/compose/performance/stability
- https://developer.android.com/develop/ui/compose/system/insets
- https://developer.android.com/develop/ui/compose/system/keyboard-animations
- https://developer.android.com/develop/ui/compose/layouts/adaptive/use-window-size-classes
- https://developer.android.com/develop/ui/compose/layouts/adaptive/list-detail
- https://developer.android.com/about/versions/15/behavior-changes-15#edge-to-edge
- https://developer.android.com/about/versions/16/behavior-changes-16
- https://developer.android.com/about/versions/17/behavior-changes-17
- https://developer.android.com/guide/navigation/custom-back/predictive-back-gesture
- https://developer.android.com/topic/performance/baselineprofiles/overview
