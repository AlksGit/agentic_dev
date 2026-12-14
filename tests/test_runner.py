"""The runner end to end, on a throwaway repository, with fake_claude.py as the session."""
import datetime
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from contextlib import redirect_stdout

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))

import agentic  # noqa: E402
import agentic_run  # noqa: E402

FAKE = [sys.executable, os.path.join(ROOT, "tests", "fake_claude.py")]

TASK = """---
id: TASK-{n}
title: Tâche {n}
state: ready
depends_on: [{deps}]
blocked_on: []
---
## Contexte
fake: {mode}

## Critères d'acceptation
- [ ] AC1 — le fichier existe · vérif : auto (`python -c "import os,sys; sys.exit(not os.path.exists('TASK-{n}.txt'))"`)
{human}
## Hors périmètre
- rien

## Livré
"""


def alive(pid):
    """Whether a process still runs, after a short grace for its kill to land."""
    import time
    for _ in range(20):
        if os.name == "nt":
            import ctypes
            k32 = ctypes.WinDLL("kernel32")
            k32.OpenProcess.restype = ctypes.c_void_p
            handle = k32.OpenProcess(0x00100000 | 0x1000, False, pid)  # SYNCHRONIZE | QUERY_LIMITED
            if not handle:
                return False
            running = k32.WaitForSingleObject(ctypes.c_void_p(handle), 0) == 0x102  # WAIT_TIMEOUT
            k32.CloseHandle(ctypes.c_void_p(handle))
        else:
            try:
                os.kill(pid, 0)
                running = True  # an orphan, reaped by init once killed
            except OSError:
                running = False
        if not running:
            return False
        time.sleep(0.25)
    return True


def git(cwd, *args):
    out = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, encoding="utf-8")
    return out.stdout.strip()


class RunnerTest(unittest.TestCase):
    def setUp(self):
        self.root = os.path.realpath(tempfile.mkdtemp())
        os.environ["CLAUDE_PROJECT_DIR"] = self.root
        os.environ["AGENTIC_SCRIPT"] = os.path.join(ROOT, "scripts", "agentic.py")
        git(self.root, "init", "-q", "-b", "main")
        git(self.root, "config", "user.email", "test@example.invalid")
        git(self.root, "config", "user.name", "Test")
        with redirect_stdout(io.StringIO()):
            agentic.main(["setup", "--integration", "main", "--check", "python -c pass", "--ci", "none",
                          "--no-marketplace"])

    def tearDown(self):
        os.environ.pop("CLAUDE_PROJECT_DIR", None)
        git(self.root, "worktree", "prune")
        shutil.rmtree(self.root, ignore_errors=True)

    def task(self, n, mode="deliver", deps="", human=False):
        path = os.path.join(self.root, "tasks", f"TASK-{n}-x.md")
        line = f"- [ ] AC2 — la page plaît · vérif : humain (ouvrir la page)\n" if human else ""
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(TASK.format(n=n, mode=mode, deps=deps, human=line))

    def commit(self, message="Tasks"):
        git(self.root, "add", "-A")
        git(self.root, "commit", "-q", "-m", message)

    def run_once(self, *args):
        cfg = agentic.load_config(self.root)
        buf = io.StringIO()
        with redirect_stdout(buf):
            agentic_run.Runner(self.root, cfg, ["--once", *args], claude_cmd=FAKE).run()
        self.out = buf.getvalue()
        return agentic_run.load_state(self.root)["tasks"]

    def answer(self, qid, text):
        with redirect_stdout(io.StringIO()):
            agentic.main(["answer", qid, text])
        self.commit(f"Answer {qid}")

    def read(self, rel):
        with open(os.path.join(self.root, rel), encoding="utf-8") as f:
            return f.read()

    def done(self, n):
        return os.path.exists(os.path.join(self.root, "tasks", "done", f"TASK-{n}-x.md"))

    def configure(self, **values):
        path = os.path.join(self.root, ".claude", "agentic.json")
        with open(path, encoding="utf-8") as f:
            cfg = json.load(f)
        cfg.update(values)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(cfg, f)

    def notes(self, task, n):
        with open(agentic_run.events_path(self.root), encoding="utf-8") as f:
            events = [json.loads(l) for l in f]
        return [e["note"] for e in events if e["type"] == "session_start" and e["task"] == task and e["n"] == n]


