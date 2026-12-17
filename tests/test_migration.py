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
import agentic_migration as mig  # noqa: E402

DEV = """# Agent: Dev

- Never run git reset
- Cite the source of every pin

```
some example
```
"""
QUESTIONS = "# Questions\n\n- Keep the old branch?\n"
COVERED = {"source": ".claude/commands/agents/dev.md:3", "rule": "no git reset", "category": "couvert",
           "to": "hooks/guard_git.py", "proof": "git reset is blocked. To unstage"}
PROJECT = {"source": ".claude/commands/agents/dev.md:4", "rule": "cite the source of a pin",
           "category": "projet", "to": "CLAUDE.md", "proof": "Cite the source of every pin"}
NOTHING = {"source": ".claude/commands/agents/dev.md:7", "category": "sans-regle"}
QUESTION = {"source": "QUESTIONS.md:3", "rule": "old branch", "category": "question", "to": "D1"}


class Migration(unittest.TestCase):
    def setUp(self):
        self.root = os.path.realpath(tempfile.mkdtemp())
        subprocess.run(["git", "init", "-q", self.root], check=True)
        subprocess.run(["git", "-c", "user.name=T", "-c", "user.email=t@example.com", "commit", "-q",
                        "--allow-empty", "-m", "start"], cwd=self.root, check=True)
        self.write(".claude/commands/agents/dev.md", DEV)
        self.write("QUESTIONS.md", QUESTIONS)
        self.cwd = os.getcwd()
        os.chdir(self.root)

    def tearDown(self):
        os.chdir(self.cwd)
        shutil.rmtree(self.root, ignore_errors=True)

    def write(self, rel, text):
        path = os.path.join(self.root, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)

    def cli(self, *args):
        buf = io.StringIO()
        with redirect_stdout(buf):
            try:
                code = agentic.main(["migration", *args])
            except SystemExit as e:
                return 1, str(e)
        return code, buf.getvalue()

    def rows(self, *rows):
        self.write(".agentic-migration/rules.jsonl", "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows))

    def test_start_lists_the_old_system_and_stays_out_of_git(self):
        self.write("CLAUDE.md", "# P\n\nLF everywhere\n")
        self.write(".claude/worktrees/other/CLAUDE.md", "another project\n")
        self.write("vendor/lib/.git", "gitdir: x\n")
        self.write("vendor/lib/CLAUDE.md", "another repository\n")
        note = os.path.abspath(self.root) + "-note.md"  # beside the root: still there once it is removed
        with open(note, "w") as f:
            f.write("play first\n")
        self.addCleanup(os.remove, note)
        code, out = self.cli("start", "--source", note)
        self.assertEqual(code, 0, out)
        with open(".agentic-migration/sources.txt", encoding="utf-8") as f:
            sources = f.read().splitlines()
        self.assertEqual(sources, ["CLAUDE.md", "QUESTIONS.md", ".claude/commands/agents/dev.md", note.replace("\\", "/")])
        status = subprocess.run(["git", "status", "--porcelain"], capture_output=True, text=True).stdout
        self.assertNotIn("agentic-migration", status)
        self.assertEqual(self.cli("start", "--source", "absent.md")[0], 1)

    def test_a_line_without_destination_is_reported(self):
        self.cli("start")
        self.rows(COVERED, NOTHING, QUESTION)
        code, out = self.cli("check")
        self.assertEqual(code, 1)
        self.assertIn("dev.md:4: no destination: - Cite the source of every pin", out)
        self.assertIn("1 problem", out)  # titles, blanks and fences need no row
        self.rows(COVERED, PROJECT, NOTHING, QUESTION)
        code, out = self.cli("check")
        self.assertEqual(code, 0, out)
        with open(".agentic-migration/rules.md", encoding="utf-8") as f:
            table = f.read()
        self.assertIn("cite the source of a pin", table)
        self.assertNotIn("Incomplet", table)

    def test_covered_needs_words_the_plugin_really_has(self):
        self.cli("start")
        for change, message in (({"proof": "git reset is politely discouraged"}, "proof not found"),
                                ({"proof": "git"}, "must quote"), ({"to": "../secret.md"}, "not a file of the plugin"),
                                ({"category": "skill"}, "not a skill")):
            self.rows({**COVERED, **change}, PROJECT, NOTHING, QUESTION)
            code, out = self.cli("check")
            self.assertEqual((code, message in out), (1, True), out)

    def test_a_rule_is_never_hidden_in_a_wide_row_or_dropped_without_a_reason(self):
        self.write("CLAUDE.md", "\n".join(f"rule number {w}" for w in "abcdefghijklmnop"))
        self.cli("start")
        rest = [COVERED, PROJECT, NOTHING, QUESTION]
        self.rows(*rest, {"source": "CLAUDE.md:1-16", "rule": "all", "category": "lecon"})
        self.assertIn("one behaviour per row", self.cli("check")[1])
        self.rows(*rest, {"source": ["CLAUDE.md:1-8", "CLAUDE.md:9-16"], "rule": "all", "category": "perime"})
        self.assertIn("perime needs why", self.cli("check")[1])

    def test_a_file_left_out_of_the_sources_is_reported(self):
        self.cli("start")
        self.rows(COVERED, PROJECT, NOTHING, QUESTION)
        self.write("docs/BACKLOG.md", "- one more\n")
        self.assertIn("docs/BACKLOG.md: found in the project", self.cli("check")[1])

    def test_broken_rows_are_reported_not_fatal(self):
        self.cli("start")
        self.write(".agentic-migration/rules.jsonl", "not json\n{\"category\": \"projet\"}\n")
        code, out = self.cli("check")
        self.assertEqual(code, 1)
        self.assertEqual(out.count("not a valid row"), 2)

    def test_landed_checks_the_destinations_after_the_old_files_are_gone(self):
        self.cli("start")
        self.rows(COVERED, PROJECT, NOTHING, QUESTION,
                  {"source": "QUESTIONS.md:3", "rule": "one at a time", "category": "reglage", "to": "runner_parallel"})
        self.write(".claude/agentic.json", json.dumps({"tasks_dir": "tasks"}))
        os.remove("QUESTIONS.md")
        code, out = self.cli("check", "--landed")
        self.assertEqual(code, 1)
        for lost in ("not found in CLAUDE.md", "no setting 'runner_parallel'", "'D1' is neither"):
            self.assertIn(lost, out)
        self.write(".claude/agentic.json", json.dumps({"tasks_dir": "tasks", "runner_parallel": 1}))
        self.write("CLAUDE.md", "- Cite the source of\n  every pin.\n")
        self.write("tasks/QUEUE.md", "## D1 · Garder la branche ?\n- réponse :\n")
        code, out = self.cli("check", "--landed")
        self.assertEqual(code, 0, out)


if __name__ == "__main__":
    unittest.main()
