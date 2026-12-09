# Packaging a Python desktop app for Windows

Detail behind the Packaging section of `SKILL.md`. A frozen executable is a packaging
change: ask before introducing one.

## Before freezing

- The app runs from `pip install .` (not only editable) with its entry point: freezing hides
  import errors that a clean install would show first.
- Resources (icons, translations, recorded data for `--demo`) are package data read with
  `importlib.resources.files(...)`, never paths relative to the working directory or to
  `__file__` arithmetic.
- `gui-scripts` / windowed builds have no console: `sys.stdout`, `sys.stderr` (and
  `sys.stdin`) are `None`. Any library that prints crashes with `AttributeError`; redirect
  them to a log file (or `os.devnull`) at start-up and configure `logging` to a file in the
  user's data folder.
- User data and logs go to `%LOCALAPPDATA%\<app>` (or `QStandardPaths`), never next to the
  executable: `Program Files` is read-only.

## Choosing the tool

- PyInstaller: most used, many hooks for third-party packages; `--onedir` by default.
- `pyside6-deploy` (ships with PySide6): wraps Nuitka, configured by a spec file; compiles
  to C, slower to build, usually smaller and faster to start.
- Briefcase: produces a real installer (MSI) and a project layout; more opinionated.
- Pick one, record why in the project's decisions, and put the build command in one script.

## PyInstaller pitfalls

- Prefer `--onedir`: `--onefile` unpacks to a temporary folder at each start (slow start,
  more antivirus false positives, temp files removed when the process exits).
- `multiprocessing.freeze_support()` first thing under `if __name__ == "__main__":`, or the
  app respawns itself in a loop.
- Missing modules (plugins loaded dynamically, Qt plugins, matplotlib backends): add hidden
  imports or hooks, and test the frozen build, not only the source.
- Subprocesses from a frozen app inherit a modified DLL search path and `PATH`
  (`sys._MEIPASS` entries): launch vendor tools with a cleaned `env=`; to restart the app
  itself as an independent process set `PYINSTALLER_RESET_ENVIRONMENT=1`.
- Windows caches icons by path: an old icon after a rebuild is the cache, not the build.
- Build on the oldest Windows and Python you support, in a clean venv with only runtime
  dependencies; the build pulls in everything importable.
- A running executable cannot be overwritten: stop it before rebuilding.

## Distribution

- Sign the executable and installer when distributing outside a test bench: unsigned
  binaries trigger SmartScreen and antivirus warnings.
- Version the build: the version shown in the window and in `--version` comes from the
  package metadata (`importlib.metadata.version`), not a second constant.
- Smoke-test the artefact in CI: run `<app>.exe --selftest` on the frozen build.
- Ship the licence files of bundled components (PySide6 and Qt are LGPL/commercial); check
  the obligations before distributing.

## High DPI and appearance

- Qt 6 is per-monitor DPI aware V2 on Windows by default; no manifest work needed. Override
  only through `qt.conf` (`[Platforms] WindowsArguments = dpiawareness=...`) if required.
- Ship the application icon as `.ico` with several sizes (16 to 256 px).

## Sources

- https://packaging.python.org/en/latest/specifications/entry-points/
- https://packaging.python.org/en/latest/specifications/dependency-groups/
- https://pip.pypa.io/en/stable/user_guide/
- https://pyinstaller.org/en/stable/common-issues-and-pitfalls.html
- https://pyinstaller.org/en/stable/operating-mode.html
- https://doc.qt.io/qtforpython-6/deployment/deployment-pyside6-deploy.html
- https://briefcase.readthedocs.io/
- https://doc.qt.io/qt-6/highdpi.html
- https://docs.python.org/3/library/importlib.resources.html