class Fixes(RunnerTest):
    def test_rework_after_a_refusal_is_not_stalling(self):
        self.task("001")
        self.commit()
        self.run_once("--level", "1", "--max-sessions", "1")
        self.answer("V1", "Refusé : trop petit")
        state = self.run_once("--level", "1", "--max-sessions", "1")
        self.assertEqual(state["TASK-001"]["sessions"], 2, self.out)
        self.assertIn("## V2 ·", self.read("tasks/QUEUE.md"))
        self.assertIn("trop petit", self.notes("TASK-001", 2)[0])

    def test_sessions_in_a_row_without_progress_ask_the_user(self):
        self.task("001", mode="broken")
        self.commit()
        state = self.run_once("--level", "2", "--max-sessions", "2")
        self.assertEqual((state["TASK-001"]["sessions"], state["TASK-001"]["waiting_on"]), (2, "E1"), self.out)
        self.assertIn("## E1 · TASK-001 : 2 sessions de suite sans progrès. Relancer ?", self.read("tasks/QUEUE.md"))

    def test_a_session_out_of_turns_is_continued_without_asking(self):
        self.task("001", mode="long")
        self.commit()
        state = self.run_once("--level", "2")
        self.assertEqual((state["TASK-001"]["status"], state["TASK-001"]["sessions"]), ("merged", 2), self.out)
        self.assertNotIn("## E", self.read("tasks/QUEUE.md"))
        self.assertIn("ran out of turns", self.notes("TASK-001", 2)[0])

    def test_out_of_turns_without_progress_still_asks(self):
        self.task("001", mode="spin")
        self.commit()
        state = self.run_once("--level", "2", "--max-sessions", "3")
        self.assertEqual((state["TASK-001"]["sessions"], state["TASK-001"]["waiting_on"]), (3, "E1"), self.out)
        self.assertIn("sans progrès", self.read("tasks/QUEUE.md"))

    def test_the_task_budget_asks_once_then_goes_on(self):
        self.task("001", mode="long")
        self.commit()
        state = self.run_once("--level", "2", "--task-budget", "0.005")
        self.assertEqual((state["TASK-001"]["sessions"], state["TASK-001"]["waiting_on"]), (1, "E1"), self.out)
        self.assertIn("plafond de la tâche 0.005 $. Continuer ?", self.read("tasks/QUEUE.md"))
        self.answer("E1", "Continuer jusqu'au bout de la tâche")
        state = self.run_once("--level", "2", "--task-budget", "0.005")
        self.assertEqual(state["TASK-001"]["status"], "merged", self.out)

    def test_relaunch_carries_the_users_words(self):
        self.task("001", mode="fail")
        self.commit()
        self.run_once("--level", "2")
        self.answer("E1", "Relancer, et regarde le fichier de config")
        self.run_once("--level", "2")
        self.assertIn("regarde le fichier de config", self.notes("TASK-001", 2)[0])

    def test_validation_words_reach_the_session_after_a_conflict(self):
        self.task("001", mode="shared", human=True)
        self.task("002", mode="shared", human=True)
        self.commit()
        self.run_once("--level", "2")
        self.answer("V1", "Validé")
        self.answer("V2", "Validé : garder les deux lignes au merge")
        self.run_once("--level", "2")
        self.assertIn("garder les deux lignes au merge", self.notes("TASK-002", 2)[0])

    def test_nothing_a_session_started_outlives_it(self):
        self.task("001", mode="leftover")
        self.commit()
        import time
        start = time.time()
        state = self.run_once("--level", "2")
        self.assertLess(time.time() - start, 60, "the leftover kept the session's output open")
        self.assertEqual(state["TASK-001"]["status"], "merged", self.out)
        with open(os.path.join(self.root, "leftover.pid")) as f:
            pid = int(f.read())
        self.assertFalse(alive(pid), f"process {pid} is still running")
        self.assertFalse(os.path.exists(os.path.join(self.root, ".claude", "worktrees", "TASK-001")))

    def test_install_command_runs_in_fresh_worktrees(self):
        marker = "python -c \"import os,sys; sys.exit(not os.path.exists('installed.txt'))\""
        self.configure(install_command="python -c \"open('installed.txt', 'w').write('x')\"",
                       check_command=marker)
        self.task("001")
        self.commit()
        state = self.run_once("--level", "2")
        self.assertEqual(state["TASK-001"]["status"], "merged", self.out)

    def test_a_fixed_command_applies_without_restarting_the_runner(self):
        stale = agentic.load_config(self.root)  # what the runner read when it started
        marker = "python -c \"import os,sys; sys.exit(not os.path.exists('installed.txt'))\""
        self.configure(install_command="python -c \"open('installed.txt', 'w').write('x')\"",
                       check_command=marker)  # fixed since, on the integration branch
        self.task("001")
        self.commit()
        with redirect_stdout(io.StringIO()) as buf:
            agentic_run.Runner(self.root, stale, ["--once", "--level", "2"], claude_cmd=FAKE).run()
        state = agentic_run.load_state(self.root)["tasks"]
        self.assertEqual(state["TASK-001"]["status"], "merged", buf.getvalue())

    def test_claude_missing_for_a_moment_is_tried_again_before_asking(self):
        self.task("001")
        self.commit()
        cfg = agentic.load_config(self.root)
        missing = [os.path.join(self.root, "no-such-claude.exe")]
        with redirect_stdout(io.StringIO()) as buf:
            agentic_run.Runner(self.root, cfg, ["--once", "--level", "2"], claude_cmd=missing).run()
        st = agentic_run.load_state(self.root)["tasks"]["TASK-001"]
        self.assertEqual((st["status"], st["start_failures"], st["sessions"]), ("resume", 1, 0), buf.getvalue())
        self.assertNotIn("## E", self.read("tasks/QUEUE.md"))

    def test_an_existing_venv_is_not_created_again(self):
        import agentic_work
        cmd = 'python -m venv .venv && python -m pip install -e ".[dev]"'
        self.assertEqual(agentic_work.install_command(cmd, self.root), cmd)  # no venv yet: created
        os.makedirs(os.path.join(self.root, ".venv"))
        self.assertEqual(agentic_work.install_command(cmd, self.root), 'python -m pip install -e ".[dev]"')
        self.assertEqual(agentic_work.install_command("npm ci", self.root), "npm ci")


