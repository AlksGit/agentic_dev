import io
import json
import os
import shutil
import subprocess
import time
import sys
import tempfile
import unittest
from contextlib import redirect_stdout

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
sys.path.insert(0, os.path.join(ROOT, "hooks"))

import agentic  # noqa: E402
import agentic_work as work  # noqa: E402
import branch_first  # noqa: E402

PY = sys.executable.replace("\\", "/")

TASK = """---
id: TASK-001
title: Exporter en CSV
state: {state}
depends_on: [{deps}]
blocked_on: [{blocked}]
branch:
---
## Contexte
Relire une session dans un tableur.

## Critères d'acceptation
- [ ] AC1 — le marqueur existe · vérif : auto (`"{py}" -c "import os,sys; sys.exit(0 if os.path.exists('done.flag') else 1)"`)
- [ ] AC2 — moins de 2 s · vérif : mesure (`"{py}" -c "print('1.2 s')"`, < 2 s)
- [ ] AC3 — bouton visible · vérif : humain (ouvrir le menu)

## Hors périmètre
- L'import.

## Livré
"""


def sh(cwd, *args):
    return subprocess.run(list(args), cwd=cwd, capture_output=True, text=True, check=True).stdout.strip()


class Repo(unittest.TestCase):
    def setUp(self):
        self.root = tempfile.mkdtemp()
        sh(self.root, "git", "init", "-q", "-b", "dev")
        sh(self.root, "git", "config", "user.email", "t@example.invalid")
        sh(self.root, "git", "config", "user.name", "t")
        os.makedirs(os.path.join(self.root, ".claude"))
        os.makedirs(os.path.join(self.root, "tasks", "done"))
        self.cfg = {"integration_branch": "dev", "tasks_dir": "tasks",
                    "check_command": f'"{PY}" -c "pass"'}
        with open(os.path.join(self.root, ".claude", "agentic.json"), "w") as f:
            json.dump(self.cfg, f)
        with open(os.path.join(self.root, "tasks", "QUEUE.md"), "w", encoding="utf-8") as f:
            f.write("# File\n\n## D1 · Choix ?\n- réponse :\n\n## D2 · Autre ?\n- réponse : oui\n")
        self.write_task()
        sh(self.root, "git", "add", ".")
        sh(self.root, "git", "commit", "-qm", "init")
        os.environ["CLAUDE_PROJECT_DIR"] = self.root

    def tearDown(self):
        os.environ.pop("CLAUDE_PROJECT_DIR", None)
        shutil.rmtree(self.root, ignore_errors=True)

    def write_task(self, state="ready", deps="", blocked=""):
        with open(self.task_path(), "w", encoding="utf-8") as f:
            f.write(TASK.format(state=state, deps=deps, blocked=blocked, py=PY))

    def task_path(self):
        return os.path.join(self.root, "tasks", "TASK-001-export-csv.md")

    def task_text(self, path=None):
        with open(path or self.task_path(), encoding="utf-8") as f:
            return f.read()

    def run_cli(self, *args):
        buf = io.StringIO()
        with redirect_stdout(buf):
            try:
                code = agentic.main(list(args))
            except SystemExit as e:
                return 1, str(e)
        return code, buf.getvalue()

    def start_branch(self):
        code, out = self.run_cli("start", "TASK-001")
        self.assertEqual(code, 0, out)
        sh(self.root, "git", "add", "tasks")
        sh(self.root, "git", "commit", "-qm", "Start TASK-001")
        sh(self.root, "git", "checkout", "-q", "-b", "feat/task-001-export-csv")


