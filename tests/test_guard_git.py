import json
import os
import subprocess
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "hooks"))

import guard_git as g  # noqa: E402

INTEG = ("dev",)


def decide(command, branch="feat/task-1-x"):
    return g.evaluate(command, branch, INTEG)[0]


class Deny(unittest.TestCase):
    CASES = [
        "git reset --hard",
        "git reset HEAD~1",
        "git reset",
        "git clean -fd",
        "git rebase dev",
        "git rebase -i HEAD~3",
        "git checkout -- src/a.py",
        "git checkout .",
        "git checkout -f feat/other",
        "git restore src/a.py",
        "git restore --worktree --staged src/a.py",
        "git switch --discard-changes dev",
        "git branch -D feat/old",
        "git branch -d -f feat/old",
        "git branch --delete --force feat/old",
        "git branch -f dev HEAD",
        "git stash drop",
        "git stash clear",
        "git worktree remove --force wt/task-1",
        "git add -A",
        "git add --all",
        "git add .",
        "git add -u",
        "git commit -am 'msg'",
        "git commit --all -m msg",
        "git push --force",
        "git push -f origin feat/x",
        "git push --force-with-lease origin feat/x",
        "git push origin +feat/x",
        "git push origin :feat/x",
        "git push --delete origin feat/x",
        "git push --mirror",
        "git -C ../other status",
        "git --git-dir=../other/.git log",
        "git filter-branch --tree-filter x",
        "git reflog expire --all",
        # chained, wrapped, and Windows forms
        "cd src && git reset --hard",
        "git status; git clean -f",
        "git log | head && git add .",
        "C:/Program Files/Git/bin/git.exe reset --hard",
        "& git.exe reset --hard",
        "git -c core.pager=cat reset --hard",
        "git status\ngit add -A",
        "(git add -A)",
    ]

    def test_denied(self):
        for cmd in self.CASES:
            with self.subTest(cmd=cmd):
                self.assertEqual(decide(cmd), g.DENY)


class Ask(unittest.TestCase):
    def test_push_to_integration(self):
        for cmd in ["git push origin dev", "git push origin HEAD:dev", "git push origin feat/x:refs/heads/dev",
                    "git push --all origin"]:
            with self.subTest(cmd=cmd):
                self.assertEqual(decide(cmd), g.ASK)

    def test_push_while_on_integration(self):
        self.assertEqual(decide("git push", branch="dev"), g.ASK)
        self.assertEqual(decide("git push origin HEAD", branch="dev"), g.ASK)

    def test_merge_into_integration(self):
        self.assertEqual(decide("git merge --no-ff feat/task-1-x", branch="dev"), g.ASK)

    def test_deny_wins_over_ask(self):
        self.assertEqual(decide("git push origin dev && git reset --hard"), g.DENY)


class Allow(unittest.TestCase):
    CASES = [
        "git status",
        "git log --oneline -5",
        "git diff HEAD~1",
        "git fetch origin",
        "git checkout -b feat/task-1-x dev",
        "git checkout feat/task-2-y",
        "git switch -c fix/task-3-z",
        "git add src/a.py tests/test_a.py",
        "git restore --staged src/a.py",
        "git commit -m 'Write the CSV as UTF-8; Excel reads it'",
        'git commit -m "Stop calling git reset in the build script"',
        "git push -u origin feat/task-1-x",
        "git push origin HEAD",
        "git merge dev",
        "git stash",
        "git stash pop",
        "git branch -m feat/old-name feat/new-name",
        "git branch -d feat/merged",
        "git branch --delete feat/merged",
        "git branch --contains HEAD",
        "git worktree add wt/task-1 -b feat/task-1-x",
        "git worktree remove wt/task-1",
        "echo digit && ls",
        "python -m unittest",
    ]

    def test_allowed(self):
        for cmd in self.CASES:
            with self.subTest(cmd=cmd):
                self.assertEqual(decide(cmd), g.ALLOW)

    def test_merge_abort_on_integration(self):
        self.assertEqual(decide("git merge --abort", branch="dev"), g.ALLOW)


class Config(unittest.TestCase):
    def test_default_when_no_config(self):
        self.assertEqual(g.integration_branches(os.path.join(ROOT, "no-such-dir")), g.DEFAULT_INTEGRATION)


class EndToEnd(unittest.TestCase):
    """Run the script the way Claude Code does: JSON on stdin, in an agentic project."""

    def setUp(self):
        import tempfile
        self.project = tempfile.mkdtemp()
        subprocess.run(["git", "init", "-q", "-b", "main", self.project], capture_output=True)
        os.makedirs(os.path.join(self.project, ".claude"))
        with open(os.path.join(self.project, ".claude", "agentic.json"), "w") as f:
            f.write('{"integration_branch": "main"}')

    def tearDown(self):
        import shutil
        shutil.rmtree(self.project, ignore_errors=True)

    def run_hook(self, command, cwd=None):
        payload = {"tool_name": "Bash", "tool_input": {"command": command}, "cwd": cwd or self.project}
        env = {k: v for k, v in os.environ.items() if k != "CLAUDE_PROJECT_DIR"}
        return subprocess.run([sys.executable, os.path.join(ROOT, "hooks", "guard_git.py")],
                              input=json.dumps(payload), capture_output=True, text=True, timeout=30, env=env)

    def test_other_projects_are_left_alone(self):
        os.remove(os.path.join(self.project, ".claude", "agentic.json"))
        r = self.run_hook("git reset --hard")
        self.assertEqual((r.returncode, r.stdout, r.stderr), (0, "", ""))

    def test_a_subfolder_of_the_project_is_guarded(self):
        sub = os.path.join(self.project, "src")
        os.makedirs(sub)
        self.assertEqual(self.run_hook("git reset --hard", cwd=sub).returncode, 2)

    def test_deny_exits_2_with_reason(self):
        r = self.run_hook("git reset --hard")
        self.assertEqual(r.returncode, 2)
        self.assertIn("git revert", r.stderr)

    def test_allow_exits_0_silently(self):
        r = self.run_hook("git status")
        self.assertEqual((r.returncode, r.stdout, r.stderr), (0, "", ""))

    def test_ask_prints_permission_json(self):
        r = self.run_hook("git push origin main")
        self.assertEqual(r.returncode, 0)
        out = json.loads(r.stdout)["hookSpecificOutput"]
        self.assertEqual(out["permissionDecision"], "ask")

    def test_bad_payload_is_reported_not_blocking(self):
        r = subprocess.run([sys.executable, os.path.join(ROOT, "hooks", "guard_git.py")],
                           input="not json", capture_output=True, text=True, timeout=30)
        self.assertEqual(r.returncode, 1)
        self.assertIn("internal error", r.stderr)


if __name__ == "__main__":
    unittest.main()
