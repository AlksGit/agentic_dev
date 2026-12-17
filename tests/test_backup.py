import io
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
sys.path.insert(0, os.path.join(ROOT, "hooks"))

import agentic  # noqa: E402
import agentic_backup as saved  # noqa: E402
import guard_git  # noqa: E402

BINARY = bytes(range(256)) + b"\r\nmixed\n"


class Backup(unittest.TestCase):
    """The project before, a migration, the way back: every byte is the same."""

    def setUp(self):
        self.root = os.path.realpath(tempfile.mkdtemp())
        self.cwd = os.getcwd()
        os.chdir(self.root)
        self.git("init", "-q", "-b", "dev")
        self.git("config", "user.name", "T")
        self.git("config", "user.email", "t@example.com")
        self.git("config", "core.autocrlf", "false")
        self.write(".gitignore", b"CLAUDE.local.md\n.env\nnotes/\nbuild/\n.claude/settings.local.json\n")
        self.write("CLAUDE.md", "# Projet\n\nrègle é\n".encode())
        self.write(".claude/commands/agents/dev.md", b"# Dev\r\n- rule\r\n")
        self.write("BACKLOG.md", b"- T-1\n")
        self.git("add", ".gitignore", "CLAUDE.md", ".claude/commands/agents/dev.md", "BACKLOG.md")
        self.git("commit", "-qm", "old system")
        self.git("branch", "fix/old-work")
        self.write("CLAUDE.local.md", BINARY)
        self.write("notes/é à.md", b"note\n")
        self.write(".claude/settings.local.json", b"{}\n")
        self.write(".env", b"KEY=1\n")
        self.write("build/out.bin", b"generated")
        self.before = self.snapshot()

    def tearDown(self):
        os.chdir(self.cwd)
        shutil.rmtree(self.root, ignore_errors=True)

    def write(self, rel, data):
        path = os.path.join(self.root, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as f:
            f.write(data)

    def git(self, *args):
        return subprocess.run(["git", *args], cwd=self.root, capture_output=True, text=True, check=True).stdout

    def snapshot(self):
        """Every file's bytes, the folders, the branches, HEAD, the index and git's config."""
        files, folders = {}, set()
        for folder, dirs, found in os.walk(self.root):
            dirs[:] = [d for d in dirs if d not in (".git", ".agentic-migration")]
            folders.add(os.path.relpath(folder, self.root))
            for name in found:
                with open(os.path.join(folder, name), "rb") as f:
                    files[os.path.relpath(os.path.join(folder, name), self.root)] = f.read()
        with open(os.path.join(self.root, ".git", "config"), "rb") as f:
            config = f.read()
        return {"files": files, "folders": folders, "heads": saved.heads(self.root), "head": saved.head(self.root),
                "index": self.git("ls-files", "-s"), "config": config}

    def cli(self, *args):
        buf = io.StringIO()
        with redirect_stdout(buf):
            try:
                code = agentic.main(["migration", *args])
            except SystemExit as e:
                return 1, buf.getvalue() + str(e)
        return code, buf.getvalue()

    def assertBack(self):
        code, out = self.cli("restore", "--yes")
        self.assertEqual(code, 0, out)
        after = self.snapshot()
        for key in self.before:
            self.assertEqual(after[key], self.before[key], key)

    def migrate_direct(self):
        self.git("checkout", "-qb", "chore/migrate-agentic")
        self.git("mv", "BACKLOG.md", "done.md")
        self.git("rm", "-q", ".claude/commands/agents/dev.md")
        self.write("CLAUDE.md", b"new\n")
        self.write(".claude/agentic.json", b'{"tasks_dir": "tasks", "decisions_log": "log.md"}')
        self.write("tasks/QUEUE.md", b"# File\n")
        self.git("add", "CLAUDE.md", ".claude/agentic.json", "tasks/QUEUE.md")
        self.git("commit", "-qm", "migrate")
        self.git("checkout", "-q", "dev")
        self.git("merge", "-q", "--no-ff", "-m", "merge", "chore/migrate-agentic")
        self.git("branch", "-m", "fix/old-work", "feat/task-001-old")

    def test_direct_migration_merged_then_undone(self):
        self.assertEqual(self.cli("start")[0], 0)
        self.migrate_direct()
        done = self.git("rev-parse", "dev").strip()
        self.write("CLAUDE.local.md", b"changed")
        os.remove(os.path.join(self.root, "notes", "é à.md"))
        code, out = self.cli("restore")  # shows, changes nothing
        self.assertEqual(code, 0)
        self.assertIn("--yes", out)
        self.assertEqual(self.git("rev-parse", "dev").strip(), done)
        self.assertBack()
        kept = self.git("for-each-ref", "--format=%(objectname) %(refname)", "refs/agentic")
        self.assertRegex(kept, rf"{done} refs/agentic/[\d-]+/apres/dev")
        self.assertIn("/apres/feat/task-001-old", kept)
        self.assertIn("rien à faire", self.cli("restore")[1])

    def test_features_migration_undone_without_any_commit(self):
        self.cli("start")
        self.write("CLAUDE.md", b"rules moved\n")  # tracked, changed, never committed
        self.write(".claude/agentic.json", b'{"tasks_dir": ".claude/agentic/tasks"}')
        self.write(".claude/agentic/tasks/TASK-001-x.md", b"work\n")
        with open(os.path.join(self.root, ".git", "info", "exclude"), "ab") as f:
            f.write(b".claude/\nCLAUDE.md\n")
        self.git("rm", "-q", "--cached", "BACKLOG.md")  # on disk, out of git
        self.write("BACKLOG.md", b"edited since\n")
        self.git("config", "branch.dev.remote", "origin")
        self.assertBack()
        with open(os.path.join(self.root, ".git", "info", "exclude")) as f:
            self.assertNotIn("CLAUDE.md", f.read())
        kept = [os.path.join(d, n) for d, _, found in os.walk(".agentic-migration") for n in found if "apres-" in d]
        for name in ("TASK-001-x.md", "BACKLOG.md", "CLAUDE.md"):  # nothing done since is lost
            self.assertTrue(any(k.endswith(name) for k in kept), name)

    def test_unrelated_new_files_stay(self):
        self.cli("start")
        self.write("recording.csv", b"1,2\n")
        self.write("CLAUDE.local.md", b"changed")
        code, out = self.cli("restore", "--yes")
        self.assertEqual(code, 0, out)
        self.assertIn("recording.csv", out)
        self.assertTrue(os.path.exists(os.path.join(self.root, "recording.csv")))

    def test_secrets_and_big_files_are_named_not_copied(self):
        self.write("notes/big.dat", b"0" * (saved.MAX_COPY + 1))
        out = self.cli("start")[1]
        self.assertIn("(secret) : .env", out)
        self.assertIn("(gros fichier) : notes/big.dat", out)
        self.assertFalse(os.path.exists(os.path.join(saved.paths(self.root), "fichiers", ".env")))
        self.write(".env", b"KEY=22\n")
        self.assertIn("ATTENTION", self.cli("restore")[1])

    def test_refuses_what_it_cannot_put_back(self):
        self.write("CLAUDE.md", b"half done\n")
        code, out = self.cli("start")
        self.assertEqual(code, 1)
        self.assertIn("CLAUDE.md", out)
        self.assertEqual(self.cli("restore")[0], 1)  # no backup

    def test_a_branch_open_in_another_worktree_stops_the_way_back(self):
        self.cli("start")
        other = self.root + "-wt"
        self.addCleanup(shutil.rmtree, other, True)
        self.git("worktree", "add", "-q", "-b", "feat/new", other)
        code, out = self.cli("restore", "--yes")
        self.assertEqual(code, 1)
        self.assertIn("feat/new", out)
        self.assertIn("refs/heads/feat/new", saved.heads(self.root))

    def test_the_first_backup_holds_once_agentic_is_installed(self):
        self.cli("start")
        first = saved.load(self.root)
        self.cli("start")
        self.assertEqual(saved.load(self.root), first)
        self.write("notes/b.md", b"before installing\n")
        self.cli("start")
        self.assertIn("notes/b.md", saved.load(self.root)["files"])
        self.migrate_direct()
        self.cli("start")
        self.assertEqual(saved.load(self.root)["head"], first["head"])

    def test_the_guard_asks_before_the_way_back(self):
        for command, want in (("agentic migration restore --yes", "ask"), ("agentic migration restore", "allow"),
                              ("python scripts/agentic.py migration restore --yes", "ask")):
            self.assertEqual(guard_git.evaluate(command, "x", ("dev",))[0], want, command)


if __name__ == "__main__":
    unittest.main()
