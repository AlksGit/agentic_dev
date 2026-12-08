"""agentic preview and its validation page: every delivery waiting for the user, in one tab."""
import io
import json
import os
import threading
import unittest
import urllib.error
import urllib.request
from contextlib import redirect_stdout

from test_runner import RunnerTest, agentic, agentic_run, git

import agentic_serve  # noqa: E402  (test_runner put scripts/ on the path)

PREVIEW = ("python -c \"import os; open('preview.txt', 'w').write(' '.join(sorted("
           "f for f in os.listdir('.') if f.startswith('TASK-0') and f.endswith('.txt'))))\"")


class Preview(RunnerTest):
    def setup_preview(self, command=PREVIEW, views="preview.txt"):
        self.configure(preview_command=command, preview_open=views)

    def preview(self, *args):
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = agentic.main(["preview", *args])
        return code, buf.getvalue()

    def shown(self, *parts):
        with open(os.path.join(self.root, ".claude", "worktrees", *parts), encoding="utf-8") as f:
            return f.read()

    def report(self):
        with open(os.path.join(agentic_run.runner_dir(self.root), "preview.json"), encoding="utf-8") as f:
            return json.load(f)

    def two_deliveries(self, mode="deliver", views="preview.txt"):
        self.setup_preview(views=views)
        self.task("001", mode=mode, human=True)
        self.task("002", mode=mode, human=True)
        self.commit()
        self.run_once("--level", "2")

    def test_one_preview_of_every_waiting_delivery(self):
        self.two_deliveries()
        queue = self.read("tasks/QUEUE.md")
        self.assertIn("aperçu commun : agentic preview --open", queue)
        self.assertIn("→ à regarder : en haut à gauche, la survoler", queue)
        code, out = self.preview()
        self.assertEqual(code, 0, out)
        self.assertIn("preview: main + TASK-001, TASK-002", out)
        self.assertEqual(self.shown("_preview", "preview.txt"), "TASK-001.txt TASK-002.txt")
        self.assertEqual(git(self.root, "status", "--porcelain"), "")  # the user's checkout untouched
        self.assertEqual([q["id"] for q in self.report()["questions"]], ["V1", "V2"])

    def test_a_conflicting_delivery_is_previewed_apart(self):
        self.two_deliveries(mode="shared")
        code, out = self.preview()
        self.assertEqual(code, 0, out)
        self.assertIn("preview: main + TASK-001 ", out)
        self.assertIn("apart: TASK-002 seule (conflit avec l'aperçu commun)", out)
        self.assertEqual(self.shown("TASK-002", "preview.txt"), "TASK-002.txt")
        self.assertEqual([g["id"] for g in self.report()["groups"]], ["common", "TASK-002"])

    def test_a_branch_apart_is_shown_with_its_own_settings(self):
        self.two_deliveries(mode="shared")
        self.answer("V1", "Validé")
        self.run_once("--level", "2")  # merges TASK-001: TASK-002 now clashes with main itself
        self.configure(preview_command="python -c \"import sys; sys.exit(3)\"")  # not on TASK-002's branch
        out = self.preview()[1]
        self.assertIn("apart: TASK-002 seule (conflit avec main) (.claude/worktrees/TASK-002): OK", out)
        self.assertEqual(self.report()["groups"][-1]["views"], ["preview.txt"])

    def test_rebuilt_from_scratch_once_a_delivery_is_answered(self):
        self.two_deliveries()
        self.preview()
        self.answer("V1", "Validé")
        self.run_once("--level", "2")  # merges TASK-001
        code, out = self.preview()
        self.assertIn("preview: main + TASK-002", out)
        self.assertEqual(self.shown("_preview", "preview.txt"), "TASK-001.txt TASK-002.txt")

    def test_install_runs_before_the_preview(self):
        self.setup_preview(command="python -c \"import os,sys; sys.exit(not os.path.exists('installed.txt'))\"")
        self.configure(install_command="python -c \"open('installed.txt', 'w').write('x')\"")
        self.task("001", human=True)
        self.commit()
        self.run_once("--level", "2")
        self.assertEqual(self.preview()[0], 0)

    def test_without_preview_command(self):
        self.task("001", human=True)
        self.commit()
        self.run_once("--level", "2")
        code, out = self.preview()
        self.assertEqual(code, 1)
        self.assertIn("TASK-001: .claude/worktrees/TASK-001", out)

    def test_nothing_waits(self):
        self.setup_preview()
        self.assertEqual(self.preview(), (0, "preview: no delivery waits for a validation\n"))