class Start(Repo):
    def test_start_sets_state_and_prints_branch(self):
        code, out = self.run_cli("start", "TASK-001")
        self.assertEqual(code, 0, out)
        self.assertIn("git checkout -b feat/task-001-export-csv dev", out)
        text = self.task_text()
        self.assertIn("state: in-progress", text)
        self.assertIn("branch: feat/task-001-export-csv", text)

    def test_start_fix_prefix(self):
        _, out = self.run_cli("start", "TASK-001", "--fix")
        self.assertIn("fix/task-001-export-csv", out)

    def test_refuses_unanswered_question(self):
        self.write_task(blocked="D1")
        code, out = self.run_cli("start", "TASK-001")
        self.assertEqual(code, 1)
        self.assertIn("waits for D1", out)

    def test_answered_question_does_not_block(self):
        self.write_task(blocked="D2")
        self.assertEqual(self.run_cli("start", "TASK-001")[0], 0)

    def test_refuses_non_ready(self):
        self.write_task(state="backlog")
        code, out = self.run_cli("start", "TASK-001")
        self.assertEqual(code, 1)
        self.assertIn("only a ready task can start", out)


class Verify(Repo):
    def test_red_then_green_ticks_only_auto(self):
        self.start_branch()
        code, out = self.run_cli("verify", "TASK-001")
        self.assertEqual(code, 1, out)
        self.assertIn("- [ ] AC1", self.task_text())
        self.assertIn("ÉCHEC", self.task_text())
        open(os.path.join(self.root, "done.flag"), "w").close()
        code, out = self.run_cli("verify")  # task id from the branch
        self.assertEqual(code, 0, out)
        text = self.task_text()
        self.assertIn("- [x] AC1", text)
        self.assertIn("- [ ] AC2", text)  # mesure: left to the reviewer
        self.assertIn("1.2 s · à juger par le reviewer", text)
        self.assertEqual(text.count("### Vérification"), 1)

    def test_rerun_replaces_block(self):
        self.start_branch()
        open(os.path.join(self.root, "done.flag"), "w").close()
        self.run_cli("verify", "TASK-001")
        self.run_cli("verify", "TASK-001")
        self.assertEqual(self.task_text().count("### Vérification"), 1)

    def test_stamp_survives_task_file_edits_not_code_edits(self):
        self.start_branch()
        open(os.path.join(self.root, "done.flag"), "w").close()
        self.run_cli("verify", "TASK-001")
        cfg = self.cfg
        self.assertTrue(work.is_verified(self.root, cfg, "TASK-001"))
        sh(self.root, "git", "add", "tasks", "done.flag")
        sh(self.root, "git", "commit", "-qm", "work")
        self.assertTrue(work.is_verified(self.root, cfg, "TASK-001"))
        with open(os.path.join(self.root, "code.py"), "w") as f:
            f.write("x = 1\n")
        self.assertFalse(work.is_verified(self.root, cfg, "TASK-001"))

    def test_review_needs_green(self):
        self.start_branch()
        code, out = self.run_cli("state", "TASK-001", "review")
        self.assertEqual(code, 1)
        self.assertIn("agentic verify", out)
        open(os.path.join(self.root, "done.flag"), "w").close()
        self.run_cli("verify", "TASK-001")
        self.assertEqual(self.run_cli("state", "TASK-001", "review")[0], 0)


class Tick(Repo):
    def test_rules(self):
        cases = [
            (["AC1", "--by", "reviewer", "--evidence", "x"], "only 'agentic verify' ticks it"),
            (["AC2", "--by", "dev", "--evidence", "x"], "never the developer"),
            (["AC3", "--by", "reviewer", "--evidence", "x"], "only the user validates it"),
            (["AC2", "--by", "reviewer", "--evidence", " "], "no evidence"),
        ]
        for args, msg in cases:
            with self.subTest(args=args):
                code, out = self.run_cli("tick", "TASK-001", *args)
                self.assertEqual(code, 1)
                self.assertIn(msg, out)

    def test_reviewer_and_user(self):
        self.assertEqual(self.run_cli("tick", "TASK-001", "AC2", "--by", "reviewer", "--evidence", "1.2 s < 2 s")[0], 0)
        self.assertEqual(self.run_cli("tick", "TASK-001", "AC3", "--by", "user", "--evidence", "vu dans le menu")[0], 0)
        text = self.task_text()
        self.assertIn("- [x] AC2", text)
        self.assertIn("- [x] AC3", text)
        self.assertEqual(text.count("### Validations"), 1)
        self.assertIn("AC3 · validé par l'utilisateur", text)


