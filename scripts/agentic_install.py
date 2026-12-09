"""agentic install-cli: put the `agentic` command on this machine's PATH, once.

Copies scripts/agentic_launcher.py into a user folder (default ~/.local/bin), with a
wrapper per shell (agentic.cmd for cmd and PowerShell, agentic for sh and Git Bash), and
records which plugin installed it. The launcher finds the plugin again at each run, so
plugin updates do not need a reinstall.

On Windows, a folder missing from PATH is added to the user PATH (registry, HKCU), never
to the system PATH. Elsewhere, the line to add to the shell profile is printed.
"""
import os
import stat
import subprocess
import sys

PLUGIN = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LAUNCHER = os.path.join(PLUGIN, "scripts", "agentic_launcher.py")

USAGE = """usage: agentic install-cli [--dir FOLDER] [--no-path] [--dry-run] [--check]
  --dir FOLDER  where to put the command (default ~/.local/bin)
  --no-path     do not touch PATH
  --dry-run     say what would be done
  --check       say whether `agentic` works in a terminal; exit 1 if not"""


def on_path(folder, path_value):
    want = os.path.normcase(os.path.normpath(folder))
    return any(os.path.normcase(os.path.normpath(os.path.expandvars(p))) == want
               for p in path_value.split(os.pathsep) if p)


def wrappers(python, powershell=False):
    cmd = f'@echo off\r\n"{python}" "%~dp0agentic_launcher.py" %*\r\n'
    sh = f'#!/usr/bin/env sh\nexec "{python}" "$(dirname "$0")/agentic_launcher.py" "$@"\n'
    files = {"agentic": sh}
    if os.name == "nt":
        files["agentic.cmd"] = cmd
    if powershell:
        # PowerShell runs agentic.ps1 before agentic.cmd (as with npm): no batch file, so no
        # "Terminate batch job (Y/N)?" on Ctrl+C. cmd itself always asks for a .cmd.
        files["agentic.ps1"] = f'& "{python}" "$PSScriptRoot\\agentic_launcher.py" @args\r\nexit $LASTEXITCODE\r\n'
    return files


def powershell_runs_scripts():
    """Whether PowerShell runs a local .ps1. If not, an agentic.ps1 would shadow agentic.cmd
    with an error, so it is not written."""
    if os.name != "nt":
        return False
    try:
        out = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", "Get-ExecutionPolicy"],
                             capture_output=True, text=True, timeout=30,
                             creationflags=subprocess.CREATE_NO_WINDOW).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return False
    return out in ("RemoteSigned", "Unrestricted", "Bypass")


def add_to_user_path_windows(folder):
    import ctypes
    import winreg
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment", 0,
                        winreg.KEY_READ | winreg.KEY_WRITE) as key:
        try:
            current, kind = winreg.QueryValueEx(key, "Path")
        except FileNotFoundError:
            current, kind = "", winreg.REG_EXPAND_SZ
        if on_path(folder, current):
            return False
        value = f"{current.rstrip(';')};{folder}" if current else folder
        winreg.SetValueEx(key, "Path", 0, kind, value)
    # Tell running programs (Explorer) that the environment changed; open terminals keep theirs.
    ctypes.windll.user32.SendMessageTimeoutW(0xFFFF, 0x001A, 0, "Environment", 0x0002, 5000, None)
    return True


def default_folder():
    return os.path.join(os.path.expanduser("~"), ".local", "bin")


def this_terminal(folder):
    """How to use the command at once: a terminal keeps the PATH it started with, and all the
    terminals of one VS Code keep the PATH VS Code started with."""
    if os.name == "nt":
        launcher = os.path.join(folder, "agentic.cmd")
        return ("No restart needed. Right now, in any terminal, with the full path:\n"
                f'  "{launcher}" run\n'
                "Or open a terminal outside VS Code (cmd, Windows Terminal): it has the new PATH.\n"
                "Or add it to the terminal already open, by its kind:\n"
                f'  PowerShell (prompt PS C:\\...>):  $env:Path += ";{folder}"\n'
                f'  cmd (prompt C:\\...>):            set PATH=%PATH%;{folder}\n'
                f'  Git Bash:                        export PATH="$PATH:$(cygpath -u \'{folder}\')"\n'
                "Then: agentic run")
    return f'Right now, in an open terminal: export PATH="{folder}:$PATH"   Then: agentic run'


def check(folder):
    installed = os.path.isfile(os.path.join(folder, "agentic_launcher.py"))
    if installed and on_path(folder, os.environ.get("PATH", "")):
        print(f"agentic: OK ({folder})")
        return 0
    if installed:
        print(f"agentic: installed in {folder}, but not on the PATH of this terminal.")
        print(this_terminal(folder))
    else:
        print("agentic: not installed. Run: agentic install-cli")
    return 1


def main(args):
    if "-h" in args or "--help" in args:
        print(USAGE)
        return 0
    folder = default_folder()
    if "--dir" in args:
        folder = os.path.abspath(os.path.expanduser(args[args.index("--dir") + 1]))
    if "--check" in args:
        return check(folder)
    dry = "--dry-run" in args
    files = wrappers(sys.executable, powershell_runs_scripts())
    with open(LAUNCHER, encoding="utf-8") as f:
        files["agentic_launcher.py"] = f.read()
    files["agentic-plugin-dir"] = PLUGIN + "\n"
    for name in files:
        print(f"{'would write' if dry else 'write'}  {os.path.join(folder, name)}")
    if not dry:
        os.makedirs(folder, exist_ok=True)
        for name, text in files.items():
            path = os.path.join(folder, name)
            with open(path, "w", encoding="utf-8", newline="") as f:
                f.write(text)
            if name in ("agentic", "agentic_launcher.py"):
                os.chmod(path, os.stat(path).st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    print(f"plugin: {PLUGIN}")
    if "--no-path" in args or on_path(folder, os.environ.get("PATH", "")):
        print("Done. Type: agentic run")
        return 0
    if os.name == "nt":
        if dry:
            print(f"would add {folder} to the user PATH")
        elif add_to_user_path_windows(folder):
            print(f"added {folder} to the user PATH.")
        print(this_terminal(folder))
    else:
        print(f'{folder} is not on PATH. Add this line to ~/.bashrc (or ~/.zshrc), then open a new terminal:')
        print(f'  export PATH="{folder}:$PATH"')
    return 0
