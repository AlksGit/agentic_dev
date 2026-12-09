"""find_gh: gh is found even when the editor started before it was installed."""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))
import agentic as core  # noqa: E402


class FindGh(unittest.TestCase):
    def test_on_the_path(self):
        d = tempfile.mkdtemp()
        name = "gh.exe" if os.name == "nt" else "gh"
        exe = os.path.join(d, name)
        with open(exe, "w") as f:
            f.write("")
        os.chmod(exe, 0o755)
        env = {"PATH": d, "PATHEXT": ".EXE"}
        self.assertEqual(os.path.normcase(core.find_gh(env)), os.path.normcase(exe))

    @unittest.skipUnless(os.name == "nt", "Windows install folders")
    def test_in_program_files_when_missing_from_path(self):
        base = tempfile.mkdtemp()
        os.makedirs(os.path.join(base, "GitHub CLI"))
        exe = os.path.join(base, "GitHub CLI", "gh.exe")
        open(exe, "w").close()
        self.assertEqual(core.find_gh({"PATH": tempfile.mkdtemp(), "ProgramFiles": base}), exe)

    @unittest.skipUnless(os.name == "nt", "Windows install folders")
    def test_per_user_install(self):
        local = tempfile.mkdtemp()
        os.makedirs(os.path.join(local, "Programs", "GitHub CLI"))
        exe = os.path.join(local, "Programs", "GitHub CLI", "gh.exe")
        open(exe, "w").close()
        self.assertEqual(core.find_gh({"PATH": tempfile.mkdtemp(), "LOCALAPPDATA": local}), exe)

    def test_nothing_found_gives_the_bare_name(self):
        self.assertEqual(core.find_gh({"PATH": tempfile.mkdtemp()}), "gh")


if __name__ == "__main__":
    unittest.main()
