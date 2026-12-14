"""agentic board: one local server for all the projects of a hub (board.md).

A hub is a list of projects in the user's config, outside any repository, one per line:
    <git url of the project> [<local clone>]
`pro` and `perso` are kept apart: one file each. For every project the server fetches the
`agentic/state` branch that `agentic publish` writes (with the git credentials already set
up: no token), every --refresh seconds. A project with a local clone on this machine is read
live from it instead: its state from the task files, its events as the runner writes them.

  agentic board add <url | clone folder> [--hub pro] [--local FOLDER]
  agentic board remove <url> [--hub pro]
  agentic board list [--hub pro]
  agentic board [--hub pro] [--port 8770] [--refresh 45] [--ui FOLDER] [--open]
      --ui defaults to the build in the user data folder (agentic/board-ui), when there is one

Serves on 127.0.0.1 only, same origin, no CORS: a web page elsewhere cannot read it.
  GET  /api/projects                 the selector: one line per project
  GET  /api/projects/<id>/state      its `agentic export` (contract v1), plus `published`
  GET  /api/projects/<id>/events     its last runner events (?n=100)
  GET  /api/session                  the token the dashboard sends back to write
  POST /api/projects/<id>/answer     answers a question of its queue, as /agentic:decide does
  /                                  --ui FOLDER (a dashboard build) or a plain list
A write needs the X-Agentic-Token header (a page elsewhere cannot read the token, and a custom
header needs a preflight this server never grants), a Host of 127.0.0.1 or localhost (no DNS
rebinding) and no Origin but this server's.
"""
import datetime
import html
import http.server
import json
import os
import re
import secrets
import threading
import time
import webbrowser

from agentic_run import git, runner_dir

DEFAULT_PORT = 8770


# ---- where things live ---------------------------------------------------------------