class Chaining(RunnerTest):
    def test_delivers_one_task_then_the_one_that_depends_on_it(self):
        self.task("001")
        self.task("002", deps="TASK-001")
        self.commit()
        state = self.run_once("--level", "2")
        self.assertEqual((state["TASK-001"]["status"], state["TASK-002"]["status"]), ("merged", "merged"),
                         self.out)
        self.assertTrue(self.done("001") and self.done("002"))
        self.assertTrue(os.path.exists(os.path.join(self.root, "TASK-002.txt")))  # user checkout moved forward
        self.assertIn("state: done", self.read("tasks/done/TASK-002-x.md"))
        self.assertIn("Merge TASK-001", git(self.root, "log", "--format=%s"))
        self.assertFalse(os.path.exists(os.path.join(self.root, ".claude", "worktrees", "TASK-001")))
        self.assertEqual(git(self.root, "branch", "--list", "feat/*"), "")
        self.assertEqual(git(self.root, "status", "--porcelain"), "")
        events = [json.loads(l)["type"] for l in open(agentic_run.events_path(self.root), encoding="utf-8")]
        self.assertIn("tool", events)
        self.assertEqual(events.count("task_merged"), 2)

    def test_a_stale_generated_index_does_not_block_publishing(self):
        self.task("001")
        with open(os.path.join(self.root, "tasks", "INDEX.md"), "w", encoding="utf-8") as f:
            f.write("# Tâches\n")
        self.commit()
        with open(os.path.join(self.root, "tasks", "INDEX.md"), "w", encoding="utf-8") as f:
            f.write("# Tâches\n\nregenerated by a session, not committed\n")
        state = self.run_once("--level", "2")
        self.assertEqual(state["TASK-001"]["status"], "merged", self.out)
        self.assertTrue(os.path.exists(os.path.join(self.root, "TASK-001.txt")))  # checkout moved forward

    def test_a_task_claimed_by_a_runner_stopped_before_saving_is_taken_back(self):
        self.task("001")
        self.commit()
        runner = agentic_run.Runner(self.root, agentic.load_config(self.root), ["--level", "2"], claude_cmd=FAKE)
        with redirect_stdout(io.StringIO()):
            runner.prepare()
            task = runner.pick(*runner.load(runner.control))
            self.assertTrue(runner.claim(task))
        runner.state["tasks"].clear()  # stopped during install_command: the claim was never saved
        runner.save()
        state = self.run_once("--level", "2")
        self.assertEqual(state["TASK-001"]["status"], "merged", self.out)
        self.assertIn("reprise", self.out)

    def test_a_long_command_is_reported_with_what_it_is(self):
        events = []

        class Quiet:
            def emit(self, kind, tid, **k):
                events.append(dict(k, type=kind, task=tid))

            def say(self, *a):
                pass

        s = agentic_run.Session(Quiet(), "TASK-001", self.root, 1, "")
        s.handle(json.dumps({"type": "assistant", "message": {"content": [
            {"type": "tool_use", "id": "t1", "name": "Bash", "input": {"command": "npm test"}}]}}))
        s.pulse()
        self.assertEqual([e["type"] for e in events], ["tool"])  # too soon
        s.heard -= 300
        s.pulsed -= 300
        s.running["t1"] = ("Bash", "npm test", time.time() - 300)
        s.pulse()
        self.assertEqual((events[-1]["type"], events[-1]["detail"], events[-1]["minutes"]), ("busy", "npm test", 5))
        import agentic_board
        events[-1]["ts"] = datetime.datetime.now().isoformat(timespec="seconds")
        info = agentic_board.runner_info([{"type": "runner_start", "ts": events[-1]["ts"]}, events[-1]])
        self.assertIn("npm test (depuis 5 min)", info["doing"])
        s.handle(json.dumps({"type": "user", "message": {"content": [{"type": "tool_result", "tool_use_id": "t1"}]}}))
        self.assertEqual(s.running, {})

    def test_an_idle_runner_gives_a_sign_of_life_every_five_minutes(self):
        self.commit()
        runner = agentic_run.Runner(self.root, agentic.load_config(self.root), ["--level", "2"], claude_cmd=FAKE)
        emitted = []
        runner.emit = lambda kind, *a, **k: emitted.append(kind)
        with redirect_stdout(io.StringIO()):
            runner.prepare()
            runner.idle_report()
            runner.idle_report()  # nothing changed, too soon
            self.assertEqual(emitted, ["idle"])
            runner.idle_at -= 300
            runner.idle_report()
        self.assertEqual(emitted, ["idle", "idle"])

    def test_a_task_started_by_hand_is_left_alone(self):
        self.task("001")
        self.commit()
        with redirect_stdout(io.StringIO()):
            agentic.main(["start", "TASK-001"])
        self.commit("Start TASK-001")
        state = self.run_once("--level", "2")
        self.assertNotIn("TASK-001", state, self.out)

    def test_publishes_without_touching_a_checkout_on_another_branch(self):
        self.task("001")
        self.commit()
        git(self.root, "checkout", "-q", "-b", "feat/other")
        state = self.run_once("--level", "2")
        self.assertEqual(state["TASK-001"]["status"], "merged", self.out)
        self.assertEqual(git(self.root, "rev-parse", "--abbrev-ref", "HEAD"), "feat/other")
        self.assertFalse(os.path.exists(os.path.join(self.root, "TASK-001.txt")))
        self.assertIn("Close TASK-001", git(self.root, "log", "main", "--format=%s"))


