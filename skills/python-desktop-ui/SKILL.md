---
name: python-desktop-ui
description: Domain knowledge for Python desktop and command-line tools (pyproject packaging, PySide6/Qt windows, worker threads, host tools that talk to devices over serial, USB or BLE, vendor CLIs), on Windows first. Loaded by the dev, PM and reviewer roles when the project lists it in domain_skills; use it when writing, framing or reviewing a Python tool or desktop app.
---

# Python desktop and command-line tools

Project facts (the devices, the vendor tools, the languages) live in the host `CLAUDE.md`;
this skill holds what is true for any such tool.

## Packaging

- One `pyproject.toml`: console and GUI entry points in `[project.scripts]` /
  `[project.gui-scripts]`, test dependencies in an optional `[test]` extra.
- Setup is `python -m venv .venv` then `pip install -e .[test]`; written in the README.
- Pin what the tool needs to run, not what it needs to build docs.
- Scratch scripts live in a scratch folder outside the package, never in the repository.

## One engine, a thin face

- All computing and decoding live in one engine module, used by the CLI, the window and the
  tests. The window never computes: two paths once disagreed and the export did not match
  the screen.
- Only the window module imports Qt; the CLI never loads it (a test checks the imports), so
  the CLI starts fast and runs headless.
- Every window has a `--selftest` that wires everything without a human and prints the numbers
  the CLI prints.

## Qt windows

- Default look: dark theme (`qdarkstyle`, or the project's theme tokens), plots with
  matplotlib on the `QtAgg` backend embedded in the window.
- A port picker shows the real device (description and serial number), not only `COMx`.
- Long work (device IO, analysis) runs in a worker thread and reports through signals; the UI
  thread never blocks.
- A prompt the operator must answer mid-run is a modal dialog with Continue and Stop.
- The action button stays disabled until every required choice is made; a line says what is
  missing; nothing is preselected for the operator.
- Every user-visible string lives in one table per language; a test checks each key exists in
  every language with the same placeholders.
- Every colour is a named theme token; a test holds each text/background pair to WCAG AA in
  light and dark, and fails on a colour literal outside the theme.
- A refusal the operator must not ignore is an error state, never a dismissible warning.

## Talking to devices and tools

- Devices are found by USB serial number through the system's device list, never by port name.
- Every external command goes through one runner object with a timeout scaled to the work;
  tests swap in a fake. Only that object touches the machine.
- Record real device and tool output under `tests/recorded/`; the fake replays it and injects
  faults. The same fake powers a `--demo` mode that writes to a temporary folder.
- Writes to a device follow the `hardware-bench` rules when that skill is listed.

## Windows

- Paths through `pathlib`; open a SQLite file read-only with `Path.as_uri()` + `?mode=ro`.
- From Git Bash, convert paths for Windows programs with `cygpath -m`.
- PowerShell 5.1 scripts stay ASCII-only: other characters become parse errors. Text files
  are written as UTF-8 explicitly.
- An executable that is running cannot be rebuilt: stop it first.
- Crashes of a packaged app are in the Windows event log (Application, Id 1000).

## Tests

- pytest; test names are sentences describing a behaviour; every failure path has one.
- Qt tests run offscreen (`QT_QPA_PLATFORM=offscreen`) and skip when Qt is missing.
- The check command runs the tests and the CLI's `--selftest`; it never touches real hardware.
- What the operator sees and does in the window is a `humain` criterion: say which screen.

## Demander

- A new dependency, a GUI toolkit other than the one in use, a packaging change (installer,
  frozen executable).
- A new vendor tool or a change in how one is called.
- A new language for the interface.

## Refus automatique

- Computing or decoding in the window code; Qt imported outside the window module.
- A device found by port or name; an external command without timeout or outside the runner.
- A user string outside the text tables; a colour literal outside the theme.
- A blocking call on the UI thread.
- A test that needs real hardware in the check command.
