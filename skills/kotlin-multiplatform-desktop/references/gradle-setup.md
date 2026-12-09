# Gradle setup and storage for Android plus desktop

## Layout

```
settings.gradle.kts      include(":domain", ":storage", ":ui-shared", ":app", ":desktop")
gradle/libs.versions.toml
domain/      plain Kotlin/JVM: protocol, models, pure logic
storage/     plain Kotlin/JVM: schema, queries, over a small database interface
ui-shared/   KMP: commonMain (Compose UI), androidMain, jvmMain
app/         Android application
desktop/     JVM application (Compose Desktop)
```

- `repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)` in `settings.gradle.kts`, with
  `google()` and `mavenCentral()`.
- An Android application cannot be a KMP module with the new plugin: keep `:app` on
  `com.android.application` and put shared code in libraries.

## Version catalog

```toml
[versions]
agp = "<agp>"
kotlin = "<kotlin>"
compose-multiplatform = "<cmp>"
coroutines = "<coroutines>"
sqlite-jdbc = "<version>"

[libraries]
coroutines-core = { module = "org.jetbrains.kotlinx:kotlinx-coroutines-core", version.ref = "coroutines" }
coroutines-swing = { module = "org.jetbrains.kotlinx:kotlinx-coroutines-swing", version.ref = "coroutines" }
sqlite-jdbc = { module = "org.xerial:sqlite-jdbc", version.ref = "sqlite-jdbc" }

[plugins]
android-application = { id = "com.android.application", version.ref = "agp" }
android-kotlin-multiplatform-library = { id = "com.android.kotlin.multiplatform.library", version.ref = "agp" }
kotlin-jvm = { id = "org.jetbrains.kotlin.jvm", version.ref = "kotlin" }
kotlin-multiplatform = { id = "org.jetbrains.kotlin.multiplatform", version.ref = "kotlin" }
kotlin-compose = { id = "org.jetbrains.kotlin.plugin.compose", version.ref = "kotlin" }
compose-multiplatform = { id = "org.jetbrains.compose", version.ref = "compose-multiplatform" }
```

- Root `build.gradle.kts` declares every plugin with `alias(...) apply false`.
- Compose UI libraries: since CMP 1.10 the `compose.ui`, `compose.material3`, ... aliases are
  deprecated; add the coordinates the deprecation notice suggests to the catalog. Material 3 is
  versioned separately from Compose Multiplatform.
- Keep the coroutine version equal to what the Android app already ships; `-swing` and `-core`
  always on the same version.

## A shared KMP UI module

```kotlin
plugins {
    alias(libs.plugins.kotlin.multiplatform)
    alias(libs.plugins.android.kotlin.multiplatform.library)
    alias(libs.plugins.kotlin.compose)
    alias(libs.plugins.compose.multiplatform)
}

kotlin {
    jvmToolchain(17)
    android {
        namespace = "com.example.meter.ui"
        compileSdk = 36
        minSdk = 26
        // withHostTest { }   // opt in only if Android host tests exist
        // androidResources { enable = true }   // needed for Compose resources on Android
    }
    jvm()
    sourceSets {
        commonMain.dependencies { /* Compose runtime, foundation, material3, ui */ }
        androidMain.dependencies { /* androidx.* the app already uses */ }
        jvmMain.dependencies { }
    }
}
```

- `android { }` is the block from AGP 8.12; `androidLibrary { }` is the older, deprecated name.
- Source folders are `src/androidMain`, `src/androidHostTest`, `src/androidDeviceTest`; the old
  `src/main`, `src/test`, `src/androidTest` are ignored by the new plugin.
- No build types: a debug-only dependency goes into `androidRuntimeClasspath` from the app, or
  into the app module.
- Compose resources in an Android KMP library: enable Android resources in the `android` block;
  community reports show missing-resource crashes when this is forgotten. Check the current
  JetBrains setup page before relying on it.
- `jvmToolchain(N)` sets the bytecode level consumers need; for an Android library, JVM 11 or 17
  is enough.

## A plain JVM module

```kotlin
plugins { alias(libs.plugins.kotlin.jvm) }
kotlin { jvmToolchain(17) }
dependencies {
    api(project(":domain"))
    api(libs.coroutines.core)
    testImplementation(kotlin("test"))
}
```

- A library the Android platform already provides (for example `org.json`) is `compileOnly`
  in the shared module and `implementation` in the desktop app only.

## The desktop app

```kotlin
plugins {
    alias(libs.plugins.kotlin.jvm)
    alias(libs.plugins.kotlin.compose)
    alias(libs.plugins.compose.multiplatform)
}
dependencies {
    implementation(project(":ui-shared"))
    implementation(compose.desktop.currentOs)
    implementation(libs.coroutines.swing)
    implementation(libs.sqlite.jdbc)
}
compose.desktop { application { mainClass = "com.example.meter.desktop.MainKt" } }
```

- Stamp name and version into a resource with `processResources { expand(...) }` (declare them
  as task inputs) and read it at runtime; never hard-code the version twice.
- `tasks.withType<JavaExec>().configureEach { if (name == "run") systemProperty("app.dev", "true") }`
  turns on development features only for `./gradlew :desktop:run`.
- Compose Hot Reload is bundled with the Compose Multiplatform Gradle plugin from 1.10 (Kotlin
  2.1.20 or later).

## SQLite on the desktop

- One storage interface (`execute`, `query`, `transaction`) implemented over Android's
  `SQLiteDatabase` and over JDBC; schema and migrations written once, in the shared module.
- `DriverManager.getConnection("jdbc:sqlite:$path")`; set `PRAGMA foreign_keys = ON` per
  connection (SQLite default is off).
- Keep the schema version in `PRAGMA user_version`, the same number Android uses, so a file
  created on one side opens on the other without migration.
- Set `PRAGMA busy_timeout` and still retry a failed batch: a file held by another process for
  seconds must delay writes, never drop them.
- Choose the journal mode on purpose: WAL is faster but keeps `-wal`/`-shm` files beside the
  database, which must travel with it when the file is copied, and does not work on network
  shares. `DELETE` keeps a single file.
- Batch stream writes in transactions (`autoCommit = false`), as on Android.
- sqlite-jdbc extracts its native library to the temp folder at first use; a locked-down PC
  may block it. Test on the target machine profile.
- The package needs the `java.sql` JDK module (see `packaging.md`).
- Tests run the same schema and migrations on a temporary file through JDBC; add a test that
  opens a database written by the other platform's code path.

## Sources

- https://developer.android.com/kotlin/multiplatform/plugin
- https://kotlinlang.org/docs/multiplatform/whats-new-compose-110.html
- https://kotlinlang.org/docs/multiplatform/compose-multiplatform-resources-setup.html
- https://kotlinlang.org/docs/multiplatform/compose-multiplatform-resources-usage.html
- https://kotlinlang.org/api/kotlinx.coroutines/kotlinx-coroutines-swing/kotlinx.coroutines.swing/
- https://www.sqlite.org/pragma.html
- https://www.sqlite.org/wal.html
- https://github.com/xerial/sqlite-jdbc
