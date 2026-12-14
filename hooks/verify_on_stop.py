"""Stop hook: a task in review must have a green verification of the code as it stands.

Only acts on a task's branch (feat|fix/task-NNN-..., or the branch of a small feature) whose
task is in state 'review'.
While the task is in-progress the developer may stop freely, to talk to the user.
Exit 2 with the failure on stderr makes Claude continue and fix it.
The verification gets BUDGET seconds, under the hook's timeout in hooks.json: a long suite,
or another verification holding the lock, would otherwise get the hook killed and the stop
let through unchecked. Out of time, the session is told to run the verification itself.
"""
import io
import json
import os
import sys
import time
from contextlib import redirect_stdout

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))

import agentic as core  # noqa: E402
import agentic_work as work  # noqa: E402

BUDGET = int(os.environ.get("AGENTIC_STOP_BUDGET") or 1500)  # seconds; the hook's timeout in hooks.json is 1800


def main():
    payload = json.load(sys.stdin)
    cwd = payload.get("cwd") or os.getcwd()
    _, root = work.git(cwd, "rev-parse", "--show-toplevel")
    if not root or not core.has_config(core.home(root)):
        return 0
    try:
        cfg = core.load_config(root)
    except SystemExit as exc:  # a broken config is reported, it never stops the session
        print(f"agentic: {exc}", file=sys.stderr)
        return 0
    tasks_dir = core.tasks_path(root, cfg)
    tasks = core.load_tasks(tasks_dir)
    task_id = work.task_for_branch(tasks, work.current_branch(root))
    if not task_id:
        return 0
    task = next((t for t in tasks if t.id == task_id), None)
    if task is None or task.state != "review":
        return 0
    if work.is_verified(root, cfg, task_id):
        return 0
    queue = core.parse_queue(os.path.join(tasks_dir, "QUEUE.md"))
    buf = io.StringIO()
    with redirect_stdout(buf):
        code = work.cmd_verify(root, cfg, tasks, queue, [task_id], deadline=time.time() + BUDGET)
    if code == 0:
        return 0
    if code == work.OUT_OF_TIME:
        print(f"agentic verify_on_stop: {task_id} is in review, and its verification did not finish "
              f"within the {BUDGET} s this hook has ({buf.getvalue().strip()[-300:]}). Run "
              f"'agentic verify {task_id}' yourself (in the background when it takes over 10 minutes), "
              f"until green, then stop.", file=sys.stderr)
        return 2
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
