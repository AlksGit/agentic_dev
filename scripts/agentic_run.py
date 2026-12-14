"""agentic run: work through the ready tasks headless, one `claude -p` session per task.

Each claimed task gets its own branch and worktree under .claude/worktrees/<id>. The
runner alone writes on the integration branch, from its own detached worktree
(.claude/worktrees/_integration), and publishes by fast-forward: the user's checkout is
never reset, a change it would overwrite only delays the publication.

Sessions never ask: they end with a line `AGENTIC-RESULT: delivered|blocked|failed`.
The runner turns a block or a failure into a question in QUEUE.md, asks the user to
validate each delivery (humain criteria, and the merge below level 2), merges, runs the
check again on the merge, closes the task, and goes on until nothing is left that can be
done without the user. Then it says what waits and polls until the queue changes.

In the features workflow (`workflow: features`) the runner is agentic_run_features.py.

Its own state (state.json), the live event feed (events.jsonl) and the session logs live
in <git common dir>/agentic/runner/, outside every worktree, never versioned.
"""
import datetime
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time

import agentic as core
import agentic_issues
import agentic_work as work

PLUGIN_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPT = os.path.join(PLUGIN_ROOT, "scripts", "agentic.py")
WORKTREES = ".claude/worktrees"
CONTROL = "_integration"
RESULT_RE = re.compile(r"^\s*AGENTIC-RESULT:\s*(delivered|blocked|failed)\b[ \t]*\|?(.*)$", re.M)
YES_RE = re.compile(r"^\s*(1\b|valid|oui|ok\b|yes|go\b|merge|relanc|continu|publi)", re.I)
DATE_RE = re.compile(r"\s*\(\d{4}-\d\d-\d\d \d\d:\d\d(?: · [\w-]+)?\)\s*$")  # the date, and where it was answered
ACTIVE = ("running", "resume", "deliver", "merging", "waiting", "asking")

USAGE = """usage: agentic run [options]
  --parallel N       sessions at the same time (default runner_parallel, else 1)
  --level 1|2        autonomy level, overrides autonomy_level (2: merge without asking)
  --max-turns N      per session (default runner_budget.max_turns, else 40); a session that
                     runs out mid-work is continued by a new one, without asking
  --task-budget X    $ per task over all its sessions before asking (runner_budget.task_max_usd, 15)
  --budget USD       per session (default runner_budget.max_usd, else 3)
  --max-sessions N   sessions in a row without progress before asking the user (default 4)
  --model M          model of the sessions
  --poll S           seconds between two looks at the queue when idle (default 15)
  --once             stop when nothing is left to do instead of waiting
  --claude PATH      the claude executable (default: found on PATH)
  --how              print the command that starts the runner from any terminal"""


class Abort(Exception):
    pass


# Never a console window for a helper program, even from a process without a console.
NO_WINDOW = {"creationflags": subprocess.CREATE_NO_WINDOW} if os.name == "nt" else {}


class ProcessGroup:
    """Everything one session starts, so that nothing outlives it: a server left running holds
    ports and locks its worktree. On Windows a job object (every process the session starts
    joins it; closing it kills them all, also if the runner dies); elsewhere a process group."""

    def __init__(self):
        self.job, self.lock = None, threading.Lock()
        if os.name == "nt":
            try:
                self.job = _windows_job()
            except OSError:
                self.job = None  # no job: the session still runs, leftovers are not swept

    def popen_options(self):
        return {} if os.name == "nt" else {"start_new_session": True}

    def adopt(self, proc):
        if self.job:
            import ctypes
            ctypes.WinDLL("kernel32").AssignProcessToJobObject(self.job, int(proc._handle))

    def kill(self, proc):
        with self.lock:
            job, self.job = self.job, None
        if job:
            import ctypes
            k32 = ctypes.WinDLL("kernel32")
            k32.TerminateJobObject(job, 1)
            k32.CloseHandle(job)
        elif os.name != "nt" and proc is not None:
            import signal
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except OSError:
                pass


def _windows_job():
    import ctypes
    from ctypes import wintypes

    class Basic(ctypes.Structure):
        _fields_ = [("PerProcessUserTimeLimit", ctypes.c_int64), ("PerJobUserTimeLimit", ctypes.c_int64),
                    ("LimitFlags", wintypes.DWORD), ("MinimumWorkingSetSize", ctypes.c_size_t),
                    ("MaximumWorkingSetSize", ctypes.c_size_t), ("ActiveProcessLimit", wintypes.DWORD),
                    ("Affinity", ctypes.c_size_t), ("PriorityClass", wintypes.DWORD),
                    ("SchedulingClass", wintypes.DWORD)]

    class Extended(ctypes.Structure):
        _fields_ = [("BasicLimitInformation", Basic), ("IoInfo", ctypes.c_uint64 * 6),
                    ("ProcessMemoryLimit", ctypes.c_size_t), ("JobMemoryLimit", ctypes.c_size_t),
                    ("PeakProcessMemoryUsed", ctypes.c_size_t), ("PeakJobMemoryUsed", ctypes.c_size_t)]

    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.CreateJobObjectW.restype = wintypes.HANDLE
    job = k32.CreateJobObjectW(None, None)
    if not job:
        raise ctypes.WinError(ctypes.get_last_error())
    info = Extended()
    info.BasicLimitInformation.LimitFlags = 0x2000  # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
    if not k32.SetInformationJobObject(wintypes.HANDLE(job), 9, ctypes.byref(info), ctypes.sizeof(info)):
        k32.CloseHandle(wintypes.HANDLE(job))
        raise ctypes.WinError(ctypes.get_last_error())
    return wintypes.HANDLE(job)


def git(cwd, *args, timeout=300):
    try:
        out = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True,
                             encoding="utf-8", errors="replace", timeout=timeout, **NO_WINDOW)
    except (OSError, subprocess.SubprocessError) as e:
        return 1, str(e)
    return out.returncode, (out.stdout + out.stderr).strip()


# The events after which the published state is refreshed (agentic publish).
PUBLISH_ON = {"runner_start", "task_claimed", "session_start", "session_end", "question", "answer",
              "task_merged", "idle", "runner_stop"}


def ancestor(a, b, cwd):
    """True when commit a is an ancestor of (or equal to) commit b."""
    return git(cwd, "merge-base", "--is-ancestor", a, b)[0] == 0


def runner_dir(root):
    code, out = git(root, "rev-parse", "--path-format=absolute", "--git-common-dir")
    return os.path.join(out, "agentic", "runner") if code == 0 and out else ""