def config_dir(env=os.environ):
    if env.get("AGENTIC_CONFIG_DIR"):
        return env["AGENTIC_CONFIG_DIR"]
    if os.name == "nt" and env.get("APPDATA"):
        return os.path.join(env["APPDATA"], "agentic")
    return os.path.join(env.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config"), "agentic")


def cache_dir(env=os.environ):
    if env.get("AGENTIC_CACHE_DIR"):
        return env["AGENTIC_CACHE_DIR"]
    if os.name == "nt" and env.get("LOCALAPPDATA"):
        return os.path.join(env["LOCALAPPDATA"], "agentic", "board")
    return os.path.join(env.get("XDG_CACHE_HOME") or os.path.expanduser("~/.cache"), "agentic", "board")


def ui_dir(env=os.environ):
    """Where a dashboard build is looked for when --ui is not given."""
    if env.get("AGENTIC_UI_DIR"):
        return env["AGENTIC_UI_DIR"]
    if os.name == "nt" and env.get("LOCALAPPDATA"):
        return os.path.join(env["LOCALAPPDATA"], "agentic", "board-ui")
    return os.path.join(env.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share"), "agentic", "board-ui")


def default_ui():
    folder = ui_dir()
    return folder if os.path.isfile(os.path.join(folder, "index.html")) else None


def hub_file(hub):
    if not re.fullmatch(r"[\w-]+", hub):
        raise SystemExit(f"agentic board: hub name '{hub}': letters, digits, - and _ only")
    return os.path.join(config_dir(), "hubs", f"{hub}.txt")


# ---- the hub's list ------------------------------------------------------------------

def read_hub(hub):
    """[{id, url, local}] in file order; ids are unique and URL-safe."""
    try:
        with open(hub_file(hub), encoding="utf-8") as f:
            lines = f.read().splitlines()
    except FileNotFoundError:
        return []
    out, seen = [], set()
    for line in lines:
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        url, _, local = line.partition(" ")
        base = re.sub(r"\.git$", "", re.split(r"[/:\\]", url.rstrip("/\\"))[-1]) or "project"
        pid = re.sub(r"[^\w.-]", "-", base)
        n = 2
        while pid in seen:
            pid, n = f"{base}-{n}", n + 1
        seen.add(pid)
        out.append({"id": pid, "url": url, "local": local.strip()})
    return out


def write_hub(hub, projects):
    path = hub_file(hub)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(f"# agentic board, hub {hub}: <git url> [<local clone>] per line\n")
        for p in projects:
            f.write(f"{p['url']} {p['local']}".rstrip() + "\n")


def resolve(target, local=""):
    """A clone folder gives its own remote URL (state_remote, else origin) and itself as local."""
    if os.path.exists(os.path.join(target, ".git")):  # a clone; a bare repository is a URL
        folder = os.path.abspath(target)
        remote = "origin"
        try:
            with open(os.path.join(folder, ".claude", "agentic.json"), encoding="utf-8") as f:
                remote = json.load(f).get("state_remote") or remote
        except (OSError, ValueError):
            pass
        code, url = git(folder, "remote", "get-url", remote)
        if code:
            raise SystemExit(f"agentic board: {folder} has no remote '{remote}'")
        return url, local or folder
    return target, local


def add(target, hub, local=""):
    """Put a project on a hub's list (replacing the same URL); returns the line to print."""
    url, local = resolve(target, local)
    projects = [p for p in read_hub(hub) if not same_url(p["url"], url)]
    projects.append({"url": url, "local": os.path.abspath(local) if local else ""})
    write_hub(hub, projects)
    return f"hub {hub}: {url}" + (f" (local: {local})" if local else "") + f" · {hub_file(hub)}"


def same_url(a, b):
    return a.rstrip("/").removesuffix(".git").lower() == b.rstrip("/").removesuffix(".git").lower()


# ---- reading one project -------------------------------------------------------------

def tail_events(path, n):
    if not path or not os.path.exists(path):
        return []
    with open(path, encoding="utf-8", errors="replace") as f:
        lines = f.read().splitlines()[-n:]
    return [json.loads(l) for l in lines if l.strip().startswith("{")]


def runner_info(events):
    """running: started and not stopped, with an event in the last 10 minutes. doing: what a
    session has been doing for a while (a long command, or thinking), from its last 'busy'."""
    last = events[-1]["ts"] if events else ""
    doing = ""
    if events and events[-1].get("type") == "busy":
        e = events[-1]
        what = f"{e.get('tool')} {e.get('detail')}".strip() if e.get("tool") else e.get("detail", "")
        doing = f"{e.get('task')} : {what[:120]} (depuis {e.get('minutes', 0)} min)"
    marks = [e["type"] for e in events if e.get("type") in ("runner_start", "runner_stop")]
    running = bool(marks) and marks[-1] == "runner_start"
    if running and last:
        try:
            age = (datetime.datetime.now() - datetime.datetime.fromisoformat(last)).total_seconds()
            running = age < 600
        except ValueError:
            pass
    return {"running": running, "last_event": last, "doing": doing if running else ""}


def live_state(folder):
    """The export of a local clone, read now."""
    import agentic as core
    import agentic_work as work
    cfg = core.load_config(folder)
    tasks_dir = os.path.join(folder, cfg.get("tasks_dir", "tasks"))
    tasks = core.load_tasks(tasks_dir)
    queue = core.parse_queue(os.path.join(tasks_dir, "QUEUE.md"))
    return work.export_state(folder, cfg, tasks, queue)


class Hub:
    def __init__(self, hub, cache=None):
        self.hub = hub
        self.cache = os.path.join(cache or cache_dir(), hub)
        self.remote = {}  # id -> {"state", "events", "fetched", "error"}
        self.lock = threading.Lock()

    def projects(self):
        return read_hub(self.hub)

    def repo(self, pid):
        path = os.path.join(self.cache, f"{pid}.git")
        if not os.path.isdir(path):
            os.makedirs(path, exist_ok=True)
            git(path, "init", "-q", "--bare")
        return path

    def fetch(self, p):
        path = self.repo(p["id"])
        code, out = git(path, "fetch", "-q", "--no-tags", p["url"], "+refs/heads/agentic/state:refs/heads/state",
                        timeout=90)
        entry = {"fetched": datetime.datetime.now().isoformat(timespec="seconds"), "error": ""}
        if code:
            entry["error"] = "no agentic/state on the remote yet" if "couldn't find remote ref" in out \
                else f"fetch failed: {out[-200:]}"
        code, state = git(path, "show", "state:state.json")
        _, events = git(path, "show", "state:events.jsonl")
        entry["state"] = json.loads(state) if code == 0 and state else None
        entry["events"] = [json.loads(l) for l in events.splitlines() if l.strip().startswith("{")]
        with self.lock:
            self.remote[p["id"]] = entry

    def refresh(self):
        for p in self.projects():
            if not (p["local"] and os.path.isdir(p["local"])):
                self.fetch(p)

    def read(self, p, n=300):
        """(state, events, source, error) for one project."""
        if p["local"] and os.path.isdir(p["local"]):
            try:
                state = live_state(p["local"])
            except (SystemExit, OSError, ValueError) as e:
                return None, [], "local", str(e)
            return state, tail_events(runner_dir(p["local"]) and os.path.join(runner_dir(p["local"]), "events.jsonl"), n), \
                "local", ""
        with self.lock:
            entry = self.remote.get(p["id"])
        if entry is None:
            return None, [], "remote", "not fetched yet"
        return entry["state"], entry["events"][-n:], "remote", entry["error"]

    def summary(self, p):
        state, events, source, error = self.read(p, 300)
        import agentic_board_answer as board_answer
        why = board_answer.blocked(p)
        line = {"id": p["id"], "url": p["url"], "source": source, "error": error,
                "name": (state or {}).get("project") or p["id"], "runner": runner_info(events),
                "answerable": not why, "answer_blocked": why}
        if state:
            line.update(counts=state.get("counts", {}), generated_at=state.get("generated_at", ""),
                        published=state.get("published", {}),
                        pending=sum(1 for q in state.get("queue", []) if not q.get("answered")))
        return line


# ---- the server ----------------------------------------------------------------------

class Server(http.server.ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, hub, port, ui=None):
        super().__init__(("127.0.0.1", port), Handler)
        self.hub, self.ui = hub, ui
        self.token = secrets.token_urlsafe(24)

    def handle_error(self, request, client_address):
        """A page closed or reloaded while it was answered is no error: only the rest is printed."""
        import sys
        if isinstance(sys.exc_info()[1], (ConnectionAbortedError, ConnectionResetError, BrokenPipeError)):
            return
        super().handle_error(request, client_address)


class Handler(http.server.BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def send(self, code, body, kind="application/json; charset=utf-8"):
        data = body if isinstance(body, bytes) else (body if isinstance(body, str) else
                                                      json.dumps(body, ensure_ascii=False)).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        from urllib.parse import parse_qs, unquote, urlparse
        url = urlparse(self.path)
        parts = [unquote(p) for p in url.path.strip("/").split("/") if p]
        hub = self.server.hub
        if parts == ["api", "projects"]:
            return self.send(200, [hub.summary(p) for p in hub.projects()])
        if parts == ["api", "session"]:
            return self.send(200, {"token": self.server.token})
        if len(parts) == 4 and parts[:2] == ["api", "projects"] and parts[3] in ("state", "events"):
            p = next((p for p in hub.projects() if p["id"] == parts[2]), None)
            if not p:
                return self.send(404, {"error": "no such project"})
            n = int((parse_qs(url.query).get("n") or ["100"])[0])
            state, events, source, error = hub.read(p, max(1, min(n, 1000)))
            if parts[3] == "events":
                return self.send(200, events)
            return self.send(200 if state else 404, state or {"error": error or "no state yet"})
        if self.server.ui:
            return self.static(url.path)
        if parts:
            return self.send(404, {"error": "not found"})
        return self.send(200, plain_page(hub), "text/html; charset=utf-8")

    def refuse(self, status, code, message):
        return self.send(status, {"error": code, "message": message})

    def trusted(self):
        """The request comes from the dashboard this server serves, not from another site."""
        port = self.server.server_address[1]
        host = (self.headers.get("Host") or "").lower()
        if host not in (f"127.0.0.1:{port}", f"localhost:{port}"):
            return False
        origin = (self.headers.get("Origin") or "").lower()
        if origin and origin not in (f"http://127.0.0.1:{port}", f"http://localhost:{port}"):
            return False
        return secrets.compare_digest(self.headers.get("X-Agentic-Token") or "", self.server.token)

    def do_POST(self):
        from urllib.parse import unquote, urlparse
        import agentic_board_answer as board_answer
        parts = [unquote(p) for p in urlparse(self.path).path.strip("/").split("/") if p]
        if not (len(parts) == 4 and parts[:2] == ["api", "projects"] and parts[3] == "answer"):
            return self.refuse(404, "not_found", "Route inconnue.")
        if not self.trusted():
            return self.refuse(403, "forbidden", "Requête refusée : jeton ou origine invalide.")
        p = next((p for p in self.server.hub.projects() if p["id"] == parts[2]), None)
        if not p:
            return self.refuse(404, "unknown_project", "Projet inconnu sur ce hub.")
        why = board_answer.blocked(p)
        if why:
            return self.refuse(409, "not_answerable", why)
        try:
            length = int(self.headers.get("Content-Length") or 0)
            body = json.loads(self.rfile.read(min(length, 100_000)) or b"{}")
            qid, text = str(body.get("question") or ""), body.get("answer")
            validated = body.get("validated")
        except (ValueError, AttributeError):
            return self.refuse(400, "bad_request", "Corps JSON attendu : question, answer, validated.")
        if not isinstance(text, str):
            return self.refuse(422, "empty_answer", "La réponse est vide.")
        try:
            return self.send(200, board_answer.answer(p["local"], qid, text, validated is True))
        except board_answer.Refused as e:
            return self.refuse(e.status, e.code, e.message)
        except SystemExit as e:
            return self.refuse(500, "failed", str(e))

    def static(self, path):
        import mimetypes
        base = os.path.realpath(self.server.ui)
        rel = path.lstrip("/") or "index.html"
        target = os.path.realpath(os.path.join(base, rel))
        if os.path.commonpath([base, target]) != base or not os.path.isfile(target):
            return self.send(404, {"error": "not found"})
        with open(target, "rb") as f:
            self.send(200, f.read(), mimetypes.guess_type(target)[0] or "application/octet-stream")


def plain_page(hub):
    e = html.escape
    rows = []
    for s in (hub.summary(p) for p in hub.projects()):
        counts = s.get("counts") or {}
        open_ = sum(v for k, v in counts.items() if k != "done")
        pub = s.get("published") or {}
        rows.append(f"<tr><td><b>{e(s['name'])}</b><br><small>{e(s['url'])}</small></td>"
                    f"<td>{e(s['source'])}</td><td>{'▶' if s['runner']['running'] else ''}</td>"
                    f"<td>{open_} ouvertes · {counts.get('done', 0)} livrées</td><td>{s.get('pending', 0)}</td>"
                    f"<td>{e(pub.get('machine', ''))} {e(pub.get('at', '') or s.get('generated_at', ''))}</td>"
                    f"<td>{e(s['error'])}</td></tr>")
    return (f"<!DOCTYPE html><html lang=fr><meta charset=utf-8><title>agentic board · {e(hub.hub)}</title>"
            "<style>body{font:14px system-ui;margin:24px;background:#111;color:#ddd}td,th{padding:6px 10px;"
            "border-bottom:1px solid #333;text-align:left}small{color:#888}</style>"
            f"<h1>Hub {e(hub.hub)}</h1><table><tr><th>Projet</th><th>Source</th><th>Runner</th><th>Tâches</th>"
            "<th>Questions</th><th>Publié</th><th></th></tr>" + "".join(rows) + "</table>"
            "<p><small>Données : /api/projects. Le vrai tableau de bord : --ui.</small></p></html>")


def serve(hub_name, port, refresh, ui, open_page):
    hub = Hub(hub_name)
    if not hub.projects():
        raise SystemExit(f"agentic board: hub '{hub_name}' is empty; add a project: agentic board add <url>")

    def loop():
        while True:
            hub.refresh()
            time.sleep(refresh)

    threading.Thread(target=loop, daemon=True).start()
    srv = Server(hub, port, ui)
    url = f"http://127.0.0.1:{srv.server_address[1]}/"
    print(f"agentic board · hub {hub_name} · {len(hub.projects())} projets · {url} · Ctrl+C pour arrêter", flush=True)
    if open_page:
        webbrowser.open(url)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        srv.server_close()
    return 0


def opt(args, name, default):
    return args[args.index(name) + 1] if name in args and args.index(name) + 1 < len(args) else default


def main(args):
    if "-h" in args or "--help" in args:
        print(__doc__)
        return 0
    hub = opt(args, "--hub", "pro")
    if args[:1] == ["add"] and len(args) > 1:
        print(add(args[1], hub, opt(args, "--local", "")))
        return 0
    if args[:1] == ["remove"] and len(args) > 1:
        projects = read_hub(hub)
        kept = [p for p in projects if not same_url(p["url"], args[1]) and p["id"] != args[1]]
        write_hub(hub, kept)
        print(f"hub {hub}: {len(projects) - len(kept)} removed")
        return 0
    if args[:1] == ["list"]:
        for p in read_hub(hub):
            print(f"{p['id']:20} {p['url']}" + (f"  (local: {p['local']})" if p["local"] else ""))
        print(f"({hub_file(hub)})")
        return 0
    return serve(hub, int(opt(args, "--port", DEFAULT_PORT)), float(opt(args, "--refresh", 45)),
                 opt(args, "--ui", None) or default_ui(), "--open" in args)
