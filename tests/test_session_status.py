"""SessionStart hook: the status of an agentic project, and the plugin's news."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "hooks"))

import session_status as h  # noqa: E402

CHANGELOG = """# Changelog
## 1.3.0
Trois.
## 1.2.0
Deux,
sur deux lignes.
## 1.1.0
Un.
"""


class News(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.log = os.path.join(self.dir, "CHANGELOG.md")
        with open(self.log, "w", encoding="utf-8") as f:
            f.write(CHANGELOG)

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def test_sections_between_two_versions_newest_first(self):
        self.assertEqual(h.changelog_since("1.1.0", "1.3.0", self.log),
                         ["agentic 1.3.0 : Trois.", "agentic 1.2.0 : Deux, sur deux lignes."])

    def test_nothing_when_up_to_date_or_no_file(self):
        self.assertEqual(h.changelog_since("1.3.0", "1.3.0", self.log), [])
        self.assertEqual(h.changelog_since("1.0.0", "1.3.0", os.path.join(self.dir, "none")), [])

    def test_version_order_is_numeric(self):
        self.assertLess(h.key("1.9.0"), h.key("1.10.0"))

    def test_first_session_is_silent_then_an_update_is_told_once(self):
        project = os.path.join(self.dir, "p")
        self.assertEqual(h.news(project, self.dir), [])
        mark = os.path.join(self.dir, "seen", os.listdir(os.path.join(self.dir, "seen"))[0])
        with open(mark, "w", encoding="utf-8") as f:
            f.write("0.0.1")
        self.assertTrue(h.news(project, self.dir)[0].startswith(f"agentic {h.plugin_version()} : "))
        self.assertEqual(h.news(project, self.dir), [])

    def test_no_data_folder_no_news(self):
        self.assertEqual(h.news(self.dir, ""), [])


class EndToEnd(unittest.TestCase):
    def setUp(self):
        self.project = tempfile.mkdtemp()
        subprocess.run(["git", "init", "-q", "-b", "main", self.project], capture_output=True)
        os.makedirs(os.path.join(self.project, ".claude"))
        os.makedirs(os.path.join(self.project, "tasks"))
        with open(os.path.join(self.project, ".claude", "agentic.json"), "w") as f:
            f.write('{"integration_branch": "main", "tasks_dir": "tasks"}')

    def tearDown(self):
        shutil.rmtree(self.project, ignore_errors=True)

    def run_hook(self, source="startup", **env):
        payload = {"hook_event_name": "SessionStart", "source": source, "cwd": self.project}
        e = {k: v for k, v in os.environ.items() if k not in ("CLAUDE_PROJECT_DIR", "AGENTIC_RUNNER")}
        e.update(env, CLAUDE_PLUGIN_DATA=os.path.join(self.project, ".data"))
        return subprocess.run([sys.executable, os.path.join(ROOT, "hooks", "session_status.py")],
                              input=json.dumps(payload), capture_output=True, text=True,
                              encoding="utf-8", timeout=60, env=e)

    def test_status_goes_to_context_and_to_the_user(self):
        r = self.run_hook()
        self.assertEqual(r.returncode, 0, r.stderr)
        out = json.loads(r.stdout)
        context = out["hookSpecificOutput"]["additionalContext"]
        self.assertIn("Maintenant : /agentic:pm", context)
        self.assertEqual(out["systemMessage"], context)

    def test_after_compaction_only_the_context(self):
        out = json.loads(self.run_hook("compact").stdout)
        self.assertNotIn("systemMessage", out)

    def test_quiet_in_runner_sessions_and_other_projects(self):
        self.assertEqual(self.run_hook(AGENTIC_RUNNER="1").stdout, "")
        os.remove(os.path.join(self.project, ".claude", "agentic.json"))
        self.assertEqual(self.run_hook().stdout, "")

    def test_a_broken_project_does_not_stop_the_session(self):
        with open(os.path.join(self.project, ".claude", "agentic.json"), "w") as f:
            f.write("{not json")
        r = self.run_hook()
        self.assertEqual((r.returncode, r.stdout), (0, ""))


if __name__ == "__main__":
    unittest.main()
