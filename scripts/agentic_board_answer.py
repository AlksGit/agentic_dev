"""Answering a question of the queue from the dashboard (board.md, section 7).

What /agentic:decide does, for one answer: `agentic answer`, the criterion ticked for a V
question the runner did not ask, then a commit "Answer <id> (board)" on the integration
branch and a publish. A question the runner asked gets the answer only: the runner ticks,
merges or resumes. Only a project cloned on this machine can be answered.

The commit is made in a worktree of its own at the integration tip, so the main checkout may
be on any branch; the branch then moves like the runner moves it: fast-forward of the
checkout that has it, else an update of the ref that fails if it moved meanwhile. In the
features workflow the queue is local and out of git: no commit, no publish of the queue.
"""
import os
import re
import shutil

import agentic as core
import agentic_work as work
from agentic_run import cli, git


class Refused(Exception):
    """An answer the server does not record: an HTTP status, a code for the dashboard, a
    message for the user, in French."""

    def __init__(self, status, code, message):
        super().__init__(message)
        self.status, self.code, self.message = status, code, message


def blocked(p):
    """Why this project of the hub cannot be answered from here, '' when it can."""
    if not (p.get("local") and os.path.isdir(p["local"])):
        return "pas de clone local sur cette machine : réponds avec /agentic:decide là où le projet est cloné"
    if not core.has_config(p["local"]):
        return "le clone local n'a pas de .claude/agentic.json"
    return ""


def answer(root, qid, text, validated=None):
    cfg = core.load_config(root)
    text = (text or "").strip()
    if not text:
        raise Refused(422, "empty_answer", "La réponse est vide.")
    queue = core.parse_queue(os.path.join(core.tasks_path(root, cfg), "QUEUE.md"))
    if qid not in queue:
        raise Refused(404, "unknown_question", f"{qid} n'est pas dans la file de ce projet.")
    if queue[qid]["answer"]:
        raise Refused(409, "already_answered", f"{qid} a déjà une réponse : {queue[qid]['answer']}")
    if core.is_not_yet(text, queue[qid]["options"]):  # an error status: the dashboard shows the choices again
        raise Refused(409, "left_open", f"C'est noté : {qid} reste ouverte, réponds-y quand tu seras prêt.")
    tick = None
    if validated and qid.startswith("V") and "runner" not in queue[qid]["asked"]:
        m = re.match(r"\s*(TASK-\d+)\s*,\s*(AC\d+)\b", queue[qid]["question"])
        tick = m.groups() if m else None
    if core.features_mode(cfg):
        out, commit = record(root, qid, text, tick), ""
    else:
        out, commit = committed(root, cfg, qid, text, tick)
    cli(root, "publish", "--quiet")
    freed = re.search(r"^unblocked: (.+)$", out, re.M)
    return {"question": qid, "answered": True, "ticked": "-".join(tick) if tick else "",
            "freed": freed.group(1).split(", ") if freed else [], "committed": commit}


def record(cwd, qid, text, tick):
    code, out = cli(cwd, "answer", qid, text, "--source", "board", "--if-unanswered")
    if code:
        if "already answered" in out:
            raise Refused(409, "already_answered", f"{qid} vient de recevoir une réponse ailleurs.")
        raise Refused(500, "answer_failed", f"agentic answer a échoué : {out[-300:]}")
    if tick:
        code, more = cli(cwd, "tick", tick[0], tick[1], "--by", "user",
                         "--evidence", f"validé depuis le tableau de bord : {text}")
        if code:
            raise Refused(500, "tick_failed", f"agentic tick a échoué : {more[-300:]}")
    return out


def holder(root, branch):
    """The worktree that has the branch checked out, or None."""
    path = None
    for line in git(root, "worktree", "list", "--porcelain")[1].splitlines():
        if line.startswith("worktree "):
            path = line[len("worktree "):]
        elif line.strip() == f"branch refs/heads/{branch}":
            return path
    return None


def committed(root, cfg, qid, text, tick):
    integ = work.integration(cfg)
    rel = os.path.relpath(core.tasks_path(root, cfg), root).replace("\\", "/")
    checkout = holder(root, integ)
    if checkout and git(checkout, "status", "--porcelain", "--", rel)[1].strip():
        raise Refused(409, "dirty_checkout", f"Le dossier sur {integ} a des modifications non commitées dans "
                                             f"{rel} : commite-les, puis réponds à nouveau.")
    code, old = git(root, "rev-parse", "--verify", f"refs/heads/{integ}")
    if code:
        raise Refused(409, "no_integration_branch", f"Pas de branche {integ} dans le clone local.")
    common = git(root, "rev-parse", "--path-format=absolute", "--git-common-dir")[1]
    wt = os.path.join(common, "agentic", "board-answer")
    git(root, "worktree", "remove", "--force", wt)
    shutil.rmtree(wt, ignore_errors=True)
    git(root, "worktree", "prune")
    code, out = git(root, "worktree", "add", "-q", "--detach", wt, old)
    if code:
        raise Refused(500, "worktree_failed", f"Impossible de préparer la réponse : {out[-300:]}")
    try:
        out = record(wt, qid, text, tick)
        git(wt, "add", "-A", "--", rel)
        code, more = git(wt, "commit", "-q", "-m", f"Answer {qid} (board)")
        if code:
            raise Refused(500, "commit_failed", f"Le commit de la réponse a échoué : {more[-300:]}")
        new = git(wt, "rev-parse", "HEAD")[1]
        checkout = holder(root, integ)
        if checkout:  # the user has the branch checked out: move it forward, never reset it
            code, more = git(checkout, "merge", "--ff-only", "-q", new)
            why = f"Le dossier sur {integ} n'a pas pu avancer (modifications locales ?) : {more[-200:]}"
        else:
            code, more = git(root, "update-ref", f"refs/heads/{integ}", new, old)
            why = f"{integ} a bougé pendant la réponse : réessaie."
        if code:
            raise Refused(409, "conflict", why)
        return out, new[:7]
    finally:
        git(root, "worktree", "remove", "--force", wt)
        shutil.rmtree(wt, ignore_errors=True)
