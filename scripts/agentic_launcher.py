#!/usr/bin/env python3
"""The `agentic` command in any terminal, installed once per machine by `agentic install-cli`.

This file is copied out of the plugin, so it must stand alone (standard library only). It
finds the plugin each time it runs, so a plugin update never breaks it:
  1. AGENTIC_PLUGIN_DIR, when set;
  2. the plugin that installed this launcher (a development clone, say), while it exists;
  3. the newest installed copy of the plugin under the Claude Code plugins folder.
Then it runs that plugin's scripts/agentic.py with the same arguments.
"""
import json
import os
import subprocess
import sys

NAME = "agentic"
POINTER = "agentic-plugin-dir"  # next to this file: the plugin that installed it


def is_plugin(path):
    try:
        with open(os.path.join(path, ".claude-plugin", "plugin.json"), encoding="utf-8") as f:
            return json.load(f).get("name") == NAME and os.path.isfile(os.path.join(path, "scripts", "agentic.py"))
    except (OSError, ValueError):
        return False


def version_of(path):
    try:
        with open(os.path.join(path, ".claude-plugin", "plugin.json"), encoding="utf-8") as f:
            raw = str(json.load(f).get("version", "0"))
    except (OSError, ValueError):
        raw = "0"
    return tuple(int(p) if p.isdigit() else 0 for p in raw.split("."))


def installed_copies(plugins_dir, max_depth=6):
    """Every copy of the plugin under the Claude Code plugins folder, whatever its layout."""
    found = []
    base_depth = plugins_dir.rstrip(os.sep).count(os.sep)
    for dirpath, dirnames, _ in os.walk(plugins_dir):
        if is_plugin(dirpath):
            found.append(dirpath)
            dirnames[:] = []
        elif dirpath.count(os.sep) - base_depth >= max_depth:
            dirnames[:] = []
    return found


def plugins_folder(env):
    config = env.get("CLAUDE_CONFIG_DIR") or os.path.join(os.path.expanduser("~"), ".claude")
    return os.path.join(config, "plugins")


def resolve(here, env):
    explicit = env.get("AGENTIC_PLUGIN_DIR")
    if explicit and is_plugin(explicit):
        return explicit
    try:
        with open(os.path.join(here, POINTER), encoding="utf-8") as f:
            recorded = f.read().strip()
        if recorded and is_plugin(recorded):
            return recorded
    except OSError:
        pass
    copies = installed_copies(plugins_folder(env))
    return max(copies, key=lambda p: (version_of(p), os.path.getmtime(p))) if copies else None


def main(argv):
    here = os.path.dirname(os.path.abspath(__file__))
    plugin = resolve(here, os.environ)
    if not plugin:
        print("agentic: plugin not found. Install it in Claude Code (/plugin), or set "
              "AGENTIC_PLUGIN_DIR to a clone of it.", file=sys.stderr)
        return 1
    if argv[:1] == ["--where"]:
        print(plugin)
        return 0
    child = subprocess.Popen([sys.executable, os.path.join(plugin, "scripts", "agentic.py"), *argv])
    while True:
        try:
            return child.wait()
        except KeyboardInterrupt:
            # Ctrl+C reaches the child too: let it stop cleanly (the runner saves its state).
            continue


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
