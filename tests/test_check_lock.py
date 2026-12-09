"""One verification at a time per project: suites that share a resource fail for nothing otherwise."""
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))

import agentic_work as work  # noqa: E402


class Lock(unittest.TestCase):
    def setUp(self):
        self.root = os.path.realpath(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.root, ignore_errors=True)
        subprocess.run(["git", "init", "-q", self.root], capture_output=True)
        subprocess.run(["git", "-c", "user.name=T", "-c", "user.email=t@example.invalid", "commit", "-q",
                        "--allow-empty", "-m", "x"], cwd=self.root, capture_output=True)
        self.wt = os.path.join(self.root, "wt")
        subprocess.run(["git", "worktree", "add", "-q", "--detach", self.wt], cwd=self.root, capture_output=True)

    def test_two_worktrees_take_turns(self):
        said, order = [], []

        def second():
            with work.CheckLock(self.wt, wait=0.05, say=said.append):
                order.append("second")

        with work.CheckLock(self.root, wait=0.05):
            t = threading.Thread(target=second)
            t.start()
            time.sleep(0.4)
            order.append("first")
        t.join(5)
        self.assertEqual(order, ["first", "second"])
        self.assertEqual(len(said), 1)
        self.assertIn("another verification", said[0])

    def test_released_after_an_error(self):
        lock = work.CheckLock(self.root)
        with self.assertRaises(RuntimeError):
            with lock:
                raise RuntimeError
        self.assertFalse(os.path.exists(lock.path))

    def test_a_dead_holder_is_taken_over(self):
        lock = work.CheckLock(self.root, wait=0.05)
        os.makedirs(os.path.dirname(lock.path), exist_ok=True)
        dead = subprocess.Popen([sys.executable, "-c", "pass"])
        dead.wait()
        with open(lock.path, "w") as f:
            f.write(f"{dead.pid} {time.time()}")
        started = time.time()
        with lock:
            pass
        self.assertLess(time.time() - started, 2)

    def test_pid_alive(self):
        self.assertTrue(work.pid_alive(os.getpid()))
        self.assertFalse(work.pid_alive(0))


if __name__ == "__main__":
    unittest.main()
