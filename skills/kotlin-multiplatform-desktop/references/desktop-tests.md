# Desktop UI and screenshot tests

## Setup

```kotlin
// desktop/build.gradle.kts (plain JVM app)
dependencies {
    testImplementation(compose.desktop.uiTestJUnit4)
    testImplementation(compose.desktop.currentOs)
    // JUnit 5 for the other tests: run the JUnit 4 UI tests through the vintage engine
    testRuntimeOnly("org.junit.vintage:junit-vintage-engine")
}
tasks.test { useJUnitPlatform() }
```

- In a KMP module, desktop tests live in `src/jvmTest` (or the name of your JVM target) and run
  with `./gradlew :module:jvmTest`.
- Common UI tests (`commonTest`) use `org.jetbrains.compose.ui:ui-test` and `runComposeUiTest`;
  they run on every target, desktop included.

## Three APIs

| API | Where | Note |
|---|---|---|
| `createComposeRule()` | JUnit 4, desktop | `@get:Rule`; package `androidx.compose.ui.test.junit4` (a `v2` variant exists in recent versions) |
| `runComposeUiTest { }` | common code | no JUnit rule; `@OptIn(ExperimentalTestApi::class)` |
| `runDesktopComposeUiTest(width, height) { }` | desktop only | sets the off-screen window size; experimental |

- All render off screen in the test JVM: no window opens, no mouse moves.
- Use `runDesktopComposeUiTest` when the layout depends on the window size.
- Finders, actions and assertions are the Jetpack Compose ones (`onNodeWithText`,
  `onNodeWithTag`, `performClick`, `performTextInput`, `assertExists`).

## Example

```kotlin
@OptIn(ExperimentalTestApi::class)
class SessionsPageTest {
    @get:Rule val folder = TemporaryFolder()

    @Test fun smallScreen() = page(1280, 800)
    @Test fun usualScreen() = page(1920, 1080)

    private fun page(width: Int, height: Int) = runDesktopComposeUiTest(width, height) {
        val fixture = Fixture(File(folder.root, "test.db"), simulatedDevices = 2)
        try {
            setContent { App(fixture.model) }
            waitUntil(timeoutMillis = 10_000) { fixture.connected() == 2 }
            onNodeWithText("New session").performClick()
            onNodeWithText("2 devices connected").assertExists()
            val node = onNodeWithText("Device 2").fetchSemanticsNode()
            assertTrue(node.boundsInRoot.bottom < height)     // in view without scrolling
            screenshot("sessions-${width}x$height")
        } finally {
            fixture.close()
        }
    }

    private fun ComposeUiTest.screenshot(name: String) {
        val dir = File("build/screenshots").apply { mkdirs() }
        ImageIO.write(onRoot().captureToImage().toAwtImage(), "png", File(dir, "$name.png"))
    }
}
```

## Rules

- A fixture builds the app's real model over a temporary database and simulated devices; the
  test drives the UI exactly as a user would.
- Each test: its own database file, its own `Preferences` node, its own coroutine scope,
  cancelled and closed in `finally`.
- Wait with `waitUntil { condition }` for anything asynchronous (devices connecting, a
  computation, a chart drawn); `waitForIdle()` only settles composition, not your coroutines.
- When a value is computed then drawn, wait for the drawn node, not only for the value: on a
  loaded machine the screen lags the model.
- `Thread.sleep` only to let a real-time stream produce data, never as synchronisation.
- Test at the smallest supported screen and the usual one; assert key elements are in view
  (`boundsInRoot`) rather than comparing pixels.
- Screenshots go to `build/` as evidence for review; compare them by eye or with a tolerance
  tool, never byte for byte across machines (fonts and antialiasing differ).
- Test every language the app ships on at least one dense page: text gets cut.
- Desktop scaling (125 %, 150 %) changes the space available: a fixed window size that fits a
  1920x1080 screen may not fit a laptop at 125 %. Open maximised or size from the screen.
- Shared logic tests run in the plain JVM modules; UI tests stay in the app that owns the UI.
- Headless CI on Linux may need a virtual display or `-Djava.awt.headless` handling depending on
  the Compose and Skiko versions: try on the CI image before relying on it.

## Sources

- https://kotlinlang.org/docs/multiplatform/compose-desktop-ui-testing.html
- https://kotlinlang.org/docs/multiplatform/compose-test.html
- https://developer.android.com/develop/ui/compose/testing
- https://junit.org/junit5/docs/current/user-guide/#migrating-from-junit4-running