class Questions(RunnerTest):
    def test_human_criterion_waits_for_the_user_then_merges(self):
        self.task("001", human=True)
        self.commit()
        state = self.run_once("--level", "2")
        self.assertEqual(state["TASK-001"]["status"], "waiting", self.out)
        queue = self.read("tasks/QUEUE.md")
        self.assertIn("## V1 · TASK-001 livrée : valider AC2 ?", queue)
        self.assertIn("- débloque : TASK-001", queue)
        self.assertIn("V1 (TASK-001)", self.out)
        self.assertIn("| V1 |", self.read("tasks/INDEX.md"))  # the index shows what the task waits for
        self.answer("V1", "Validé")
        state = self.run_once("--level", "2")
        self.assertEqual(state["TASK-001"]["status"], "merged", self.out)
        self.assertIn("- AC2 · validé par l'utilisateur", self.read("tasks/done/TASK-001-x.md"))

    def test_level_1_asks_for_the_merge(self):
        self.task("001")
        self.commit()
        self.run_once("--level", "1")
        self.assertIn("## V1 · TASK-001 livrée : merger dans main ?", self.read("tasks/QUEUE.md"))
        self.assertFalse(self.done("001"))
        self.answer("V1", "Validé, merger")
        self.assertEqual(self.run_once("--level", "1")["TASK-001"]["status"], "merged", self.out)

    def test_refused_delivery_goes_back_to_the_developer(self):
        self.task("001")
        self.commit()
        self.run_once("--level", "1")
        self.answer("V1", "Refusé : le titre est coupé")
        state = self.run_once("--level", "1")
        self.assertEqual(state["TASK-001"]["sessions"], 2)
        self.assertIn("## V2 ·", self.read("tasks/QUEUE.md"))  # delivered again, asked again

    def test_blocked_session_resumes_with_the_answer(self):
        self.task("001", mode="block")
        self.commit()
        state = self.run_once("--level", "2")
        self.assertEqual(state["TASK-001"]["waiting_on"], "D1", self.out)
        self.assertIn("1. Sombre (recommandé)", self.read("tasks/QUEUE.md"))
        self.answer("D1", "Sombre")
        state = self.run_once("--level", "2")
        self.assertEqual(state["TASK-001"]["status"], "merged", self.out)
        self.assertIn("Décision D1 (TASK-001 : Thème sombre ou clair ?) : Sombre",
                      self.read("tasks/done/TASK-001-x.md"))

    def test_failed_session_asks_then_relaunches(self):
        self.task("001", mode="fail")
        self.commit()
        state = self.run_once("--level", "2")
        self.assertEqual(state["TASK-001"]["waiting_on"], "E1", self.out)
        self.answer("E1", "Relancer")
        self.assertEqual(self.run_once("--level", "2")["TASK-001"]["status"], "merged", self.out)

    def test_hand_back_frees_the_branch(self):
        self.task("001", mode="fail")
        self.commit()
        self.run_once("--level", "2")
        self.answer("E1", "Je reprends la main")
        state = self.run_once("--level", "2")
        self.assertEqual(state["TASK-001"]["status"], "handed")
        self.assertFalse(os.path.exists(os.path.join(self.root, ".claude", "worktrees", "TASK-001")))


class Selection(RunnerTest):
    def test_does_not_take_a_task_that_waits(self):
        self.task("001", mode="block")
        self.task("002", deps="TASK-001")
        self.commit()
        state = self.run_once("--level", "2")
        self.assertNotIn("TASK-002", state)
        self.assertIn("D1 (TASK-001)", self.out)

    def test_export_carries_the_runner_state(self):
        self.task("001", human=True)
        self.commit()
        self.run_once("--level", "2")
        buf = io.StringIO()
        with redirect_stdout(buf):
            agentic.main(["export"])
        data = json.loads(buf.getvalue())
        self.assertEqual(data["runner"]["tasks"]["TASK-001"]["status"], "waiting")
        self.assertTrue(data["runner"]["events_path"].endswith("agentic/runner/events.jsonl"))
        self.assertEqual({t["id"]: t["waits_for"] for t in data["tasks"]}["TASK-001"], ["V1"])


if __name__ == "__main__":
    unittest.main()
