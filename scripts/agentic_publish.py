"""agentic publish: the project's state on a branch of its own remote, for `agentic board`.

Branch `agentic/state` holds one commit, replaced at each publication, without parent:
  state.json    the `agentic export` contract, plus who published it, from which machine
  events.jsonl  the runner's last events (bounded)
Written with git plumbing (hash-object, mktree, commit-tree): the user's checkout, index and
integration branch are never touched. Pushed with a lease on the previous value, so two
machines replacing it at once do not silently lose an update; the newest one wins at retry.

Off unless `state_remote` names a remote in .claude/agentic.json: skills and the runner call
it at every step that matters, and it does nothing in a project that does not publish. Off
in the features workflow too: there agent files never reach the repository, and the board
reads the local clone.
"""
import datetime
import json
import os
import platform
import subprocess

import agentic_work as work
from agentic_run import NO_WINDOW, events_path, git, scrubber

BRANCH = "agentic/state"
REF = f"refs/heads/{BRANCH}"
MAX_EVENTS = 300


def blob(root, data):
    out = subprocess.run(["git", "hash-object", "-w", "--stdin"], cwd=root, input=data,
                         capture_output=True, timeout=60, **NO_WINDOW)
    if out.returncode:
        raise RuntimeError(out.stderr.decode("utf-8", "replace"))
    return out.stdout.decode().strip()


def tree(root, files):
    listing = "".join(f"100644 blob {blob(root, data)}\t{name}\n" for name, data in sorted(files.items()))
    out = subprocess.run(["git", "mktree"], cwd=root, input=listing.encode("utf-8"),
                         capture_output=True, timeout=60, **NO_WINDOW)
    if out.returncode:
        raise RuntimeError(out.stderr.decode("utf-8", "replace"))
    return out.stdout.decode().strip()


def last_events(root, n=MAX_EVENTS):
    path = events_path(root)
    if not path or not os.path.exists(path):
        return b""
    with open(path, encoding="utf-8", errors="replace") as f:
        lines = f.read().splitlines()[-n:]
    scrub = scrubber(root)  # events written before the runner scrubbed them, too
    return "".join(scrub(line) + "\n" for line in lines).encode("utf-8")


def snapshot(root, cfg, tasks, queue, base=None):
    state = work.export_state(root, cfg, tasks, queue, base)
    state["published"] = {"at": datetime.datetime.now().isoformat(timespec="seconds"),
                          "by": git(root, "config", "user.name")[1], "machine": platform.node()}
    text = scrubber(root)(json.dumps(state, ensure_ascii=False, indent=1))  # notes and paths too
    return {"state.json": (text + "\n").encode("utf-8"),
            "events.jsonl": last_events(root)}


def publish(root, cfg, tasks, queue, base=None):
    """Returns (ok, message). ok with 'off' when the project does not publish. base: the
    folder the tasks were read from, when not root (the runner reads the integration tip)."""
    remote = (cfg.get("state_remote") or "").strip()
    if not remote:
        return True, "off: no state_remote in .claude/agentic.json"
    if cfg.get("workflow") == "features":  # agent files are never shared in the repository
        return True, "off: the features workflow keeps the agentic state on this machine (the board reads the clone)"
    try:
        sha_tree = tree(root, snapshot(root, cfg, tasks, queue, base))
    except (RuntimeError, OSError, subprocess.SubprocessError) as e:
        return False, f"cannot write the state commit: {e}"
    code, sha = git(root, "-c", "user.name=agentic", "-c", "user.email=agentic@localhost",
                    "commit-tree", sha_tree, "-m", "agentic state")
    if code:
        return False, f"cannot write the state commit: {sha}"
    for _ in range(2):
        code, remote_sha = git(root, "ls-remote", remote, REF, timeout=60)
        if code:
            return False, f"{remote} unreachable: {remote_sha[-200:]}"
        lease = remote_sha.split()[0] if remote_sha else ""
        code, out = git(root, "push", "-q", f"--force-with-lease={REF}:{lease}", remote, f"{sha}:{REF}",
                        timeout=120)
        if code == 0:
            git(root, "update-ref", "refs/agentic/state", sha)  # kept out of the user's branch list
            return True, f"published on {remote} {BRANCH} ({sha[:8]})"
    return False, f"push to {remote} failed: {out[-200:]}"


def cmd_publish(root, cfg, tasks, queue, args):
    ok, message = publish(root, cfg, tasks, queue)
    if "--quiet" not in args or not ok:
        print(f"publish: {message}")
    return 0 if ok else 1
