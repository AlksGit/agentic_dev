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

import agentic  # noqa: E402

TASK = """---
id: TASK-{n}
title: Tâche {n}
state: {state}
depends_on: [{deps}]
blocked_on: [{blocked}]
branch: {branch}
---
## Contexte
Pourquoi.

## Critères d'acceptation
- [x] AC1 — a · vérif : auto (`true`)
- [ ] AC2 — b · vérif : humain (regarder)

## Hors périmètre
- rien

## Livré
"""

QUEUE = """# File de décisions

## D1 · Stockage : SQLite ou CSV ?
- débloque : TASK-002, TASK-003
- posée : 2026-03-02 09:08, par pm
- contexte : l'export filtre par période.
- options :
  1. SQLite (recommandé)
  2. CSV
- réponse :

## E1 · Revue refusée deux fois : période vide ?
- débloque : TASK-003
- réponse :
"""


class Base(unittest.TestCase):
    def setUp(self):
        self.root = tempfile.mkdtemp()
        os.environ["CLAUDE_PROJECT_DIR"] = self.root

    def tearDown(self):
        os.environ.pop("CLAUDE_PROJECT_DIR", None)
        shutil.rmtree(self.root, ignore_errors=True)

    def cli(self, *args):
        buf = io.StringIO()
        with redirect_stdout(buf):
            try:
                code = agentic.main(list(args))
            except SystemExit as e:
                return 1, str(e)
        return code, buf.getvalue()

    def read(self, rel):
        with open(os.path.join(self.root, rel), encoding="utf-8") as f:
            return f.read()


