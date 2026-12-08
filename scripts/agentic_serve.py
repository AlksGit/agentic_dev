"""agentic serve: the validation page of one project, on 127.0.0.1.

One small server per project, started on demand by `agentic preview --open` and detached
from it, so that the page outlives the Claude session. It serves:
  /                   the validation page: a tab per preview view, the questions on the side
  /view/<group>/<f>   the files of a preview worktree (group: common or a task id)
  /agentic/version    changes when the preview is rebuilt; the open tab polls it and reloads
  /agentic/ping       which project it serves, and how long since a tab last polled
It stops by itself after IDLE seconds without any request (an open tab keeps it alive).
"""
import html
import http.server
import json
import mimetypes
import os
import socket
import subprocess
import sys
import threading
import time
import urllib.request
import webbrowser

from agentic_preview import report_path
from agentic_run import runner_dir

SCRIPT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "agentic.py")
DEFAULT_PORT = 8765
IDLE = 20 * 60
FRESH = 6  # seconds: an open tab polls every 2 s


def load_report(path):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {"groups": [], "questions": [], "views": [], "configured": False}


def version(path):
    try:
        return str(os.path.getmtime(path))
    except OSError:
        return "0"


def tabs(report):
    """[(tab id, label, src or None, error lines)] for every group and view."""
    out = []
    for g in report.get("groups", []):
        views = g.get("views", report.get("views")) or []
        if not g.get("ok"):
            out.append((f"{g['id']}-0", g["label"], None, g.get("output") or ["preview failed"]))
            continue
        for i, view in enumerate(views or [""]):
            label = g["label"] + (f" · {view}" if len(views) > 1 else "")
            src = view if "://" in view else f"/view/{g['id']}/{view}"
            out.append((f"{g['id']}-{i}", label, src if view else None,
                        [] if view else ["preview_open is empty in .claude/agentic.json"]))
    return out


def page(root, report):
    e = html.escape
    items = tabs(report)
    buttons = "".join(f'<button data-tab="{e(t)}">{e(label)}</button>' for t, label, _, _ in items)
    panes = "".join(
        f'<section id="{e(t)}">' + (f'<iframe src="{e(src)}"></iframe>' if src else
                                    "<pre>" + e("\n".join(err)) + "</pre>") + "</section>"
        for t, _, src, err in items)
    questions = "".join(
        f'<li><b>{e(q["id"])}</b> {e(q["question"])}<p>{e(q.get("context", ""))}</p></li>'
        for q in report.get("questions", []))
    empty = "" if items else "<p class=empty>Rien à valider pour l'instant.</p>"
    return f"""<!DOCTYPE html>
<html lang="fr"><head><meta charset="utf-8"><title>Validation · {e(os.path.basename(root))}</title>
<style>
:root {{ color-scheme: dark; font: 14px/1.4 system-ui, sans-serif; }}
body {{ margin: 0; display: grid; grid-template-columns: 1fr 340px; height: 100vh; background: #111; color: #ddd; }}
main {{ display: flex; flex-direction: column; min-width: 0; }}
nav {{ display: flex; gap: 4px; padding: 6px; background: #1a1a1a; flex-wrap: wrap; }}
nav button {{ background: #262626; color: #ccc; border: 1px solid #333; border-radius: 6px; padding: 6px 10px; cursor: pointer; }}
nav button.on {{ background: #3b3b6b; color: #fff; border-color: #5a5aa0; }}
section {{ display: none; flex: 1; }} section.on {{ display: flex; }}
iframe {{ flex: 1; border: 0; background: #fff; }}
pre {{ padding: 16px; color: #f88; white-space: pre-wrap; }}
aside {{ overflow: auto; padding: 12px 16px; background: #161616; border-left: 1px solid #2a2a2a; }}
aside h2 {{ font-size: 15px; margin: 4px 0 10px; }} aside li {{ margin-bottom: 12px; }}
aside p {{ margin: 4px 0 0; color: #999; font-size: 12.5px; }}
.hint {{ color: #8c8; font-size: 12.5px; }} .empty {{ padding: 24px; color: #999; }}
</style></head><body>
<main><nav>{buttons}</nav>{panes}{empty}</main>
<aside><h2>À valider ({len(report.get("questions", []))})</h2><ol>{questions}</ol>
<p class=hint>Réponds dans Claude : /agentic:decide. Cette page se recharge seule.</p></aside>
<script>
const tabs = [...document.querySelectorAll("nav button")];
function pick(id) {{
  const want = tabs.find(b => b.dataset.tab === id) || tabs[0];
  if (!want) return;
  tabs.forEach(b => b.classList.toggle("on", b === want));
  document.querySelectorAll("section").forEach(s => s.classList.toggle("on", s.id === want.dataset.tab));
  history.replaceState(null, "", "#" + want.dataset.tab);
}}
tabs.forEach(b => b.onclick = () => pick(b.dataset.tab));
pick(location.hash.slice(1));
let seen = null;
setInterval(async () => {{
  try {{
    const v = await (await fetch("/agentic/version", {{cache: "no-store"}})).text();
    if (seen !== null && v !== seen) location.reload();
    seen = v;
  }} catch (e) {{}}
}}, 2000);
</script></body></html>"""


