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
from contextlib import redirect_stderr, redirect_stdout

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

    def test_a_page_that_hangs_up_is_no_error(self):
        srv = agentic_board.Server(agentic_board.Hub("pro"), 0)
        err = io.StringIO()
        try:
            with redirect_stderr(err):
                try:
                    raise ConnectionAbortedError(10053, "aborted")
                except ConnectionAbortedError:
                    srv.handle_error(None, ("127.0.0.1", 1))
                try:
                    raise ValueError("a real bug")
                except ValueError:
                    srv.handle_error(None, ("127.0.0.1", 1))
        finally:
            srv.server_close()
        self.assertNotIn("ConnectionAbortedError", err.getvalue())
        self.assertIn("a real bug", err.getvalue())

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

    # ---- answering from the dashboard -----------------------------------------------------

    def post(self, path, body, token=True, origin=None, host=None):
        headers = {"Content-Type": "application/json"}
        if token:
            headers["X-Agentic-Token"] = self.srv.token if token is True else token
        if origin:
            headers["Origin"] = origin
        if host:
            headers["Host"] = host
        req = urllib.request.Request(self.base + path, data=json.dumps(body).encode("utf-8"),
                                     headers=headers, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                return r.status, json.loads(r.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read().decode("utf-8") or "{}")

    def asked(self):
        """Two tasks blocked by the runner, each on its own question; the hub knows the clone."""
        self.run_once("--level", "2")
        agentic_board.write_hub("pro", [{"url": self.remote, "local": self.root}])
        self.start()
        return sorted(q for q in agentic.parse_queue(os.path.join(self.root, "tasks", "QUEUE.md")))

    def test_only_this_servers_dashboard_may_write(self):
        qid = self.asked()[0]
        self.assertEqual(json.loads(self.get("/api/session")[1])["token"], self.srv.token)
        body = {"question": qid, "answer": "Sombre"}
        self.assertEqual(self.post("/api/projects/proj/answer", body, token=False)[0], 403)
        self.assertEqual(self.post("/api/projects/proj/answer", body, token="guess")[0], 403)
        self.assertEqual(self.post("/api/projects/proj/answer", body, origin="https://evil.example")[0], 403)
        self.assertEqual(self.post("/api/projects/proj/answer", body, host="evil.example")[0], 403)
        self.assertNotIn("réponse : Sombre", self.read("tasks/QUEUE.md"))

    def test_an_answer_is_recorded_committed_and_published_as_decide_does(self):
        qid = self.asked()[0]
        line = json.loads(self.get("/api/projects")[1])[0]
        self.assertEqual((line["answerable"], line["answer_blocked"]), (True, ""))
        code, out = self.post("/api/projects/proj/answer", {"question": qid, "answer": "Refusé : trop sombre"})
        self.assertEqual(code, 200, out)
        self.assertTrue(out["answered"])
        self.assertEqual(git(self.root, "log", "-1", "--format=%s", "main"), f"Answer {qid} (board)")
        self.assertEqual(out["committed"], git(self.root, "rev-parse", "--short=7", "main"))
        self.assertRegex(self.read("tasks/QUEUE.md"), r"réponse : Refusé : trop sombre \(.+ · board\)")
        self.assertEqual(git(self.root, "status", "--porcelain"), "")  # the checkout moved forward
        self.assertEqual(self.post("/api/projects/proj/answer", {"question": qid, "answer": "x"})[1]["error"],
                         "already_answered")
        self.assertEqual(self.post("/api/projects/proj/answer", {"question": qid + "9", "answer": "x"})[0], 404)
        self.assertEqual(self.post("/api/projects/proj/answer", {"question": qid, "answer": "  "})[0], 422)
        state = json.loads(self.published())
        self.assertTrue(next(q for q in state["queue"] if q["id"] == qid)["answered"])
        tid = re.search(r"TASK-\d+", agentic.parse_queue(os.path.join(self.root, "tasks", "QUEUE.md"))[qid]["unblocks"]).group(0)
        self.assertEqual(self.run_once("--level", "2")[tid]["status"], "merged", self.out)  # the runner takes it up

    def test_the_branch_moves_even_when_the_checkout_is_elsewhere(self):
        qid = self.asked()[0]
        git(self.root, "checkout", "-q", "-b", "work")
        code, out = self.post("/api/projects/proj/answer", {"question": qid, "answer": "Sombre"})
        self.assertEqual(code, 200, out)
        self.assertEqual(git(self.root, "log", "-1", "--format=%s", "main"), f"Answer {qid} (board)")
        self.assertNotEqual(git(self.root, "log", "-1", "--format=%s", "work"), f"Answer {qid} (board)")

    def test_not_yet_leaves_the_question_open_without_a_commit(self):
        qid = self.asked()[0]
        before, head = self.read("tasks/QUEUE.md"), git(self.root, "rev-parse", "main")
        code, out = self.post("/api/projects/proj/answer", {"question": qid, "answer": "Pas encore"})
        self.assertEqual((code, out["error"]), (409, "left_open"), out)
        self.assertIn("reste ouverte", out["message"])
        self.assertEqual((self.read("tasks/QUEUE.md"), git(self.root, "rev-parse", "main")), (before, head))
        self.assertEqual(self.post("/api/projects/proj/answer", {"question": qid, "answer": "Sombre"})[0], 200)

    def test_a_checkout_with_uncommitted_queue_changes_is_left_alone(self):
        qid = self.asked()[0]
        with open(os.path.join(self.root, "tasks", "QUEUE.md"), "a", encoding="utf-8") as f:
            f.write("\n")
        code, out = self.post("/api/projects/proj/answer", {"question": qid, "answer": "Sombre"})
        self.assertEqual((code, out["error"]), (409, "dirty_checkout"))

    def test_a_human_criterion_validated_on_the_board_is_ticked(self):
        self.task("003", human=True)
        with open(os.path.join(self.root, "tasks", "QUEUE.md"), "a", encoding="utf-8") as f:
            f.write("\n## V9 · TASK-003, AC2 : la page plaît ?\n- débloque : TASK-003\n"
                    "- posée : 2026-01-01 10:00, par pm\n- réponse :\n")
        self.commit("Ask V9")
        agentic_board.write_hub("pro", [{"url": self.remote, "local": self.root}])
        self.start()
        code, out = self.post("/api/projects/proj/answer", {"question": "V9", "answer": "Validé", "validated": True})
        self.assertEqual((code, out["ticked"]), (200, "TASK-003-AC2"), out)
        self.assertRegex(self.read("tasks/TASK-003-x.md"), r"- \[x\] AC2")

    def test_a_project_without_a_clone_here_is_read_only(self):
        self.run_once("--level", "2")
        agentic_board.write_hub("pro", [{"url": self.remote, "local": ""}])
        self.start()
        line = json.loads(self.get("/api/projects")[1])[0]
        self.assertFalse(line["answerable"])
        self.assertIn("clone local", line["answer_blocked"])
        code, out = self.post("/api/projects/proj/answer", {"question": "D1", "answer": "x"})
        self.assertEqual((code, out["error"]), (409, "not_answerable"))


if __name__ == "__main__":
    import unittest
    unittest.main()
