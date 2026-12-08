"""Several people on one repository: claims are pushed, git arbitrates between runners."""
import io
import os
import shutil
import tempfile
import time
from contextlib import redirect_stdout

from test_runner import FAKE, RunnerTest, agentic, agentic_run, git


class Shared(RunnerTest):
    """self.root is Ann's clone; self.bea is Bea's; both push to a bare repository."""

    def setUp(self):
        super().setUp()
        self.hub = os.path.realpath(tempfile.mkdtemp())
        git(self.hub, "init", "-q", "--bare", "-b", "main")
        self.configure(shared_remote="origin")
        git(self.root, "remote", "add", "origin", self.hub)
        self.task("001", mode="block")
        self.task("002", mode="block")
        self.commit()
        git(self.root, "push", "-q", "origin", "main")
        self.bea = os.path.realpath(tempfile.mkdtemp())
        git(self.bea, "clone", "-q", self.hub, ".")
        git(self.bea, "config", "user.email", "bea@example.invalid")
        git(self.bea, "config", "user.name", "Bea")

    def tearDown(self):
        git(self.bea, "worktree", "prune")
        shutil.rmtree(self.bea, ignore_errors=True)
        shutil.rmtree(self.hub, ignore_errors=True)
        super().tearDown()

    def runner(self, root, only=None):
        r = agentic_run.Runner(root, agentic.load_config(root), ["--once"], claude_cmd=FAKE)
        if only:  # this person takes only these tasks, leaving the others to the next one
            pick = r.pick
            r.pick = lambda tasks, queue: pick([t for t in tasks if t.id in only], queue)
        return r

    def run_in(self, root, runner=None):
        if runner is None and root == self.root:
            runner = self.runner(root, only={"TASK-001"})
        buf = io.StringIO()
        with redirect_stdout(buf):
            (runner or self.runner(root)).run()
        self.out = buf.getvalue()
        return agentic_run.load_state(root)["tasks"]

    def on_hub(self, rel):
        return git(self.hub, "show", f"main:{rel}")

    def test_a_claim_is_pushed_with_its_owner(self):
        tasks = self.run_in(self.root)
        self.assertEqual(sorted(tasks), ["TASK-001"])
        hub = self.on_hub("tasks/TASK-001-x.md")
        self.assertIn("state: in-progress", hub)
        self.assertIn("owner: Test", hub)
        self.assertIn("Start TASK-001", git(self.hub, "log", "--format=%s", "main"))
        self.assertEqual(git(self.hub, "rev-parse", "main"), git(self.root, "rev-parse", "main"))

    def test_the_other_runner_takes_the_next_task(self):
        self.run_in(self.root)
        tasks = self.run_in(self.bea)  # Bea's clone is behind: the runner catches up first
        self.assertEqual(sorted(tasks), ["TASK-002"])
        self.assertIn("owner: Test", self.on_hub("tasks/TASK-001-x.md"))
        self.assertIn("owner: Bea", self.on_hub("tasks/TASK-002-x.md"))

    def test_a_task_claimed_in_between_is_left(self):
        self.run_in(self.root)
        late = self.runner(self.bea)
        late.fetched_at = time.time()  # no catching up: Bea still sees TASK-001 ready
        tasks = self.run_in(self.bea, late)
        self.assertEqual(sorted(tasks), ["TASK-002"])
        self.assertIn("TASK-001  non prise : TASK-001: state is 'in-progress'", self.out)

    def test_a_rejected_push_is_redone_on_top(self):
        original = agentic_run.cli

        def racing(cwd, *args):
            if args[:1] == ("start",) and not racing.done:  # Bea publishes right after our fetch
                racing.done = True
                with open(os.path.join(self.bea, "note.txt"), "w") as f:
                    f.write("x")
                git(self.bea, "add", "note.txt")
                git(self.bea, "commit", "-q", "-m", "Bea's note")
                git(self.bea, "push", "-q", "origin", "main")
            return original(cwd, *args)

        racing.done = False
        agentic_run.cli = racing
        try:
            tasks = self.run_in(self.root)
        finally:
            agentic_run.cli = original
        self.assertEqual(sorted(tasks), ["TASK-001"])
        log = git(self.hub, "log", "--format=%s", "main")
        self.assertIn("Start TASK-001", log)
        self.assertIn("Bea's note", log)
        self.assertTrue(os.path.exists(os.path.join(self.root, "note.txt")))

    def test_an_unreachable_remote_is_no_refusal(self):
        git(self.root, "remote", "set-url", "origin", os.path.join(self.hub, "missing"))
        runner = self.runner(self.root)
        tasks = self.run_in(self.root, runner)
        self.assertEqual(tasks, {})
        self.assertIn("unreachable", self.out)
        self.assertEqual(runner.refused, {})

    def test_start_by_hand_checks_the_remote(self):
        self.run_in(self.root)
        os.environ["CLAUDE_PROJECT_DIR"] = self.bea
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = agentic.main(["start", "TASK-001"])
        self.assertEqual(code, 1)
        self.assertIn("on origin/main its state is 'in-progress', taken by Test", buf.getvalue())
        self.assertIn("origin/main has commits you lack: git pull --ff-only origin main first", buf.getvalue())
        git(self.bea, "pull", "-q", "--ff-only", "origin", "main")
        with redirect_stdout(buf):
            code = agentic.main(["start", "TASK-002"])
        self.assertEqual(code, 0, buf.getvalue())
        self.assertIn("git push origin main", buf.getvalue())
        with open(os.path.join(self.bea, "tasks", "TASK-002-x.md"), encoding="utf-8") as f:
            self.assertIn("owner: Bea", f.read())


if __name__ == "__main__":
    import unittest
    unittest.main()