class Page(Preview):
    """The validation page, served from a thread on a free port."""

    def start(self):
        self.srv = agentic_serve.Server(self.root, 0)
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.port = self.srv.server_address[1]
        self.configure(preview_port=self.port)

    def tearDown(self):
        if getattr(self, "srv", None):
            self.srv.shutdown()
            self.srv.server_close()
        super().tearDown()

    def get(self, path):
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{self.port}{path}", timeout=5) as r:
                return r.status, r.read().decode("utf-8")
        except urllib.error.HTTPError as e:
            return e.code, ""

    def test_one_page_with_a_tab_per_group_and_view(self):
        self.two_deliveries(mode="shared", views=["preview.txt", "other.txt"])
        self.preview()
        self.start()
        _, body = self.get("/")
        for tab in ("common-0", "common-1", "TASK-002-0", "TASK-002-1"):
            self.assertIn(f'data-tab="{tab}"', body)
        self.assertIn('src="/view/common/preview.txt"', body)
        self.assertIn("TASK-002 seule (conflit avec l&#x27;aperçu commun) · other.txt", body)
        self.assertIn("<b>V1</b>", body)
        self.assertEqual(self.get("/view/common/preview.txt"), (200, "TASK-001.txt"))
        self.assertEqual(self.get("/view/TASK-002/preview.txt"), (200, "TASK-002.txt"))
        self.assertEqual(self.get("/view/common/../../../.git/config")[0], 404)
        self.assertEqual(self.get("/view/nope/preview.txt")[0], 404)

    def test_serving_starts_no_process(self):
        self.two_deliveries()
        self.preview()
        self.start()
        from unittest import mock
        with mock.patch("subprocess.Popen", side_effect=AssertionError("a process was started")):
            for path in ("/", "/agentic/version", "/agentic/ping", "/view/common/preview.txt"):
                self.assertEqual(self.get(path)[0], 200, path)

    def test_an_open_tab_is_reused_and_reloads(self):
        self.two_deliveries()
        self.preview()
        self.start()
        cfg = agentic.load_config(self.root)
        opened = []
        url, first = agentic_serve.show(self.root, cfg, opener=opened.append)
        self.assertTrue(first)
        before = self.get("/agentic/version")[1]  # the tab polls
        url, again = agentic_serve.show(self.root, cfg, opener=opened.append)
        self.assertFalse(again)
        self.assertEqual(opened, [url])
        os.utime(os.path.join(agentic_run.runner_dir(self.root), "preview.json"), (1, 1))
        self.assertNotEqual(self.get("/agentic/version")[1], before)  # so the tab reloads

    def test_a_real_detached_server_starts_and_stops(self):
        self.two_deliveries()
        self.preview()
        free = agentic_serve.Server(self.root, 0)
        port = free.server_address[1]
        free.server_close()
        self.configure(preview_port=port)
        url, opened = agentic_serve.show(self.root, agentic.load_config(self.root), opener=lambda u: None)
        self.port = port
        try:
            self.assertEqual(self.get("/agentic/ping")[0], 200)
            self.assertIn("main + TASK-001, TASK-002", self.get("/")[1])
        finally:
            urllib.request.urlopen(urllib.request.Request(f"{url}agentic/stop", method="POST"), timeout=5)


class LookAt(unittest.TestCase):
    def test_reads_the_block_in_livre_only(self):
        text = ("## Contexte\n- AC1 : pas ici\n\n## Livré\n\n### Vérification\n- AC1 · auto\n\n"
                "### À regarder\n- AC2 : carte en haut\n- AC3 — le menu Vue\n\n## Revue\n")
        self.assertEqual(agentic_run.look_at(text), {"AC2": "carte en haut", "AC3": "le menu Vue"})
        self.assertEqual(agentic_run.look_at("## Livré\n"), {})


if __name__ == "__main__":
    unittest.main()