class Close(Repo):
    def test_refuses_open_criteria(self):
        code, out = self.run_cli("close", "TASK-001")
        self.assertEqual(code, 1)
        self.assertIn("AC1, AC2, AC3", out)

    def test_close_moves_and_indexes(self):
        self.start_branch()
        open(os.path.join(self.root, "done.flag"), "w").close()
        self.run_cli("verify", "TASK-001")
        self.run_cli("tick", "TASK-001", "AC2", "--by", "reviewer", "--evidence", "1.2 s")
        self.run_cli("tick", "TASK-001", "AC3", "--by", "user", "--evidence", "vu")
        code, out = self.run_cli("close", "TASK-001")
        self.assertEqual(code, 0, out)
        dest = os.path.join(self.root, "tasks", "done", "TASK-001-export-csv.md")
        self.assertTrue(os.path.exists(dest))
        self.assertFalse(os.path.exists(self.task_path()))
        self.assertIn("state: done", self.task_text(dest))
        with open(os.path.join(self.root, "tasks", "INDEX.md"), encoding="utf-8") as f:
            self.assertIn("## Livrées (1)", f.read())


class BranchFirst(unittest.TestCase):
    cfg = {"integration_branch": "dev", "tasks_dir": "tasks", "decisions_log": "docs/decisions.md"}
    root = os.path.abspath("/proj")

    def reason(self, rel, branch="dev"):
        return branch_first.decide(os.path.join(self.root, rel), self.root, branch, self.cfg)

    def test_blocks_code_on_integration(self):
        self.assertIn("Branch first", self.reason("src/a.py"))

    def test_allows_task_files_and_log(self):
        self.assertEqual(self.reason("tasks/TASK-001-x.md"), "")
        self.assertEqual(self.reason("docs/decisions.md"), "")

    def test_allows_design_dir_when_set(self):
        cfg = dict(self.cfg, design_dir="docs/design")
        path = os.path.join(self.root, "docs/design/protocol.md")
        self.assertEqual(branch_first.decide(path, self.root, "dev", cfg), "")
        self.assertIn("Branch first", self.reason("docs/design/protocol.md"))

    def test_allows_on_task_branch(self):
        self.assertEqual(self.reason("src/a.py", branch="feat/task-001-x"), "")

    def test_ignores_files_outside_repo(self):
        self.assertEqual(branch_first.decide(os.path.abspath("/elsewhere/n.md"), self.root, "dev", self.cfg), "")

    def test_prefix_is_not_enough(self):
        self.assertIn("Branch first", self.reason("tasks-old/a.py"))


