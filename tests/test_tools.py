"""The repository's own checks: private names in a commit, and the shape of the prompts."""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import check_names  # noqa: E402
import check_skills  # noqa: E402


class Names(unittest.TestCase):
    def test_whole_words_any_case(self):
        rx = check_names.pattern(["Acme", "Widget Pro"])
        self.assertTrue(rx.search("built for ACME today"))
        self.assertTrue(rx.search("the widget pro board"))
        self.assertFalse(rx.search("acmeology"))
        self.assertIsNone(check_names.pattern([]))

    def test_comments_and_blanks_are_not_names(self):
        d = tempfile.mkdtemp()
        p = os.path.join(d, "n.txt")
        with open(p, "w", encoding="utf-8") as f:
            f.write("# private\n\nAcme\n  \n")
        self.assertEqual(check_names.load_names(p), ["Acme"])

    def test_the_hook_refuses_a_staged_name(self):
        repo = tempfile.mkdtemp()
        run = lambda *a: subprocess.run(a, cwd=repo, capture_output=True, text=True)  # noqa: E731
        run("git", "init", "-q")
        os.makedirs(os.path.join(repo, "tools"))
        shutil.copy(os.path.join(ROOT, "tools", "check_names.py"), os.path.join(repo, "tools"))
        with open(os.path.join(repo, ".git", "private-names.txt"), "w", encoding="utf-8") as f:
            f.write("Acme\n")
        with open(os.path.join(repo, "a.md"), "w", encoding="utf-8") as f:
            f.write("made for acme\n")
        run("git", "add", "a.md")
        res = run(sys.executable, "tools/check_names.py")
        self.assertEqual(res.returncode, 1, res.stderr)
        self.assertIn("acme", res.stderr)
        with open(os.path.join(repo, "a.md"), "w", encoding="utf-8") as f:
            f.write("made for a client\n")
        run("git", "add", "a.md")
        self.assertEqual(run(sys.executable, "tools/check_names.py").returncode, 0)


class Skills(unittest.TestCase):
    def test_the_plugin_passes(self):
        self.assertEqual(check_skills.problems(), [])

    def test_problems_are_found(self):
        root = tempfile.mkdtemp()
        os.makedirs(os.path.join(root, "skills", "good", "references"))
        with open(os.path.join(root, "skills", "good", "SKILL.md"), "w", encoding="utf-8") as f:
            f.write("---\nname: bad\ndescription: x\n---\nRead `references/gone.md` when …\n")
        found = check_skills.problems(root)
        self.assertTrue(any("not the folder name" in p for p in found), found)
        self.assertTrue(any("gone.md" in p for p in found), found)


if __name__ == "__main__":
    unittest.main()
