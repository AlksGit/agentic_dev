# Qt threads, signals and tests (PySide6)

Detail behind the Threads and Tests sections of `SKILL.md`.

## Versions

- PySide6 follows Qt 6 (6.12 at the end of 2026) and supports the Python versions in its
  `requires-python` (3.10 to 3.15 for 6.12). Pin a minor range (`PySide6>=6.x,<6.y`) and
  upgrade on purpose: Qt minors do change behaviour.
- Import from `PySide6.QtCore` / `QtWidgets` explicitly; signals are `Signal`, slots
  `Slot` (not the PyQt names).

## The rules

- Widgets (every `QWidget`) are used only from the main thread. A worker that needs to
  change the screen emits a signal; the slot on a widget runs in the UI thread because the
  connection across threads is queued.
- A `QObject` belongs to the thread it was created in (its affinity). Its children are
  created in the same thread; an object with a parent cannot be moved.
- Delete objects owned by another thread with `deleteLater()`, never directly.
- Signals carry plain data (numbers, strings, tuples, dataclasses) copied once; never a
  widget, never a mutable object both threads keep changing.

## Choosing the mechanism

- `QObject` worker + `moveToThread(QThread)`: a long-lived object that receives several
  requests through signals (a device session, a measurement loop). The worker's slots run in
  the worker thread.
- `QRunnable` + `QThreadPool.globalInstance().start(...)`: many short independent jobs (file
  analysis, exports). `QRunnable` is not a `QObject`: give it a small `QObject` holding its
  signals.
- Subclassing `QThread` and overriding `run()`: acceptable for one loop without slots;
  remember that the `QThread` object itself lives in the creating thread, only `run()`
  executes in the new one.
- Python `threading` + Qt signals works but loses the event loop; prefer Qt's mechanisms in
  the window module. The engine stays thread-agnostic.
- Pure CPU work in Python does not run in parallel under the GIL (free-threaded builds
  aside); a process pool is the tool for heavy computation, not more threads.

## Worker skeleton

- Create the thread and the worker without a parent; `worker.moveToThread(thread)`.
- `thread.started.connect(worker.run)`; `worker.finished.connect(thread.quit)`;
  `worker.finished.connect(worker.deleteLater)`; `thread.finished.connect(thread.deleteLater)`.
- Keep Python references to both (attributes of the window) until `finished`: a collected
  `QThread` while running aborts the process ("Destroyed while thread is still running").
- Stop: set a flag (or `QThread.requestInterruption()` and check
  `isInterruptionRequested()`) between steps; IO calls have their own timeouts so a stop is
  seen within one timeout.
- `closeEvent`: request stop, `thread.quit()`, `thread.wait(timeout_ms)`; log if it does not
  stop in time.
- Exceptions in a worker do not reach the UI: catch in `run()`, emit an `error(str)` signal,
  and show it as an error state.
- Progress: emit at a bounded rate (for example every 100 ms), not for every sample; the UI
  thread drowns otherwise.

## Plots

- Embed `FigureCanvasQTAgg` from `matplotlib.backends.backend_qtagg`; matplotlib uses the Qt
  binding already imported (or `QT_API=pyside6`).
- Update data on the existing artists (`set_data`) and call `canvas.draw_idle()`; recreate
  axes only when the layout changes.
- Plot data arrives by signal from the worker; matplotlib objects are touched only in the UI
  thread.

## Tests with pytest-qt

- Set `qt_api = pyside6` in the pytest configuration (or `PYTEST_QT_API`).
- `qtbot.addWidget(w)` for each top-level widget so it is closed after the test.
- `with qtbot.waitSignal(worker.finished, timeout=5000):` to wait for asynchronous work;
  `waitSignals([...], order="strict")` for a sequence; `check_params_cb` to accept only the
  right arguments.
- `qtbot.waitUntil(lambda: <condition>, timeout=...)` for a state, `assertNotEmitted` for a
  signal that must not fire.
- Never `time.sleep()` and never a bare `QTest.qWait()` as a synchronisation: flaky and slow.
- pytest-qt fails a test on an exception raised inside a slot or virtual method; keep it on.
- Simulate the operator with `qtbot.mouseClick(button, Qt.LeftButton)` and `keyClicks`;
  modal dialogs block, so drive them through a patched `exec()` or a timer.
- Headless: `QT_QPA_PLATFORM=offscreen` (set in CI and in the test configuration). Fonts
  and sizes differ offscreen; assert on state and text, not on pixels.
- Skip cleanly when Qt is absent: `pytest.importorskip("PySide6")` in the Qt tests' conftest.

## High DPI

- Qt 6 always scales; Windows awareness is Per-Monitor V2 by default. Do not set the old
  `AA_EnableHighDpiScaling` attributes.
- Fractional scales (125 %, 150 %) use the `PassThrough` rounding policy by default; switch
  to `Round` only if artefacts appear.
- `QT_SCALE_FACTOR=1.5` reproduces a high-DPI screen for a manual check.
- Pixmaps you draw yourself: multiply by `devicePixelRatio()` and set it on the pixmap.

## Sources

- https://doc.qt.io/qt-6/threads-qobject.html
- https://doc.qt.io/qt-6/threads-technologies.html
- https://doc.qt.io/qt-6/qthread.html
- https://doc.qt.io/qt-6/highdpi.html
- https://doc.qt.io/qtforpython-6/
- https://pypi.org/project/PySide6/
- https://pytest-qt.readthedocs.io/en/latest/intro.html
- https://pytest-qt.readthedocs.io/en/latest/signals.html
- https://pytest-qt.readthedocs.io/en/latest/wait_until.html
- https://matplotlib.org/stable/gallery/user_interfaces/embedding_in_qt_sgskip.html
