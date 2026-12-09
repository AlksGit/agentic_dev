---
name: android-kotlin
description: Domain knowledge for Android apps in Kotlin with Jetpack Compose and Gradle, on phones and tablets, including Bluetooth LE devices, background collection, local storage and live charts. Loaded by the dev, PM and reviewer roles when the project lists it in domain_skills; use it when writing, framing or reviewing Android or Kotlin code.
---

# Android, Kotlin and Compose

Project facts (the devices, the protocol, the supported tablets, the languages) live in the
host `CLAUDE.md`; this skill holds what is true for any such app.

## Structure

- Protocol, storage and domain logic live in plain Kotlin/JVM modules with no Android import:
  they are tested on the build machine, with no device, and can be reused by a desktop app.
- Storage behind a small interface, so the same code runs on Android SQLite and on JDBC.
- Versions in the version catalog (`gradle/libs.versions.toml`), never inline in a module.
- No DI framework unless agreed: the `Application` holds lazy singletons, ViewModels get them
  through `viewModelFactory { initializer { … } }`.
- Never two same-named files in one package across modules: Android silently keeps one class.
- minSdk is set by the oldest real device that must run the app; say which in the host file.
- targetSdk follows Play: by 31 August each year, updates must target the previous year's API
  level (36 in 2026). Read the behaviour changes of every level crossed.

## State and threads

- The UI only reads state (`StateFlow`, Compose `State`). IO and computation run off the main
  thread, never inside composition.
- Never change UI-observed state from a background thread: the screen may never show it.
- Copy byte arrays from callbacks before emitting them; hot streams use a `SharedFlow` with a
  large `extraBufferCapacity` and `tryEmit`, so a slow collector never blocks the producer.

## Bluetooth LE

Read `references/ble.md` when writing or reviewing scanning, connection, GATT or bonding code.

- Permissions by API level: `BLUETOOTH_SCAN` (`neverForLocation`) and `BLUETOOTH_CONNECT`
  from 31; `ACCESS_FINE_LOCATION` with `maxSdkVersion="30"` before. Check at the entry point.
- Show why Bluetooth cannot work (no adapter, off, not allowed, location off): up to API 30 a
  scan with location services off finds nothing and says nothing.
- To pick a device, prefer `CompanionDeviceManager`: no location permission, background restart.
- At most 5 scan starts in 30 s, or Android silently ignores the next (unofficial). Count them.
  Restart a long scan before 30 minutes: it is quietly downgraded to opportunistic.
- Scan hard only while nothing is connected; balanced once a device is.
- Screen off, only filtered results arrive; filter on known addresses (service data may not).
- One GATT operation in flight, MTU and priority included, each with a timeout (`Mutex`).
- A fresh `BluetoothGatt` (`autoConnect = false`, `TRANSPORT_LE`) on every reconnect; always
  `disconnect()` then `close()` the old one.
- A partly discovered service or a failed CCCD write is a failure: drop the link, reconnect.
- On `ACTION_STATE_CHANGED` to off, drop every link: some stacks restart with no disconnect.
- API 33+ calls the new `onCharacteristicChanged`/`Read`, whose default bodies call the old
  ones: override both, never call `super` in the new ones, or each event is handled twice.
- Use the API 33 `writeCharacteristic(…, value, …)` overloads behind a version check; retry a
  busy write (`ERROR_GATT_WRITE_REQUEST_BUSY` or the peripheral) a few times, short delay.

## Background work

- Collection runs in a `connectedDevice` foreground service; start it only once a Bluetooth
  runtime permission is granted, or API 34+ throws `SecurityException`.
- Ask for `POST_NOTIFICATIONS` (API 33+); if refused, keep working: the service still runs.
- "Screen off, locked, on battery, one hour or more" is proven on the real target device.

## Data

- Stream writes are batched in transactions (size and age limits) on a dedicated writer; one
  transaction per row caps throughput.
- The producer never waits for storage. A busy database means retry, never drop.
- Store raw payloads as received, decode later; count and keep unknown types.
- Read long recordings into primitive arrays, never one object per sample; refuse before OOM.
- Caches are bounded by size, kept on disk to survive process death.
- Schema exported to version control; every migration tested (Room `MigrationTestHelper`) and
  by installing over the previous build. A missing migration crashes at open.
- Files leave the app through a `FileProvider`; export formats and headers are not translated.

## Charts

- Decimate to min/max per pixel column, with pre-aggregated buckets for long windows: a
  chart's cost must not depend on the sample rate.
- Compute frames on `Dispatchers.Default`; redraw when a version counter changes.
- Many charts go in a lazy list: off-screen charts drawn 30 times a second starve a slow tablet.
- Display lag has a numeric limit, held by a long-run test.

## Layout and text

Read `references/compose-ui.md` when building screens, fixing jank or adapting to tablets.

- Lay out by window size class, never by device model: width compact < 600 dp, medium < 840,
  expanded >= 840; height compact < 480. Wide windows get two panes (list-detail).
- Targeting 35 enforces edge-to-edge, with no opt-out from 36: every screen handles insets;
  `adjustResize` plus `imePadding()` for the keyboard.
- Targeting 36: orientation locks are ignored on screens >= 600 dp, and back is predictive
  (`onBackPressed` is not called; use `BackHandler`).
- Check every screen at the real ratio, both orientations, every language: text gets cut.
- All user text through one translation function, values as arguments; a unit test scans the
  sources so a missing translation fails the build.

## Tests and checks

- Check: JVM module tests, `:app:testDebugUnitTest`, `:app:lint`, `:app:assembleDebug`; no new
  lint error.
- Release runs R8 (`isMinifyEnabled`): test the minified build; measure performance only there.
- `StrictMode` in debug builds, so disk or network access on the main thread shows at once.
- Device tests (`connectedDebugAndroidTest`) on an emulator named with `ANDROID_SERIAL` when a
  real device may be plugged in; restart a long-running emulator before a full suite; device
  tests uninstall the app, reinstall after.
- On Git Bash, set `MSYS_NO_PATHCONV=1` for `adb` paths on the device.
- Wait on conditions, never on sleeps. A flaky test is never fixed by weakening its assertion.
- Simulated devices exist only in debug builds (`FLAG_DEBUGGABLE`): demos need no hardware.
- Anything on a real device or a real peripheral is a `humain` criterion: say what to observe.

## Demander

- Raising minSdk or targetSdk; a new permission; a background or foreground-service change.
- A schema change, a migration, a change to the export format.
- The scan rhythm or connection parameters (battery, load on the peripheral).
- Bonding a peripheral, or a hidden-API workaround (GATT cache refresh).
- A new dependency or a DI framework; signing and release configuration.
- Dropping a layout class (phone or tablet).

## Refus automatique

- GATT calls without serialization or timeout, or a `BluetoothGatt` never closed.
- A scan start without rate limit or without a stop.
- Permissions not split by API level, or `MissingPermission` suppressed without a check.
- IO or heavy work on the main thread or in composition; one transaction per row on a stream;
  one object per sample in bulk reads.
- A data path that swallows errors or drops data without counting it.
- `fallbackToDestructiveMigration` on a database holding user data.
- A user-visible string outside the translation function.
- Simulated or debug features reachable in a release build.
- A test weakened or a sleep added to make it pass; a new lint error.
