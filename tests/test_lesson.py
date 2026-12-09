"""agentic lesson: nothing that names the project leaves it."""
import io
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))

import agentic_lesson as l  # noqa: E402


class Findings(unittest.TestCase):
    def test_a_name_is_found_whatever_its_separators_and_case(self):
        names = {"blue-falcon"}
        for text in ("la carte Blue Falcon chauffe", "BLUE_FALCON", "blue.falcon", "bluefalcon v2"):
            self.assertTrue(l.findings(text, names, home=""), text)

    def test_a_name_inside_another_word_is_not_a_finding(self):
        self.assertEqual(l.findings("les bluefalconry du coin", {"falcon"}, home=""), [])

    def test_line_number_is_given(self):
        self.assertEqual(l.findings("a\nb\nfalcon", {"falcon"}, home=""), ["nom privé « falcon » (ligne 3)"])

    def test_mails_and_machine_paths_are_refused(self):
        found = l.findings("écrire à ann@example.org, voir C:\\Work\\x.txt et /home/ann/x", set(), home="")
        self.assertEqual(len(found), 3, found)

    def test_home_folder_is_refused(self):
        self.assertTrue(l.findings("dans /srv/me/projets", set(), home="/srv/me"))

    def test_a_generic_lesson_passes(self):
        text = "Un hook Stop qui relance les tests doit borner sa durée : 30 min au plus."
        self.assertEqual(l.findings(text, {"blue-falcon", "acme"}, home="/srv/me"), [])


class Project(unittest.TestCase):
    def setUp(self):
        self.root = os.path.realpath(os.path.join(tempfile.mkdtemp(), "blue-falcon"))
        os.makedirs(self.root)
        subprocess.run(["git", "init", "-q", self.root], capture_output=True)
        subprocess.run(["git", "remote", "add", "origin", "git@gitlab.acme-corp.ch:hardware/falcon-fw.git"],
                       cwd=self.root, capture_output=True)

    def tearDown(self):
        shutil.rmtree(os.path.dirname(self.root), ignore_errors=True)

    def test_project_folder_remote_and_listed_names_are_private(self):
        names = l.private_names(self.root, {"private_names": ["Orion board", ""]})
        self.assertEqual(names, {"blue-falcon", "hardware", "falcon-fw", "Orion board"})

    def run_cli(self, *args):
        out = io.StringIO()
        with redirect_stdout(out):
            code = l.cmd_lesson(self.root, {"private_names": ["Orion"]}, [], {}, list(args))
        return code, out.getvalue()

    def draft(self, text):
        path = os.path.join(self.root, "lesson.md")
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)
        return path

    def test_check_refuses_and_says_what(self):
        code, out = self.run_cli("check", self.draft("Sur la carte Orion, le firmware falcon-fw…"))
        self.assertEqual(code, 1)
        self.assertIn("« Orion »", out)
        self.assertIn("« falcon-fw »", out)

    def test_send_refuses_before_gh_and_needs_a_title(self):
        self.assertEqual(self.run_cli("send", self.draft("Orion"), "--title", "x")[0], 1)
        self.assertEqual(self.run_cli("send", self.draft("générique"))[0], 2)
        self.assertEqual(self.run_cli("send", self.draft("générique"), "--title", "Orion chauffe")[0], 1)

    def test_check_passes_a_clean_draft(self):
        self.assertEqual(self.run_cli("check", self.draft("Borner la durée d'un hook Stop."))[0], 0)


class Repo(unittest.TestCase):
    def test_plugin_repository_is_read_from_plugin_json(self):
        self.assertRegex(l.plugin_repo(), r"^[\w.-]+/[\w.-]+$")


if __name__ == "__main__":
    unittest.main()