class StopHook(Repo):
    def run_hook(self):
        payload = {"cwd": self.root, "hook_event_name": "Stop", "stop_hook_active": False}
        return subprocess.run([sys.executable, os.path.join(ROOT, "hooks", "verify_on_stop.py")],
                              input=json.dumps(payload), capture_output=True, text=True, timeout=120)

    def test_silent_off_task_branch(self):
        self.assertEqual(self.run_hook().returncode, 0)

    def test_silent_while_in_progress(self):
        self.start_branch()
        self.assertEqual(self.run_hook().returncode, 0)

    def test_blocks_review_with_red_code(self):
        self.start_branch()
        open(os.path.join(self.root, "done.flag"), "w").close()
        self.run_cli("verify", "TASK-001")
        self.run_cli("state", "TASK-001", "review")
        os.remove(os.path.join(self.root, "done.flag"))  # code changed after the green run
        r = self.run_hook()
        self.assertEqual(r.returncode, 2, r.stderr)
        self.assertIn("verification fails", r.stderr)

    def test_out_of_time_asks_the_session_to_verify_instead_of_dying(self):
        self.start_branch()
        open(os.path.join(self.root, "done.flag"), "w").close()
        self.run_cli("verify", "TASK-001")
        self.run_cli("state", "TASK-001", "review")
        os.remove(os.path.join(self.root, "done.flag"))  # the code changed: the hook must verify again
        common = subprocess.run(["git", "rev-parse", "--path-format=absolute", "--git-common-dir"], cwd=self.root,
                                capture_output=True, text=True).stdout.strip()
        lock = os.path.join(common, "agentic", "verify.lock")
        os.makedirs(os.path.dirname(lock), exist_ok=True)
        with open(lock, "w") as f:  # another verification, alive (this test's process), holds the lock
            f.write(f"{os.getpid()} {time.time()}")
        before = open(self.task_path(), encoding="utf-8").read()
        os.environ["AGENTIC_STOP_BUDGET"] = "3"
        try:
            r = self.run_hook()
        finally:
            del os.environ["AGENTIC_STOP_BUDGET"]
            os.remove(lock)
        self.assertEqual(r.returncode, 2, r.stderr)
        self.assertIn("did not finish", r.stderr)
        self.assertEqual(open(self.task_path(), encoding="utf-8").read(), before)  # nothing recorded

    def test_passes_review_when_green(self):
        self.start_branch()
        open(os.path.join(self.root, "done.flag"), "w").close()
        self.run_cli("verify", "TASK-001")
        self.run_cli("state", "TASK-001", "review")
        r = self.run_hook()
        self.assertEqual(r.returncode, 0, r.stderr)


class BranchFirstEndToEnd(Repo):
    def test_hook_blocks_edit_on_dev(self):
        payload = {"tool_name": "Write", "cwd": self.root,
                   "tool_input": {"file_path": os.path.join(self.root, "src", "a.py"), "content": "x"}}
        r = subprocess.run([sys.executable, os.path.join(ROOT, "hooks", "branch_first.py")],
                           input=json.dumps(payload), capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 2, r.stderr)


NO_CODE = """---
id: TASK-001
title: Vérifier la livraison du fournisseur
state: ready
kind: sans-code
depends_on: []
blocked_on: []
branch:
---
## Contexte
Le fournisseur annonce une version corrigée.

## Critères d'acceptation
- [ ] AC1 — la version reçue démarre · vérif : humain (lancer la version reçue)

## Hors périmètre
- Corriger quoi que ce soit.

## Livré
"""


class NoCode(Repo):
    def write_no_code(self, text=NO_CODE):
        with open(self.task_path(), "w", encoding="utf-8") as f:
            f.write(text)

    def test_never_starts_a_branch(self):
        self.write_no_code()
        code, out = self.run_cli("start", "TASK-001")
        self.assertEqual(code, 1)
        self.assertIn("without code", out)

    def test_auto_criterion_is_refused(self):
        self.write_no_code(NO_CODE.replace("humain (lancer la version reçue)", "auto (`true`)"))
        task = agentic.parse_task(self.task_path())
        self.assertTrue(any("no verification run" in e for e in agentic.check_task(task, {"TASK-001"}, {})))

    def test_user_ticks_then_it_closes(self):
        self.write_no_code()
        self.assertEqual(self.run_cli("tick", "TASK-001", "AC1", "--by", "user", "--evidence", "démarre, v2.1")[0], 0)
        code, out = self.run_cli("close", "TASK-001")
        self.assertEqual(code, 0, out)
        self.assertTrue(os.path.exists(os.path.join(self.root, "tasks", "done", "TASK-001-export-csv.md")))

    def test_export_says_its_kind(self):
        self.write_no_code()
        tasks = agentic.load_tasks(os.path.join(self.root, "tasks"))
        state = work.export_state(self.root, self.cfg, tasks, {})
        self.assertEqual(state["tasks"][0]["kind"], "sans-code")


if __name__ == "__main__":
    unittest.main()
