"""agentic status: where the project stands, in a few lines.

Read by the SessionStart hook, /agentic:status and the user in a terminal. Reads only: the
task files, QUEUE.md and the runner's state and events, through `agentic export`.
"""
import datetime
import sys

LABELS = {"in-progress": "En cours", "review": "En revue", "blocked": "Bloquée"}


def ago(ts, now=None):
    try:
        then = datetime.datetime.fromisoformat(ts)
    except (TypeError, ValueError):
        return ""
    minutes = int(((now or datetime.datetime.now()) - then).total_seconds() // 60)
    if minutes < 1:
        return "à l'instant"
    if minutes < 60:
        return f"il y a {minutes} min"
    if minutes < 48 * 60:
        return f"il y a {minutes // 60} h"
    return f"il y a {minutes // 1440} j"


def runner_line(state, info, now=None):
    if not info["last_event"]:
        return "Runner : jamais lancé ici"
    active = [k for k, v in state["runner"]["tasks"].items() if v.get("status") == "running"]
    if info["running"]:
        doing = f", session sur {', '.join(active)}" if active else ", au repos"
        line = f"Runner : tourne{doing} (dernier événement {ago(info['last_event'], now)})"
        return line + (f"\n  en cours : {info['doing']}" if info.get("doing") else "")
    return f"Runner : arrêté (dernier événement {ago(info['last_event'], now)})"


def next_step(state, me):
    """The one command that moves the project now, like /agentic:help."""
    pending = [q for q in state["queue"] if not q["answered"]]
    tasks = state["tasks"]
    mine = [t for t in tasks if t["state"] in ("in-progress", "review")
            and t["branch"] and t["branch"] == state["current_branch"]]
    ready = [t for t in tasks if t["state"] == "ready" and not t["waits_for"]
             and t.get("kind") != "sans-code"]
    no_code = [t for t in tasks if t["state"] == "ready" and not t["waits_for"]
               and t.get("kind") == "sans-code"]
    if pending:
        return f"/agentic:decide — {len(pending)} question(s) attendent ta réponse"
    if mine:
        return f"/agentic:dev {mine[0]['id']} — la branche courante est la sienne"
    if len(ready) > 1:
        return f"agentic run — {len(ready)} tâches prêtes"
    if ready:
        return f"/agentic:dev {ready[0]['id']} — une tâche prête"
    if no_code:
        return f"/agentic:pm {no_code[0]['id']} — tâche sans code : rassembler la preuve"
    return "/agentic:pm — rien de prêt, il faut cadrer la suite"


def status_lines(state, info, me="", now=None):
    c = state["counts"]
    total = sum(c.values())
    lines = [f"agentic · {state['project']} · branche {state['current_branch']} · "
             f"intégration {state['integration_branch']} · autonomie {state['autonomy_level']}",
             runner_line(state, info, now)]
    for t in state["tasks"]:
        if t["state"] not in LABELS:
            continue
        extra = []
        if t["owner"] and me and t["owner"] != me:
            extra.append(f"prise par {t['owner']}")
        if t["waits_for"]:
            extra.append(f"attend {', '.join(t['waits_for'])}")
        tail = f" ({'; '.join(extra)})" if extra else ""
        lines.append(f"{LABELS[t['state']]} : {t['id']} {t['title']}{tail}")
    pending = [q for q in state["queue"] if not q["answered"]]
    if pending:
        lines.append(f"Questions pour toi : {len(pending)} — "
                     + ", ".join(f"{q['id']} {q['question'][:60]}" for q in pending[:4])
                     + (" …" if len(pending) > 4 else ""))
    lines.append(f"Prêtes {c['ready']} · Backlog {c['backlog']} · Livrées {c['done']}/{total}")
    lines.append(f"Maintenant : {next_step(state, me)}")
    return lines


def collect(root, cfg, tasks, queue):
    import agentic_board
    import agentic_work as work
    state = work.export_state(root, cfg, tasks, queue)
    info = agentic_board.runner_info(agentic_board.tail_events(state["runner"]["events_path"], 200))
    _, me = work.git(root, "config", "user.name")
    return state, info, me


def cmd_status(root, cfg, tasks, queue, args):
    if hasattr(sys.stdout, "reconfigure"):  # a console may not be UTF-8
        sys.stdout.reconfigure(encoding="utf-8")
    print("\n".join(status_lines(*collect(root, cfg, tasks, queue))))
    return 0
