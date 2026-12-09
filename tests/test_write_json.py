"""write_json survives a reader that holds the file for a moment (Windows refuses the rename)."""
import json
import os
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))
import agentic as core  # noqa: E402

REAL = os.replace


def busy(times):
    calls = {"n": 0}

    def replace(src, dst):
        calls["n"] += 1
        if calls["n"] <= times:
            raise PermissionError(5, "Access is denied")
        return REAL(src, dst)
    return replace


class WriteJson(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.path = os.path.join(self.dir, "state.json")

    def test_writes_and_replaces(self):
        self.assertTrue(core.write_json(self.path, {"a": 1}))
        self.assertTrue(core.write_json(self.path, {"a": 2}))
        with open(self.path, encoding="utf-8") as f:
            self.assertEqual(json.load(f), {"a": 2})

    def test_retries_while_a_reader_holds_the_file(self):
        with mock.patch("os.replace", side_effect=busy(3)):
            self.assertTrue(core.write_json(self.path, {"a": 3}, wait=0))
        with open(self.path, encoding="utf-8") as f:
            self.assertEqual(json.load(f), {"a": 3})

    def test_gives_up_without_raising(self):
        with mock.patch("os.replace", side_effect=busy(1000)):
            self.assertFalse(core.write_json(self.path, {"a": 4}, tries=3, wait=0))

    def test_really_held_open_on_windows(self):
        core.write_json(self.path, {"a": 5})
        with open(self.path, encoding="utf-8"):
            # Python opens with sharing that may or may not allow the rename; either way no crash.
            result = core.write_json(self.path, {"a": 6}, tries=2, wait=0)
        self.assertIn(result, (True, False))



class LoadState(unittest.TestCase):
    def test_retries_a_file_being_replaced(self):
        import agentic_run
        d = tempfile.mkdtemp()
        core.write_json(os.path.join(d, "state.json"), {"tasks": {"TASK-001": {}}})
        real_open = open
        calls = {"n": 0}

        def flaky(path, *a, **k):
            if str(path).endswith("state.json") and calls["n"] < 2:
                calls["n"] += 1
                raise PermissionError(13, "denied")
            return real_open(path, *a, **k)
        with mock.patch.object(agentic_run, "runner_dir", return_value=d), \
                mock.patch("builtins.open", side_effect=flaky):
            self.assertIn("TASK-001", agentic_run.load_state("x")["tasks"])


if __name__ == "__main__":
    unittest.main()