class Setup(Base):
    ARGS = ["setup", "--integration", "dev", "--check", "pytest -q", "--ci", "github", "--marketplace"]

    def test_fresh_project(self):
        code, out = self.cli(*self.ARGS)
        self.assertEqual(code, 0, out)
        cfg = json.loads(self.read(".claude/agentic.json"))
        self.assertEqual((cfg["integration_branch"], cfg["check_command"]), ("dev", "pytest -q"))
        settings = json.loads(self.read(".claude/settings.json"))
        self.assertIn("Bash(git reset *)", settings["permissions"]["deny"])
        self.assertTrue(settings["extraKnownMarketplaces"]["agentic"]["autoUpdate"])
        self.assertIn("/agentic:help", self.read("CLAUDE.md"))
        self.assertIn("# File de décisions", self.read("tasks/QUEUE.md"))
        ci = self.read(".github/workflows/agentic-check.yml")
        self.assertIn('run: "pytest -q"', ci)
        self.assertIn("branches: [dev]", ci)
        self.assertEqual((cfg["issue_host"], cfg["issue_trusted"]), ("", []))

    def test_issues_are_set_with_their_trusted_authors(self):
        self.cli(*self.ARGS, "--issues", "github", "--issue-trusted", "bea, carl")
        cfg = json.loads(self.read(".claude/agentic.json"))
        self.assertEqual((cfg["issue_host"], cfg["issue_trusted"], cfg["issue_poll"]), ("github", ["bea", "carl"], 300))

    def test_hub_puts_the_project_on_the_dashboard(self):
        cfg_dir = tempfile.mkdtemp()
        os.environ["AGENTIC_CONFIG_DIR"] = cfg_dir
        try:
            subprocess.run(["git", "init", "-q"], cwd=self.root, check=True)
            subprocess.run(["git", "remote", "add", "origin", "https://example.invalid/me/demo.git"],
                           cwd=self.root, check=True)
            code, out = self.cli(*self.ARGS, "--state-remote", "origin", "--hub", "perso")
            self.assertEqual(code, 0, out)
            with open(os.path.join(cfg_dir, "hubs", "perso.txt"), encoding="utf-8") as f:
                hub = f.read()
            self.assertIn("https://example.invalid/me/demo.git", hub)
            self.assertIn(os.path.abspath(self.root), hub)
        finally:
            os.environ.pop("AGENTIC_CONFIG_DIR", None)

    def test_hub_without_a_remote_says_so_and_goes_on(self):
        cfg_dir = tempfile.mkdtemp()
        os.environ["AGENTIC_CONFIG_DIR"] = cfg_dir
        try:
            subprocess.run(["git", "init", "-q"], cwd=self.root, check=True)
            code, out = self.cli(*self.ARGS, "--hub", "pro")
            self.assertEqual(code, 0, out)
            self.assertIn("dashboard: not added", out)
            self.assertIn("agentic board add", out)
        finally:
            os.environ.pop("AGENTIC_CONFIG_DIR", None)

    def test_an_installed_project_gets_new_settings_and_keeps_its_own(self):
        os.makedirs(os.path.join(self.root, ".claude"))
        old = {"integration_branch": "main", "tasks_dir": "work", "decisions_log": "d.md",
               "check_command": "make test", "autonomy_level": 2}
        with open(os.path.join(self.root, ".claude", "agentic.json"), "w", encoding="utf-8") as f:
            json.dump(old, f)
        code, out = self.cli("setup", "--skills", "pcb-kicad", "--private-names", "Acme, Widget")
        self.assertEqual(code, 0, out)
        cfg = json.loads(self.read(".claude/agentic.json"))
        self.assertEqual((cfg["integration_branch"], cfg["tasks_dir"], cfg["check_command"],
                          cfg["autonomy_level"]), ("main", "work", "make test", 2))
        self.assertEqual(cfg["domain_skills"], ["pcb-kicad"])
        self.assertEqual(cfg["private_names"], ["Acme", "Widget"])
        self.assertIn("design_dir", cfg)
        self.assertIn("update (", out)
        self.assertIn("+design_dir", out)

    def test_an_up_to_date_project_has_nothing_to_do(self):
        self.cli(*self.ARGS)
        code, out = self.cli("setup")
        self.assertEqual(code, 0, out)
        self.assertNotIn("agentic.json", out)

    def test_a_venv_install_ignores_the_venv(self):
        code, out = self.cli(*self.ARGS, "--install", "python -m venv .venv && python -m pip install -e .")
        self.assertEqual(code, 0, out)
        self.assertIn(".venv/", self.read(".gitignore"))
        code, out = self.cli("setup")
        self.assertNotIn(".gitignore", out)

    def test_an_ignored_claude_folder_is_reported(self):
        subprocess.run(["git", "init", "-q"], cwd=self.root, check=True)
        with open(os.path.join(self.root, ".gitignore"), "w") as f:
            f.write(".claude/\n")
        err = io.StringIO()
        with redirect_stderr(err):
            code, out = self.cli(*self.ARGS)
        self.assertEqual(code, 0, out)
        self.assertIn("git ignores .claude/agentic.json", err.getvalue())

    def test_new_sub_settings_reach_an_installed_project(self):
        os.makedirs(os.path.join(self.root, ".claude"))
        with open(os.path.join(self.root, ".claude", "agentic.json"), "w", encoding="utf-8") as f:
            json.dump({"integration_branch": "dev", "check_command": "x", "runner_budget": {"max_usd": 9}}, f)
        self.cli("setup")
        budget = json.loads(self.read(".claude/agentic.json"))["runner_budget"]
        self.assertEqual(budget["max_usd"], 9)
        self.assertIn("task_max_usd", budget)

    def test_ci_check_is_quoted(self):
        subprocess.run(["git", "init", "-q"], cwd=self.root, check=True)
        self.cli("setup", "--integration", "dev", "--check", "echo a: b", "--ci", "github", "--marketplace")
        self.assertIn('run: "echo a: b"', self.read(".github/workflows/agentic-check.yml"))

    def test_design_dir_is_set(self):
        self.cli(*self.ARGS, "--design", "docs/design")
        self.assertEqual(json.loads(self.read(".claude/agentic.json"))["design_dir"], "docs/design")

    def test_domain_skills_are_set(self):
        self.cli(*self.ARGS, "--skills", "django-web, embedded-stm32")
        cfg = json.loads(self.read(".claude/agentic.json"))
        self.assertEqual(cfg["domain_skills"], ["django-web", "embedded-stm32"])

    def test_idempotent_and_merges(self):
        os.makedirs(os.path.join(self.root, ".claude"))
        with open(os.path.join(self.root, ".claude", "settings.json"), "w") as f:
            json.dump({"permissions": {"allow": ["Bash(ls *)"], "deny": ["Bash(rm *)", "Bash(git branch -d *)"]},
                       "model": "x"}, f)
        with open(os.path.join(self.root, "CLAUDE.md"), "w", encoding="utf-8") as f:
            f.write("# Mon projet\n\nRègles maison.\n")
        self.cli(*self.ARGS)
        settings = json.loads(self.read(".claude/settings.json"))
        self.assertEqual(settings["model"], "x")
        self.assertEqual(settings["permissions"]["allow"], ["Bash(ls *)"])
        self.assertIn("Bash(rm *)", settings["permissions"]["deny"])
        self.assertNotIn("Bash(git branch -d *)", settings["permissions"]["deny"])  # retired: a merged branch's cleanup
        self.assertIn("Bash(git branch -D *)", settings["permissions"]["deny"])
        self.assertTrue(self.read("CLAUDE.md").startswith("# Mon projet\n\nRègles maison.\n"))
        code, out = self.cli(*self.ARGS)
        self.assertIn("nothing to do", out)

    def test_working_copy_skips_marketplace(self):
        self.cli("setup", "--integration", "dev", "--check", "x", "--no-marketplace")
        settings = json.loads(self.read(".claude/settings.json"))
        self.assertNotIn("extraKnownMarketplaces", settings)
        self.assertIn("deny", settings["permissions"])

    def test_dry_run_writes_nothing(self):
        _, out = self.cli(*self.ARGS, "--dry-run")
        self.assertIn("create   .claude/agentic.json", out)
        self.assertFalse(os.path.exists(os.path.join(self.root, ".claude")))

    def test_requires_branch_and_check(self):
        code, out = self.cli("setup", "--integration", "dev")
        self.assertEqual(code, 1)
        self.assertIn("required", out)


