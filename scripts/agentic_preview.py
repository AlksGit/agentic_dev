"""agentic preview: one look at every delivery that waits for the user.

Builds .claude/worktrees/_preview from the integration branch, merges into it each task
branch that waits for a validation (a pending V question naming it), in task order, then
runs `preview_command` there. The user sees the integration branch as it will be once
those tasks are merged, on one page. A branch that conflicts with the others is left out of
it and previewed alone, in its own worktree, and the report says so.

The merges happen on a detached HEAD in a throwaway worktree: nothing is published.
"""
import os
import subprocess
import sys
import webbrowser

import agentic as core
import agentic_work as work
from agentic_run import WORKTREES, exclude_worktrees, git

NAME = "_preview"


def waiting_validation(tasks, queue):
    """[(task id, branch, question id)] for pending V questions, in task order."""
    by_id = {t.id: t for t in tasks}
    out = []
    for qid, entry in queue.items():
        if not qid.startswith("V") or entry["answer"]:
            continue
        for tid in core.unblocks_of(entry):
            task = by_id.get(tid)
            if task and task.meta.get("branch") and tid not in [o[0] for o in out]:
                out.append((tid, task.meta["branch"], qid))
    return sorted(out)


def target(cwd, cfg):
    value = (cfg.get("preview_open") or "").strip()
    if not value:
        return ""
    if "://" in value:
        return value
    return os.path.normpath(os.path.join(cwd, value))


def render(cwd, cfg):
    code, lines = work.run_shell(cfg["preview_command"], cwd)
    return code, lines


def reset_worktree(root, path, integration):
    if not os.path.exists(os.path.join(path, ".git")):
        git(root, "worktree", "prune")
        code, out = git(root, "worktree", "add", "--detach", path, integration)
        if code:
            raise SystemExit(f"agentic preview: cannot create {path}: {out}")
        return
    git(path, "merge", "--abort")
    git(path, "checkout", "--detach", "-f", integration)
    git(path, "clean", "-fdq")


def build(root, cfg, tasks, queue, only=None):
    """Return a report dict; never raises for a conflict or a failing preview command."""
    pending = [p for p in waiting_validation(tasks, queue) if not only or p[0] in only]
    report = {"tasks": [p[0] for p in pending], "included": [], "apart": [], "ok": False, "open": "",
              "path": "", "output": []}
    if not cfg.get("preview_command"):
        report["output"] = ["preview_command is empty in .claude/agentic.json"]
        return report
    if not pending:
        return report
    exclude_worktrees(root)
    path = os.path.join(root, *WORKTREES.split("/"), NAME)
    reset_worktree(root, path, work.integration(cfg))
    for tid, branch, _ in pending:
        code, _ = git(path, "-c", "user.name=agentic", "-c", "user.email=agentic@localhost",
                      "merge", "--no-ff", "--no-edit", "-q", branch)
        if code:
            git(path, "merge", "--abort")
            report["apart"].append({"task": tid, "branch": branch})
        else:
            report["included"].append(tid)
    install = cfg.get("install_command")
    code, lines = work.run_shell(install, path) if install else (0, [])
    if code == 0:
        code, lines = render(path, cfg)
    report.update(ok=code == 0, open=target(path, cfg), path=path, output=lines[-8:])
    for item in report["apart"]:
        own = os.path.join(root, *WORKTREES.split("/"), item["task"])
        if os.path.isdir(own):
            code, lines = render(own, cfg)
            item.update(ok=code == 0, open=target(own, cfg), output=lines[-4:])
        else:
            item.update(ok=False, open="", output=[f"no worktree for {item['task']}"])
    return report


def open_target(value):
    if not value:
        return
    if "://" in value:
        webbrowser.open(value)
    elif os.name == "nt":
        os.startfile(value)  # noqa: the default application, as a double click would
    elif sys.platform == "darwin":
        subprocess.Popen(["open", value])
    else:
        subprocess.Popen(["xdg-open", value], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def cmd_preview(root, cfg, tasks, queue, args):
    only = [a for a in args if a.startswith("TASK-")]
    report = build(root, cfg, tasks, queue, only)
    if not report["tasks"]:
        print("preview: no delivery waits for a validation")
        return 0
    if not cfg.get("preview_command"):
        print("preview: no preview_command in .claude/agentic.json; look in each task's worktree:")
        for tid in report["tasks"]:
            print(f"  {tid}: {WORKTREES}/{tid}")
        return 1
    rel = os.path.relpath(report["path"], root).replace("\\", "/")
    print(f"preview: {rel} = {work.integration(cfg)} + {', '.join(report['included']) or 'nothing'}")
    print(f"  `{cfg['preview_command']}`: {'OK' if report['ok'] else 'FAILED'}")
    if not report["ok"]:
        for line in report["output"]:
            print(f"    {line}")
    if report["open"]:
        print(f"  open: {report['open']}")
    for item in report["apart"]:
        print(f"apart (conflicts with the preview): {item['task']}"
              + (f", open: {item['open']}" if item.get("open") else f", {item['output'][-1:]}"))
    if "--open" in args:
        if report["ok"]:
            open_target(report["open"])
        for item in report["apart"]:
            if item.get("ok"):
                open_target(item["open"])
    return 0 if report["ok"] else 1
