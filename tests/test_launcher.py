"""install-cli and the standalone launcher it puts on PATH."""
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))

import agentic_install  # noqa: E402
import agentic_launcher  # noqa: E402


def fake_plugin(path, version):
    os.makedirs(os.path.join(path, ".claude-plugin"))
    os.makedirs(os.path.join(path, "scripts"))
    with open(os.path.join(path, ".claude-plugin", "plugin.json"), "w") as f:
        json.dump({"name": "agentic", "version": version}, f)
    with open(os.path.join(path, "scripts", "agentic.py"), "w") as f:
        f.write("import sys\nprint('ran', *sys.argv[1:])\n")


class Resolve(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.bin = os.path.join(self.tmp, "bin")
        os.makedirs(self.bin)
        self.config = os.path.join(self.tmp, "claude")
        self.env = {"CLAUDE_CONFIG_DIR": self.config}

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_newest_installed_copy_whatever_the_layout(self):
        old = os.path.join(self.config, "plugins", "cache", "agentic", "agentic", "0.1.0")
        new = os.path.join(self.config, "plugins", "cache", "agentic", "agentic", "0.10.0")
        fake_plugin(old, "0.1.0")
        fake_plugin(new, "0.10.0")
        fake_plugin(os.path.join(self.config, "plugins", "other"), "9.0.0")
        with open(os.path.join(self.config, "plugins", "other", ".claude-plugin", "plugin.json"), "w") as f:
            json.dump({"name": "something-else", "version": "9.0.0"}, f)
        self.assertEqual(agentic_launcher.resolve(self.bin, self.env), new)

    def test_recorded_plugin_first_while_it_exists(self):
        clone = os.path.join(self.tmp, "clone")
        fake_plugin(clone, "0.0.1")
        fake_plugin(os.path.join(self.config, "plugins", "cache", "x"), "5.0.0")
        with open(os.path.join(self.bin, agentic_launcher.POINTER), "w") as f:
            f.write(clone + "\n")
        self.assertEqual(agentic_launcher.resolve(self.bin, self.env), clone)
        shutil.rmtree(clone)  # an update replaced it: fall back to the installed copy
        self.assertTrue(agentic_launcher.resolve(self.bin, self.env).endswith("x"))

    def test_environment_wins(self):
        clone = os.path.join(self.tmp, "clone")
        fake_plugin(clone, "0.0.1")
        fake_plugin(os.path.join(self.config, "plugins", "cache", "x"), "5.0.0")
        self.assertEqual(agentic_launcher.resolve(self.bin, dict(self.env, AGENTIC_PLUGIN_DIR=clone)), clone)

    def test_nothing_found(self):
        self.assertIsNone(agentic_launcher.resolve(self.bin, self.env))


class Install(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def install(self, *args):
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = agentic_install.main(["--dir", self.tmp, "--no-path", *args])
        return code, buf.getvalue()

    def test_writes_the_command_and_it_runs_this_plugin(self):
        code, out = self.install()
        self.assertEqual(code, 0, out)
        self.assertTrue(os.path.isfile(os.path.join(self.tmp, "agentic")))
        if os.name == "nt":
            with open(os.path.join(self.tmp, "agentic.cmd"), encoding="utf-8") as f:
                self.assertIn("agentic_launcher.py", f.read())
        launcher = os.path.join(self.tmp, "agentic_launcher.py")
        env = {k: v for k, v in os.environ.items() if k != "AGENTIC_PLUGIN_DIR"}
        env["PYTHONIOENCODING"] = "utf-8"
        where = subprocess.run([sys.executable, launcher, "--where"], capture_output=True, text=True, env=env)
        self.assertEqual(os.path.normcase(where.stdout.strip()), os.path.normcase(ROOT))
        helped = subprocess.run([sys.executable, launcher, "help"], capture_output=True, text=True,
                                encoding="utf-8", env=env)
        self.assertIn("agentic run", helped.stdout)

    @unittest.skipUnless(agentic_install.powershell_runs_scripts(), "PowerShell scripts allowed here")
    def test_powershell_runs_its_own_script(self):
        self.install()
        script = os.path.join(self.tmp, "agentic.ps1")
        env = {k: v for k, v in os.environ.items() if k != "AGENTIC_PLUGIN_DIR"}
        out = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-File", script, "--where"],
                             capture_output=True, text=True, env=env)
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertEqual(os.path.normcase(out.stdout.strip()), os.path.normcase(ROOT))

    def test_no_powershell_script_where_scripts_are_refused(self):
        self.assertNotIn("agentic.ps1", agentic_install.wrappers(sys.executable, powershell=False))

    def test_dry_run_writes_nothing(self):
        _, out = self.install("--dry-run")
        self.assertIn("would write", out)
        self.assertEqual(os.listdir(self.tmp), [])

    def test_check(self):
        with redirect_stdout(io.StringIO()):
            self.assertEqual(agentic_install.check(self.tmp), 1)
        self.install()
        path = os.environ["PATH"]
        os.environ["PATH"] = self.tmp + os.pathsep + path
        try:
            with redirect_stdout(io.StringIO()):
                self.assertEqual(agentic_install.check(self.tmp), 0)
        finally:
            os.environ["PATH"] = path

    def test_on_path(self):
        self.assertTrue(agentic_install.on_path(self.tmp, os.pathsep.join(["x", self.tmp + os.sep])))
        self.assertFalse(agentic_install.on_path(self.tmp, "x"))

    @unittest.skipUnless(os.name == "nt", "Windows shells")
    def test_tells_how_in_each_windows_shell(self):
        text = agentic_install.this_terminal(r"C:\u\.local\bin")
        self.assertIn(r'$env:Path += ";C:\u\.local\bin"', text)
        self.assertIn(r"set PATH=%PATH%;C:\u\.local\bin", text)
        self.assertIn("cygpath -u", text)


if __name__ == "__main__":
    unittest.main()
