"""hooks/run picks the Python of the platform: Windows has python, Kubuntu only python3."""
import os
import shutil
import stat
import subprocess
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RUN = os.path.join(ROOT, "hooks", "run")
SH = shutil.which("sh")


@unittest.skipUnless(SH, "no sh on this machine")
class Run(unittest.TestCase):
    def setUp(self):
        self.bin = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.bin, ignore_errors=True)

    def fake(self, name):
        path = os.path.join(self.bin, name)
        with open(path, "w", newline="\n") as f:
            f.write(f'#!/bin/sh\necho "{name} $*"\n')
        os.chmod(path, os.stat(path).st_mode | stat.S_IEXEC)

    def run_with(self, windows):
        env = {k: v for k, v in os.environ.items() if k.upper() != "WINDIR"}
        env["PATH"] = self.bin  # only the fakes: command -v and exec are built into sh
        if windows:
            env["WINDIR"] = "C:\Windows"
        out = subprocess.run([SH, RUN, "hook.py", "--x"], env=env, capture_output=True, text=True)
        return out.stdout.strip()

    def test_python3_outside_windows(self):
        self.fake("python3")
        self.fake("python")
        self.assertEqual(self.run_with(windows=False), "python3 hook.py --x")

    def test_python_on_windows(self):
        self.fake("python3")
        self.fake("python")
        self.assertEqual(self.run_with(windows=True), "python hook.py --x")

    def test_python_when_there_is_no_python3(self):
        self.fake("python")
        self.assertEqual(self.run_with(windows=False), "python hook.py --x")

    def test_every_hook_goes_through_it(self):
        with open(os.path.join(ROOT, "hooks", "hooks.json"), encoding="utf-8") as f:
            text = f.read()
        self.assertNotIn('"python ', text)
        self.assertEqual(text.count('hooks/run\\"'), text.count('"command": '))


if __name__ == "__main__":
    unittest.main()
