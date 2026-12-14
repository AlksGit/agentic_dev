"""The features workflow: one issue and one branch per feature, local task files, the
integration branch moved only by merge request. The forge is tests/fake_forge.py."""
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
sys.path.insert(0, os.path.join(ROOT, "hooks"))

import agentic  # noqa: E402
import agentic_feature as feature  # noqa: E402
import agentic_work as work  # noqa: E402
import branch_first  # noqa: E402
import guard_git  # noqa: E402

PY = sys.executable.replace("\\", "/")
TASKS = ".claude/agentic/tasks"

TASK = """---
id: {id}
title: Tâche {id}
state: ready
depends_on: []
blocked_on: []
feature: {feature}
---
## Contexte
Pour la feature.

## Critères d'acceptation
- [ ] AC1 — passe · vérif : auto (`"{py}" -c "pass"`)

## Hors périmètre
- rien

## Livré
"""


def sh(cwd, *args):
    out = subprocess.run(list(args), cwd=cwd, capture_output=True, text=True)
    if out.returncode:
        raise AssertionError(f"{args}: {out.stdout}{out.stderr}")
    return out.stdout.strip()


class FeaturesBase(unittest.TestCase):
    def setUp(self):
        self.tmp = os.path.realpath(tempfile.mkdtemp())
        self.remote = os.path.join(self.tmp, "remote.git")
        self.root = os.path.join(self.tmp, "repo")
        sh(self.tmp, "git", "init", "-q", "--bare", "-b", "dev", self.remote)
        os.makedirs(self.root)
        sh(self.root, "git", "init", "-q", "-b", "dev")
        sh(self.root, "git", "config", "user.email", "t@example.invalid")
        sh(self.root, "git", "config", "user.name", "t")
        sh(self.root, "git", "remote", "add", "origin", self.remote)
        with open(os.path.join(self.root, ".gitignore"), "w") as f:
            f.write(".claude/\nCLAUDE.md\n")
        with open(os.path.join(self.root, "app.py"), "w") as f:
            f.write("print('v1')\n")
        sh(self.root, "git", "add", ".gitignore", "app.py")
        sh(self.root, "git", "commit", "-qm", "init")
        sh(self.root, "git", "push", "-q", "origin", "dev")
        self.cfg = {"integration_branch": "dev", "workflow": "features", "tasks_dir": TASKS,
                    "check_command": f'"{PY}" -c "pass"', "feature_branch": "feature/{issue}-{slug}"}
        os.makedirs(os.path.join(self.root, *TASKS.split("/"), "done"))
        self.write_cfg()
        with open(self.path("QUEUE.md"), "w", encoding="utf-8") as f:
            f.write("# File\n")
        self.db = os.path.join(self.tmp, "forge.json")
        os.environ.update(CLAUDE_PROJECT_DIR=self.root, AGENTIC_FORGE_CMD=os.path.join(ROOT, "tests", "fake_forge.py"),
                          AGENTIC_FAKE_FORGE_DB=self.db)

    def tearDown(self):
        for k in ("CLAUDE_PROJECT_DIR", "AGENTIC_FORGE_CMD", "AGENTIC_FAKE_FORGE_DB", "AGENTIC_FAKE_FORGE_FAIL"):
            os.environ.pop(k, None)
        sh(self.root, "git", "worktree", "prune")
        shutil.rmtree(self.tmp, ignore_errors=True)

    def write_cfg(self):
        os.makedirs(os.path.join(self.root, ".claude"), exist_ok=True)
        with open(os.path.join(self.root, ".claude", "agentic.json"), "w") as f:
            json.dump(self.cfg, f)

    def path(self, *parts):
        return os.path.join(self.root, *TASKS.split("/"), *parts)

    def task(self, tid, feat):
        with open(self.path(f"{tid}-x.md"), "w", encoding="utf-8") as f:
            f.write(TASK.format(id=tid, feature=feat, py=PY))

    def cli(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            try:
                code = agentic.main(list(args))
            except SystemExit as e:
                code, err = 1, io.StringIO(str(e))
        self.out, self.err = out.getvalue(), err.getvalue()
        return code

    def forge(self):
        with open(self.db, encoding="utf-8") as f:
            return json.load(f)

    def body(self, n=1):
        return self.forge()["issues"][str(n)]["body"]

    def start(self, title="Ajouter le capteur", *flags):
        self.assertEqual(self.cli("feature", "start", title, *flags), 0, self.out + self.err)

    def done(self, tid):
        """A task carried to done the way the dev skill does it (criteria ticked by verify)."""
        self.assertEqual(self.cli("start", tid), 0, self.out)
        branch = agentic.parse_task(self.path(f"{tid}-x.md")).meta["branch"]
        base = agentic.parse_task(self.path(f"{tid}-x.md")).meta["base"]
        small = not branch.startswith("feat/")  # a small feature's task works on the feature branch
        if small:
            sh(self.root, "git", "checkout", "-q", branch)
        else:
            sh(self.root, "git", "checkout", "-q", "-b", branch, base)
        with open(os.path.join(self.root, f"{tid}.txt"), "w") as f:
            f.write(tid)
        sh(self.root, "git", "add", f"{tid}.txt")
        sh(self.root, "git", "commit", "-qm", tid)
        self.assertEqual(self.cli("verify", tid), 0, self.out)
        if not small:
            sh(self.root, "git", "checkout", "-q", base)
            sh(self.root, "git", "merge", "-q", "--no-ff", "--no-edit", branch)
        self.assertEqual(self.cli("close", tid), 0, self.out + self.err)


class Features(FeaturesBase):
    def test_glab_talks_to_the_remotes_host_whatever_gitlab_host_says(self):
        import agentic_feature
        sh(self.root, "git", "remote", "set-url", "origin", "git@forge.example:group/repo.git")
        os.environ["GITLAB_HOST"] = "other.example"
        try:
            forge = agentic_feature.Forge(self.root, {"forge": "gitlab"})
            forge.cmd = [sys.executable, "-c", "import os; print(os.environ['GITLAB_HOST'])"]
            self.assertEqual(forge.run("api", "x").strip(), "forge.example")
            self.assertEqual(forge.path, "group/repo")
        finally:
            del os.environ["GITLAB_HOST"]

    def test_conformity_checks_the_ci_and_the_runners_that_would_take_it(self):
        import agentic as core
        import agentic_conformity
        # a forge URL: a local path has no host, so nothing would be asked of the forge
        sh(self.root, "git", "remote", "set-url", "origin", "git@forge.example:group/repo.git")
        cfg = core.load_config(self.root)
        self.assertIn("no CI file", " ".join(agentic_conformity.ci_items(self.root, cfg)))
        with open(os.path.join(self.root, ".gitlab-ci.yml"), "w", encoding="utf-8") as f:
            f.write("check:\n  image: python:3.12\n  script:\n    - x\n")
        db = {"issues": {}, "mrs": {}, "calls": []}
        db.update(runners=[{"id": 7, "tag_list": ["docker"], "run_untagged": False}], pipelines_must_succeed=False)
        with open(self.db, "w", encoding="utf-8") as f:
            json.dump(db, f)
        items = " ".join(agentic_conformity.ci_items(self.root, cfg))
        self.assertIn("Pipelines must succeed", items)
        self.assertIn("would stay pending", items)
        self.assertIn("docker", items)
        with open(os.path.join(self.root, ".gitlab-ci.yml"), "a", encoding="utf-8") as f:
            f.write("  tags: [docker]\n")
        self.assertNotIn("pending", " ".join(agentic_conformity.ci_items(self.root, cfg)))

    # ---- features and their issue ------------------------------------------------------

    def test_start_creates_the_issue_and_pushes_the_branch_from_dev(self):
        self.start()
        self.assertIn("feature/1-ajouter-le-capteur", sh(self.remote, "git", "branch", "--list"))
        self.assertEqual(sh(self.root, "git", "rev-parse", "feature/1-ajouter-le-capteur"),
                         sh(self.root, "git", "rev-parse", "dev"))
        self.assertIn(feature.START, self.body())
        self.assertIn("Tâches pas encore cadrées", self.body())

    def test_a_task_branches_from_its_feature_and_the_issue_follows_it(self):
        self.start()
        self.task("TASK-001", "1")
        self.task("TASK-002", "1")
        self.assertEqual(self.cli("feature", "sync", "1"), 0, self.out)
        self.assertIn("- [ ] TASK-001 · Tâche TASK-001 · prête", self.body())
        self.assertEqual(self.cli("start", "TASK-001"), 0, self.out)
        self.assertIn("git checkout -b feat/task-001-x feature/1-ajouter-le-capteur", self.out)
        self.assertNotIn("git add", self.out)
        self.assertIn("TASK-001 · Tâche TASK-001 · en cours", self.body())
        self.assertEqual(sh(self.root, "git", "status", "--porcelain"), "")  # task files stay out of git
        sh(self.root, "git", "checkout", "-q", "-b", "feat/task-001-x", "feature/1-ajouter-le-capteur")
        self.assertEqual(self.cli("verify", "TASK-001"), 0, self.out)
        self.assertEqual(self.cli("close", "TASK-001"), 0, self.out)
        self.assertIn("- [x] TASK-001 · Tâche TASK-001 · livrée", self.body())
        self.assertIn("1/2 tâches livrées", self.body())

    def test_the_users_own_text_in_the_issue_is_kept(self):
        self.start()
        data = self.forge()
        data["issues"]["1"]["body"] = "Le but, écrit à la main.\n\n" + data["issues"]["1"]["body"]
        with open(self.db, "w", encoding="utf-8") as f:
            json.dump(data, f)
        self.task("TASK-001", "1")
        self.cli("feature", "sync", "1")
        self.assertTrue(self.body().startswith("Le but, écrit à la main."))
        self.assertEqual(self.body().count(feature.START), 1)

    def test_a_stacked_task_still_merges_into_its_feature(self):
        self.start()
        self.task("TASK-001", "1")
        self.task("TASK-002", "1")
        with open(self.path("TASK-002-x.md"), encoding="utf-8") as f:
            text = f.read().replace("depends_on: []", "depends_on: [TASK-001]")
        with open(self.path("TASK-002-x.md"), "w", encoding="utf-8") as f:
            f.write(text)
        self.cli("start", "TASK-001")
        sh(self.root, "git", "branch", "feat/task-001-x", "feature/1-ajouter-le-capteur")
        self.assertEqual(self.cli("start", "TASK-002", "--from", "TASK-001"), 0, self.out)
        self.assertIn("git checkout -b feat/task-002-x feat/task-001-x", self.out)
        self.assertIn("stacked on TASK-001", self.out)
        self.assertEqual(agentic.parse_task(self.path("TASK-002-x.md")).meta["base"], "feature/1-ajouter-le-capteur")

    def test_a_small_feature_is_worked_on_its_own_branch(self):
        self.start("Corriger le libellé", "--small")
        self.task("TASK-001", "1")
        self.assertEqual(self.cli("start", "TASK-001"), 0, self.out)
        self.assertIn("git checkout feature/1-corriger-le-libelle", self.out)
        # its diff is read against dev: against its own branch it would be empty
        self.assertEqual(agentic.parse_task(self.path("TASK-001-x.md")).meta["base"], "dev")
        sh(self.root, "git", "checkout", "-q", "feature/1-corriger-le-libelle")
        tasks = agentic.load_tasks(self.path())
        self.assertEqual(work.task_for_branch(tasks, "feature/1-corriger-le-libelle"), "TASK-001")
        self.assertEqual(self.cli("verify"), 0, self.out)  # finds its task from the feature branch

    def test_a_task_needs_a_feature_and_check_says_so(self):
        self.task("TASK-001", "")
        self.assertEqual(self.cli("check"), 1)
        self.assertIn("no feature", self.out)
        self.assertEqual(self.cli("start", "TASK-001"), 1)

    def test_a_backlog_task_waits_for_its_feature(self):
        self.task("TASK-001", "")
        with open(self.path("TASK-001-x.md"), encoding="utf-8") as f:
            text = f.read().replace("state: ready", "state: backlog")
        with open(self.path("TASK-001-x.md"), "w", encoding="utf-8") as f:
            f.write(text)
        self.assertEqual(self.cli("check"), 0, self.out)

    def test_the_issue_takes_the_filled_template_and_the_tracking_block(self):
        body = os.path.join(self.tmp, "issue.md")
        with open(body, "w", encoding="utf-8") as f:
            f.write("## But\n\nMesurer la température.\n")
        self.start("Ajouter le capteur", "--body", body)
        self.assertEqual(self.forge()["issues"]["1"]["title"], "Ajouter le capteur")
        self.assertTrue(self.body().startswith("## But"))
        self.assertIn(feature.START, self.body())

    def test_a_branch_under_way_is_adopted_as_a_feature(self):
        sh(self.root, "git", "checkout", "-q", "-b", "old/capteur")
        with open(os.path.join(self.root, "capteur.py"), "w") as f:
            f.write("x = 1\n")
        sh(self.root, "git", "add", "capteur.py")
        sh(self.root, "git", "commit", "-qm", "work under way")
        tip = sh(self.root, "git", "rev-parse", "HEAD")
        self.start("Ajouter le capteur", "--branch", "old/capteur")
        self.assertEqual(sh(self.root, "git", "rev-parse", "--abbrev-ref", "HEAD"), "feature/1-ajouter-le-capteur")
        self.assertEqual(sh(self.remote, "git", "rev-parse", "feature/1-ajouter-le-capteur"), tip)
        self.assertEqual(sh(self.root, "git", "branch", "--list", "old/*"), "")
        self.assertEqual(self.cli("feature", "start", "Autre", "--branch", "nope"), 1)

    def test_an_issue_left_behind_keeps_check_failing_until_synced(self):
        self.start()
        self.task("TASK-001", "1")
        self.cli("feature", "sync", "1")
        os.environ["AGENTIC_FAKE_FORGE_FAIL"] = "1"
        self.assertEqual(self.cli("start", "TASK-001"), 0, self.out)  # the work is not stopped...
        self.assertIn("not updated", self.err)  # ...but the miss is said
        self.assertEqual(self.cli("check"), 1)
        self.assertIn("agentic feature sync 1", self.out)
        del os.environ["AGENTIC_FAKE_FORGE_FAIL"]
        self.assertEqual(self.cli("feature", "sync", "1"), 0)
        self.assertEqual(self.cli("check"), 0, self.out)

    # ---- delivery ----------------------------------------------------------------------

    def test_delivery_by_merge_request(self):
        self.start()
        self.task("TASK-001", "1")
        self.assertEqual(self.cli("feature", "finish", "1"), 1)  # a task is not done
        self.done("TASK-001")
        self.assertEqual(self.cli("feature", "finish", "1"), 0, self.out + self.err)
        checklist = os.path.join(self.tmp, "mr.md")
        with open(checklist, "w", encoding="utf-8") as f:
            f.write("## Forme\n\n- [x] Issue liée\n- [ ] Tests faits\n- [ ] ~~Hardware : BOM~~\n\n"
                    "## Après le merge\n\n- [ ] La branche est supprimée\n")
        self.assertEqual(self.cli("feature", "mr", "1", "--body", checklist), 0, self.out + self.err)
        mr = self.forge()["mrs"]["1"]
        self.assertIn("## Forme", mr["body"])
        self.assertNotIn("Liste de vérification", mr["body"])
        self.assertEqual((mr["source"], mr["target"]), ("feature/1-ajouter-le-capteur", "dev"))
        self.assertIn("Closes #1", mr["body"])
        self.assertIn("TASK-001", mr["body"])
        self.assertIn("TASK-001.txt", sh(self.remote, "git", "ls-tree", "-r", "--name-only",
                                         "feature/1-ajouter-le-capteur"))
        # the forge merges: the fake one does not touch git, so play its part on the remote
        sh(self.root, "git", "push", "-q", "origin", "feature/1-ajouter-le-capteur:dev")
        self.assertEqual(self.cli("feature", "merge", "1"), 1)  # the author has not ticked the list
        self.assertIn("Tests faits", self.err)
        self.assertNotIn("BOM", self.err)
        self.assertNotIn("supprimée", self.err)
        db = self.forge()
        db["mrs"]["1"]["body"] = db["mrs"]["1"]["body"].replace("- [ ] Tests faits", "- [x] Tests faits")
        with open(self.db, "w", encoding="utf-8") as f:
            json.dump(db, f)
        self.assertEqual(self.cli("feature", "merge", "1"), 0, self.out + self.err)
        self.assertEqual(self.forge()["mrs"]["1"]["state"], "merged")
        self.assertEqual(sh(self.root, "git", "rev-parse", "--abbrev-ref", "HEAD"), "dev")
        self.assertIn("TASK-001.txt", sh(self.root, "git", "ls-files"))  # local dev caught up
        self.assertEqual(sh(self.root, "git", "branch", "--list", "feat*"), "")  # merged branches deleted
        self.assertIn("mergée", self.body())
        # closed by agentic: "Closes #1" acts only when dev is the forge's default branch
        self.assertEqual(self.forge()["issues"]["1"]["state"], "closed")

    def test_the_dashboard_answers_the_local_queue_without_a_commit(self):
        import agentic_board_answer
        with open(self.path("QUEUE.md"), "a", encoding="utf-8") as f:
            f.write("\n## D1 · Sombre ou clair ?\n- débloque : TASK-001\n- posée : 2026-01-01 10:00, par pm\n- réponse :\n")
        head = sh(self.root, "git", "rev-parse", "HEAD")
        out = agentic_board_answer.answer(self.root, "D1", "Sombre")
        self.assertEqual((out["answered"], out["committed"]), (True, ""))
        with open(self.path("QUEUE.md"), encoding="utf-8") as f:
            self.assertIn("réponse : Sombre (", f.read())
        self.assertEqual(sh(self.root, "git", "rev-parse", "HEAD"), head)
        with self.assertRaises(agentic_board_answer.Refused):
            agentic_board_answer.answer(self.root, "D1", "Clair")

    def test_a_feature_merges_only_once_its_ci_is_green(self):
        self.start()
        self.task("TASK-001", "1")
        self.done("TASK-001")
        self.assertEqual(self.cli("feature", "finish", "1"), 0, self.out + self.err)
        self.assertEqual(self.cli("feature", "mr", "1"), 0, self.out + self.err)

        def pipeline(status, sha=""):
            db = self.forge()
            db["mrs"]["1"].update(pipeline=status, pipeline_sha=sha)
            with open(self.db, "w", encoding="utf-8") as f:
                json.dump(db, f)

        for status, why in (("none", "needs a CI file"), ("running", "still running"), ("failed", "CI failed")):
            pipeline(status)
            self.assertEqual(self.cli("feature", "merge", "1"), 1)
            self.assertIn(why, self.err)
        pipeline("success", "0" * 40)  # green, but for an older commit
        self.assertEqual(self.cli("feature", "merge", "1"), 1)
        self.assertIn("still running", self.err)
        sha = sh(self.root, "git", "rev-parse", "feature/1-ajouter-le-capteur")
        pipeline("success", sha)
        self.assertEqual(self.cli("feature", "merge", "1"), 0, self.out + self.err)
        self.assertEqual(self.forge()["mrs"]["1"]["state"], "merged")

    def test_a_feature_behind_dev_is_not_proposed(self):
        self.start()
        self.task("TASK-001", "1")
        self.done("TASK-001")
        self.cli("feature", "finish", "1")
        other = os.path.join(self.tmp, "colleague")
        sh(self.tmp, "git", "clone", "-q", "-b", "dev", self.remote, other)
        sh(other, "git", "-c", "user.email=c@example.invalid", "-c", "user.name=c", "commit", "-q",
           "--allow-empty", "-m", "a colleague's feature")
        sh(other, "git", "push", "-q", "origin", "dev")
        self.assertEqual(self.cli("feature", "mr", "1"), 1)
        self.assertIn("git merge origin/dev", self.err)

    def test_a_red_clean_checkout_opens_no_merge_request(self):
        self.cfg["check_command"] = f'"{PY}" -c "import os,sys; sys.exit(0 if os.path.exists(\'local-only.txt\') else 1)"'
        self.write_cfg()
        with open(os.path.join(self.root, "local-only.txt"), "w") as f:
            f.write("only on this machine")  # makes the check pass here, not in a clone
        self.start()
        self.task("TASK-001", "1")
        self.done("TASK-001")
        self.cli("feature", "finish", "1")
        self.assertEqual(self.cli("feature", "mr", "1"), 1)
        self.assertIn("FAILED", self.out)
        self.assertNotIn("mrs", {k for k, v in self.forge().items() if v})

    def test_an_interface_change_waits_for_a_colleague(self):
        self.start("Changer le protocole", "--interface")
        self.task("TASK-001", "1")
        self.done("TASK-001")
        self.cli("feature", "finish", "1")
        self.assertEqual(self.cli("feature", "mr", "1"), 0, self.out + self.err)
        self.assertIn("colleague", self.out)
        self.assertEqual(self.cli("feature", "merge", "1"), 1)
        self.assertEqual(self.forge()["mrs"]["1"]["state"], "opened")

    def test_a_branch_moved_after_its_verification_is_not_merged(self):
        self.start()
        self.task("TASK-001", "1")
        self.done("TASK-001")
        self.cli("feature", "finish", "1")
        self.cli("feature", "mr", "1")
        sh(self.root, "git", "checkout", "-q", "feature/1-ajouter-le-capteur")
        sh(self.root, "git", "commit", "-q", "--allow-empty", "-m", "late change")
        self.assertEqual(self.cli("feature", "merge", "1"), 1)
        self.assertIn("agentic feature mr 1", self.err)

    # ---- what the board sees -----------------------------------------------------------

    def test_export_lists_the_features_with_their_tasks(self):
        self.start()
        self.task("TASK-001", "1")
        self.task("TASK-002", "1")
        self.cli("feature", "sync", "1")
        self.assertEqual(self.cli("export"), 0)
        state = json.loads(self.out)
        self.assertEqual(state["workflow"], "features")
        f = state["features"][0]
        self.assertEqual((f["issue"], f["branch"], f["state"], f["tasks"], f["done"]),
                         (1, "feature/1-ajouter-le-capteur", "open", ["TASK-001", "TASK-002"], 0))
        self.assertTrue(f["issue_up_to_date"])
        self.assertEqual(state["tasks"][0]["feature"], "1")
        self.task("TASK-003", "1")  # written by hand, not synced yet
        self.cli("export")
        self.assertFalse(json.loads(self.out)["features"][0]["issue_up_to_date"])

    def test_the_issue_template_of_the_model_until_the_repository_has_one(self):
        model = os.path.join(self.tmp, "model")
        os.makedirs(os.path.join(model, ".gitlab", "issue_templates"))
        with open(os.path.join(model, ".gitlab", "issue_templates", "Feature.md"), "w") as f:
            f.write("## But\n")
        self.assertEqual(feature.issue_template(self.root, {"conformity_template": model}),
                         os.path.join(model, ".gitlab", "issue_templates", "Feature.md"))
        os.makedirs(os.path.join(self.root, ".gitlab", "issue_templates"))
        with open(os.path.join(self.root, ".gitlab", "issue_templates", "Feature.md"), "w") as f:
            f.write("## But\n")
        self.assertEqual(feature.issue_template(self.root, {"conformity_template": model}),
                         ".gitlab/issue_templates/Feature.md")

    def test_the_issue_number_of_any_gitlab_answer(self):
        self.assertEqual(feature.Forge.number("https://git.example.org/team/app/-/work_items/7\n",
                                              "(?:issues|work_items)"), 7)
        self.assertEqual(feature.Forge.number("https://git.example.org/team/app/-/issues/8\n",
                                              "(?:issues|work_items)"), 8)

    def test_issue_links_from_the_remote_url(self):
        self.assertEqual(feature.web_url("git@git.example.org:team/fw/board.git"), "https://git.example.org/team/fw/board")
        self.assertEqual(feature.web_url("https://user@git.example.org/team/app.git"), "https://git.example.org/team/app")
        self.assertEqual(feature.issue_url("https://git.example.org/team/app", "gitlab", 4),
                         "https://git.example.org/team/app/-/issues/4")
        self.assertEqual(feature.issue_url("https://github.com/o/r", "github", 4), "https://github.com/o/r/issues/4")

    def test_the_state_is_never_published_on_the_remote(self):
        self.cfg["state_remote"] = "origin"
        self.write_cfg()
        self.assertEqual(self.cli("publish"), 0)
        self.assertIn("off", self.out)
        self.assertNotIn("agentic/state", sh(self.remote, "git", "branch", "--list"))

    # ---- worktrees read the local files of the main checkout ---------------------------

    def test_a_worktree_finds_the_config_and_tasks_of_the_main_checkout(self):
        wt = os.path.join(self.tmp, "wt")
        sh(self.root, "git", "worktree", "add", "-q", "-b", "other", wt)
        self.assertFalse(os.path.exists(os.path.join(wt, ".claude")))
        self.assertEqual(os.path.normcase(agentic.home(wt)), os.path.normcase(self.root))
        self.assertEqual(agentic.load_config(wt)["workflow"], "features")
        self.assertEqual(os.path.normcase(agentic.tasks_path(wt, self.cfg)), os.path.normcase(self.path()))

    # ---- hooks -------------------------------------------------------------------------

    def test_guard_dev_and_main_change_only_by_merge_request(self):
        self.start()
        integ, protected, free = guard_git.branch_rules(self.root, self.root)
        self.assertEqual(integ, ("feature/1-ajouter-le-capteur",))
        decide = lambda cmd, branch: guard_git.evaluate(cmd, branch, integ, protected, free)[0]
        self.assertEqual(decide("git commit -m x", "dev"), "deny")
        self.assertEqual(decide("git merge feat/task-001-x", "dev"), "deny")
        self.assertEqual(decide("git push origin dev", "feat/task-001-x"), "deny")
        self.assertEqual(decide("git push origin main", "feat/task-001-x"), "deny")
        self.assertEqual(decide("git merge --no-ff feat/task-001-x", "feature/1-ajouter-le-capteur"), "ask")
        self.assertEqual(decide("git push origin feature/1-ajouter-le-capteur", "feature/1-ajouter-le-capteur"), "allow")
        self.assertEqual(decide("git commit -m x", "feat/task-001-x"), "allow")
        self.assertEqual(decide("agentic feature merge 1", "dev"), "ask")

    def test_branch_first_in_the_features_workflow(self):
        self.start("Gros travail")
        self.start("Petit travail", "--small")
        self.task("TASK-001", "2")
        features = feature.load(self.root, self.cfg)
        tasks = agentic.load_tasks(self.path())
        edit = lambda branch, rel="app.py": branch_first.decide(os.path.join(self.root, rel), self.root, branch,
                                                                self.cfg, self.root, features, tasks)
        self.assertIn("merge request", edit("dev"))
        self.assertIn("merge request", edit("main"))
        self.assertIn("feature #1", edit("feature/1-gros-travail"))
        self.assertEqual(edit("dev", f"{TASKS}/TASK-001-x.md"), "")
        self.assertEqual(edit("dev", "CLAUDE.md"), "")  # local, never in a merge request
        self.assertEqual(edit("feat/task-009-y"), "")
        self.assertIn("feature #2", edit("feature/2-petit-travail"))  # its task has not started
        self.cli("start", "TASK-001")
        tasks = agentic.load_tasks(self.path())
        self.assertEqual(edit("feature/2-petit-travail"), "")
        features["1"]["state"] = "finishing"
        self.assertEqual(edit("feature/1-gros-travail"), "")



class Runner(FeaturesBase):
    """agentic run in the features workflow, with fake_claude.py as the sessions."""

    def setUp(self):
        super().setUp()
        os.environ["AGENTIC_SCRIPT"] = os.path.join(ROOT, "scripts", "agentic.py")
        with open(os.path.join(self.root, "CLAUDE.md"), "w", encoding="utf-8") as f:
            f.write("# Règles du projet\n")

    def task(self, tid, feat):
        super().task(tid, feat)
        with open(self.path(f"{tid}-x.md"), encoding="utf-8") as f:
            text = f.read().replace("Pour la feature.", "fake: deliver")
        with open(self.path(f"{tid}-x.md"), "w", encoding="utf-8") as f:
            f.write(text)

    def run_once(self):
        import agentic_run
        import agentic_run_features
        fake = [sys.executable, os.path.join(ROOT, "tests", "fake_claude.py")]
        out = io.StringIO()
        with redirect_stdout(out):
            agentic_run_features.FeaturesRunner(self.root, agentic.load_config(self.root),
                                                ["--once", "--level", "2"], claude_cmd=fake).run()
        self.log = out.getvalue()
        logs = os.path.join(agentic_run.runner_dir(self.root), "logs")
        for name in sorted(os.listdir(logs)) if os.path.isdir(logs) else []:
            with open(os.path.join(logs, name), encoding="utf-8", errors="replace") as f:
                self.log += f"\n--- {name}\n" + f.read()[-1500:]
        return agentic_run.load_state(self.root)["tasks"]

    def remote_files(self, branch):
        return sh(self.remote, "git", "ls-tree", "-r", "--name-only", branch).split()

    def test_a_big_feature_from_its_tasks_to_its_merge(self):
        self.start("Gros travail")
        self.task("TASK-001", "1")
        self.task("TASK-002", "1")
        dev = sh(self.remote, "git", "rev-parse", "dev")
        state = self.run_once()
        self.assertEqual((state["TASK-001"]["status"], state["TASK-002"]["status"]), ("merged", "merged"), self.log)
        files = self.remote_files("feature/1-gros-travail")
        self.assertIn("TASK-001.txt", files)
        self.assertIn("TASK-002.txt", files)
        self.assertIn("CHANGELOG.md", files)  # the delivery session's commit
        self.assertNotIn("CLAUDE.md", files)  # seeded into the worktrees, never committed
        self.assertEqual(sh(self.remote, "git", "rev-parse", "dev"), dev)  # integration untouched
        self.assertEqual(sh(self.root, "git", "rev-parse", "--abbrev-ref", "HEAD"), "dev")
        self.assertIn("2/2", self.body())
        self.assertEqual(state["F1"]["status"], "waiting", self.log)
        mr = self.forge()["mrs"]["1"]
        self.assertIn("## Forme", mr["body"])
        with open(self.path("QUEUE.md"), encoding="utf-8") as f:
            self.assertIn("## M1 · Feature #1 : merge request ouverte", f.read())
        # the checklist is not ticked yet: the merge waits, and the user is asked again
        self.assertEqual(self.cli("answer", "M1", "Liste cochée, merger"), 0, self.out + self.err)
        state = self.run_once()
        self.assertEqual(state["F1"]["status"], "waiting", self.log)
        self.assertIn("Version attribuée", self.log)
        self.assertEqual(self.forge()["mrs"]["1"]["state"], "opened")
        db = self.forge()
        db["mrs"]["1"]["body"] = db["mrs"]["1"]["body"].replace("- [ ] Version", "- [x] Version")
        with open(self.db, "w", encoding="utf-8") as f:
            json.dump(db, f)
        db["mrs"]["1"]["pipeline"] = "running"
        with open(self.db, "w", encoding="utf-8") as f:
            json.dump(db, f)
        self.assertEqual(self.cli("answer", "M2", "Liste cochée, merger"), 0, self.out + self.err)
        state = self.run_once()
        self.assertEqual(state["F1"]["status"], "merging", self.log)  # waits, asks nothing
        self.assertIn("en attente de la CI", self.log)
        db = self.forge()
        db["mrs"]["1"]["pipeline"] = "success"
        with open(self.db, "w", encoding="utf-8") as f:
            json.dump(db, f)
        import agentic_run
        path = os.path.join(agentic_run.runner_dir(self.root), "state.json")
        with open(path, encoding="utf-8") as f:
            saved = json.load(f)
        saved["tasks"]["F1"]["retry_at"] = 0  # the minute has passed
        with open(path, "w", encoding="utf-8") as f:
            json.dump(saved, f)
        state = self.run_once()
        self.assertEqual(state["F1"]["status"], "merged", self.log)
        self.assertEqual(self.forge()["mrs"]["1"]["state"], "merged")
        self.assertEqual(self.forge()["issues"]["1"]["state"], "closed")

    def test_a_small_feature_works_on_its_branch_unless_the_user_has_it_open(self):
        self.start("Petit travail", "--small")
        self.task("TASK-001", "1")
        sh(self.root, "git", "checkout", "-q", "feature/1-petit-travail")
        state = self.run_once()
        self.assertNotIn("TASK-001", state)
        self.assertIn("ouverte dans", self.log)
        sh(self.root, "git", "checkout", "-q", "dev")
        state = self.run_once()
        self.assertEqual(state["TASK-001"]["status"], "merged", self.log)
        self.assertIn("TASK-001.txt", self.remote_files("feature/1-petit-travail"))
        self.assertTrue(os.path.exists(self.path("done", "TASK-001-x.md")))
        self.assertIn("feature/1-petit-travail", sh(self.root, "git", "branch", "--list", "feature/*"))


class Setup(unittest.TestCase):
    def setUp(self):
        self.root = os.path.realpath(tempfile.mkdtemp())
        sh(self.root, "git", "init", "-q", "-b", "dev")

    def tearDown(self):
        shutil.rmtree(self.root, ignore_errors=True)

    def setup(self, *args):
        import agentic_setup
        with redirect_stdout(io.StringIO()) as out, redirect_stderr(io.StringIO()) as err:
            agentic_setup.main(self.root, [*args, "--no-marketplace"])
        return out.getvalue(), err.getvalue()

    def cfg(self):
        with open(os.path.join(self.root, ".claude", "agentic.json"), encoding="utf-8") as f:
            return json.load(f)

    def test_features_keep_agent_files_out_of_git_with_nothing_to_commit(self):
        _, err = self.setup("--integration", "dev", "--check", "pytest -q", "--workflow", "features", "--ci", "gitlab")
        self.assertEqual((self.cfg()["workflow"], self.cfg()["tasks_dir"]), ("features", TASKS))
        with open(os.path.join(self.root, ".git", "info", "exclude"), encoding="utf-8") as f:
            exclude = f.read().split()
        self.assertIn(".claude/", exclude)
        self.assertIn("CLAUDE.md", exclude)
        self.assertFalse(os.path.exists(os.path.join(self.root, ".gitignore")))
        self.assertEqual(sh(self.root, "git", "status", "--porcelain"), "?? .gitlab-ci.yml")
        with open(os.path.join(self.root, ".gitlab-ci.yml"), encoding="utf-8") as f:
            self.assertNotIn("agentic", f.read())  # a shared repository names the job, not the tool
        self.assertNotIn("WARNING", err)

    def test_a_direct_project_switches_to_features(self):
        sh(self.root, "git", "config", "user.email", "t@example.invalid")
        sh(self.root, "git", "config", "user.name", "t")
        self.setup("--integration", "dev", "--check", "pytest -q")
        with open(os.path.join(self.root, "tasks", "TASK-001-x.md"), "w", encoding="utf-8") as f:
            f.write("---\nid: TASK-001\n---\n")
        sh(self.root, "git", "add", "-A")
        sh(self.root, "git", "commit", "-qm", "direct")
        out, err = self.setup("--workflow", "features")
        cfg = self.cfg()
        self.assertEqual((cfg["tasks_dir"], cfg["decisions_log"]), (TASKS, ".claude/agentic/decisions.md"))
        local = os.path.join(self.root, *TASKS.split("/"))
        self.assertTrue(os.path.exists(os.path.join(local, "TASK-001-x.md")))
        with open(os.path.join(local, "QUEUE.md"), encoding="utf-8") as f:
            self.assertIn("File de décisions", f.read())  # copied, not created empty over it
        self.assertTrue(os.path.exists(os.path.join(self.root, ".claude", "agentic", "decisions.md")))
        self.assertIn("docs/decisions.md, tasks", out)  # the tracked originals, for the conformity feature
        self.assertIn(".claude/", out)
        self.assertIn("CLAUDE.md", out)
        # dev: only the tracked config, which the conformity feature takes out of git
        self.assertEqual(sh(self.root, "git", "status", "--porcelain"), "M .claude/agentic.json")


class CI(unittest.TestCase):
    def setUp(self):
        self.root = os.path.realpath(tempfile.mkdtemp())
        self.cfg = {"integration_branch": "dev", "install_command": "python -m venv .venv && python -m pip install -e .",
                    "build_command": "cmake --build build", "check_command": "python -m pytest -q"}

    def tearDown(self):
        shutil.rmtree(self.root, ignore_errors=True)

    def test_the_stack_is_guessed_from_skills_and_files(self):
        import agentic_ci
        self.assertEqual(agentic_ci.detect({"domain_skills": ["embedded-stm32"]}, self.root), "stm32")
        self.assertEqual(agentic_ci.detect({}, self.root), "generic")
        with open(os.path.join(self.root, "pyproject.toml"), "w") as f:
            f.write("")
        self.assertEqual(agentic_ci.detect({}, self.root), "python")
        with open(os.path.join(self.root, "west.yml"), "w") as f:
            f.write("manifest:\n  projects:\n    - name: sdk-nrf\n      revision: v3.2.1\n")
        self.assertEqual(agentic_ci.detect({}, self.root), "nrf")
        self.assertEqual(agentic_ci.image("nrf", self.root)[0], "ghcr.io/nrfconnect/sdk-nrf-toolchain:v3.2.1")

    def test_the_ci_runs_the_projects_own_commands_with_its_toolchain(self):
        import agentic_ci
        rel, text, _ = agentic_ci.ci_file("gitlab", self.cfg, self.root, "stm32")
        self.assertEqual(rel, ".gitlab-ci.yml")
        self.assertIn("gcc-arm-none-eabi", text)
        for cmd in ('"cmake --build build"', '"python -m pytest -q"'):
            self.assertIn(cmd, text)
        self.assertLess(text.index("cmake --build"), text.index("pytest"))  # build, then check
        self.assertIn("$CI_OPEN_MERGE_REQUESTS", text)  # one pipeline per push
        self.assertNotIn("tags:", text)
        self.assertIn("  tags: [docker]\n", agentic_ci.ci_file("gitlab", dict(self.cfg, ci_tags=["docker"]), self.root, "python")[1])
        self.assertNotIn("agentic", text)  # a shared repository names no tool
        _, text, _ = agentic_ci.ci_file("github", self.cfg, self.root, "zephyr")
        self.assertIn("container: ghcr.io/zephyrproject-rtos/ci:", text)
        self.assertIn("shell: bash", text)
        _, text, warning = agentic_ci.ci_file("gitlab", self.cfg, self.root, "nrf")
        self.assertIn("vX.Y.Z", text)
        self.assertIn("SDK version", warning)
        with self.assertRaises(SystemExit):
            agentic_ci.ci_file("gitlab", self.cfg, self.root, "cobol")


class Conformity(unittest.TestCase):
    def setUp(self):
        self.tmp = os.path.realpath(tempfile.mkdtemp())
        self.model = os.path.join(self.tmp, "model")
        self.root = os.path.join(self.tmp, "repo")
        for rel, text in (("README.md", "# X\n## État\n## Tests\n"), ("CHANGELOG.md", "# H\n"),
                          (".gitignore", "# agents\n.claude/\nCLAUDE.md\n__pycache__/\n"),
                          ("src/.gitkeep", ""), (".gitlab/merge_request_templates/Default.md", "- [ ] x\n")):
            os.makedirs(os.path.dirname(os.path.join(self.model, rel)), exist_ok=True)
            with open(os.path.join(self.model, rel), "w", encoding="utf-8") as f:
                f.write(text)
        os.makedirs(os.path.join(self.root, "src"))
        sh(self.root, "git", "init", "-q", "-b", "dev")
        for rel, text in (("README.md", "# Y\n## Tests\n"), (".gitignore", "__pycache__\n"), ("CLAUDE.md", "x\n")):
            with open(os.path.join(self.root, rel), "w", encoding="utf-8") as f:
                f.write(text)
        sh(self.root, "git", "add", "-A")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_what_the_project_lacks_against_its_model(self):
        import agentic_conformity
        diff = dict(agentic_conformity.compare(self.root, self.model))
        self.assertEqual(diff["missing (from the model)"], ["CHANGELOG.md", ".gitlab/merge_request_templates/Default.md"])
        self.assertEqual(diff[agentic_conformity.NOTE], ["README.md: État"])  # information only
        self.assertEqual(diff[".gitignore lines missing"], [".claude/", "CLAUDE.md"])
        self.assertEqual([v for k, v in diff.items() if k.startswith("tracked")], [["CLAUDE.md"]])

    def test_a_project_that_follows_its_model(self):
        import agentic_conformity
        self.assertEqual(agentic_conformity.compare(self.model, self.model), [])

    def test_a_readme_section_that_does_not_apply_is_no_gap(self):
        import agentic_conformity
        project = os.path.join(self.tmp, "project")
        shutil.copytree(self.model, project)
        with open(os.path.join(project, "README.md"), "w", encoding="utf-8") as f:
            f.write("# Y\n## Tests\n")  # no state section: it does not apply here
        with redirect_stdout(io.StringIO()) as out:
            code = agentic_conformity.main(project, {}, [self.model])
        self.assertEqual(code, 0, out.getvalue())
        self.assertIn("État", out.getvalue())


if __name__ == "__main__":
    unittest.main()