def events_path(root):
    d = runner_dir(root)
    return os.path.join(d, "events.jsonl").replace("\\", "/") if d else ""


def load_state(root):
    path = os.path.join(runner_dir(root), "state.json")
    # The runner may be replacing the file this very moment, which Windows refuses to readers:
    # retry before concluding there is no state, or a restarting runner forgets its tasks.
    for attempt in range(40):
        try:
            with open(path, encoding="utf-8") as f:
                return json.load(f)
        except PermissionError:
            time.sleep(0.05)
        except (OSError, ValueError):
            break
    return {"tasks": {}}


def look_at(task_text):
    """{AC id: where to look} from the '### À regarder' block the developer writes in Livré."""
    bounds = work.section_bounds(task_text, "Livré")
    if not bounds:
        return {}
    body = task_text[bounds[0]:bounds[1]]
    m = re.search(r"^### À regarder\s*$(.*?)(?=^### |\Z)", body, re.M | re.S)
    out = {}
    for line in (m.group(1) if m else "").splitlines():
        item = re.match(r"^- (AC\d+)\s*[:·—-]\s*(.+)$", line.strip())
        if item:
            out[item.group(1)] = item.group(2).strip()
    return out


def exclude_worktrees(root):
    """Keep .claude/worktrees out of the user's git status, without a versioned change."""
    code, common = git(root, "rev-parse", "--path-format=absolute", "--git-common-dir")
    if code:
        return
    exclude = os.path.join(common, "info", "exclude")
    os.makedirs(os.path.dirname(exclude), exist_ok=True)
    try:
        with open(exclude, encoding="utf-8") as f:
            if "/.claude/worktrees/" in f.read().split():
                return
    except OSError:
        pass
    with open(exclude, "a", encoding="utf-8", newline="\n") as f:
        f.write("\n/.claude/worktrees/\n")


def stamp():
    return datetime.datetime.now().isoformat(timespec="seconds")


def tail(text, n=6):
    lines = [l for l in str(text).strip().splitlines() if l.strip()]
    return " / ".join(lines[-n:])[:600]


def one_line(text, n=200):
    return re.sub(r"\s+", " ", str(text)).strip()[:n]


def cli(cwd, *args):
    """Run the agentic CLI in another checkout: a subprocess, so no global state leaks."""
    env = dict(os.environ, CLAUDE_PROJECT_DIR=cwd, PYTHONIOENCODING="utf-8")
    out = subprocess.run([sys.executable, SCRIPT, *args], cwd=cwd, env=env, capture_output=True,
                         text=True, encoding="utf-8", errors="replace", timeout=work.CMD_TIMEOUT + 60)
    return out.returncode, (out.stdout + out.stderr).strip()


def opt(args, name, default=None, cast=str):
    if name in args:
        i = args.index(name)
        if i + 1 >= len(args):
            raise SystemExit(f"agentic run: {name} needs a value")
        return cast(args[i + 1])
    return default


def path_pattern(path):
    """A regex for path in any spelling a session uses: C:\\x\\y, C:/x/y, /c/x/y (Git Bash)."""
    path = os.path.abspath(path).replace("\\", "/")
    drive, rest = os.path.splitdrive(path)
    parts = [re.escape(p) for p in rest.strip("/").split("/") if p]
    head = (rf"(?:{re.escape(drive[0])}:|/{re.escape(drive[0])})" if drive else "")
    return re.compile(head + "".join(r"[\\/]+" + p for p in parts) + r"(?![\w.-])", re.I)


def slug_pattern(path):
    return re.compile(re.escape(re.sub(r"[^A-Za-z0-9]", "-", os.path.abspath(path))), re.I)


def scrubber(root):
    """Turns the machine's paths into short ones: a task's worktree drops out, the project
    becomes '.', the home folder '~'. Events leave the machine (agentic publish): they must not
    carry the user's folder names."""
    home = os.path.expanduser("~")
    rules = [(path_pattern(os.path.join(root, *WORKTREES.split("/"))), "<wt>"),
             (path_pattern(root), "."), (path_pattern(home), "~"),
             # Claude Code names its folder of a project after the path, each other sign a '-'.
             (slug_pattern(root), "<project>"), (slug_pattern(home), "<home>")]

    def scrub(text):
        for pattern, short in rules:
            text = pattern.sub(short, text)
        return text
    return scrub


def summarize_tool(name, data):
    data = data or {}
    for key in ("command", "file_path", "notebook_path", "pattern", "skill", "description", "url", "query"):
        if data.get(key):
            value = str(data[key])
            if key.endswith("path"):
                value = value.replace("\\", "/").split("/.claude/worktrees/")[-1]
            return one_line(value, 140)
    return ""