class Server(http.server.ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, root, port):
        super().__init__(("127.0.0.1", port), Handler)
        self.root, self.last_request, self.last_poll = root, time.time(), 0.0
        # Found once: a request must start no process. Started without a console (detached),
        # every console program it ran would flash a window on Windows, at each poll.
        self.report = report_path(root)


class Handler(http.server.BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def send(self, code, body, kind="text/plain; charset=utf-8"):
        data = body.encode("utf-8") if isinstance(body, str) else body
        self.send_response(code)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        srv = self.server
        srv.last_request = time.time()
        path = self.path.split("?", 1)[0].split("#", 1)[0]
        if path == "/agentic/ping":
            age = time.time() - srv.last_poll if srv.last_poll else None
            return self.send(200, json.dumps({"root": srv.root, "viewer_age": age}), "application/json")
        if path == "/agentic/version":
            srv.last_poll = time.time()
            return self.send(200, version(srv.report))
        if path in ("/", "/index.html"):
            return self.send(200, page(srv.root, load_report(srv.report)), "text/html; charset=utf-8")
        if path.startswith("/view/"):
            return self.static(path[len("/view/"):])
        return self.send(404, "not found")

    def do_POST(self):
        if self.path == "/agentic/stop":
            self.send(200, "stopping")
            threading.Thread(target=self.server.shutdown, daemon=True).start()
            return
        self.send(404, "not found")

    def static(self, rest):
        from urllib.parse import unquote
        group, _, rel = unquote(rest).partition("/")
        dirs = {g["id"]: g["dir"] for g in load_report(self.server.report).get("groups", [])}
        base = dirs.get(group)
        if not base:
            return self.send(404, "no such preview")
        base = os.path.realpath(base)
        target = os.path.realpath(os.path.join(base, rel))
        if os.path.commonpath([base, target]) != base or not os.path.isfile(target):
            return self.send(404, "not found")
        with open(target, "rb") as f:
            data = f.read()
        self.send(200, data, mimetypes.guess_type(target)[0] or "application/octet-stream")


def serve(root, port, idle=IDLE):
    srv = Server(root, port)
    thread = threading.Thread(target=srv.serve_forever, daemon=True)
    thread.start()
    try:
        while thread.is_alive():
            thread.join(5)
            if time.time() - srv.last_request > idle:
                srv.shutdown()
    finally:
        srv.server_close()


def ping(port):
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/agentic/ping", timeout=1) as r:
            return json.loads(r.read().decode("utf-8"))
    except (OSError, ValueError):
        return None


def port_free(port):
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        try:
            s.bind(("127.0.0.1", port))
            return True
        except OSError:
            return False


def same_root(a, b):
    return os.path.normcase(os.path.realpath(a or "")) == os.path.normcase(os.path.realpath(b or ""))


def ensure(root, cfg):
    """Return the port of this project's server, starting it when none answers."""
    first = int(cfg.get("preview_port") or DEFAULT_PORT)
    for port in range(first, first + 20):
        info = ping(port)
        if info and same_root(info.get("root"), root):
            return port
        if info is None and port_free(port):
            break
    else:
        raise SystemExit(f"agentic preview: no free port from {first} to {first + 19}")
    env = dict(os.environ, CLAUDE_PROJECT_DIR=root)
    opts = {"cwd": root, "env": env, "stdin": subprocess.DEVNULL, "stdout": subprocess.DEVNULL,
            "stderr": subprocess.DEVNULL, "close_fds": True}
    if os.name == "nt":
        # Its own hidden console, not none: what it runs then opens no window either.
        opts["creationflags"] = subprocess.CREATE_NO_WINDOW | subprocess.CREATE_NEW_PROCESS_GROUP
    else:
        opts["start_new_session"] = True
    subprocess.Popen([sys.executable, SCRIPT, "serve", "--port", str(port)], **opts)
    for _ in range(40):
        info = ping(port)
        if info and same_root(info.get("root"), root):
            return port
        time.sleep(0.2)
    raise SystemExit(f"agentic preview: the page server did not start on port {port}")


def show(root, cfg, opener=webbrowser.open):
    """Make sure the page is served; open it only when no tab shows it. Returns (url, opened)."""
    port = ensure(root, cfg)
    url = f"http://127.0.0.1:{port}/"
    info = ping(port) or {}
    age = info.get("viewer_age")
    if age is not None and age < FRESH:
        return url, False
    opener(url)
    return url, True


def main(root, cfg, args):
    port = int(args[args.index("--port") + 1]) if "--port" in args else int(cfg.get("preview_port") or DEFAULT_PORT)
    if not runner_dir(root):
        raise SystemExit("agentic serve: not a git repository")
    serve(root, port)
    return 0
