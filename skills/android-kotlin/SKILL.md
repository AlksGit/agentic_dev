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
- Never two files with the same name in the same package across modules: Android keeps only
  one class, silently.
- minSdk is set by the oldest real device that must run the app; say which in the host file.

## State and threads

- The UI only reads state (`StateFlow`, Compose `State`). IO and computation run off the main
  thread, never inside composition.
- Never change UI-observed state from a background thread: the screen may never show it.
- Copy byte arrays from callbacks before emitting them; hot streams use a `SharedFlow` with a
  large `extraBufferCapacity` and `tryEmit`, so a slow collector never blocks the producer.

## Bluetooth LE

- Permissions by API level: `BLUETOOTH_SCAN` (`neverForLocation`) and `BLUETOOTH_CONNECT`
  from 31; `ACCESS_FINE_LOCATION` with `maxSdkVersion="30"` before. Check at the entry point.
- Up to API 30 a scan with location services off finds nothing and says nothing: check it.
- Show why Bluetooth cannot work (no adapter, off, not allowed, location off); never fail
  silently.
- At most 5 scan starts in 30 s, or Android stops the app's scans without telling it. Count
  the starts. Restart a long scan every few minutes: Android weakens it quietly.
- Scan hard only while nothing is connected; balanced once a device is.
- Screen off: only filtered scan results arrive, and some controllers cannot filter on service
  data. Filter on known addresses.
- One GATT operation in flight, each awaited with a timeout (a `Mutex` and a
  `CompletableDeferred`).
- A fresh `BluetoothGatt` on every reconnect; always `disconnect()` then `close()` the old one.
- A partly discovered service or a failed CCCD write is a failure: drop the link, reconnect.
- Listen to `ACTION_STATE_CHANGED` and drop every link when Bluetooth goes off: on some
  versions the stack restarts without a disconnect callback, and the link stays stale.
- API 33+ calls both the old and the new `onCharacteristicChanged`/`Read`: handle each event in
  exactly one. Use the API 33 `writeCharacteristic(…, value, …)` overloads behind a version
  check.
- Retry a write the peripheral answers as busy, a few times with a short delay.

## Background work

- Continuous collection runs in a foreground service of type `connectedDevice`; start it only
  once `BLUETOOTH_CONNECT` is granted (API 34+ refuses it otherwise).
- Ask for `POST_NOTIFICATIONS` on API 33+, and keep working if it is refused.
- "Screen off, locked, on battery, one hour or more" is proven on the real target device.

## Data

- Stream writes are batched in transactions (size and age limits) on a dedicated writer; one
  transaction per row caps throughput.
- The producer never waits for storage. A busy database means retry, never drop.
- Store raw payloads as received, decode later; count and keep unknown types.
- Long recordings are read into primitive arrays, never one object per sample; refuse cleanly
  before running out of memory.
- Caches are bounded by size, kept on disk to survive process death.
- A database upgrade is tested by installing over the previous build.
- Files leave the app through a `FileProvider`; export formats and headers are not translated.

## Charts

- Decimate to min/max per pixel column, with pre-aggregated buckets for long windows: a
  chart's cost must not depend on the sample rate.
- Compute frames on `Dispatchers.Default`; redraw when a version counter changes.
- Many charts go in a lazy list: off-screen charts drawn 30 times a second starve a slow tablet.
- Display lag has a numeric limit, held by a long-run test.

## Layout and text

- Lay out by window size in dp (compact below 600 wide or 480 high), never by device model.
- `adjustResize` and edge-to-edge insets handled.
- Every screen checked at the real screen ratio, both orientations, every language: text gets
  cut.
- All user text through one translation function, values as arguments; a unit test scans the
  sources so a missing translation fails the build.

## Tests and checks

- Check command: the JVM module tests, `:app:testDebugUnitTest`, `:app:lint`,
  `:app:assembleDebug`. No new lint error.
- Device tests (`connectedDebugAndroidTest`) on an emulator named with `ANDROID_SERIAL` when a
  real device may be plugged in; restart a long-running emulator before a full suite; device
  tests uninstall the app, reinstall after.
- On Git Bash, set `MSYS_NO_PATHCONV=1` for `adb` paths on the device.
- Wait on conditions, never on sleeps. A flaky test is never fixed by weakening its assertion.
- Simulated devices exist only in debug builds (`FLAG_DEBUGGABLE`), so the app can be shown
  without hardware.
- Anything on a real device or a real peripheral is a `humain` criterion: say what to observe.

## Demander

- Raising minSdk or targetSdk; a new permission; a change to background or foreground-service
  behaviour.
- A schema change, a migration, a change to the export format.
- The scan rhythm or connection parameters (battery, load on the peripheral).
- A new dependency or a DI framework; signing and release configuration.
- Dropping a layout class (phone or tablet).

## Refus automatique

- GATT calls without serialization or timeout, or a `BluetoothGatt` never closed.
- A scan start without rate limit or without a stop.
- Permissions not split by API level, or `MissingPermission` suppressed without a check.
- IO or heavy work on the main thread or in composition; one transaction per row on a stream;
  one object per sample in bulk reads.
- A data path that swallows errors or drops data without counting it.
- A user-visible string outside the translation function.
- Simulated or debug features reachable in a release build.
- A test weakened or a sleep added to make it pass; a new lint error.
