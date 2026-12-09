---
name: kotlin-multiplatform-desktop
description: Domain knowledge for sharing Kotlin code between an Android app and a Compose Multiplatform desktop app on the JVM, including module split, Gradle setup, desktop packaging, desktop UI tests, Bluetooth or serial links on a PC, local storage and crash logging. Loaded by the dev, PM and reviewer roles when the project lists it in domain_skills; use it when writing, framing or reviewing desktop or shared Kotlin code.
---

# Kotlin Multiplatform for Android and desktop

Android rules (BLE on Android, services, Room, layouts) live in the `android-kotlin` skill; this
one covers what changes when the same code also runs on a PC. Project facts (target OSes,
installer formats, the device link, data folders) live in the host `CLAUDE.md`.

## Module split

Read `references/gradle-setup.md` when creating or changing a shared module, the version
catalog, the desktop build or the JDBC storage.

- Default to plain Kotlin/JVM modules for protocol, storage and domain logic: Android uses them
  as they are, tests run on the build machine.
- A KMP module (`commonMain`, `androidMain`, `jvmMain`) only for code that must touch a
  platform API: shared Compose UI, images, sharing a file, kept preferences.
- App modules stay thin (`:app`, `:desktop`); nothing shared depends on an app module.
- Move code out of the Android app in its own change, behaviour unchanged, proved by the Android
  unit and device tests; keep package names so Android compiles untouched.
- Where both apps must agree (decoded values, export bytes), both suites read the same fixtures.

## expect/actual or interfaces

- Prefer an interface in common code, implemented per platform and handed in at startup:
  testable with a fake, a third platform needs no compiler change.
- `expect`/`actual` only for small stateless leaves (image from pixels, dialog properties).
- Never a runtime OS check around a platform call in `commonMain`.
- Platform state (preferences, folders) is set once in `main` or `Application.onCreate` through
  a settable interface the tests replace.

## Gradle

- Plugins and libraries in `gradle/libs.versions.toml`, plugins `apply false` in the root.
- Compose needs `org.jetbrains.kotlin.plugin.compose` (Kotlin's version) and, for desktop or
  KMP UI, `org.jetbrains.compose`.
- Android target of a KMP library: `com.android.kotlin.multiplatform.library` with
  `kotlin { android { … } }`; `com.android.library` in KMP is deprecated from AGP 9.
- That plugin has one variant: no build types, flavors or `BuildConfig`; host tests, device
  tests and Android resources are opt-in.
- `compose.*` dependency aliases are deprecated since CMP 1.10: use direct catalog coordinates.
- `compose.desktop.currentOs` only in the desktop app, never in a library.
- Shared modules use the library versions the Android app already ships: sharing changes
  nothing on Android.

## Threads

- Desktop `Dispatchers.Main` needs `kotlinx-coroutines-swing`, same version as `-core`.
- UI state changes on `Dispatchers.Main` (the AWT event thread); IO and computation off it.
- Swing dialogs are modal, on the event thread: open them from a UI callback only.
- One app `CoroutineScope(SupervisorJob() + Dispatchers.Default)`; in `onCloseRequest` cancel
  it, stop helpers, close ports and the database, then `exitApplication()`.

## Device links on a PC

Read `references/device-links.md` when writing or reviewing Bluetooth LE or serial code on the
desktop side.

- The JDK has no Bluetooth API: use a native helper driven over stdin/stdout, or a library
  whose support for each shipped OS you have checked.
- Every link behind the interface the Android app uses, with a simulated device for tests.
- Serial through jSerialComm; identify a device by USB serial number or location, never by
  `COMx` name. Never reopen a port inside its own disconnect callback.

## Files, paths and storage

- Files with `java.awt.FileDialog` (native); folders with `JFileChooser` `DIRECTORIES_ONLY`:
  `FileDialog` cannot pick a folder on Windows, and ignores a `FilenameFilter` there (set
  `file = "*.ext"`).
- Never build user folders from `user.home + "/Documents"`: they may be redirected (OneDrive,
  share). Ask, then remember the folder picked last.
- Settings in `java.util.prefs.Preferences`, one node per app, another for tests; on Windows
  they live in `HKCU\Software\JavaSoft\Prefs` and survive uninstall.
- On Windows another program holding the file (sync, antivirus) is normal: retry, keep the
  data, show that storage is busy and since when.
- SQLite through `sqlite-jdbc`, same schema and `user_version` as Android: a file opens on both.
- `File(parent, child)`, never string paths; keep build and install paths short (260 limit).

## Resources and text

- Shared images, fonts, strings in `commonMain/composeResources/`; `painterResource`,
  `stringResource`, suspend `getString` outside composition.
- Files the installer carries beside the jars go under `appResourcesRootDir`; at runtime
  `compose.application.resources.dir`, null under `run`.
- One translation mechanism for both apps; the missing-translation check scans both.

## Packaging

Read `references/packaging.md` before changing `nativeDistributions`, versions or signing.

- Build each installer on its own OS (MSI, DMG, DEB): no cross build.
- A higher `packageVersion` for every package given out: an MSI upgrades in place only to a
  higher version; MAJOR and MINOR <= 255, BUILD <= 65535.
- `upgradeUuid` generated once, never changed: a new one installs a second copy.
- List the JDK modules needed (`modules("java.sql", …)`, `suggestModules`): a missing one fails
  only in the installed app.
- Test the installed package, not `run`: over the previous version, on a PC without a JDK.
- Development features (simulated devices) switched on by the `run` task only.

## Tests and crash logging

Read `references/desktop-tests.md` when writing UI or screenshot tests for the desktop app.

- UI tests render off screen: `runDesktopComposeUiTest(width, height)` or `runComposeUiTest`.
- Every page at the smallest and the usual screen size; screenshots kept as build output.
- Wait on conditions (`waitUntil`), never on sleeps; each test has its own database file.
- `Thread.setDefaultUncaughtExceptionHandler` first in `main`: version, OS, Java and stack to a
  rotated log in the app's data folder (a package has no console); the UI says where it is.

## Demander

- Turning a JVM module into KMP, or a new shared module.
- A new installer format or OS; `upgradeUuid`, per-user versus per-machine install, signing.
- Choosing a BLE helper or library, or a serial dependency.
- A schema change shared with Android; moving where data or settings are stored.
- Upgrading Kotlin, AGP or Compose Multiplatform.

## Refus automatique

- Android imports in a module the desktop uses; a platform call in `commonMain`.
- `compose.desktop.currentOs` in a library; versions inline in a module build file.
- UI state changed off the event thread; a modal dialog opened from a background coroutine.
- A package with the same version as the last one given out; a changed `upgradeUuid`.
- A device addressed by `COMx` name; a port reopened in its own callback.
- A busy file that drops data; data folders hard-coded from `user.home`.
- No uncaught-exception handler; a process left after close.
- Simulated devices in the package; a test that sleeps instead of waiting.
