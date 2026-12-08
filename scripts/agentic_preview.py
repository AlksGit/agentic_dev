"""agentic preview: every delivery waiting for a validation, on one page that stays open.

Builds .claude/worktrees/_preview from the integration branch, merges into it each task
branch that waits for a validation (a pending V question naming it), in task order, runs
`install_command` then `preview_command` there. A branch that conflicts with the others is
left out and previewed alone, in its own worktree. `preview_open` names what to look at: one
file or URL, or a list of them (several views, as a normal and a large fixture).

The result is one validation page, served by agentic_serve on 127.0.0.1: a tab per view,
the questions on the side. `--open` starts the server if needed and opens the page only when
no browser tab shows it yet; an open tab reloads by itself. Nothing is published: the merges
happen on a detached HEAD in a throwaway worktree.
"""
import datetime
import json
import os

import agentic as core
import agentic_work as work
from agentic_run import WORKTREES, exclude_worktrees, git, runner_dir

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


def views_of(cfg):
    """preview_open as a list: '' -> [], 'a.html' -> ['a.html'], [...] -> [...]."""
    value = cfg.get("preview_open") or []
    items = [value] if isinstance(value, str) else list(value)
    return [v.strip() for v in items if v and v.strip()]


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


def render(cwd, cfg):
    """install_command then preview_command, in cwd. Returns (ok, last lines)."""
    for cmd in (cfg.get("install_command"), cfg.get("preview_command")):
        if cmd:
            code, lines = work.run_shell(cmd, cwd)
            if code:
                return False, [f"`{cmd}` failed"] + lines[-8:]
    return True, []


def own_config(path, cfg):
    """The settings a worktree's own branch carries, over the project's; the project's if none."""
    try:
        with open(os.path.join(path, ".claude", "agentic.json"), encoding="utf-8") as f:
            return {**cfg, **json.load(f)}
    except (OSError, ValueError):
        return cfg


def report_path(root):
    d = runner_dir(root)
    return os.path.join(d, "preview.json") if d else ""


def build(root, cfg, tasks, queue, only=None):
    """Build the previews and return the report (also saved for the server)."""
    pending = [p for p in waiting_validation(tasks, queue) if not only or p[0] in only]
    integration = work.integration(cfg)
    report = {"built": datetime.datetime.now().isoformat(timespec="seconds"), "integration": integration,
              "views": views_of(cfg), "groups": [], "questions": [],
              "configured": bool(cfg.get("preview_command"))}
    for tid, _, qid in pending:
        entry = queue[qid]
        report["questions"].append({"id": qid, "task": tid, "question": entry["question"],
                                    "context": entry["context"], "options": entry["options"]})
    if pending and report["configured"]:
        exclude_worktrees(root)
        path = os.path.join(root, *WORKTREES.split("/"), NAME)
        reset_worktree(root, path, integration)
        included, apart = [], []
        for tid, branch, _ in pending:
            code, _ = git(path, "-c", "user.name=agentic", "-c", "user.email=agentic@localhost",
                          "merge", "--no-ff", "--no-edit", "-q", branch)
            if code:
                git(path, "merge", "--abort")
                apart.append(tid)
            else:
                included.append(tid)
        ok, output = render(path, cfg)
        report["groups"].append({"id": "common", "label": f"{integration} + {', '.join(included) or '—'}",
                                 "tasks": included, "dir": path, "ok": ok, "output": output, "apart": False})
        clash = f"conflit avec {integration}" if not included else "conflit avec l'aperçu commun"
        for tid in apart:
            own = os.path.join(root, *WORKTREES.split("/"), tid)
            # The branch is shown as it is, so with its own settings: a preview command added
            # on the integration branch since the task started does not exist there yet.
            mine = own_config(own, cfg)
            ok, output = render(own, mine) if os.path.isdir(own) else (False, [f"no worktree for {tid}"])
            report["groups"].append({"id": tid, "label": f"{tid} seule ({clash})", "views": views_of(mine),
                                     "tasks": [tid], "dir": own, "ok": ok, "output": output, "apart": True})
    path = report_path(root)
    if path:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path + ".tmp", "w", encoding="utf-8", newline="\n") as f:
            json.dump(report, f, ensure_ascii=False, indent=2)
        os.replace(path + ".tmp", path)
    return report


def cmd_preview(root, cfg, tasks, queue, args):
    only = [a for a in args if a.startswith("TASK-")]
    report = build(root, cfg, tasks, queue, only)
    if not report["questions"]:
        print("preview: no delivery waits for a validation")
        return 0
    if not report["configured"]:
        print("preview: no preview_command in .claude/agentic.json; look in each task's worktree:")
        for q in report["questions"]:
            print(f"  {q['task']}: {WORKTREES}/{q['task']}")
        return 1
    for g in report["groups"]:
        rel = os.path.relpath(g["dir"], root).replace("\\", "/")
        print(f"{'apart' if g['apart'] else 'preview'}: {g['label']} ({rel}): {'OK' if g['ok'] else 'FAILED'}")
        for line in g["output"]:
            print(f"    {line}")
    if "--open" in args:
        import agentic_serve
        url, opened = agentic_serve.show(root, cfg)
        print(f"page: {url} ({'opened' if opened else 'already open, it reloads by itself'})")
    return 0 if all(g["ok"] for g in report["groups"]) else 1
