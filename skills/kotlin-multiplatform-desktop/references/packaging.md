# Desktop packaging (jpackage via Compose)

The Compose Gradle plugin packages through `jpackage` (JDK 17+) and bundles a trimmed runtime
made by `jlink`. Set `JAVA_HOME` or `compose.desktop.application.javaHome` to that JDK.

## Example

```kotlin
import org.jetbrains.compose.desktop.application.dsl.TargetFormat

compose.desktop {
    application {
        mainClass = "com.example.meter.desktop.MainKt"
        nativeDistributions {
            targetFormats(TargetFormat.Msi, TargetFormat.Dmg, TargetFormat.Deb)
            packageName = "Sample Meter"
            packageVersion = project.version.toString()   // "1.4.0"
            vendor = "Example"
            modules("java.sql", "jdk.unsupported")
            appResourcesRootDir.set(layout.buildDirectory.dir("app-resources"))
            windows {
                upgradeUuid = "<generate once, then never change>"
                perUserInstall = true      // no administrator rights needed
                menuGroup = "Sample Meter"
            }
        }
    }
}
```

## Formats and where to build them

| OS | Formats | Task |
|---|---|---|
| Windows | `Msi`, `Exe` | `packageMsi`, `packageExe` |
| macOS | `Dmg`, `Pkg` | `packageDmg`, `packagePkg` |
| Linux | `Deb`, `Rpm` | `packageDeb`, `packageRpm` |

- No cross-compilation: each format is built on its own OS; tasks for other OSes are skipped.
  A CI that ships three installers needs three runners.
- `packageDistributionForCurrentOS` builds every format of the current OS;
  `createDistributable` makes the unpacked app folder, fastest to test.
- Each task has a `Release` twin (`packageReleaseMsi`, ...) that runs ProGuard: test that build
  if you ship it; reflection-based libraries (JDBC drivers, JSON) need keep rules.

## Versions

- Version precedence: `<os>.<format>PackageVersion` > `<os>.packageVersion` > `packageVersion`.
- MSI and EXE: `MAJOR.MINOR.BUILD`, MAJOR and MINOR <= 255, BUILD <= 65535. No suffix such as
  `-beta`: keep a separate display version if needed.
- DMG and PKG: `MAJOR[.MINOR][.PATCH]`. DEB: must start with a digit. RPM: no `-`.
- One version source (`project.version`) feeds the package and the version shown in the app.
- An MSI installed over an older one upgrades in place only when the version is higher and the
  `upgradeUuid` is the same; the same version again is refused or installs beside it. Bump the
  version for every build given to anyone.

## Windows install options

- `upgradeUuid`: generated once per application, kept for ever, committed in the build file.
  Changing it means users get two installed copies.
- `perUserInstall = true`: installs under the user's profile, no administrator prompt; per-user
  and per-machine installs of the same app do not upgrade each other: pick one and keep it.
- `dirChooser = true` lets the user choose the folder; `menuGroup` names the Start menu folder;
  `console = true` adds a console (debug builds only).
- Settings in `Preferences` and data in user folders survive uninstall; say so to the user and
  never delete user data from the installer.

## JDK modules and size

- `jlink` keeps only the modules listed plus those the plugin needs; it does not detect them.
  A missing module shows as `ClassNotFoundException` or `NoClassDefFoundError` only in the
  installed app.
- Run `./gradlew suggestModules` and review: `jdeps` misses reflection and may over-report.
  Common additions: `java.sql` (JDBC), `jdk.unsupported` (libraries using `sun.misc.Unsafe`),
  `java.naming`, `java.net.http`, `jdk.crypto.ec` (TLS).
- `includeAllModules = true` removes the risk but grows the package; use it only to diagnose.
- Measure the installer size at each release and keep the number in the host file; a jump means
  a new dependency or module.

## Extra files beside the jars

- `appResourcesRootDir` subfolders: `common/`, `windows/`, `macos/`, `linux/`, or
  `<os>-<arch>/` (`x64`, `arm64`).
- Generated files (a helper exe built by another toolchain) are copied there by a Gradle task
  that `prepareAppResources` depends on, so the package is never built without them.
- At runtime: `File(System.getProperty("compose.application.resources.dir"), "helper.exe")`;
  the property is null under `run`, so fall back to the build output folder.

## Signing

- macOS: unsigned apps downloaded from the internet are blocked ("is damaged"). Configure
  `macOS { signing { … }; notarization { … } }`, then `notarize<Format>` and
  `checkNotarizationStatus`; entitlements for Bluetooth or USB access if sandboxed.
- Windows: the Compose plugin has no signing option. Sign the installer afterwards with the
  Windows SDK `signtool`; an unsigned MSI shows a SmartScreen warning and may be blocked by
  company policy. Whether the launcher exe inside also needs signing depends on the target
  machines' policy: ask.
- Never commit certificates or passwords; read them from the environment in CI.

## Release check (installed package)

- Install over the previous released version: settings and data kept, version shown updated.
- Start on a machine with no JDK and no development tools; use every feature that loads a
  library or a JDK module (database, file dialogs, device link, export).
- Close: no process left. Uninstall: app gone, user data left in place.
- Development-only features absent (`run`-only system property not set in the package).

## Sources

- https://kotlinlang.org/docs/multiplatform/compose-native-distribution.html
- https://docs.oracle.com/en/java/javase/21/jpackage/packaging-overview.html
- https://learn.microsoft.com/en-us/windows/win32/msi/major-upgrades
- https://learn.microsoft.com/en-us/windows/win32/seccrypto/signtool
