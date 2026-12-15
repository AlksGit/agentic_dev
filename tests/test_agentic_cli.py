import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))

import agentic  # noqa: E402

GOOD = """---
id: TASK-{n}
title: Exporter une session en CSV
state: {state}
depends_on: [{deps}]
blocked_on: [{blocked}]
branch:
---
## Contexte
Les utilisateurs veulent relire une session dans un tableur.

## Critères d'acceptation
- [ ] AC1 — 10 000 lignes en moins de 2 s · vérif : auto (`pytest -k large`)
- [x] AC2 — accents intacts · vérif : mesure (`pytest -k utf8`, 0 caractère altéré)
- [ ] AC3 — bouton dans le menu Session · vérif : humain (ouvrir le menu Session)

## Hors périmètre
- L'import CSV.

## Livré
"""

QUEUE = """# File de décisions

## D1 · Stockage : SQLite ou CSV ?
- débloque : TASK-002
- options :
  1. SQLite (recommandé)
- réponse :

## V1 · Le bouton est-il au bon endroit ?
- débloque : TASK-001
- réponse : oui
"""


class Project:
    def __init__(self):
        self.root = tempfile.mkdtemp()
        os.makedirs(os.path.join(self.root, ".claude"))
        with open(os.path.join(self.root, ".claude", "agentic.json"), "w") as f:
            json.dump({"tasks_dir": "tasks"}, f)
        self.tasks = os.path.join(self.root, "tasks")
        os.makedirs(os.path.join(self.tasks, "done"))

    def add(self, n, state="ready", deps="", blocked="", text=None, sub=""):
        path = os.path.join(self.tasks, sub, f"TASK-{n}-export-csv.md")
        with open(path, "w", encoding="utf-8") as f:
            f.write(text if text is not None else GOOD.format(n=n, state=state, deps=deps, blocked=blocked))
        return path

    def queue(self, text=QUEUE):
        with open(os.path.join(self.tasks, "QUEUE.md"), "w", encoding="utf-8") as f:
            f.write(text)

    def run(self, *args):
        os.environ["CLAUDE_PROJECT_DIR"] = self.root
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = agentic.main(list(args))
        return code, buf.getvalue()

    def close(self):
        os.environ.pop("CLAUDE_PROJECT_DIR", None)
        shutil.rmtree(self.root)


class Base(unittest.TestCase):
    def setUp(self):
        self.p = Project()
        self.p.queue()

    def tearDown(self):
        self.p.close()


class Check(Base):
    def test_good_task_passes(self):
        self.p.add("001")
        self.p.add("002", deps="TASK-001", blocked="D1", state="blocked")
        code, out = self.p.run("check")
        self.assertEqual(code, 0, out)
        self.assertIn("OK: 2", out)

    def test_parsed_criteria(self):
        t = agentic.parse_task(self.p.add("001"))
        self.assertEqual([a["method"] for a in t.criteria], ["auto", "mesure", "humain"])
        self.assertEqual([a["done"] for a in t.criteria], [" ", "x", " "])

    def expect_error(self, fragment, **kw):
        self.p.add("001", **{k: v for k, v in kw.items() if k != "text"}, text=kw.get("text"))
        code, out = self.p.run("check", "TASK-001")
        self.assertEqual(code, 1, out)
        self.assertIn(fragment, out)

    def test_auto_without_command(self):
        text = GOOD.format(n="001", state="ready", deps="", blocked="").replace(
            "vérif : auto (`pytest -k large`)", "vérif : auto")
        self.expect_error("needs the exact command", text=text)

    def test_humain_without_observation(self):
        text = GOOD.format(n="001", state="ready", deps="", blocked="").replace(
            "vérif : humain (ouvrir le menu Session)", "vérif : humain")
        self.expect_error("needs what to observe", text=text)

    def test_criterion_without_method(self):
        text = GOOD.format(n="001", state="ready", deps="", blocked="").replace(
            "- [ ] AC1 — 10 000 lignes en moins de 2 s · vérif : auto (`pytest -k large`)",
            "- [ ] AC1 — ça marche bien")
        self.expect_error("not in the expected form", text=text)

    def test_no_criteria(self):
        text = GOOD.format(n="001", state="ready", deps="", blocked="")
        text = text.split("## Critères")[0] + "## Critères d'acceptation\n\n## Hors périmètre\n- x\n\n## Livré\n"
        self.expect_error("no acceptance criterion", text=text)

    def test_missing_out_of_scope(self):
        text = GOOD.format(n="001", state="ready", deps="", blocked="").replace("- L'import CSV.\n", "")
        self.expect_error("Hors périmètre is empty", text=text)

    def test_unknown_dependency(self):
        self.expect_error("TASK-099 does not exist", deps="TASK-099")

    def test_unknown_question(self):
        self.expect_error("D7 is not in QUEUE.md", blocked="D7")

    def test_blocked_without_reason(self):
        self.expect_error("blocked_on is empty", state="blocked")

    def test_bad_state(self):
        self.expect_error("state 'doing'", state="doing")

    def test_cycle(self):
        self.p.add("001", deps="TASK-002")
        self.p.add("002", deps="TASK-001")
        code, out = self.p.run("check")
        self.assertEqual(code, 1)
        self.assertIn("dependency cycle", out)

    def test_unknown_id_argument(self):
        code, out = self.p.run("check", "TASK-042")
        self.assertEqual(code, 1)
        self.assertIn("no such task", out)


