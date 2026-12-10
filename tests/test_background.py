"""Checks and sessions run below normal priority, with the project's .venv first on the PATH."""
import os
import shutil
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))
import agentic_work as work  # noqa: E402


class ChildEnv(unittest.TestCase):
    def setUp(self):
        self.root = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.root, ignore_errors=True)

    def test_venv_comes_first_even_before_it_exists(self):
        env = work.child_env(self.root, {"PATH": "elsewhere"})
        self.assertEqual(env["PATH"].split(os.pathsep), [work.venv_bin(self.root), "elsewhere"])
        self.assertNotIn("VIRTUAL_ENV", env)

    def test_an_existing_venv_is_announced(self):
        os.makedirs(work.venv_bin(self.root))
        env = work.child_env(self.root, {"PATH": ""})
        self.assertEqual(env["VIRTUAL_ENV"], os.path.join(self.root, ".venv"))

    def test_a_check_finds_the_venv_commands(self):
        folder = work.venv_bin(self.root)
        os.makedirs(folder)
        if os.name == "nt":
            with open(os.path.join(folder, "venvtool.cmd"), "w") as f:
                f.write("@echo from-the-venv\n")
        else:
            path = os.path.join(folder, "venvtool")
            with open(path, "w") as f:
                f.write("#!/bin/sh\necho from-the-venv\n")
            os.chmod(path, 0o755)
        code, lines = work.run_shell("venvtool", self.root)
        self.assertEqual((code, lines[-1]), (0, "from-the-venv"))


class Priority(unittest.TestCase):
    def test_children_run_below_normal(self):
        opts = work.background({"start_new_session": True})
        self.assertTrue(opts["start_new_session"])
        if os.name == "nt":
            self.assertTrue(opts["creationflags"] & work.BELOW_NORMAL)
        else:
            self.assertTrue(callable(opts["preexec_fn"]))

    @unittest.skipUnless(os.name == "nt", "Windows priority classes")
    def test_a_check_really_runs_below_normal(self):
        cmd = ('powershell -NoProfile -Command "(Get-Process -Id '
               '(Get-CimInstance Win32_Process -Filter \\"ProcessId=$PID\\").ParentProcessId).PriorityClass"')
        code, lines = work.run_shell(cmd, tempfile.gettempdir())
        self.assertEqual((code, lines[-1].strip()), (0, "BelowNormal"))


if __name__ == "__main__":
    unittest.main()
