"""agentic status: a few lines on where the project stands."""
import datetime
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))

import agentic_status as s  # noqa: E402

NOW = datetime.datetime(2026, 1, 10, 12, 0, 0)


def task(tid, state, **kw):
    t = {"id": tid, "title": f"Tâche {tid}", "state": state, "branch": "", "owner": "", "waits_for": []}
    t.update(kw)
    return t


def state(tasks=(), queue=(), runner=None, branch="main"):
    counts = {k: 0 for k in ("backlog", "ready", "in-progress", "review", "blocked", "done")}
    for t in tasks:
        counts[t["state"]] += 1
    return {"project": "demo", "current_branch": branch, "integration_branch": "main",
            "autonomy_level": 1, "counts": counts, "tasks": list(tasks), "queue": list(queue),
            "runner": {"tasks": runner or {}}}


def question(qid, answered=False):
    return {"id": qid, "question": f"Question {qid}", "answered": answered}


class Lines(unittest.TestCase):
    def test_empty_project_points_to_pm(self):
        lines = s.status_lines(state(), {"running": False, "last_event": ""}, now=NOW)
        self.assertEqual(lines[1], "Runner : jamais lancé ici")
        self.assertEqual(lines[-2], "Prêtes 0 · Backlog 0 · Livrées 0/0")
        self.assertTrue(lines[-1].startswith("Maintenant : /agentic:pm"))

    def test_questions_come_first(self):
        st = state([task("TASK-001", "ready"), task("TASK-002", "blocked", waits_for=["D1"])],
                   [question("D1"), question("V2", answered=True)])
        lines = s.status_lines(st, {"running": False, "last_event": ""}, now=NOW)
        self.assertIn("Bloquée : TASK-002 Tâche TASK-002 (attend D1)", lines)
        self.assertIn("Questions pour toi : 1 — D1 Question D1", lines)
        self.assertTrue(lines[-1].startswith("Maintenant : /agentic:decide — 1 question"))

    def test_someone_elses_task_says_whose(self):
        st = state([task("TASK-003", "in-progress", owner="Bea", branch="feat/task-003-x")])
        lines = s.status_lines(st, {"running": False, "last_event": ""}, me="Ann", now=NOW)
        self.assertIn("En cours : TASK-003 Tâche TASK-003 (prise par Bea)", lines)

    def test_current_branch_task_points_to_dev(self):
        st = state([task("TASK-004", "in-progress", branch="feat/task-004-x"), task("TASK-005", "ready"),
                    task("TASK-006", "ready")], branch="feat/task-004-x")
        line = s.status_lines(st, {"running": False, "last_event": ""}, now=NOW)[-1]
        self.assertEqual(line, "Maintenant : /agentic:dev TASK-004 — la branche courante est la sienne")

    def test_several_ready_tasks_point_to_the_runner(self):
        st = state([task("TASK-005", "ready"), task("TASK-006", "ready"),
                    task("TASK-007", "ready", waits_for=["TASK-005"])])
        self.assertEqual(s.next_step(st, ""), "agentic run — 2 tâches prêtes")

    def test_a_task_without_code_goes_to_the_pm(self):
        st = state([task("TASK-008", "ready", kind="sans-code")])
        self.assertEqual(s.next_step(st, ""), "/agentic:pm TASK-008 — tâche sans code : rassembler la preuve")
        st = state([task("TASK-008", "ready", kind="sans-code"), task("TASK-009", "ready")])
        self.assertTrue(s.next_step(st, "").startswith("/agentic:dev TASK-009"))

    def test_runner_running_names_its_session(self):
        st = state(runner={"TASK-008": {"status": "running"}, "TASK-001": {"status": "merged"}})
        info = {"running": True, "last_event": "2026-01-10T11:55:00"}
        self.assertEqual(s.runner_line(st, info, NOW),
                         "Runner : tourne, session sur TASK-008 (dernier événement il y a 5 min)")

    def test_runner_stopped_says_since_when(self):
        info = {"running": False, "last_event": "2026-01-09T09:00:00"}
        self.assertEqual(s.runner_line(state(), info, NOW), "Runner : arrêté (dernier événement il y a 27 h)")


if __name__ == "__main__":
    unittest.main()