class NextId(Base):
    def test_first(self):
        self.assertEqual(self.p.run("next-id")[1].strip(), "TASK-001")

    def test_counts_done_tasks(self):
        self.p.add("001")
        self.p.add("007", state="done", sub="done")
        self.assertEqual(self.p.run("next-id")[1].strip(), "TASK-008")

    def test_numbers_of_an_older_system_are_never_reused(self):
        task = agentic.parse_task(self.p.add("007"))
        self.assertEqual(agentic.next_id([task], 45), "TASK-046")
        self.assertEqual(agentic.next_id([task], 3), "TASK-008")


class Index(Base):
    def test_index_groups_and_waits(self):
        self.p.add("001", state="done", sub="done")
        self.p.add("002", deps="TASK-001", blocked="D1", state="blocked")
        self.p.add("003", deps="TASK-002", state="ready")
        code, _ = self.p.run("index")
        self.assertEqual(code, 0)
        with open(os.path.join(self.p.tasks, "INDEX.md"), encoding="utf-8") as f:
            idx = f.read()
        self.assertIn("3 tâches · 1 livrées · 1 questions en attente", idx)
        self.assertIn("## Bloquées (1)", idx)
        self.assertIn("| [TASK-002](TASK-002-export-csv.md) | Exporter une session en CSV | TASK-001 | D1 | 1/3 |", idx)
        self.assertIn("| [TASK-003](TASK-003-export-csv.md) | Exporter une session en CSV | TASK-002 | TASK-002 | 1/3 |", idx)
        self.assertIn("[TASK-001](done/TASK-001-export-csv.md)", idx)

    def test_answered_question_does_not_wait(self):
        self.p.add("001", blocked="V1", state="ready")
        self.p.run("index")
        with open(os.path.join(self.p.tasks, "INDEX.md"), encoding="utf-8") as f:
            self.assertIn("| — | 1/3 |", f.read())


class ConfigDrafts(Base):
    def test_backlog_draft_needs_no_criteria_yet(self):
        text = GOOD.format(n="001", state="backlog", deps="", blocked="")
        text = text.split("## Critères")[0] + "## Critères d'acceptation\n\n## Hors périmètre\n\n## Livré\n"
        self.p.add("001", text=text)
        code, out = self.p.run("check")
        self.assertEqual(code, 0, out)

    def test_invalid_config_is_said_plainly(self):
        with open(os.path.join(self.p.root, ".claude", "agentic.json"), "w") as f:
            f.write("{ broken")
        with self.assertRaises(SystemExit) as ctx:
            self.p.run("check")
        self.assertIn("not valid JSON", str(ctx.exception))

    def test_the_repository_you_are_in_wins(self):
        inner = tempfile.mkdtemp()
        try:
            subprocess.run(["git", "init", "-q"], cwd=inner, check=True)
            os.makedirs(os.path.join(inner, ".claude"))
            with open(os.path.join(inner, ".claude", "agentic.json"), "w") as f:
                json.dump({"tasks_dir": "tasks"}, f)
            here = os.getcwd()
            os.environ["CLAUDE_PROJECT_DIR"] = self.p.root
            os.chdir(inner)
            try:
                self.assertEqual(os.path.normcase(os.path.realpath(agentic.project_root())),
                                 os.path.normcase(os.path.realpath(inner)))
            finally:
                os.chdir(here)
        finally:
            shutil.rmtree(inner, ignore_errors=True)


class Config(unittest.TestCase):
    def test_missing_config_points_to_init(self):
        root = tempfile.mkdtemp()
        os.environ["CLAUDE_PROJECT_DIR"] = root
        try:
            with self.assertRaises(SystemExit) as ctx:
                agentic.main(["index"])
            self.assertIn("/agentic:init", str(ctx.exception))
        finally:
            os.environ.pop("CLAUDE_PROJECT_DIR", None)
            shutil.rmtree(root)


class Wrapper(unittest.TestCase):
    def test_help_through_python(self):
        r = subprocess.run([sys.executable, os.path.join(ROOT, "scripts", "agentic.py"), "help"],
                           capture_output=True, text=True, timeout=30)
        self.assertEqual(r.returncode, 0)
        self.assertIn("next-id", r.stdout)


if __name__ == "__main__":
    unittest.main()
