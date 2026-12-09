"""agentic publish and agentic board: the state of every project of a hub, in one place."""
import io
import json
import re
import os
import shutil
import tempfile
import threading
import urllib.error
import urllib.request
from contextlib import redirect_stdout

from test_runner import RunnerTest, agentic, git

import agentic_board  # noqa: E402
import agentic_publish  # noqa: E402


class Board(RunnerTest):
    def setUp(self):
        super().setUp()
        self.side = os.path.realpath(tempfile.mkdtemp())
        self.remote = os.path.join(self.side, "proj.git")
        os.makedirs(self.remote)
        git(self.remote, "init", "-q", "--bare", "-b", "main")
        git(self.root, "remote", "add", "origin", self.remote)
        self.configure(state_remote="origin")
        self.task("001", mode="block")
        self.task("002", mode="block")
        self.commit()
        git(self.root, "push", "-q", "origin", "main")
        self.env = {k: os.environ.get(k) for k in ("AGENTIC_CONFIG_DIR", "AGENTIC_CACHE_DIR")}
        os.environ["AGENTIC_CONFIG_DIR"] = os.path.join(self.side, "config")
        os.environ["AGENTIC_CACHE_DIR"] = os.path.join(self.side, "cache")

    def tearDown(self):
        for k, v in self.env.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        if getattr(self, "srv", None):
            self.srv.shutdown()
            self.srv.server_close()
        shutil.rmtree(self.side, ignore_errors=True)
        super().tearDown()

    def cli(self, *args):
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = agentic.main(list(args))
        return code, buf.getvalue()

    def published(self, name="state.json"):
        return git(self.remote, "show", f"agentic/state:{name}")

    # ---- publish ----------------------------------------------------------------------

    def test_off_without_a_state_remote(self):
        self.configure(state_remote="")
        self.assertEqual(self.cli("publish"), (0, "publish: off: no state_remote in .claude/agentic.json\n"))

    def test_one_commit_replaced_and_the_user_untouched(self):
        before = (git(self.root, "rev-parse", "HEAD"), git(self.root, "branch", "--list"))
        self.assertEqual(self.cli("publish")[0], 0)
        self.assertEqual(self.cli("publish")[0], 0)
        self.assertEqual(git(self.remote, "rev-list", "--count", "agentic/state"), "1")
        state = json.loads(self.published())
        self.assertEqual(state["counts"]["ready"], 2)
        self.assertEqual(state["published"]["by"], "Test")
        self.assertTrue(state["published"]["machine"])
        self.assertEqual((git(self.root, "rev-parse", "HEAD"), git(self.root, "branch", "--list")), before)
        self.assertEqual(git(self.root, "status", "--porcelain"), "")

    def test_the_runner_publishes_as_it_goes(self):
        self.run_once()
        state = json.loads(self.published())
        self.assertEqual(sorted(state["runner"]["tasks"]), ["TASK-001", "TASK-002"])
        self.assertEqual(state["tasks"][0]["path"], "tasks/TASK-001-x.md")  # not the control worktree's
        events = [json.loads(l)["type"] for l in self.published("events.jsonl").splitlines()]
        self.assertIn("task_claimed", events)
        self.assertEqual(events[-1], "runner_stop")

    def test_no_folder_of_this_machine_leaves_it(self):
        import agentic_run
        runner = agentic_run.Runner(self.root, agentic.load_config(self.root), ["--once"])
        os.makedirs(runner.dir, exist_ok=True)
        wt = os.path.join(self.root, ".claude", "worktrees", "TASK-001")
        slash = self.root.replace(os.sep, "/")
        runner.emit("tool", "TASK-001", tool="Bash", detail=f'cd "{wt}" && ls {slash}/src')
        slug = re.sub(r"[^A-Za-z0-9]", "-", self.root)  # how Claude Code names a project's folder
        with open(agentic_run.events_path(self.root), "a", encoding="utf-8") as f:  # old, raw lines
            f.write(json.dumps({"ts": "x", "type": "text", "task": None, "text": f"read {self.root}"}) + "\n")
            f.write(json.dumps({"ts": "x", "type": "text", "task": None, "text": f"log ~/.claude/projects/{slug}/a"}) + "\n")
        runner.state["tasks"]["TASK-001"] = {"status": "waiting", "note": f"journal dans {self.root}\\.git"}
        runner.save()  # the runner's notes travel in state.json
        self.cli("publish")
        lines = self.published("events.jsonl")
        state = self.published("state.json")
        parent = os.path.dirname(self.root)  # the project's name may show, never where it lives
        spellings = {parent, parent.replace("\\", "/"), json.dumps(parent)[1:-1], re.sub(r"[^A-Za-z0-9]", "-", parent)}
        for text in (lines, state):
            for spelling in spellings:
                self.assertNotIn(spelling, text)
        details = [json.loads(l).get("detail") or json.loads(l).get("text") for l in lines.splitlines()]
        self.assertIn(f'cd "<wt>{os.sep}TASK-001" && ls ./src', details)
        self.assertIn("read .", details)
        self.assertIn("log ~/.claude/projects/<project>/a", details)
        self.assertEqual(json.loads(state)["runner"]["tasks"]["TASK-001"]["note"], "journal dans .\\.git")

    # ---- the hub ------------------------------------------------------------------------

    def test_add_a_clone_list_and_remove(self):
        code, out = self.cli("board", "add", self.root)
        self.assertEqual(code, 0, out)
        self.cli("board", "add", self.remote)  # same project, by URL: replaces the line
        hub = agentic_board.read_hub("pro")
        self.assertEqual([(p["id"], p["url"]) for p in hub], [("proj", self.remote)])
        self.assertEqual(agentic_board.read_hub("perso"), [])
        self.cli("board", "add", self.root, "--hub", "perso")
        self.assertEqual(agentic_board.read_hub("perso")[0]["local"], self.root)
        self.cli("board", "remove", "proj")
        self.assertEqual(agentic_board.read_hub("pro"), [])

    def test_a_remote_project_is_read_from_its_state_branch(self):
        self.run_once()
        other = os.path.join(self.side, "empty.git")
        os.makedirs(other)
        git(other, "init", "-q", "--bare")
        agentic_board.write_hub("pro", [{"url": self.remote, "local": ""}, {"url": other, "local": ""}])
        hub = agentic_board.Hub("pro")
        hub.refresh()
        first, second = (hub.summary(p) for p in hub.projects())
        self.assertEqual(first["source"], "remote")
        self.assertEqual(first["counts"]["in-progress"], 2)
        self.assertEqual(first["pending"], 2)  # each task asked its D question
        self.assertFalse(first["runner"]["running"])  # stopped
        self.assertEqual(first["published"]["by"], "Test")
        self.assertEqual(second["error"], "no agentic/state on the remote yet")

    def test_a_local_clone_is_read_live(self):
        agentic_board.write_hub("pro", [{"url": self.remote, "local": self.root}])
        hub = agentic_board.Hub("pro")
        path = os.path.join(self.root, "tasks", "TASK-002-x.md")
        with open(path, encoding="utf-8") as f:
            text = f.read()
        with open(path, "w", encoding="utf-8") as f:
            f.write(text.replace("state: ready", "state: backlog"))
        line = hub.summary(hub.projects()[0])
        self.assertEqual((line["source"], line["counts"]["backlog"]), ("local", 1))

    # ---- the server ---------------------------------------------------------------------

    def start(self, ui=None):
        self.srv = agentic_board.Server(agentic_board.Hub("pro"), 0, ui)
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.srv.hub.refresh()
        self.base = f"http://127.0.0.1:{self.srv.server_address[1]}"

    def get(self, path):
        try:
            with urllib.request.urlopen(self.base + path, timeout=5) as r:
                return r.status, r.read().decode("utf-8"), r.headers
        except urllib.error.HTTPError as e:
            return e.code, "", e.headers

    def test_serves_the_selector_state_and_events(self):
        self.run_once()
        agentic_board.write_hub("pro", [{"url": self.remote, "local": ""}])
        self.start()
        code, body, headers = self.get("/api/projects")
        self.assertEqual(code, 200)
        self.assertIsNone(headers.get("Access-Control-Allow-Origin"))  # no other site reads it
        self.assertEqual(json.loads(body)[0]["id"], "proj")
        self.assertEqual(json.loads(self.get("/api/projects/proj/state")[1])["version"], 1)
        events = json.loads(self.get("/api/projects/proj/events?n=2")[1])
        self.assertEqual(len(events), 2)
        self.assertEqual(self.get("/api/projects/nope/state")[0], 404)
        self.assertIn("Hub pro", self.get("/")[1])

    def test_serves_a_dashboard_folder_and_nothing_around_it(self):
        agentic_board.write_hub("pro", [{"url": self.remote, "local": ""}])
        ui = os.path.join(self.side, "ui")
        os.makedirs(ui)
        with open(os.path.join(ui, "index.html"), "w") as f:
            f.write("board ui")
        self.start(ui)
        self.assertEqual(self.get("/")[:2], (200, "board ui"))
        self.assertEqual(self.get("/../config/hubs/pro.txt")[0], 404)
        self.assertEqual(self.get("/%2e%2e/cache")[0], 404)


if __name__ == "__main__":
    import unittest
    unittest.main()