class Session(threading.Thread):
    """One headless claude session; streams its events, keeps the final result."""

    def __init__(self, runner, task_id, cwd, number, prompt, command=None):
        super().__init__(daemon=True)
        self.runner, self.task_id, self.cwd, self.number, self.prompt = runner, task_id, cwd, number, prompt
        self.command = command
        self.result_text, self.cost, self.turns, self.subtype, self.error = "", 0.0, 0, "", ""
        self.proc = None
        self.running = {}  # tool_use id -> (tool, detail, started): commands not answered yet
        self.heard = self.pulsed = time.time()

    PULSE = 120  # seconds of silence before the runner says what the session is doing

    def pulse(self):
        """A sign of life while a command runs long, or while the model thinks: the log and the
        board show what the session does, not only when it last did something."""
        now = time.time()
        if now - max(self.heard, self.pulsed) < self.PULSE:
            return
        self.pulsed = now
        if self.running:
            tool, detail, started = min(self.running.values(), key=lambda v: v[2])
            minutes = int((now - started) // 60)
            self.runner.emit("busy", self.task_id, tool=tool, detail=detail, minutes=minutes)
            self.runner.say(f"en cours depuis {minutes} min : {tool} {detail}", self.task_id)
        else:
            minutes = int((now - self.heard) // 60)
            self.runner.emit("busy", self.task_id, tool="", detail="réflexion", minutes=minutes)
            self.runner.say(f"réfléchit depuis {minutes} min", self.task_id)

    def run(self):
        r = self.runner
        log_path = os.path.join(r.dir, "logs", f"{self.task_id}-{self.number}.jsonl")
        env = dict(work.child_env(self.cwd), CLAUDE_PROJECT_DIR=self.cwd, AGENTIC_RUNNER="1")  # hooks: a runner session
        env.pop("CLAUDECODE", None)
        group = ProcessGroup()
        try:
            with open(log_path, "w", encoding="utf-8", newline="\n") as log:
                self.proc = subprocess.Popen(self.command or r.session_command(), cwd=self.cwd, env=env, stdin=subprocess.PIPE,
                                             stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                                             encoding="utf-8", errors="replace",
                                             **work.background(group.popen_options()))
                group.adopt(self.proc)
                # When claude exits, whatever it left running goes too; that also closes the
                # output pipe a leftover may hold, which would keep the reading below waiting.
                threading.Thread(target=lambda: (self.proc.wait(), group.kill(self.proc)), daemon=True).start()
                self.proc.stdin.write(self.prompt)
                self.proc.stdin.close()
                with self.proc.stdout:
                    for line in self.proc.stdout:
                        log.write(line)
                        log.flush()
                        self.handle(line)
                self.proc.wait()
        except OSError as e:
            self.error = f"cannot start claude: {e}"
        finally:
            group.kill(self.proc)

    def handle(self, line):
        try:
            evt = json.loads(line)
        except ValueError:
            return
        r, tid = self.runner, self.task_id
        self.heard = time.time()
        if evt.get("type") == "user":
            for part in (evt.get("message") or {}).get("content") or []:
                if isinstance(part, dict) and part.get("type") == "tool_result":
                    self.running.pop(part.get("tool_use_id"), None)
        if evt.get("type") == "assistant":
            for part in (evt.get("message") or {}).get("content") or []:
                if part.get("type") == "tool_use":
                    detail = summarize_tool(part.get("name"), part.get("input"))
                    self.running[part.get("id")] = (part.get("name"), detail, time.time())
                    r.emit("tool", tid, tool=part.get("name"), detail=detail)
                    r.say(f"{part.get('name')} {detail}", tid)
                elif part.get("type") == "text" and part.get("text", "").strip():
                    r.emit("text", tid, text=one_line(part["text"], 400))
                    r.say("» " + one_line(part["text"], 110), tid)
        elif evt.get("type") == "result":
            self.result_text = evt.get("result") or ""
            self.cost = float(evt.get("total_cost_usd") or 0)
            self.turns = evt.get("num_turns") or 0
            self.subtype = evt.get("subtype") or ""

    def stop(self):
        if self.proc and self.proc.poll() is None:
            self.proc.terminate()


START_RETRIES, START_DELAY = 3, 60  # claude not found: tries again before asking the user


class Runner:
    def __init__(self, root, cfg, args, claude_cmd=None):
        self.root, self.cfg = root, cfg
        self.integ = work.integration(cfg)
        self.tasks_rel = cfg.get("tasks_dir", "tasks").strip("/")
        budget = cfg.get("runner_budget") or {}
        self.level = opt(args, "--level", cfg.get("autonomy_level", 1), int)
        self.parallel = max(1, opt(args, "--parallel", cfg.get("runner_parallel", 1), int))
        self.max_turns = opt(args, "--max-turns", budget.get("max_turns", 40), int)
        self.budget = opt(args, "--budget", budget.get("max_usd", 3), float)
        self.max_sessions = opt(args, "--max-sessions", 4, int)
        self.task_budget = opt(args, "--task-budget", budget.get("task_max_usd", 15), float)
        self.model = opt(args, "--model", "")
        self.poll = opt(args, "--poll", 15, float)
        self.once = "--once" in args
        exe = opt(args, "--claude") or shutil.which("claude")
        self.claude = claude_cmd or ([exe] if exe else None)
        self.wt_root = os.path.join(root, *WORKTREES.split("/"))
        self.control = os.path.join(self.wt_root, CONTROL)
        self.dir = runner_dir(root)
        self.state = load_state(root)
        self.state.setdefault("tasks", {})
        self.sessions = {}
        self.refused = {}  # task id -> integration tip when it was refused; retried once it moves
        self.idle_key, self.idle_at = None, 0.0
        self.lock = threading.Lock()
        # Shared project: claims and merges go to this remote first, so git arbitrates
        # between the runners of several people (collaboration.md).
        self.remote = (cfg.get("shared_remote") or "").strip()
        self.fetched_at = 0.0
        self.remote_down = False
        self.publish_due, self.published_at = False, 0.0
        self.scrub = scrubber(root)
        # Issues assigned to the user (collaboration.md §2): off unless issue_host is set.
        self.issues = agentic_issues.Desk(self) if cfg.get("issue_host") == "github" else None

    # ---- output ----------------------------------------------------------------------

    def emit(self, event, task=None, **data):
        if event in PUBLISH_ON:
            self.publish_due = True
        data = {k: self.scrub(v) if isinstance(v, str) else v for k, v in data.items()}
        line = json.dumps({"ts": stamp(), "type": event, "task": task, **data}, ensure_ascii=False)
        with self.lock:
            with open(os.path.join(self.dir, "events.jsonl"), "a", encoding="utf-8", newline="\n") as f:
                f.write(line + "\n")

    def publish_state(self, force=False):
        """The project's state on its remote for `agentic board` (state_remote): at every event
        that matters, and once a minute while sessions run, so the last tool shows."""
        if not (self.cfg.get("state_remote") or "").strip():
            return
        now = time.time()
        if not (force or self.publish_due or (self.sessions and now - self.published_at >= 60)):
            return
        self.publish_due, self.published_at = False, now
        import agentic_publish
        tasks, queue = self.load(self.control)
        ok, message = agentic_publish.publish(self.root, self.cfg, tasks, queue, base=self.control)
        if not ok:
            self.say(f"état non publié : {message}")

    def say(self, message, task=None):
        with self.lock:
            print(f"{datetime.datetime.now():%H:%M:%S} {task or 'runner':9} {message}", flush=True)

    def save(self):
        self.state["updated"] = stamp()
        if not core.write_json(os.path.join(self.dir, "state.json"), self.state):
            # Still held open by a reader after the retries: the next save writes it.
            self.say("state.json occupé par un lecteur, enregistré au prochain tour")

    # ---- integration branch, written only from the control worktree --------------------

    def tip(self):
        code, out = git(self.root, "rev-parse", "--verify", "-q", f"refs/heads/{self.integ}")
        return out if code == 0 else ""

    def prepare(self):
        os.makedirs(os.path.join(self.dir, "logs"), exist_ok=True)
        exclude_worktrees(self.root)
        git(self.root, "worktree", "prune")
        if not os.path.isdir(os.path.join(self.control, ".git")) and not os.path.isfile(os.path.join(self.control, ".git")):
            code, out = git(self.root, "worktree", "add", "--detach", self.control, self.integ)
            if code:
                raise SystemExit(f"agentic run: cannot create {self.control}: {out}")

    def sync_control(self):
        git(self.control, "merge", "--abort")
        git(self.control, "checkout", "--detach", "-f", self.tip())
        git(self.control, "clean", "-fdq")

    def integration_checkout(self):
        _, out = git(self.root, "worktree", "list", "--porcelain")
        path = None
        for line in out.splitlines():
            if line.startswith("worktree "):
                path = line[len("worktree "):]
            elif line.strip() == f"branch refs/heads/{self.integ}":
                return path
        return None

    def publish(self, sha, old):
        checkout = self.integration_checkout()
        if checkout:  # the user has it checked out: move it forward, never reset it
            index = f"{self.tasks_rel}/INDEX.md"
            dirty = [l.split(None, 1)[1] for l in git(checkout, "status", "--porcelain")[1].splitlines() if l.strip()]
            if dirty == [index]:
                # Only the generated index differs (a session ran `agentic index` without
                # committing): it is regenerated from the task files, nothing is lost.
                git(checkout, "checkout", "-q", "--", index)
            return git(checkout, "merge", "--ff-only", "-q", sha)
        return git(self.root, "update-ref", f"refs/heads/{self.integ}", sha, old)

    # ---- shared remote ------------------------------------------------------------------

    def remote_tip(self):
        """Fetch the shared integration branch: its sha, or '' when the remote has none yet.
        Raises Abort('remote: ...') when the remote cannot be reached."""
        ref = f"refs/remotes/{self.remote}/{self.integ}"
        code, out = git(self.root, "fetch", "-q", self.remote, f"+refs/heads/{self.integ}:{ref}", timeout=120)
        if code:
            if git(self.root, "ls-remote", "--exit-code", "--heads", self.remote, self.integ, timeout=60)[0] == 2:
                return ""
            raise Abort(f"remote: {self.remote} unreachable: {tail(out, 2)}")
        self.fetched_at = time.time()
        return git(self.root, "rev-parse", ref)[1]

    def refresh(self, every=30):
        """Bring the local integration branch up to the shared one when it is only behind,
        so that the next pick sees what others claimed. Diverged: left to transact."""
        if not self.remote or time.time() - self.fetched_at < every:
            return
        try:
            shared = self.remote_tip()
        except Abort as e:
            self.fetched_at = time.time()
            if not self.remote_down:
                self.say(f"{e} ; nouvel essai plus tard")
            self.remote_down = True
            return
        if self.remote_down:
            self.say(f"remote: {self.remote} joignable de nouveau")
        self.remote_down = False
        old = self.tip()
        if shared and shared != old and ancestor(old, shared, self.root):
            if self.publish(shared, old)[0] == 0:
                self.emit("integration", label=f"from {self.remote}", sha=shared[:8])

    def transact(self, label, op):
        """Run op(control) on the integration tip and publish its commits: on the shared
        remote first when there is one (a rejected push means someone else wrote: start over
        from their state), then locally.
        Returns (True, result), or (False, reason) when op aborted or publishing failed.
        Reasons starting with publish:, remote: or shared: are worth retrying later."""
        for _ in range(3):
            old = self.tip()
            shared = ""
            if self.remote:
                try:
                    shared = self.remote_tip()
                except Abort as e:
                    return False, str(e)
            self.sync_control()
            if shared and not ancestor(shared, old, self.root):
                code, out = git(self.control, "merge", "--no-edit", "-q", shared)
                if code:
                    self.sync_control()
                    return False, (f"shared: your {self.integ} and {self.remote}/{self.integ} diverge with "
                                   f"conflicts; merge them yourself: {tail(out, 3)}")
            try:
                result = op(self.control)
            except Abort as e:
                self.sync_control()
                return False, str(e)
            head = git(self.control, "rev-parse", "HEAD")[1]
            if head == old and (not self.remote or head == shared):
                return True, result
            if self.remote and head != shared:
                code, out = git(self.control, "push", "-q", self.remote, f"{head}:refs/heads/{self.integ}",
                                timeout=180)
                if code:
                    if re.search(r"rejected|fetch first|non-fast-forward|stale info", out):
                        continue  # someone else published first: redo on top of their work
                    return False, f"remote: push to {self.remote} failed: {tail(out, 3)}"
            if head == old:
                return True, result
            code, out = self.publish(head, old)
            if code == 0:
                self.emit("integration", label=label, sha=head[:8])
                return True, result
            if self.remote:  # it is shared already; the local branch catches up in refresh()
                self.emit("integration", label=f"{label} ({self.remote} only)", sha=head[:8])
                self.say(f"publié sur {self.remote} ; ta branche {self.integ} locale suivra "
                         f"quand ton checkout le permettra ({tail(out, 1)})")
                return True, result
            if self.tip() == old:  # no race: the user's working tree is in the way
                return False, f"publish: {tail(out, 3)}"
        return False, "publish: the integration branch keeps moving"

    def load(self, cwd):
        tasks_dir = os.path.join(cwd, self.tasks_rel)
        return core.load_tasks(tasks_dir), core.parse_queue(os.path.join(tasks_dir, "QUEUE.md"))

    def commit(self, cwd, paths, message):
        git(cwd, "add", "--", *paths)
        code, _ = git(cwd, "diff", "--cached", "--quiet")
        if code:
            git(cwd, "commit", "-q", "-m", message)

    # ---- queue ----------------------------------------------------------------------

    def add_question(self, cwd, letter, question, task_id, context, options):
        qpath = os.path.join(cwd, self.tasks_rel, "QUEUE.md")
        queue = core.parse_queue(qpath)
        nums = [int(k[1:]) for k in queue if k[0] == letter]
        qid = f"{letter}{max(nums) + 1 if nums else 1}"
        block = [f"## {qid} · {one_line(question, 300)}", f"- débloque : {task_id}",
                 f"- posée : {work.now()}, par runner", f"- contexte : {one_line(context, 600)}",
                 "- options :"]
        block += [f"  {i}. {one_line(o, 200)}" for i, o in enumerate(options, 1)]
        block.append("- réponse :")
        text = work.read(qpath) if os.path.exists(qpath) else "# File de décisions\n"
        work.write(qpath, text.rstrip("\n") + "\n\n" + "\n".join(block) + "\n")
        cli(cwd, "index")
        self.commit(cwd, [f"{self.tasks_rel}/QUEUE.md", f"{self.tasks_rel}/INDEX.md"], f"Ask {qid} for {task_id}")
        return qid

    def ask(self, tid, st, letter, question, context, options, kind):
        st["ask"] = {"letter": letter, "question": question, "context": context, "options": options, "kind": kind}
        st["status"] = "asking"
        ok, res = self.transact(f"ask for {tid}",
                                lambda c: self.add_question(c, letter, question, tid, context, options))
        if not ok:
            self.say(f"question pas encore inscrite ({res}) ; nouvel essai", tid)
            self.save()
            return
        st.pop("ask")
        st.update(status="waiting", waiting_on=res, waiting_kind=kind)
        if kind == "validation":  # the delivery passed every check: progress
            st["stalled"] = 0
        self.emit("question", tid, id=res, question=question, kind=kind)
        self.say(f"attend {res} : {question}", tid)
        self.save()

    # ---- tasks ----------------------------------------------------------------------

    def refusal_mark(self):
        """What a refused task waits for to be tried again: the integration tip moving."""
        return self.tip()

    def target(self, st):
        """The branch a task is merged into."""
        return self.integ

    def task_in(self, cwd, tid):
        tasks, _ = self.load(cwd)
        return next((t for t in tasks if t.id == tid), None)

    def pick(self, tasks, queue):
        ids = {t.id for t in tasks}
        for t in sorted(tasks, key=lambda t: t.id):
            if t.state != "ready" or t.no_code or self.refused.get(t.id) == self.refusal_mark():
                continue
            if self.state["tasks"].get(t.id, {}).get("status") in ACTIVE:
                continue
            if core.waits_for(t, tasks, queue) or core.check_task(t, ids, queue):
                continue
            return t
        return None

    def claim(self, task):
        def op(c):
            code, out = cli(c, "start", task.id, "--pushed-by-caller")
            if code:
                raise Abort(out)
            branch = re.search(r"branch (\S+) from", out).group(1)
            self.commit(c, [f"{self.tasks_rel}/{os.path.basename(task.path)}"], f"Start {task.id}")
            return branch

        ok, branch = self.transact(f"start {task.id}", op)
        if not ok:
            if not branch.startswith(("remote:", "shared:")):  # those pass: try again later
                self.refused[task.id] = self.refusal_mark()
            self.say(f"non prise : {tail(branch, 3)}", task.id)
            return False
        base = git(self.control, "rev-parse", "HEAD")[1]  # the claim, even if only on the remote
        wt = os.path.join(self.wt_root, task.id)
        exists = git(self.root, "rev-parse", "--verify", "-q", f"refs/heads/{branch}")[0] == 0
        args = ["worktree", "add", wt, branch] if exists else ["worktree", "add", "-b", branch, wt, base]
        code, out = git(self.root, *args)
        if code:
            self.refused[task.id] = self.refusal_mark()
            self.say(f"worktree impossible : {tail(out, 3)}", task.id)
            return False
        code, lines = self.install(wt)
        note = "" if code == 0 else (f"`{self.cfg.get('install_command')}` failed in your worktree: "
                                     f"{tail(chr(10).join(lines))}")
        self.state["tasks"][task.id] = {
            "title": task.title, "status": "resume", "branch": branch,
            "worktree": f"{WORKTREES}/{task.id}", "sessions": 0, "stalled": 0, "cost_usd": 0.0,
            "waiting_on": None, "waiting_kind": None, "note": note, "claimed": stamp()}
        self.emit("task_claimed", task.id, title=task.title, branch=branch)
        self.say(f"prise : {task.title} ({branch})", task.id)
        self.save()
        return True

    def adopt_orphans(self):
        """A runner stopped between its claim and saving its state (during install_command,
        say) leaves a task in-progress, on its branch, in the runner's own worktree, but
        unknown here: neither ready nor tracked, it would wait forever. Take it back. A task
        the user started by hand has no worktree under WORKTREES, so it is left alone."""
        tasks, _ = self.load(self.control)
        for t in tasks:
            branch = t.meta.get("branch", "").strip()
            if t.state != "in-progress" or t.id in self.state["tasks"] or not branch:
                continue
            wt = os.path.join(self.wt_root, t.id)
            if not os.path.isdir(wt):
                continue
            code, top = git(wt, "rev-parse", "--show-toplevel")
            if code or os.path.normcase(os.path.realpath(top)) != os.path.normcase(os.path.realpath(wt)):
                continue
            if git(wt, "branch", "--show-current")[1] != branch:
                continue
            code, lines = self.install(wt)  # the stop may have cut it short
            note = "The previous runner stopped right after claiming this task: start it."
            if code:
                note += (f" `{self.cfg.get('install_command')}` failed in your worktree: "
                         f"{tail(chr(10).join(lines))}")
            self.state["tasks"][t.id] = {
                "title": t.title, "status": "resume", "branch": branch,
                "worktree": f"{WORKTREES}/{t.id}", "sessions": 0, "stalled": 0, "cost_usd": 0.0,
                "waiting_on": None, "waiting_kind": None, "note": note, "claimed": stamp()}
            self.emit("task_claimed", t.id, title=t.title, branch=branch, adopted=True)
            self.say(f"reprise : {t.title} ({branch}), le runner précédent s'était arrêté juste après l'avoir prise", t.id)
        self.save()

    def cfg_at(self, cwd):
        """The settings as cwd has them now. Read at every step and at every merge, so that a
        fix of install_command or check_command merged on the integration branch applies
        without restarting the runner."""
        try:
            return core.load_config(cwd)
        except SystemExit:
            return self.cfg

    def install(self, cwd, cfg=None):
        """A fresh worktree has no dependencies: install_command puts them in (npm ci...)."""
        cmd = (cfg or self.cfg).get("install_command")
        return work.run_shell(work.install_command(cmd, cwd), cwd) if cmd else (0, [])

    def with_user(self, st, note):
        """The user's own words at validation travel with the next session."""
        said = st.get("user_said")
        return f"{note} When validating, the user said ({said}) — follow it." if said else note

    def user_name(self):
        return git(self.root, "config", "user.name")[1] or "l'utilisateur"

    def wt(self, st):
        return os.path.join(self.root, *st["worktree"].split("/"))

    def session_command(self, read_only=False):
        # Read only (an issue's answer): the tools that write are not there at all, and any
        # call outside the read-only list is denied, since nobody can answer a prompt.
        mode = (["--tools", "Read,Grep,Glob,Bash", "--allowedTools", ",".join(agentic_issues.READ_ONLY_ALLOWED),
                 "--permission-mode", "dontAsk"] if read_only else ["--permission-mode", "auto"])
        cmd = list(self.claude) + ["-p", *mode, "--permission-prompts", "none",
                                   "--output-format", "stream-json", "--verbose",
                                   "--max-turns", str(self.max_turns), "--max-budget-usd", str(self.budget)]
        if self.model:
            cmd += ["--model", self.model]
        import agentic_setup
        if not agentic_setup.installed_from_marketplace():
            cmd += ["--plugin-dir", PLUGIN_ROOT]
        return cmd

    def prompt(self, tid, st):
        lines = [f"Use the agentic dev skill (Skill tool, `agentic:dev`) to work on {tid}, in runner mode.",
                 f"You run headless, launched by `agentic run`: {tid} is already claimed and you are on its",
                 f"branch `{st['branch']}` in its own worktree. Follow the skill's 'Runner mode' section."]
        path = self.task_file(tid, st)
        if path:
            lines.append(f"Its task file: {path}")
        if st.get("note"):
            lines += ["", "Since the last session:", st["note"]]
        return "\n".join(lines) + "\n"

    def task_file(self, tid, st):
        """The task file the session works with: the one on the task's branch."""
        tasks_dir = core.tasks_path(self.wt(st), self.cfg)
        for name in sorted(os.listdir(tasks_dir)) if os.path.isdir(tasks_dir) else []:
            if name.startswith(tid + "-") and name.endswith(".md"):
                return os.path.join(tasks_dir, name).replace("\\", "/")
        return ""

    def launch(self, tid, st):
        # Count sessions since the last progress (a delivery that passed the checks, or an
        # answer of the user): rework after a refusal or a conflict is not going in circles.
        if st.get("stalled", 0) >= self.max_sessions:
            st["last_failure"] = st.get("note") or "—"
            self.ask(tid, st, "E", f"{tid} : {st['stalled']} sessions de suite sans progrès. Relancer ?",
                     f"branche {st['branch']} ; dernier constat : {st.get('note') or '—'}",
                     ["Relancer pour une session (recommandé si le constat est clair)",
                      "Je reprends la main (/agentic:dev)"], "failure")
            return
        if st.get("cost_usd", 0) >= self.task_budget and not st.get("budget_ok"):
            self.ask(tid, st, "E", f"{tid} : {st['cost_usd']:.2f} $ dépensés, plafond de la tâche "
                                   f"{self.task_budget:g} $. Continuer ?",
                     f"branche {st['branch']} ; {st['sessions']} sessions ; plafond : runner_budget.task_max_usd",
                     ["Continuer jusqu'au bout de la tâche", "Je reprends la main (/agentic:dev)"], "budget")
            return
        st["head_before"] = git(self.wt(st), "rev-parse", "HEAD")[1]
        n = st["sessions"] + 1
        session = Session(self, tid, self.wt(st), n, self.prompt(tid, st))
        st.update(status="running", sessions=n, stalled=st.get("stalled", 0) + 1)
        self.sessions[tid] = session
        self.emit("session_start", tid, n=n, note=st.get("note", ""))
        self.say(f"session {n} lancée" + (f" ({one_line(st['note'], 80)})" if st.get("note") else ""), tid)
        st["note"] = ""
        self.save()
        session.start()

    def on_session_end(self, tid, s):
        st = self.state["tasks"][tid]
        st["cost_usd"] = round(st.get("cost_usd", 0) + s.cost, 4)
        self.emit("session_end", tid, n=s.number, cost_usd=s.cost, turns=s.turns, subtype=s.subtype)
        matches = list(RESULT_RE.finditer(s.result_text or ""))
        if s.error:
            outcome, rest = "failed", s.error
        elif matches:
            outcome, rest = matches[-1].group(1), matches[-1].group(2).strip()
        else:
            outcome, rest = "failed", f"pas de ligne AGENTIC-RESULT ({s.subtype or 'fin inattendue'})"
        self.say(f"session {s.number} terminée : {outcome} · {s.turns} tours · {s.cost:.2f} $", tid)
        if not s.error:
            st.pop("start_failures", None)
        if outcome == "delivered":
            st["status"] = "deliver"
        elif outcome == "blocked":
            parts = [p.strip() for p in rest.split("|") if p.strip()]
            question = parts[0] if parts else "question sans texte"
            self.ask(tid, st, "D", f"{tid} : {question}", f"branche {st['branch']}", parts[1:] or ["(réponse libre)"],
                     "decision")
        elif (s.subtype or "").startswith("error_max") and not s.error:
            # Out of turns or budget mid-work: not a failure, the next session continues. Going
            # in circles is still caught: without new work, stalled keeps growing to the limit.
            moved = (git(self.wt(st), "rev-parse", "HEAD")[1] != st.get("head_before")
                     or bool(git(self.wt(st), "status", "--porcelain", "--untracked-files=no")[1]))
            if moved:
                st["stalled"] = 0
            limit = "turns" if "turns" in s.subtype else "budget"
            st.update(status="resume", note=self.with_user(
                st, f"The previous session ran out of {limit} ({s.turns} turns, {s.cost:.2f} $) before "
                    "finishing. Read the branch (git log, git status) and the task file, then continue "
                    "where it stopped. Commit each step that passes."))
            self.say(f"limite de {'tours' if limit == 'turns' else 'budget'} de la session atteinte"
                     f"{'' if moved else ', sans avancée'} : nouvelle session", tid)
        elif rest.startswith("cannot start claude") and st.get("start_failures", 0) < START_RETRIES:
            # claude missing for a moment (an update replacing it): try again, no question
            st["start_failures"] = st.get("start_failures", 0) + 1
            st.update(status="resume", retry_at=time.time() + START_DELAY, sessions=st["sessions"] - 1,
                      stalled=max(0, st.get("stalled", 1) - 1))
            self.say(f"{rest} : nouvel essai dans {START_DELAY} s ({st['start_failures']}/{START_RETRIES})", tid)
        else:
            st["last_failure"] = rest
            self.ask(tid, st, "E", f"{tid} : la session a échoué. Relancer ?",
                     f"{rest} ; journal : {tid}-{s.number}.jsonl dans {self.dir}",
                     ["Relancer (recommandé)", "Je reprends la main (/agentic:dev)"], "failure")
        self.save()

    def on_answer(self, tid, st, entry):
        qid, kind = st["waiting_on"], st["waiting_kind"]
        answer = DATE_RE.sub("", entry["answer"]).strip()
        yes = bool(YES_RE.match(answer))
        wt = self.wt(st)
        st.update(waiting_on=None, waiting_kind=None, stalled=0)
        self.emit("answer", tid, id=qid, answer=answer)
        if kind == "decision":
            task = self.task_in(wt, tid)
            text = work.read(task.path)
            _, end = work.section_bounds(text, "Contexte")
            text = f"{text[:end].rstrip()}\nDécision {qid} ({entry['question']}) : {answer}\n\n{text[end:]}"
            work.write(task.path, text)
            self.commit(wt, [os.path.relpath(task.path, wt).replace("\\", "/")], f"Record {qid} for {tid}")
            st.update(status="resume", note=f"The user answered {qid} ({entry['question']}): {answer}. "
                                             "It is recorded in the task's Contexte. Resume the work.")
        elif kind == "validation" and yes:
            for ac in st.get("human", []):
                cli(wt, "tick", tid, ac, "--by", "user", "--evidence", f"{qid} : {answer}")
            task = self.task_in(wt, tid)
            self.commit(wt, [os.path.relpath(task.path, wt).replace("\\", "/")], f"Validate {tid}")
            st.update(status="merging", approved=True, user_said=f"{qid}: {answer}")
        elif kind == "validation":
            st.update(status="resume", approved=False,
                      note=f"The user refused the delivery ({qid}): {answer}. Set the task back to "
                           "in-progress with `agentic state`, fix it, verify, and get a new review.")
        elif kind == "budget" and yes:
            st.update(status="resume", budget_ok=True, note=f"The user lets you go on past the task budget "
                                                              f"({qid}): {answer}. Continue.")
        elif yes:
            st.update(status="resume", note=f"The user relaunched you ({qid}): {answer}. "
                                             f"Previous stop: {st.get('last_failure') or '—'}")
        else:
            self.hand_back(tid, st)
        self.say(f"{qid} répondue : {answer}", tid)
        self.save()

    def hand_back(self, tid, st):
        wt = self.wt(st)
        code, out = git(self.root, "worktree", "remove", wt)
        st["status"] = "handed"
        self.emit("task_handed", tid)
        self.say(f"rendue : /agentic:dev {tid}" + ("" if code == 0 else f" (worktree gardé : {tail(out, 1)})"), tid)

    def deliver(self, tid, st):
        """The session says delivered: check it, then ask the user or merge."""
        wt = self.wt(st)
        task = self.task_in(wt, tid)
        text = work.read(task.path)
        reviews = re.findall(r"^### Revue \d+ — (acceptée|refusée)", text, re.M)
        if task.state != "review" or not reviews or reviews[-1] != "acceptée":
            st.update(status="resume", note=f"You reported delivered but the task is '{task.state}' and its last "
                                             "review is not accepted: finish the review cycle.")
            return
        code, out = cli(wt, "verify", tid)
        rel = os.path.relpath(task.path, wt).replace("\\", "/")
        self.commit(wt, [rel], f"Verify {tid}")
        if code:
            st.update(status="resume", note=f"`agentic verify {tid}` fails: {tail(out)}")
            return
        task = self.task_in(wt, tid)
        open_ = [a for a in task.criteria if a["done"] not in "xX"]
        unjudged = [a["id"] for a in open_ if a["method"] != "humain"]
        if unjudged:
            st.update(status="resume", note=f"Not validated yet: {', '.join(unjudged)}; the reviewer judges "
                                             "mesure criteria.")
            return
        human = [a for a in open_ if a["method"] == "humain"]
        if human or (self.level < 2 and not st.get("approved")):
            st["human"] = [a["id"] for a in human]
            what = (f"valider {', '.join(st['human'])}" if human else "")
            merge = f"merger dans {self.target(st)}" if self.level < 2 else ""
            question = f"{tid} livrée : {' et '.join(x for x in (what, merge) if x)} ?"
            look = look_at(work.read(task.path))
            context = f"{task.title} ; branche {st['branch']}"
            context += " ; aperçu commun : agentic preview --open" if self.cfg.get("preview_command") \
                else f", à voir dans {st['worktree']}"
            for a in human:
                context += f" ; {a['id']} : {a['text']} {a['detail'].strip()}"
                if look.get(a["id"]):
                    context += f" → à regarder : {look[a['id']]}"
            yes = "Validé" + (", merger" if self.level < 2 else "") + " (recommandé)"
            self.ask(tid, st, "V", question, context, [yes, "Refusé : dis ce qui ne va pas"], "validation")
            return
        self.merge(tid, st)

    def merge(self, tid, st):
        if time.time() < st.get("retry_at", 0):
            return
        wt = self.wt(st)
        code, out = git(wt, "merge", "--no-edit", "-q", self.integ)
        if code:
            git(wt, "merge", "--abort")
            st.update(status="resume", note=self.with_user(
                st, f"Merging {self.integ} into your branch conflicts: {tail(out, 4)}. "
                    f"Run `git merge {self.integ}`, resolve, verify, review again."))
            return

        def op(c):
            code, out = git(c, "merge", "--no-ff", "-q", "-m", f"Merge {tid}: {st['title']}", st["branch"])
            if code:
                raise Abort(f"conflict: {tail(out, 4)}")
            cfg = self.cfg_at(c)  # the merged branch may fix the commands themselves
            code, lines = self.install(c, cfg)
            if code:
                raise Abort(f"red: `{cfg['install_command']}` fails: {tail(chr(10).join(lines))}")
            exclusive = cfg.get("exclusive_checks", True)
            with (work.CheckLock(c, say=lambda m: self.say(m, tid)) if exclusive else work._nothing()):
                for cmd in (cfg.get("build_command"), cfg.get("check_command")):
                    if cmd:
                        code, lines = work.run_shell(cmd, c)
                        if code:
                            raise Abort(f"red: `{cmd}` fails after the merge: {tail(chr(10).join(lines))}")
            code, out = cli(c, "close", tid)
            if code:
                raise Abort(f"close: {tail(out, 3)}")
            git(c, "add", "-A", "--", self.tasks_rel)
            git(c, "commit", "-q", "-m", f"Close {tid}")

        ok, res = self.transact(f"merge {tid}", op)
        if not ok and str(res).startswith(("publish", "remote:", "shared:")):
            st.update(status="merging", retry_at=time.time() + 60)
            self.say(f"merge prêt, publication en attente ({res})", tid)
            return
        if not ok:
            st.update(status="resume", note=self.with_user(st, f"The merge into {self.integ} was not kept. {res}"))
            self.say(f"merge refusé : {one_line(res, 100)}", tid)
            return
        # Untracked leftovers (caches, builds) are not work: the check just passed on a clean
        # checkout of the merge. A modified tracked file is, so it keeps the worktree.
        status = git(wt, "status", "--porcelain")[1].splitlines()
        tracked = [l for l in status if not l.startswith("??")]
        code, out = git(self.root, "worktree", "remove", *([] if tracked else ["--force"]), wt)
        if code:
            self.say(f"worktree gardé : {tail(out, 1)}", tid)
        else:
            git(self.root, "branch", "-d", st["branch"])
        st.update(status="merged", merged=stamp())
        st.pop("retry_at", None)
        self.emit("task_merged", tid, branch=st["branch"])
        self.say(f"mergée dans {self.integ} et close ✓", tid)

    # ---- loop -----------------------------------------------------------------------

    def step(self):
        acted = False
        for tid, s in list(self.sessions.items()):
            if s.is_alive():
                s.pulse()
            else:
                del self.sessions[tid]
                self.on_session_end(tid, s)
                acted = True
        self.refresh()
        self.sync_control()
        self.cfg = self.cfg_at(self.control)
        tasks, queue = self.load(self.control)
        for tid, st in list(self.state["tasks"].items()):
            status = st.get("status")
            if status == "waiting":
                entry = queue.get(st.get("waiting_on") or "")
                if entry and entry["answer"]:
                    self.on_answer(tid, st, entry)
                    acted = True
            elif status == "asking":
                a = st["ask"]
                self.ask(tid, st, a["letter"], a["question"], a["context"], a["options"], a["kind"])
            elif status == "deliver":
                self.deliver(tid, st)
                acted = True
            elif status == "merging":
                if time.time() >= st.get("retry_at", 0):
                    self.merge(tid, st)
                    acted = True
            if st.get("status") == "resume" and tid not in self.sessions and len(self.sessions) < self.parallel \
                    and time.time() >= st.get("retry_at", 0):
                self.launch(tid, st)
                acted = True
        self.save()
        while len(self.sessions) < self.parallel:
            tasks, queue = self.load(self.control)
            task = self.pick(tasks, queue)
            if not task:
                break
            if not self.claim(task) and task.id not in self.refused:
                break  # the remote is out of reach or diverged: try again at the next poll
            st = self.state["tasks"].get(task.id)
            if st and st["status"] == "resume":
                self.launch(task.id, st)
            acted = True
        if self.issues:
            acted |= self.issues.step()
        self.publish_state()
        return acted

    def idle_report(self):
        tasks, queue = self.load(self.control)
        pending = {k: v for k, v in queue.items() if not v["answer"]}
        waiting = {}
        for t in tasks:
            if t.state == "done":
                continue
            for q in core.waits_for(t, tasks, queue):
                if q in pending:
                    waiting.setdefault(q, []).append(t.id)
        for qid in (self.issues.pending_questions() if self.issues else []):
            waiting.setdefault(qid, []).append("issue")
        busy = [tid for tid, st in self.state["tasks"].items() if st.get("status") == "merging"]
        key = (tuple(sorted(waiting)), tuple(busy), tuple(sorted(self.refused)))
        if key == self.idle_key:
            if time.time() - self.idle_at >= 300:  # a sign of life: status and board call a silent runner stopped
                self.idle_at = time.time()
                self.emit("idle", waiting=sorted(waiting), refused=sorted(self.refused))
            return
        self.idle_key, self.idle_at = key, time.time()
        self.emit("idle", waiting=sorted(waiting), refused=sorted(self.refused))
        if waiting:
            items = ", ".join(f"{q} ({', '.join(ids)})" for q, ids in sorted(waiting.items()))
            self.say(f"rien à faire sans toi. En attente : {items}. → /agentic:decide\a")
        elif busy:
            self.say(f"publication en attente pour {', '.join(busy)} : commite ou range tes changements sur {self.integ}")
        else:
            self.say("plus aucune tâche prête. → /agentic:pm pour la suite")
        if self.refused:
            self.say(f"non prises : {', '.join(sorted(self.refused))} (voir plus haut, puis agentic check)")

    def run(self):
        if self.level < 1:
            raise SystemExit("agentic run: autonomy level 0 asks before every step; use /agentic:dev instead")
        if not self.claude:
            raise SystemExit("agentic run: claude not found on PATH; pass --claude <path>")
        if not self.dir:
            raise SystemExit("agentic run: not a git repository")
        if not self.tip():
            raise SystemExit(f"agentic run: branch {self.integ} does not exist")
        self.prepare()
        for tid, st in self.state["tasks"].items():
            if st.get("status") == "running":  # the previous runner stopped mid-session
                st.update(status="resume", note="The previous runner stopped during your session: read the branch "
                                                "state and the task file, then continue.")
        self.adopt_orphans()
        self.emit("runner_start", level=self.level, parallel=self.parallel, max_turns=self.max_turns,
                  budget_usd=self.budget)
        self.say(f"niveau {self.level} · {self.parallel} en parallèle · {self.max_turns} tours et "
                 f"{self.budget:g} $ par session · Ctrl+C pour arrêter")
        try:
            while True:
                acted = self.step()
                if self.sessions or (self.issues and self.issues.sessions) or acted:
                    time.sleep(0.5)
                    continue
                self.idle_report()
                self.publish_state()
                if self.once:
                    break
                before = self.tip()
                waited = 0.0
                while waited < self.poll and self.tip() == before:
                    time.sleep(1)
                    waited += 1
        except KeyboardInterrupt:
            for s in self.sessions.values():
                s.stop()
            if self.issues:
                self.issues.stop()
            for s in self.sessions.values():
                s.join(timeout=10)
            self.say("arrêté ; les sessions interrompues reprendront au prochain agentic run")
        finally:
            self.save()
            self.emit("runner_stop")
            self.publish_state(force=True)
        return 0


def main(root, cfg, args):
    if "-h" in args or "--help" in args:
        print(USAGE)
        return 0
    if "--how" in args:
        import agentic_install
        print(f'cd "{root}"')
        if agentic_install.check(agentic_install.default_folder()) == 0:
            print("agentic run")
        else:
            print(f'python "{SCRIPT}" run')
            print("(once per machine, to type only `agentic run`: agentic install-cli)")
        return 0
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    if core.features_mode(cfg):
        import agentic_run_features
        return agentic_run_features.FeaturesRunner(root, cfg, args).run()
    return Runner(root, cfg, args).run()
