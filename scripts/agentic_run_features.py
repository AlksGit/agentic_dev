"""agentic run in the features workflow (D-040).

The integration branch changes only by merge request, and the task files, the queue and the
feature registry are local: nothing is committed to claim a task or ask a question. A task
of a big feature works on its own branch from the feature branch and is merged back into it
(in a control worktree per feature, checked, pushed to the forge); a task of a small feature
works on the feature branch itself. When every task of a feature is done, a delivery session
prepares it on the feature branch (the author's checklist items, the filled merge request
template), the runner opens the merge request, and asks the user, who ticks the checklist,
before `agentic feature merge`. An interface change stops at the merge request: a colleague
checks and merges it. Integration and `main` are never written.
"""
import os
import re
import shutil
import time

import agentic as core
import agentic_feature as feat
import agentic_work as work
from agentic_run import Abort, Runner, WORKTREES, cli, git, one_line, stamp, tail

# Agent files of the main checkout a session needs, never versioned in this workflow.
SEED = ("CLAUDE.md", ".claude/settings.json", ".claude/settings.local.json", ".claude/skills",
        ".claude/agents", ".claude/commands")


def delivery_id(key):
    return f"F{key}"


class FeaturesRunner(Runner):
    def __init__(self, root, cfg, args, claude_cmd=None):
        super().__init__(root, cfg, args, claude_cmd)
        self.remote = ""  # no shared claims: each feature branch is its author's
        self.home = core.home(root)
        self.forge = None

    # ---- local state in place of commits on the integration branch -----------------------

    def fremote(self):
        if self.forge is None:
            self.forge = feat.Forge(self.root, self.cfg)
        return self.forge.remote

    def prepare(self):
        os.makedirs(os.path.join(self.dir, "logs"), exist_ok=True)
        import agentic_run
        agentic_run.exclude_worktrees(self.root)
        git(self.root, "worktree", "prune")

    def sync_control(self):
        pass

    def refresh(self, every=30):
        pass

    def cfg_at(self, cwd):
        try:
            return core.load_config(self.root)
        except SystemExit:
            return self.cfg

    def load(self, cwd):
        tasks_dir = core.tasks_path(self.root, self.cfg)
        return core.load_tasks(tasks_dir), core.parse_queue(os.path.join(tasks_dir, "QUEUE.md"))

    def commit(self, cwd, paths, message):
        pass  # task files and queue stay out of git

    def transact(self, label, op):
        try:
            with work.QueueLock(self.root, say=lambda m: None):  # agentic answer writes the same files
                return True, op(self.home)
        except Abort as e:
            return False, str(e)

    def refusal_mark(self):
        """A refused task is tried again once a local task file or the registry changes."""
        tasks_dir = core.tasks_path(self.root, self.cfg)
        marks = []
        for d in (tasks_dir, os.path.join(tasks_dir, "done")):
            try:
                marks += [f"{n}:{os.path.getmtime(os.path.join(d, n))}" for n in sorted(os.listdir(d))]
            except OSError:
                pass
        return "|".join(marks)

    def target(self, st):
        f = self.feature(st)
        return f["branch"] if f else self.integ

    def features(self):
        return feat.load(self.root, self.cfg)

    def feature(self, st):
        return self.features().get(str(st.get("feature", "")))

    def checked_out(self, branch):
        """The worktree where branch is checked out, or None."""
        _, out = git(self.root, "worktree", "list", "--porcelain")
        path = None
        for line in out.splitlines():
            if line.startswith("worktree "):
                path = line[len("worktree "):]
            elif line.strip() == f"branch refs/heads/{branch}":
                return path
        return None

    def seed(self, wt):
        """The agent files of the main checkout, which git no longer carries to a worktree."""
        for rel in SEED:
            src = os.path.join(self.home, *rel.split("/"))
            dst = os.path.join(wt, *rel.split("/"))
            if os.path.isdir(src):
                shutil.copytree(src, dst, dirs_exist_ok=True)
            elif os.path.isfile(src):
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                shutil.copyfile(src, dst)

    # ---- tasks ---------------------------------------------------------------------------

    def claim(self, task):
        key = task.meta.get("feature", "").strip().lstrip("#")
        f = self.features().get(key)
        if f and f.get("small") and self.checked_out(f["branch"]):
            self.refused[task.id] = self.refusal_mark()
            self.say(f"non prise : sa petite feature travaille sur {f['branch']}, ouverte dans "
                     f"{self.checked_out(f['branch'])} ; ferme-la là (git checkout {f['base']})", task.id)
            return False
        code, out = cli(self.root, "start", task.id)
        if code:
            self.refused[task.id] = self.refusal_mark()
            self.say(f"non prise : {tail(out, 3)}", task.id)
            return False
        t = self.task_in(self.root, task.id)
        branch = t.meta.get("branch", "").strip()
        f = self.features()[key]
        wt = os.path.join(self.wt_root, task.id)
        if branch == f["branch"] or git(self.root, "rev-parse", "--verify", "-q", f"refs/heads/{branch}")[0] == 0:
            args = ["worktree", "add", wt, branch]
        else:
            args = ["worktree", "add", "-b", branch, wt, f["branch"]]
        code, out = git(self.root, *args)
        if code:
            cli(self.root, "state", task.id, "ready")
            self.refused[task.id] = self.refusal_mark()
            self.say(f"worktree impossible : {tail(out, 3)}", task.id)
            return False
        self.seed(wt)
        code, lines = self.install(wt)
        note = "" if code == 0 else (f"`{self.cfg.get('install_command')}` failed in your worktree: "
                                     f"{tail(chr(10).join(lines))}")
        self.state["tasks"][task.id] = {
            "title": task.title, "status": "resume", "branch": branch, "feature": key,
            "worktree": f"{WORKTREES}/{task.id}", "sessions": 0, "stalled": 0, "cost_usd": 0.0,
            "waiting_on": None, "waiting_kind": None, "note": note, "claimed": stamp()}
        self.emit("task_claimed", task.id, title=task.title, branch=branch, feature=key)
        self.say(f"prise : {task.title} ({branch}, feature #{key})", task.id)
        self.save()
        return True

    def merge_feature(self, tid, st):
        """The user said merge: merged once the checklist is ticked and the CI is green. A CI
        still running is waited for, a minute at a time; anything else is asked again."""
        key = st["feature"]
        code, out = cli(self.root, "feature", "merge", key)
        f = self.features()[key]
        if code and "still running" in out:
            if not st.get("retry_at"):
                self.say("merge accepté, en attente de la CI de la merge request", tid)
            st.update(status="merging", retry_at=time.time() + 60)
        elif code:
            st.pop("retry_at", None)
            self.say(f"merge pas encore possible : {one_line(out, 120)}", tid)
            self.ask_merge(tid, st, f, tail(out, 4))
        else:
            st.pop("retry_at", None)
            st.update(status="merged", merged=stamp())
            self.emit("task_merged", tid, branch=f["branch"], into=f["base"])
            self.say(f"feature #{key} mergée dans {f['base']}, issue fermée ✓", tid)

    def merge(self, tid, st):
        if st.get("delivery"):
            if time.time() >= st.get("retry_at", 0):
                self.merge_feature(tid, st)
            return
        self.merge_task(tid, st)

    def merge_task(self, tid, st):
        """Into the feature branch, never the integration branch: a big feature's task is
        merged in the feature's control worktree, checked there, pushed, then the local
        branch follows; a small feature's task is pushed as it is."""
        if time.time() < st.get("retry_at", 0):
            return
        f = self.feature(st)
        wt, fb = self.wt(st), f["branch"]
        remote = self.fremote()
        if st["branch"] != fb:
            code, out = git(wt, "merge", "--no-edit", "-q", fb)
            if code:
                git(wt, "merge", "--abort")
                st.update(status="resume", note=self.with_user(
                    st, f"Merging {fb} into your branch conflicts: {tail(out, 4)}. Run `git merge {fb}`, "
                        f"resolve, verify, review again."))
                return
            try:
                self.into_feature(tid, st, fb, remote)
            except Abort as e:
                if str(e).startswith("remote:"):
                    st.update(status="merging", retry_at=time.time() + 60)
                    self.say(f"merge prêt, push en attente ({e})", tid)
                else:
                    st.update(status="resume", note=self.with_user(st, f"The merge into {fb} was not kept. {e}"))
                    self.say(f"merge refusé : {one_line(e, 100)}", tid)
                return
        else:
            code, out = git(wt, "push", "-q", remote, fb, timeout=180)
            if code:
                st.update(status="merging", retry_at=time.time() + 60)
                self.say(f"push de {fb} en attente ({tail(out, 2)})", tid)
                return
        code, out = cli(self.root, "close", tid)
        if code:
            self.say(f"close : {tail(out, 3)}", tid)
        status = git(wt, "status", "--porcelain")[1].splitlines()
        tracked = [l for l in status if not l.startswith("??")]
        code, out = git(self.root, "worktree", "remove", *([] if tracked else ["--force"]), wt)
        if code:
            self.say(f"worktree gardé : {tail(out, 1)}", tid)
        elif st["branch"] != fb:
            git(self.root, "branch", "-d", st["branch"])
        st.update(status="merged", merged=stamp())
        st.pop("retry_at", None)
        self.emit("task_merged", tid, branch=st["branch"], into=fb)
        self.say(f"{'mergée dans' if st['branch'] != fb else 'poussée sur'} {fb} et close ✓", tid)

    def into_feature(self, tid, st, fb, remote):
        ctl = os.path.join(self.wt_root, f"_feature-{st['feature']}")
        old = git(self.root, "rev-parse", f"refs/heads/{fb}")[1]
        local = old
        if git(self.root, "fetch", "-q", remote, fb, timeout=120)[0] == 0:
            pushed = git(self.root, "rev-parse", "FETCH_HEAD")[1]
            if pushed != old and git(self.root, "merge-base", "--is-ancestor", old, pushed)[0] == 0:
                old = pushed  # the local branch could not follow the last push: start from the forge's
        if not os.path.exists(os.path.join(ctl, ".git")):
            code, out = git(self.root, "worktree", "add", "--detach", ctl, old)
            if code:
                raise Abort(f"control worktree: {tail(out, 2)}")
        git(ctl, "merge", "--abort")
        git(ctl, "checkout", "--detach", "-f", old)
        git(ctl, "clean", "-fdq")
        code, out = git(ctl, "merge", "--no-ff", "-q", "-m", f"Merge {tid}: {st['title']}", st["branch"])
        if code:
            raise Abort(f"conflict: {tail(out, 4)}")
        cfg = self.cfg_at(ctl)
        code, lines = self.install(ctl, cfg)
        if code:
            raise Abort(f"red: `{cfg['install_command']}` fails: {tail(chr(10).join(lines))}")
        exclusive = cfg.get("exclusive_checks", True)
        with (work.CheckLock(ctl, say=lambda m: self.say(m, tid)) if exclusive else work._nothing()):
            for cmd in (cfg.get("build_command"), cfg.get("check_command")):
                if cmd:
                    code, lines = work.run_shell(cmd, ctl)
                    if code:
                        raise Abort(f"red: `{cmd}` fails after the merge: {tail(chr(10).join(lines))}")
        head = git(ctl, "rev-parse", "HEAD")[1]
        code, out = git(ctl, "push", "-q", remote, f"{head}:refs/heads/{fb}", timeout=180)
        if code:
            raise Abort(f"remote: push of {fb} to {remote} failed: {tail(out, 3)}")
        checkout = self.checked_out(fb)
        if checkout:  # the user has it open: move it forward, never reset it
            code, out = git(checkout, "merge", "--ff-only", "-q", head)
        else:
            code, out = git(self.root, "update-ref", f"refs/heads/{fb}", head, local)
        if code:
            self.say(f"{fb} poussée sur {remote} ; ta branche locale suivra (git pull) : {tail(out, 1)}", tid)
        self.emit("integration", label=f"merge {tid} into {fb}", sha=head[:8])

    # ---- delivery of a feature ----------------------------------------------------------

    def start_deliveries(self):
        """Every task of a feature done: a session prepares its delivery on the feature branch."""
        tasks, _ = self.load(self.root)
        acted = False
        for key, f in self.features().items():
            did = delivery_id(key)
            ts = feat.tasks_of(tasks, key)
            if f.get("state") != "open" or not ts or any(t.state != "done" for t in ts) or did in self.state["tasks"]:
                continue
            if any(self.state["tasks"].get(t.id, {}).get("status") in ("merging",) for t in ts):
                continue
            if self.refused.get(did) == self.refusal_mark():
                continue
            where = self.checked_out(f["branch"])
            if where:
                self.refused[did] = self.refusal_mark()
                self.say(f"livraison en attente : {f['branch']} est ouverte dans {where} ; "
                         f"ferme-la là (git checkout {f['base']})", did)
                continue
            code, out = cli(self.root, "feature", "finish", key)
            if code:
                self.refused[did] = self.refusal_mark()
                self.say(f"livraison impossible : {tail(out, 3)}", did)
                continue
            git(self.root, "worktree", "remove", "--force", os.path.join(self.wt_root, f"_feature-{key}"))
            wt = os.path.join(self.wt_root, did)
            code, out = git(self.root, "worktree", "add", wt, f["branch"])
            if code:
                self.say(f"worktree impossible : {tail(out, 3)}", did)
                continue
            self.seed(wt)
            code, lines = self.install(wt)
            note = "" if code == 0 else (f"`{self.cfg.get('install_command')}` failed in your worktree: "
                                         f"{tail(chr(10).join(lines))}")
            self.state["tasks"][did] = {
                "title": f"Livraison de la feature #{key} : {f['title']}", "status": "resume",
                "branch": f["branch"], "feature": key, "delivery": True, "worktree": f"{WORKTREES}/{did}",
                "sessions": 0, "stalled": 0, "cost_usd": 0.0, "waiting_on": None, "waiting_kind": None,
                "note": note, "claimed": stamp()}
            self.emit("task_claimed", did, title=f["title"], branch=f["branch"], feature=key)
            self.say(f"toutes les tâches de #{key} sont livrées : préparation de la merge request", did)
            acted = True
        self.save()
        return acted

    def task_file(self, tid, st):
        """Task files stay in the main checkout, out of git: not in the session's worktree."""
        tasks_dir = core.tasks_path(self.root, self.cfg)
        for d in (tasks_dir, os.path.join(tasks_dir, "done")):
            for name in sorted(os.listdir(d)) if os.path.isdir(d) else []:
                if name.startswith(tid + "-") and name.endswith(".md"):
                    return os.path.join(d, name).replace("\\", "/")
        return ""

    def body_path(self, key):
        return os.path.join(self.dir, f"merge-request-{key}.md")

    def prompt(self, tid, st):
        if not st.get("delivery"):
            return super().prompt(tid, st)
        key = st["feature"]
        f = self.features()[key]
        lines = [f"Use the agentic dev skill (Skill tool, `agentic:dev`), in runner mode, to prepare the delivery",
                 f"of feature #{key} ({f['title']}). You run headless, launched by `agentic run`, in a worktree",
                 f"on its branch `{f['branch']}`; `agentic feature finish {key}` is done and every task is closed.",
                 "Do the delivery steps of the skill's 'Features workflow' section, up to the merge request,",
                 f"which the runner opens: merge {self.fremote()}/{f['base']} into this branch (resolve any",
                 "conflict here), then the checklist items the author owns, one commit each. Then write the",
                 f"repository's merge request template, filled in, to {self.body_path(key)}: tick only what",
                 "you checked, and leave the name of who ticked the list empty: the user signs it.",
                 f"Never run `agentic feature mr` or `merge`, never push.",
                 "Your last line is the AGENTIC-RESULT line of runner mode."]
        if st.get("note"):
            lines += ["", "Since the last session:", st["note"]]
        return "\n".join(lines) + "\n"

    def deliver(self, tid, st):
        if not st.get("delivery"):
            return super().deliver(tid, st)
        key = st["feature"]
        args = ["feature", "mr", key] + (["--body", self.body_path(key)] if os.path.isfile(self.body_path(key)) else [])
        code, out = cli(self.root, *args)
        if code:
            st.update(status="resume", note=f"`agentic feature mr {key}` failed: {tail(out)}. Fix it on this "
                                             "branch, commit, and report delivered again.")
            self.say(f"merge request refusée : {one_line(out, 100)}", tid)
            return
        st["stalled"] = 0
        f = self.features()[key]
        git(self.root, "worktree", "remove", "--force", self.wt(st))  # the branch is pushed
        self.emit("merge_request", tid, feature=key, url=f.get("mr_url", ""))
        if f.get("interface"):
            st.update(status="handed", note="interface")
            self.say(f"merge request {f.get('mr_url')} : interface entre composants, un collègue la vérifie "
                     f"et la merge", tid)
            return
        self.ask_merge(tid, st, f, "")

    def ask_merge(self, tid, st, f, why):
        key = st["feature"]
        self.ask(tid, st, "M", f"Feature #{key} : merge request ouverte. Coche sa liste, puis merger dans {f['base']} ?",
                 f"{f['title']} ; {f.get('mr_url', '')}" + (f" ; {why}" if why else ""),
                 ["Liste cochée, merger (recommandé)", "Je m'en occupe moi-même"], "merge_request")

    def on_answer(self, tid, st, entry):
        if not st.get("delivery"):
            return super().on_answer(tid, st, entry)
        import agentic_run
        qid, kind = st["waiting_on"], st["waiting_kind"]
        answer = agentic_run.DATE_RE.sub("", entry["answer"]).strip()
        yes = bool(agentic_run.YES_RE.match(answer) or answer.lower().startswith("liste"))
        st.update(waiting_on=None, waiting_kind=None, stalled=0)
        self.emit("answer", tid, id=qid, answer=answer)
        self.say(f"{qid} répondue : {answer}", tid)
        if kind == "merge_request" and yes:
            self.merge_feature(tid, st)
        elif kind == "merge_request":
            st["status"] = "handed"
            self.say(f"rendue : agentic feature merge {st['feature']} quand tu veux", tid)
        elif kind == "decision" or yes:
            st.update(status="resume", note=f"The user answered {qid} ({entry['question']}): {answer}. Go on.")
        else:
            self.hand_back(tid, st)
        self.save()

    def adopt_orphans(self):
        super().adopt_orphans()
        tasks, _ = self.load(self.root)
        for t in tasks:
            st = self.state["tasks"].get(t.id)
            if st and not st.get("feature"):
                st["feature"] = t.meta.get("feature", "").strip().lstrip("#")
        self.save()

    def step(self):
        acted = super().step()
        return self.start_deliveries() or acted
