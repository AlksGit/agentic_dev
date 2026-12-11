"""PreToolUse hook on Edit/Write: no edit on the integration branch, except task files,
the decisions log and the design documents. In the features workflow, none on main either,
nor on a feature branch outside its small task or its delivery.

Only active in a project initialised with .claude/agentic.json. Paths outside the
repository (notes, scratch files) are not concerned.
"""
import json
import os
import subprocess
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))

import agentic as core  # noqa: E402


def git(cwd, *args):
    try:
        out = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, timeout=10)
        return out.stdout.strip() if out.returncode == 0 else ""
    except (OSError, subprocess.SubprocessError):
        return ""


def norm(path):
    # realpath expands Windows short names (ALEXAN~1) so both sides compare in long form
    return os.path.normcase(os.path.realpath(os.path.abspath(path)))


def feature_branch_closed(branch, features, tasks):
    """In the features workflow, a feature branch takes edits only from the one task of a
    small feature, or for the delivery once every task is done (agentic feature finish)."""
    for key, f in (features or {}).items():
        if f.get("branch") != branch or f.get("state") == "merged":
            continue
        working = any(t.meta.get("branch") == branch and t.state in ("in-progress", "review") for t in tasks)
        if (f.get("small") and working) or f.get("state") == "finishing":
            return ""
        return key
    return ""


def decide(file_path, root, branch, cfg, home=None, features=None, tasks=()):
    """Return a deny reason, or '' to allow."""
    home = home or root
    integration = cfg.get("integration_branch") or "main"
    integration = [integration] if isinstance(integration, str) else list(integration)
    by_request = core.features_mode(cfg)
    blocked = integration + ([b for b in ("main", "master") if b not in integration] if by_request else [])
    feature = feature_branch_closed(branch, features, tasks) if by_request else ""
    if branch not in blocked and not feature:
        return ""
    target = norm(file_path)
    if not target.startswith(norm(root) + os.sep):
        return ""
    allowed = [cfg.get("tasks_dir", "tasks")]
    if cfg.get("decisions_log"):
        allowed.append(cfg["decisions_log"])
    if cfg.get("design_dir"):
        allowed.append(cfg["design_dir"])
    if by_request:  # local agent files, never in a merge request
        allowed += [".claude", "CLAUDE.md"]
    for rel in allowed:
        for base_dir in {root, home}:
            base = norm(os.path.join(base_dir, rel))
            if target == base or target.startswith(base + os.sep):
                return ""
    if feature:
        return (f"Branch first: '{branch}' is the branch of feature #{feature}; its tasks work on "
                f"their own branches (agentic start TASK-n), and its delivery comes after "
                f"agentic feature finish {feature}.")
    if by_request:
        return (f"Branch first: '{branch}' changes only by merge request. Work on a task of a "
                f"feature (agentic start TASK-n).")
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
    home = core.home(root)
    if not core.has_config(home):
        return 0
    with open(os.path.join(home, ".claude", "agentic.json"), encoding="utf-8") as f:
        cfg = json.load(f)
    features, tasks = None, ()
    if core.features_mode(cfg):
        import agentic_feature
        features = agentic_feature.load(root, cfg)
        tasks = core.load_tasks(core.tasks_path(root, cfg))
    reason = decide(os.path.join(cwd, file_path), root, git(root, "rev-parse", "--abbrev-ref", "HEAD"), cfg,
                    home, features, tasks)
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
