"""Stop hook: a task in review must have a green verification of the code as it stands.

Only acts on a task branch (feat|fix/task-NNN-...) whose task is in state 'review'.
While the task is in-progress the developer may stop freely, to talk to the user.
Exit 2 with the failure on stderr makes Claude continue and fix it.
"""
import io
import json
import os
import sys
from contextlib import redirect_stdout

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))

import agentic as core  # noqa: E402
import agentic_work as work  # noqa: E402


def main():
    payload = json.load(sys.stdin)
    cwd = payload.get("cwd") or os.getcwd()
    _, root = work.git(cwd, "rev-parse", "--show-toplevel")
    if not root or not os.path.exists(os.path.join(root, ".claude", "agentic.json")):
        return 0
    task_id = work.task_id_of_branch(work.current_branch(root))
    if not task_id:
        return 0
    try:
        cfg = core.load_config(root)
    except SystemExit as exc:  # a broken config is reported, it never stops the session
        print(f"agentic: {exc}", file=sys.stderr)
        return 0
    tasks_dir = os.path.join(root, cfg.get("tasks_dir", "tasks"))
    tasks = core.load_tasks(tasks_dir)
    task = next((t for t in tasks if t.id == task_id), None)
    if task is None or task.state != "review":
        return 0
    if work.is_verified(root, cfg, task_id):
        return 0
    queue = core.parse_queue(os.path.join(tasks_dir, "QUEUE.md"))
    buf = io.StringIO()
    with redirect_stdout(buf):
        code = work.cmd_verify(root, cfg, tasks, queue, [task_id])
    if code == 0:
        return 0
    print(f"agentic verify_on_stop: {task_id} is in review but its verification fails on the "
          f"current code. Fix it, run 'agentic verify {task_id}' until green, then stop.\n"
          + buf.getvalue()[-3000:], file=sys.stderr)
    return 2


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as exc:  # report, never block on our own bug
        print(f"agentic verify_on_stop: internal error, not checked: {exc}", file=sys.stderr)
        sys.exit(1)