class WithTasks(Base):
    def setUp(self):
        super().setUp()
        self.cli("setup", "--integration", "dev", "--check", "true")
        with open(os.path.join(self.root, "tasks", "QUEUE.md"), "w", encoding="utf-8") as f:
            f.write(QUEUE)
        self.task("001", "done", sub="done")
        self.task("002", "ready", deps="TASK-001", blocked="D1")
        self.task("003", "blocked", blocked="D1, E1", branch="feat/task-003-x")

    def task(self, n, state, deps="", blocked="", branch="", sub=""):
        path = os.path.join(self.root, "tasks", sub, f"TASK-{n}-x.md")
        with open(path, "w", encoding="utf-8") as f:
            f.write(TASK.format(n=n, state=state, deps=deps, blocked=blocked, branch=branch))


class Answer(WithTasks):
    def test_answer_records_and_copies(self):
        code, out = self.cli("answer", "D1", "SQLite")
        self.assertEqual(code, 0, out)
        q = self.read("tasks/QUEUE.md")
        self.assertRegex(q, r"## D1 · .*\n(?:.*\n)*?- réponse : SQLite \(\d{4}-")
        self.assertIn("- réponse :\n", q.split("## E1")[1])  # E1 untouched
        t2 = self.read("tasks/TASK-002-x.md")
        self.assertIn("Décision D1 (Stockage : SQLite ou CSV ?) : SQLite\n\n## Critères", t2)
        self.assertIn("state: ready", t2)  # was ready, stays ready

    def test_blocked_task_resumes_only_when_all_answered(self):
        self.cli("answer", "D1", "SQLite")
        self.assertIn("state: blocked", self.read("tasks/TASK-003-x.md"))
        _, out = self.cli("answer", "E1", "fichier avec en-tête")
        self.assertIn("unblocked: TASK-003", out)
        self.assertIn("state: in-progress", self.read("tasks/TASK-003-x.md"))  # it had a branch

    def test_unknown_question(self):
        self.assertEqual(self.cli("answer", "D9", "x")[0], 1)

    def test_not_yet_leaves_the_question_open_and_the_task_blocked(self):
        path = os.path.join(self.root, "tasks", "QUEUE.md")
        with open(path, "a", encoding="utf-8") as f:
            f.write("\n## D2 · Séance sur le banc : prêt ?\n- débloque : TASK-004\n- options :\n"
                    "  1. Prêt\n  2. Pas encore : la question reste ouverte\n- réponse :\n")
        self.task("004", "blocked", blocked="D2")
        queue, task = self.read("tasks/QUEUE.md"), self.read("tasks/TASK-004-x.md")
        for text in ("Pas encore : la question reste ouverte", "pas encore", "Plus tard."):
            code, out = self.cli("answer", "D2", text, "--source", "board", "--if-unanswered")
            self.assertEqual(code, 0, out)
            self.assertIn("D2: left open", out)
            self.assertNotIn("unblocked", out)
            self.assertEqual(self.read("tasks/QUEUE.md"), queue)
            self.assertEqual(self.read("tasks/TASK-004-x.md"), task)
        _, out = self.cli("answer", "D2", "Prêt")  # the same question takes the real answer later
        self.assertIn("unblocked: TASK-004", out)

    def test_only_a_bare_not_yet_or_such_an_option_defers(self):
        options = ["Prêt", "Pas encore : la question reste ouverte", "Plus tard : dans la version 2"]
        for text in ("Pas encore", "plus tard", "Pas maintenant !", options[1], options[1] + " (recommandé)"):
            self.assertTrue(agentic.is_not_yet(text, options), text)
        # a refusal in the user's words, or an option that decides to postpone, is an answer
        for text in ("Pas encore assez lisible, agrandis le titre", options[2], "Prêt", ""):
            self.assertFalse(agentic.is_not_yet(text, options), text)


class Export(WithTasks):
    def test_contract(self):
        self.cli("export", "--out", os.path.join(self.root, "state.json"))
        data = json.loads(self.read("state.json"))
        self.assertEqual(data["version"], 1)
        self.assertEqual(data["counts"]["done"], 1)
        tasks = {t["id"]: t for t in data["tasks"]}
        self.assertEqual(tasks["TASK-002"]["waits_for"], ["D1"])
        self.assertEqual(tasks["TASK-003"]["waits_for"], ["D1", "E1"])
        self.assertEqual(tasks["TASK-002"]["criteria"][0], {"id": "AC1", "text": "a", "method": "auto", "done": True})
        self.assertEqual(tasks["TASK-001"]["path"], "tasks/done/TASK-001-x.md")
        q = {e["id"]: e for e in data["queue"]}
        self.assertEqual(q["D1"]["blocks"], ["TASK-002", "TASK-003"])
        self.assertEqual(q["D1"]["options"], ["SQLite (recommandé)", "CSV"])
        self.assertEqual(q["D1"]["context"], "l'export filtre par période.")
        self.assertFalse(q["D1"]["answered"])

    def test_stdout(self):
        code, out = self.cli("export")
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out)["integration_branch"], "dev")


if __name__ == "__main__":
    unittest.main()
