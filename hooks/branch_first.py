"""PreToolUse hook on Edit/Write: no edit on the integration branch, except task files,
the decisions log and the design documents.

Only active in a project initialised with .claude/agentic.json. Paths outside the
repository (notes, scratch files) are not concerned.
"""
import json
import os
import subprocess
import sys


def git(cwd, *args):
    try:
        out = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, timeout=10)
        return out.stdout.strip() if out.returncode == 0 else ""
    except (OSError, subprocess.SubprocessError):
        return ""


def norm(path):
    # realpath expands Windows short names (ALEXAN~1) so both sides compare in long form
    return os.path.normcase(os.path.realpath(os.path.abspath(path)))


def decide(file_path, root, branch, cfg):
    """Return a deny reason, or '' to allow."""
    integration = cfg.get("integration_branch") or "main"
    integration = [integration] if isinstance(integration, str) else list(integration)
    if branch not in integration:
        return ""
    target = norm(file_path)
    if not target.startswith(norm(root) + os.sep):
        return ""
    allowed = [cfg.get("tasks_dir", "tasks")]
    if cfg.get("decisions_log"):
        allowed.append(cfg["decisions_log"])
    if cfg.get("design_dir"):
        allowed.append(cfg["design_dir"])
    for rel in allowed:
        base = norm(os.path.join(root, rel))
        if target == base or target.startswith(base + os.sep):
            return ""
    return (f"Branch first: '{branch}' is the integration branch; only task files are edited "
            f"here. Start the task (agentic start TASK-n) and create its branch, then edit.")


def main():
    payload = json.load(sys.stdin)
    tool_input = payload.get("tool_input") or {}
    file_path = tool_input.get("file_path") or tool_input.get("notebook_path")
    if not file_path:
        return 0
    cwd = payload.get("cwd") or os.getcwd()
    start = os.path.dirname(os.path.abspath(os.path.join(cwd, file_path)))
    while start and not os.path.isdir(start):
        start = os.path.dirname(start)
    root = git(start, "rev-parse", "--show-toplevel")
    if not root:
        return 0
    cfg_path = os.path.join(root, ".claude", "agentic.json")
    if not os.path.exists(cfg_path):
        return 0
    with open(cfg_path, encoding="utf-8") as f:
        cfg = json.load(f)
    reason = decide(os.path.join(cwd, file_path), root, git(root, "rev-parse", "--abbrev-ref", "HEAD"), cfg)
    if reason:
        print(f"agentic branch_first: {reason}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as exc:
        print(f"agentic branch_first: internal error, not checked: {exc}", file=sys.stderr)
        sys.exit(1)
