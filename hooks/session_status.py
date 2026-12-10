"""SessionStart hook: where the project stands, and what changed in the plugin since last time.

Only active in a project initialised with .claude/agentic.json, and not in the runner's
sessions (AGENTIC_RUNNER): they get their task in their prompt. Prints one JSON object: the
status goes to Claude's context, and on a new or resumed session it is shown to the user too.
Never blocks a session: on any error it prints nothing and exits 0.
"""
import hashlib
import io
import json
import os
import re
import sys
from contextlib import redirect_stdout

PLUGIN = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(PLUGIN, "scripts"))

import agentic as core  # noqa: E402
import agentic_status as status  # noqa: E402
import agentic_work as work  # noqa: E402


def plugin_version():
    with open(os.path.join(PLUGIN, ".claude-plugin", "plugin.json"), encoding="utf-8") as f:
        return json.load(f).get("version", "")


def key(v):
    return tuple(int(n) for n in re.findall(r"\d+", v)[:3])


def changelog_since(seen, current, path=os.path.join(PLUGIN, "CHANGELOG.md")):
    """The CHANGELOG sections newer than `seen`, up to `current`, newest first."""
    try:
        with open(path, encoding="utf-8") as f:
            text = f.read()
    except OSError:
        return []
    out = []
    for m in re.finditer(r"^## (\d+\.\d+\.\d+)[^\n]*\n(.*?)(?=^## |\Z)", text, re.M | re.S):
        if key(seen) < key(m.group(1)) <= key(current):
            out.append(f"agentic {m.group(1)} : " + " ".join(m.group(2).split()))
    return out


def news(root, data_dir):
    """Lines about a plugin update since this project last saw it; remembers the version."""
    if not data_dir:
        return []
    current = plugin_version()
    mark = os.path.join(data_dir, "seen", hashlib.sha1(os.path.abspath(root).lower().encode()).hexdigest()[:16])
    try:
        with open(mark, encoding="utf-8") as f:
            seen = f.read().strip()
    except OSError:
        seen = ""
    if seen == current:
        return []
    os.makedirs(os.path.dirname(mark), exist_ok=True)
    with open(mark, "w", encoding="utf-8") as f:
        f.write(current)
    return changelog_since(seen, current) if seen else []  # first sight: nothing to compare


def main():
    payload = json.load(sys.stdin)
    if os.environ.get("AGENTIC_RUNNER"):
        return 0
    cwd = payload.get("cwd") or os.getcwd()
    root = work.git(cwd, "rev-parse", "--show-toplevel")[1] or os.environ.get("CLAUDE_PROJECT_DIR") or cwd
    if not os.path.exists(os.path.join(root, ".claude", "agentic.json")):
        return 0
    try:
        cfg = core.load_config(root)
    except SystemExit as exc:  # a broken config is reported, it never stops the session
        print(f"agentic: {exc}", file=sys.stderr)
        return 0
    tasks_dir = os.path.join(root, cfg.get("tasks_dir", "tasks"))
    with redirect_stdout(io.StringIO()):  # nothing but our JSON may reach stdout
        lines = status.status_lines(*status.collect(root, cfg, core.load_tasks(tasks_dir),
                                                    core.parse_queue(os.path.join(tasks_dir, "QUEUE.md"))))
        lines += news(root, os.environ.get("CLAUDE_PLUGIN_DATA"))
    text = "\n".join(lines)
    out = {"hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": text}}
    if payload.get("source") in ("startup", "resume", "clear", None):
        out["systemMessage"] = text
    print(json.dumps(out, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    try:
        sys.exit(main())
    except Exception as exc:  # a status must never stop a session from starting
        print(f"agentic session_status: {exc}", file=sys.stderr)
        sys.exit(0)
