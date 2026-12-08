"""agentic preview: every delivery waiting for a validation, on one page."""
import io
import json
import os
import unittest
from contextlib import redirect_stdout

from test_runner import RunnerTest, agentic, agentic_run, git

PREVIEW = ("python -c \"import os; open('preview.txt', 'w').write(' '.join(sorted("
           "f for f in os.listdir('.') if f.startswith('TASK-0') and f.endswith('.txt'))))\"")


class Preview(RunnerTest):
    def configure(self, command=PREVIEW):
        path = os.path.join(self.root, ".claude", "agentic.json")
        with open(path, encoding="utf-8") as f:
            cfg = json.load(f)
        cfg.update(preview_command=command, preview_open="preview.txt")
        with open(path, "w", encoding="utf-8") as f:
            json.dump(cfg, f)

    def preview(self, *args):
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = agentic.main(["preview", *args])
        return code, buf.getvalue()

    def shown(self, *parts):
        with open(os.path.join(self.root, ".claude", "worktrees", *parts), encoding="utf-8") as f:
            return f.read()

    def test_one_preview_of_every_waiting_delivery(self):
        self.configure()
        self.task("001", human=True)
        self.task("002", human=True)
        self.commit()
        self.run_once("--level", "2")
        queue = self.read("tasks/QUEUE.md")
        self.assertIn("## V2 ·", queue, self.out)
        self.assertIn("aperçu commun : agentic preview --open", queue)
        self.assertIn("→ à regarder : en haut à gauche, la survoler", queue)
        code, out = self.preview()
        self.assertEqual(code, 0, out)
        self.assertIn("= main + TASK-001, TASK-002", out)
        self.assertEqual(self.shown("_preview", "preview.txt"), "TASK-001.txt TASK-002.txt")
        self.assertEqual(git(self.root, "status", "--porcelain"), "")  # the user's checkout untouched
        self.assertNotIn("TASK-001.txt", os.listdir(self.root))

    def test_a_conflicting_delivery_is_previewed_apart(self):
        self.configure()
        self.task("001", mode="shared", human=True)
        self.task("002", mode="shared", human=True)
        self.commit()
        self.run_once("--level", "2")
        code, out = self.preview()
        self.assertEqual(code, 0, out)
        self.assertIn("= main + TASK-001", out)
        self.assertIn("apart (conflicts with the preview): TASK-002", out)
        self.assertEqual(self.shown("TASK-002", "preview.txt"), "TASK-002.txt")

    def test_rebuilt_from_scratch_once_a_delivery_is_answered(self):
        self.configure()
        self.task("001", human=True)
        self.task("002", human=True)
        self.commit()
        self.run_once("--level", "2")
        self.preview()
        self.answer("V1", "Validé")
        self.run_once("--level", "2")  # merges TASK-001
        code, out = self.preview()
        self.assertIn("= main + TASK-002", out)
        self.assertEqual(self.shown("_preview", "preview.txt"), "TASK-001.txt TASK-002.txt")

    def test_without_preview_command(self):
        self.task("001", human=True)
        self.commit()
        self.run_once("--level", "2")
        code, out = self.preview()
        self.assertEqual(code, 1)
        self.assertIn("TASK-001: .claude/worktrees/TASK-001", out)

    def test_nothing_waits(self):
        self.configure()
        self.assertEqual(self.preview(), (0, "preview: no delivery waits for a validation\n"))


class LookAt(unittest.TestCase):
    def test_reads_the_block_in_livre_only(self):
        text = ("## Contexte\n- AC1 : pas ici\n\n## Livré\n\n### Vérification\n- AC1 · auto\n\n"
                "### À regarder\n- AC2 : carte en haut\n- AC3 — le menu Vue\n\n## Revue\n")
        self.assertEqual(agentic_run.look_at(text), {"AC2": "carte en haut", "AC3": "le menu Vue"})
        self.assertEqual(agentic_run.look_at("## Livré\n"), {})


if __name__ == "__main__":
    unittest.main()
