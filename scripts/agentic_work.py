"""Task lifecycle commands: start, state, verify, tick, close, current.

They edit task files deterministically so that no agent has to tick its own criteria
or hand-edit a state. Imported by agentic.py.
"""
import datetime
import hashlib
import json
import os
import re
import subprocess
import sys

import agentic as core

BRANCH_RE = re.compile(r"^(feat|fix)/(task-\d{3,})(?:-|$)", re.I)
CMD_TIMEOUT = 900


def git(root, *args):
    out = subprocess.run(["git", *args], cwd=root, capture_output=True, text=True,
                         encoding="utf-8", errors="replace", timeout=60)
    return out.returncode, out.stdout.strip()


def current_branch(root):
    code, out = git(root, "rev-parse", "--abbrev-ref", "HEAD")
    return out if code == 0 else ""


def task_id_of_branch(branch):
    m = BRANCH_RE.match(branch or "")
    return m.group(2).upper() if m else ""


def task_for_branch(tasks, branch):
    """The task worked on a branch: its id is in a task branch's name; a small feature's one
    task works on the feature branch itself, named in its file."""
    tid = task_id_of_branch(branch)
    if tid or not branch:
        return tid
    return next((t.id for t in tasks if t.meta.get("branch") == branch and t.state != "done"), "")


def integration(cfg):
    value = cfg.get("integration_branch") or "main"
    return value if isinstance(value, str) else value[0]


def now():
    return datetime.datetime.now().strftime("%Y-%m-%d %H:%M")


def find(tasks, task_id):
    for t in tasks:
        if t.id == task_id:
            return t
    raise SystemExit(f"agentic: {task_id} not found")


def read(path):
    with open(path, encoding="utf-8") as f:
        return f.read().replace("\r\n", "\n")


def write(path, text):
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)


def set_meta(text, key, value):
    pattern = re.compile(rf"^{re.escape(key)}:.*$", re.M)
    head, sep, body = text.partition("\n---\n")
    if pattern.search(head):
        head = pattern.sub(f"{key}: {value}", head, count=1)
    else:
        head += f"\n{key}: {value}"
    return head + sep + body


def set_ac(text, ac_id, done):
    mark = "x" if done else " "
    return re.sub(rf"^- \[[ xX]\] {re.escape(ac_id)} —", f"- [{mark}] {ac_id} —", text, count=1, flags=re.M)


def section_bounds(text, title):
    m = re.search(rf"^## {re.escape(title)}\s*$", text, re.M)
    if not m:
        return None
    nxt = re.search(r"^## ", text[m.end():], re.M)
    return m.end(), (m.end() + nxt.start()) if nxt else len(text)


def ensure_section(text, title):
    if section_bounds(text, title) is None:
        text = text.rstrip("\n") + f"\n\n## {title}\n"
    return text


def replace_subsection(text, section, sub, content):
    """Replace (or add) '### <sub>…' inside '## <section>' with content."""
    text = ensure_section(text, section)
    start, end = section_bounds(text, section)
    body = text[start:end]
    m = re.search(rf"^### {re.escape(sub)}.*$", body, re.M)
    block = content.rstrip("\n") + "\n"
    if m:
        nxt = re.search(r"^### ", body[m.end():], re.M)
        stop = m.end() + nxt.start() if nxt else len(body)
        body = body[:m.start()] + block + ("\n" if nxt else "") + body[stop:].lstrip("\n")
    elif body.strip():
        body = body.rstrip("\n") + "\n\n" + block
    else:
        body = "\n" + block
    if not body.startswith("\n"):
        body = "\n" + body
    tail = text[end:]
    return text[:start] + body.rstrip("\n") + "\n" + ("\n" + tail if tail else "")


def append_to_subsection(text, section, sub, line):
    text = ensure_section(text, section)
    start, end = section_bounds(text, section)
    body = text[start:end]
    m = re.search(rf"^### {re.escape(sub)}\s*$", body, re.M)
    if not m:
        return replace_subsection(text, section, sub, f"### {sub}\n{line}")
    nxt = re.search(r"^### ", body[m.end():], re.M)
    stop = m.end() + nxt.start() if nxt else len(body)
    chunk = body[m.end():stop].rstrip("\n") + "\n" + line + "\n" + ("\n" if nxt else "")
    body = body[:m.end()] + chunk + body[stop:].lstrip("\n")
    tail = text[end:]
    return text[:start] + body.rstrip("\n") + "\n" + ("\n" + tail if tail else "")


def command_of(ac):
    m = re.search(r"`([^`]+)`", ac["detail"])
    return m.group(1) if m else ""


VENV = ".venv"
BELOW_NORMAL = 0x00004000  # Windows priority class; children inherit it


def venv_bin(cwd):
    return os.path.join(cwd, VENV, "Scripts" if os.name == "nt" else "bin")


def child_env(cwd, env=None):
    """The environment of a command or session run in cwd. A Python virtual environment in
    cwd/.venv comes first on the PATH, also before it exists: an install command can create
    it (`python -m venv .venv && python -m pip install -e .`) and the second `python` is
    already the venv's. A venv ignores the user's own site-packages, so a package installed
    there for another tool no longer hides the version the project asks for."""
    env = dict(os.environ if env is None else env)
    env["PATH"] = venv_bin(cwd) + os.pathsep + env.get("PATH", "")
    if os.path.isdir(os.path.join(cwd, VENV)):
        env["VIRTUAL_ENV"] = os.path.join(cwd, VENV)
    return env


VENV_CREATE = re.compile(r"^\s*(python3?|py)\s+-m\s+venv\s+\.venv\s*&&\s*")


def install_command(cmd, cwd):
    """install_command as run in cwd. `python -m venv .venv && ...` skips the venv creation
    when cwd/.venv exists: the venv's python comes first on the PATH, and re-creating a venv
    from its own python fails on Windows (the running python.exe cannot be replaced)."""
    if cmd and os.path.isdir(os.path.join(cwd, VENV)):
        return VENV_CREATE.sub("", cmd, count=1)
    return cmd


def background(options=None):
    """Popen options that run a child, and everything it starts, below normal priority, so
    that test suites and agent sessions never take the machine from the user."""
    options = dict(options or {})
    if os.name == "nt":
        options["creationflags"] = options.get("creationflags", 0) | BELOW_NORMAL
    else:
        options["preexec_fn"] = lambda: os.nice(10)
    return options


def run_shell(cmd, root, timeout=CMD_TIMEOUT):
    try:
        out = subprocess.run(cmd, cwd=root, shell=True, capture_output=True, text=True, env=child_env(root),
                             encoding="utf-8", errors="replace", timeout=timeout, **background())
        lines = (out.stdout + out.stderr).strip().splitlines()
        return out.returncode, lines
    except subprocess.TimeoutExpired:
        return 124, [f"timeout after {int(timeout)} s"]


def fingerprint(root, cfg):
    """Hash of the code as it stands, task files excluded, so that ticking a task file or
    committing it does not invalidate a green verification."""
    tasks = cfg.get("tasks_dir", "tasks").strip("/")
    code, base = git(root, "merge-base", "HEAD", integration(cfg))
    if code != 0:
        base = "HEAD"
    # Hash the current content of every file that differs from the base, whether the change
    # is committed, staged, unstaged or untracked: committing must not change the result.
    h = hashlib.sha256()
    _, head = git(root, "rev-parse", "HEAD^{tree}") if base == "HEAD" else (0, "")
    h.update(head.encode("utf-8"))
    _, changed = git(root, "diff", "--name-only", base, "--", ".", f":(exclude){tasks}")
    _, untracked = git(root, "ls-files", "--others", "--exclude-standard", "--", ".", f":(exclude){tasks}")
    for name in sorted(set(changed.splitlines()) | set(untracked.splitlines())):
        h.update(b"\0" + name.encode("utf-8") + b"\0")
        try:
            with open(os.path.join(root, name), "rb") as f:
                h.update(f.read().replace(b"\r\n", b"\n"))
        except OSError:
            h.update(b"<deleted>")
    return h.hexdigest()


def stamp_path(root, task_id):
    code, gitdir = git(root, "rev-parse", "--absolute-git-dir")
    if code != 0:
        return ""
    return os.path.join(gitdir, "agentic", f"verified-{task_id}")


def is_verified(root, cfg, task_id):
    path = stamp_path(root, task_id)
    try:
        with open(path, encoding="utf-8") as f:
            return f.read().strip() == fingerprint(root, cfg)
    except OSError:
        return False


def save_stamp(root, cfg, task_id):
    path = stamp_path(root, task_id)
    if path:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(fingerprint(root, cfg))


# ---- commands -------------------------------------------------------------------------

def cmd_start(root, cfg, tasks, queue, args):
    if not args:
        raise SystemExit("usage: agentic start TASK-n [--fix] [--from TASK-k]")
    task = find(tasks, args[0])
    kind = "fix" if "--fix" in args else "feat"
    stack = args[args.index("--from") + 1] if "--from" in args else ""
    if task.no_code:
        raise SystemExit(f"agentic: {task.id} is a task without code (kind: sans-code): no branch. "
                         f"The PM gathers the evidence, the user ticks each criterion, then "
                         f"agentic close {task.id}.")
    errors = core.check_task(task, {t.id for t in tasks}, queue)
    if task.state != "ready":
        errors.append(f"state is '{task.state}', only a ready task can start")
    pending = [q for q in task.blocked_on if not queue.get(q, {}).get("answer")]
    if pending:
        errors.append(f"waits for {', '.join(pending)} in QUEUE.md: /agentic:decide")
    by_id = {t.id: t for t in tasks}
    base = integration(cfg)
    feature = None
    if core.features_mode(cfg):
        import agentic_feature
        features = agentic_feature.load(root, cfg)
        key = task.meta.get("feature", "").strip().lstrip("#")
        feature = features.get(key)
        if not feature:
            errors.append(f"no feature #{key}" if key else "no feature: the PM gives it one (feature: <issue number>)")
        elif feature.get("state") != "open":
            errors.append(f"feature #{key} is '{feature['state']}': no new work on it")
        else:
            base = feature["branch"]
            busy = [t.id for t in tasks if t.meta.get("branch") == base and t.state not in ("done", "ready")
                    and t.id != task.id]
            if feature.get("small") and busy:
                errors.append(f"small feature #{key}: {', '.join(busy)} already works on its branch")
    for dep in task.depends_on:
        d = by_id.get(dep)
        if d and d.state != "done":
            if dep == stack and d.meta.get("branch"):
                base = d.meta["branch"]
            else:
                errors.append(f"depends on {dep} ({d.state if d else 'missing'}); "
                              f"to stack on its branch: --from {dep}")
    rel = os.path.relpath(task.path, root).replace("\\", "/")
    remote = "" if feature else (cfg.get("shared_remote") or "").strip()
    if remote and not errors and "--pushed-by-caller" not in args:  # the runner arbitrates by its push
        errors += shared_claim_errors(root, remote, integration(cfg), rel)
    if errors:
        for e in errors:
            print(f"{task.id}: {e}")
        return 1
    slug = os.path.basename(task.path)[len(task.id) + 1:-3]
    branch = f"{kind}/{task.id.lower()}-{slug}"[:80]
    if feature and feature.get("small"):
        branch = feature["branch"]
    text = set_meta(set_meta(read(task.path), "state", "in-progress"), "branch", branch)
    if feature:
        # What the task's diff is read against: the feature branch it merges back into, even
        # when stacked; a small feature's task works on that branch, so against its base.
        text = set_meta(text, "base", feature["base"] if feature.get("small") else feature["branch"])
    owner = git(root, "config", "user.name")[1]
    if owner:
        text = set_meta(text, "owner", owner)
    write(task.path, text)
    if feature:
        import agentic_feature
        agentic_feature.sync_for(root, cfg, [task.id], queue)
        if feature.get("small"):
            print(f"{task.id}: in-progress, on the branch of its small feature, {branch}")
            print("Next, exactly:")
            print(f"  git checkout {branch}")
        else:
            where = "its feature" if base == feature["branch"] else f"stacked on {stack}; it merges into {feature['branch']}"
            print(f"{task.id}: in-progress, branch {branch} from {base} ({where})")
            print("Next, exactly:")
            print(f"  git checkout -b {branch} {base}")
        print("The task file stays local: never commit it.")
        return 0
    print(f"{task.id}: in-progress, branch {branch} from {base}")
    if base != integration(cfg):
        print(f"Stacked on {stack}: say so to the user; propagate its changes by merge, never rebase.")
    print("Next, exactly:")
    print(f"  git add {rel}")
    print(f'  git commit -m "Start {task.id}"')
    if remote:
        print(f"  git push {remote} {integration(cfg)}   (shared project: this push is the claim; rejected means")
        print(f"     someone published first: git fetch {remote}, then git merge {remote}/{integration(cfg)},")
        print(f"     then agentic start again)")
    print(f"  git checkout -b {branch} {base}")
    return 0


def shared_claim_errors(root, remote, integ, rel):
    """A shared project: the task must still be free on the remote, and HEAD must contain
    everything the remote has, or the claim's push would be rejected anyway."""
    ref = f"refs/remotes/{remote}/{integ}"
    code, _ = git(root, "fetch", "-q", remote, f"+refs/heads/{integ}:{ref}")
    if code:
        if git(root, "ls-remote", "--exit-code", "--heads", remote, integ)[0] == 2:
            return []  # the remote has no integration branch yet: the first push creates it
        return [f"shared project: {remote} cannot be reached, so the claim cannot be checked; retry online"]
    errors = []
    code, text = git(root, "show", f"{ref}:{rel}")
    if code == 0:
        state = re.search(r"^state:\s*(\S+)", text, re.M)
        owner = re.search(r"^owner:\s*(.+)$", text, re.M)
        if state and state.group(1) != "ready":
            who = f", taken by {owner.group(1).strip()}" if owner else ""
            errors.append(f"on {remote}/{integ} its state is '{state.group(1)}'{who}")
    if git(root, "merge-base", "--is-ancestor", ref, "HEAD")[0] != 0:
        errors.append(f"{remote}/{integ} has commits you lack: git pull --ff-only {remote} {integ} first")
    return errors


def cmd_state(root, cfg, tasks, queue, args):
    if len(args) < 2 or args[1] not in ("in-progress", "review", "blocked"):
        raise SystemExit("usage: agentic state TASK-n in-progress|review|blocked [--on Q1,Q2]")
    task = find(tasks, args[0])
    text = set_meta(read(task.path), "state", args[1])
    if args[1] == "blocked":
        if "--on" not in args:
            raise SystemExit("agentic: blocked needs --on <queue ids>")
        ids = args[args.index("--on") + 1]
        missing = [q for q in ids.split(",") if q not in queue]
        if missing:
            raise SystemExit(f"agentic: {', '.join(missing)} not in QUEUE.md; write the question first")
        text = set_meta(text, "blocked_on", "[" + ", ".join(ids.split(",")) + "]")
    if args[1] == "review" and not is_verified(root, cfg, task.id):
        raise SystemExit(f"agentic: run 'agentic verify {task.id}' until it is green before review")
    write(task.path, text)
    print(f"{task.id}: {args[1]}")
    import agentic_feature
    agentic_feature.sync_for(root, cfg, [task.id], queue)
    return 0


def pid_alive(pid):
    if pid <= 0:
        return False
    if os.name == "nt":  # os.kill(pid, 0) would terminate the process on Windows
        import ctypes
        k32 = ctypes.WinDLL("kernel32")
        k32.OpenProcess.restype = ctypes.c_void_p
        handle = k32.OpenProcess(0x00100000 | 0x1000, False, pid)  # SYNCHRONIZE | QUERY_LIMITED
        if not handle:
            return False
        running = k32.WaitForSingleObject(ctypes.c_void_p(handle), 0) == 0x102  # WAIT_TIMEOUT
        k32.CloseHandle(ctypes.c_void_p(handle))
        return running
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


class _nothing:
    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


class CheckLock:
    """One verification at a time per project, across its worktrees: test suites often share
    a resource (a test database, a port, a device), and two runs at once fail for nothing.
    A lock left by a dead process, or older than twice the command timeout, is taken over."""

    name, what, max_age = "verify.lock", "verification", None

    def __init__(self, root, wait=2.0, say=print, until=None):
        code, common = git(root, "rev-parse", "--path-format=absolute", "--git-common-dir")
        self.path = os.path.join(common, "agentic", self.name) if code == 0 else ""
        self.wait, self.say, self.until = wait, say, until  # until: give up (TimeoutError) at that time

    def holder(self):
        try:
            with open(self.path, encoding="utf-8") as f:
                pid, since = f.read().split()
            return int(pid), float(since)
        except (OSError, ValueError):
            return 0, 0.0

    def __enter__(self):
        if not self.path:
            return self
        import time
        os.makedirs(os.path.dirname(self.path), exist_ok=True)
        told = False
        while True:
            try:
                fd = os.open(self.path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
                os.write(fd, f"{os.getpid()} {time.time()}".encode())
                os.close(fd)
                return self
            except FileExistsError:
                pid, since = self.holder()
                if not pid and time.time() - os.path.getmtime(self.path) < 5:
                    time.sleep(0.1)  # being written by its owner
                    continue
                if not pid_alive(pid) or time.time() - since > (self.max_age or 2 * CMD_TIMEOUT):
                    try:
                        os.remove(self.path)
                    except OSError:
                        pass
                    continue
                if self.until and time.time() >= self.until:
                    raise TimeoutError(f"another {self.what} of this project runs (pid {pid})")
                if not told:
                    self.say(f"waiting: another {self.what} of this project runs (pid {pid})")
                    told = True
                time.sleep(self.wait)

    def __exit__(self, *exc):
        if self.path and self.holder()[0] == os.getpid():
            try:
                os.remove(self.path)
            except OSError:
                pass


class QueueLock(CheckLock):
    """One writer of the queue at a time: agentic answer (from decide or the dashboard) and
    the runner's local writes in the features workflow. Held for a moment only."""
    name, what, max_age = "queue.lock", "answer", 60


OUT_OF_TIME = 3  # cmd_verify's code when its deadline passed: not a verdict on the code


def cmd_verify(root, cfg, tasks, queue, args, deadline=None):
    """deadline (a time.time()): the Stop hook's budget. Past it, nothing is recorded and the
    code is OUT_OF_TIME, so that the session runs the verification itself."""
    import time
    task_id = args[0] if args else task_for_branch(tasks, current_branch(root))
    if not task_id:
        raise SystemExit("usage: agentic verify TASK-n (or run it on the task's branch)")
    task = find(tasks, task_id)
    steps = []
    for label, cmd in (("build", cfg.get("build_command")), ("check", cfg.get("check_command"))):
        if cmd:
            steps.append((label, None, cmd))
    for ac in task.criteria:
        if ac["method"] in ("auto", "mesure"):
            steps.append((ac["id"], ac, command_of(ac)))
    results, ok = [], True
    try:
        with (CheckLock(root, until=deadline) if cfg.get("exclusive_checks", True) else _nothing()):
            for label, ac, cmd in steps:
                if not cmd:
                    results.append((label, ac, cmd, None, ["no command in backticks"]))
                    ok = ok and not (ac and ac["method"] == "auto")
                    continue
                left = deadline - time.time() if deadline else CMD_TIMEOUT
                if left < 5:
                    raise TimeoutError(f"time up before {label}")
                code, lines = run_shell(cmd, root, min(CMD_TIMEOUT, left))
                if code == 124 and deadline and time.time() >= deadline - 1:
                    raise TimeoutError(f"time up during {label}")
                results.append((label, ac, cmd, code, lines))
                if code != 0 and (ac is None or ac["method"] == "auto"):
                    ok = False
    except TimeoutError as e:
        print(f"{task_id}: verification not finished ({e}): nothing recorded")
        return OUT_OF_TIME
    text = read(task.path)
    _, sha = git(root, "rev-parse", "--short", "HEAD")
    block = [f"### Vérification · agentic verify · {now()} · {sha or 'sans commit'}"]
    for label, ac, cmd, code, lines in results:
        last = lines[-1][:160] if lines else ""
        if ac is None:
            block.append(f"- {label} `{cmd}` : {'OK' if code == 0 else f'ÉCHEC (code {code})'} · {last}")
        elif ac["method"] == "auto":
            passed = code == 0
            text = set_ac(text, ac["id"], passed)
            block.append(f"- {ac['id']} · auto `{cmd}` : {'OK' if passed else f'ÉCHEC (code {code})'} · {last}")
        else:
            block.append(f"- {ac['id']} · mesure `{cmd}` : code {code} · {last} · à juger par le reviewer")
    text = replace_subsection(text, "Livré", "Vérification", "\n".join(block))
    write(task.path, text)
    for label, ac, cmd, code, lines in results:
        status = "OK" if code == 0 else ("—" if code is None else f"FAIL ({code})")
        print(f"{label:6} {status:10} {cmd}")
        if code not in (0, None) and (ac is None or ac["method"] == "auto"):
            for l in lines[-15:]:
                print(f"         {l}")
    if ok:
        save_stamp(root, cfg, task.id)
        print(f"{task.id}: verification green")
        return 0
    print(f"{task.id}: verification FAILED")
    return 1


def cmd_tick(root, cfg, tasks, queue, args):
    usage = 'usage: agentic tick TASK-n ACk --by reviewer|user --evidence "<preuve>"'
    if len(args) < 2 or "--by" not in args or "--evidence" not in args:
        raise SystemExit(usage)
    task = find(tasks, args[0])
    who = args[args.index("--by") + 1]
    evidence = args[args.index("--evidence") + 1].strip()
    if who not in ("reviewer", "user"):
        raise SystemExit("agentic: only the reviewer or the user tick a criterion, never the developer")
    if not evidence:
        raise SystemExit("agentic: no evidence, no validation")
    ac = next((a for a in task.criteria if a["id"] == args[1]), None)
    if not ac:
        raise SystemExit(f"agentic: {args[1]} not in {task.id}")
    if ac["method"] == "auto":
        raise SystemExit(f"agentic: {ac['id']} is auto; only 'agentic verify' ticks it")
    if ac["method"] == "humain" and who != "user":
        raise SystemExit(f"agentic: {ac['id']} is humain; only the user validates it")
    text = set_ac(read(task.path), ac["id"], True)
    label = "le reviewer" if who == "reviewer" else "l'utilisateur"
    text = append_to_subsection(text, "Livré", "Validations", f"- {ac['id']} · validé par {label} · {now()} · {evidence}")
    write(task.path, text)
    print(f"{task.id} {ac['id']}: validated by {who}")
    return 0


def cmd_close(root, cfg, tasks, queue, args):
    if not args:
        raise SystemExit("usage: agentic close TASK-n")
    task = find(tasks, args[0])
    open_ = [a["id"] for a in task.criteria if a["done"] not in "xX"]
    if open_:
        raise SystemExit(f"agentic: {task.id} cannot close, not validated: {', '.join(open_)}")
    tasks_dir = core.tasks_path(root, cfg)
    dest = os.path.join(tasks_dir, "done", os.path.basename(task.path))
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    write(task.path, set_meta(read(task.path), "state", "done"))
    os.replace(task.path, dest)
    fresh = core.load_tasks(tasks_dir)
    with open(os.path.join(tasks_dir, "INDEX.md"), "w", encoding="utf-8", newline="\n") as f:
        f.write(core.render_index(fresh, queue))
    rel = lambda p: os.path.relpath(p, root).replace("\\", "/")
    print(f"{task.id}: done, moved to {rel(dest)}")
    if core.features_mode(cfg):
        import agentic_feature
        agentic_feature.sync_for(root, cfg, [task.id], queue)
        print("The task files stay local: nothing to stage.")
        return 0
    print(f"Stage: git add {rel(task.path)} {rel(dest)} {rel(os.path.join(tasks_dir, 'INDEX.md'))}")
    return 0


def cmd_current(root, cfg, tasks, queue, args):
    task_id = task_for_branch(tasks, current_branch(root))
    if not task_id:
        return 1
    print(task_id)
    return 0


def cmd_answer(root, cfg, tasks, queue, args):
    """agentic answer Q "réponse" [--source board] [--if-unanswered]"""
    args = list(args)
    source = ""
    if "--source" in args:
        i = args.index("--source")
        source = args[i + 1] if i + 1 < len(args) else ""
        del args[i:i + 2]
    only_new = "--if-unanswered" in args
    args = [a for a in args if a != "--if-unanswered"]
    if len(args) < 2 or not args[1].strip():
        raise SystemExit('usage: agentic answer Q "réponse" [--source board] [--if-unanswered]')
    with QueueLock(root, say=lambda m: None):
        return answer_locked(root, cfg, args[0], args[1].strip(), source, only_new)


def answer_locked(root, cfg, qid, answer, source, only_new):
    tasks_dir = core.tasks_path(root, cfg)
    qpath = os.path.join(tasks_dir, "QUEUE.md")
    tasks, queue = core.load_tasks(tasks_dir), core.parse_queue(qpath)  # read again, under the lock
    if qid not in queue:
        raise SystemExit(f"agentic: {qid} not in QUEUE.md")
    if only_new and queue[qid]["answer"]:
        raise SystemExit(f"agentic: {qid} already answered: {queue[qid]['answer']}")
    if core.is_not_yet(answer, queue[qid]["options"]):  # recorded, it would free the tasks
        print(f"{qid}: left open, nothing recorded ({answer})")
        return 0
    text = read(qpath)
    m = re.search(rf"^## {re.escape(qid)} · .*$", text, re.M)
    nxt = re.search(r"^## ", text[m.end():], re.M)
    end = m.end() + nxt.start() if nxt else len(text)
    block = text[m.end():end]
    line = f"- réponse : {answer} ({now()}{' · ' + source if source else ''})"
    if re.search(r"^- réponse :.*$", block, re.M):
        block = re.sub(r"^- réponse :.*$", line, block, count=1, flags=re.M)
    else:
        block = block.rstrip("\n") + "\n" + line + "\n\n"
    write(qpath, text[:m.end()] + block + text[end:])
    queue[qid]["answer"] = answer
    freed = []
    for t in tasks:
        if qid not in t.blocked_on:
            continue
        ttext = read(t.path)
        bounds = section_bounds(ttext, "Contexte")
        if bounds:  # the answer joins the task's context, where the developer will read it
            _, end = bounds
            body = ttext[:end].rstrip("\n")
            ttext = f"{body}\nDécision {qid} ({queue[qid]['question']}) : {answer}\n\n{ttext[end:]}"
        if t.state == "blocked" and all(queue.get(q, {}).get("answer") for q in t.blocked_on):
            ttext = set_meta(ttext, "state", "in-progress" if t.meta.get("branch") else "ready")
            freed.append(t.id)
        write(t.path, ttext)
    fresh = core.load_tasks(tasks_dir)
    with open(os.path.join(tasks_dir, "INDEX.md"), "w", encoding="utf-8", newline="\n") as f:
        f.write(core.render_index(fresh, queue))
    print(f"{qid}: answered")
    if freed:
        print(f"unblocked: {', '.join(freed)}")
    import agentic_feature
    agentic_feature.sync_for(root, cfg, [t.id for t in tasks if qid in t.blocked_on], queue)
    return 0


EXPORT_VERSION = 1


def export_state(root, cfg, tasks, queue, base=None):
    """The contract read by dashboards. Additive changes only; bump EXPORT_VERSION otherwise."""
    out_tasks = []
    for t in tasks:
        waits = core.waits_for(t, tasks, queue)
        out_tasks.append({
            "id": t.id, "title": t.title, "state": t.state, "kind": "sans-code" if t.no_code else "code",
            "depends_on": t.depends_on, "blocked_on": t.blocked_on, "waits_for": waits,
            "branch": t.meta.get("branch", ""),
            "feature": t.meta.get("feature", "").strip().lstrip("#"),
            "owner": t.meta.get("owner", ""),
            "path": os.path.relpath(t.path, base or root).replace("\\", "/"),
            "criteria": [{"id": a["id"], "text": a["text"], "method": a["method"],
                          "done": a["done"] in "xX"} for a in t.criteria],
            "reviews": len(re.findall(r"^### Revue \d+", read(t.path), re.M)),
        })
    out_queue = [{"id": k, "question": v["question"], "answered": bool(v["answer"]), "answer": v["answer"],
                  "unblocks": v["unblocks"], "asked": v["asked"], "context": v["context"],
                  "options": v["options"],
                  "blocks": [t.id for t in tasks if k in t.blocked_on or t.id in core.unblocks_of(v)]}
                 for k, v in queue.items()]
    _, head = git(root, "rev-parse", "--short", "HEAD")
    import agentic_run  # late import: agentic_run imports this module
    runner = agentic_run.load_state(root)
    import agentic_feature  # late import: agentic_feature imports agentic
    features = agentic_feature.export(root, cfg, tasks) if core.features_mode(cfg) else []
    return {
        "version": EXPORT_VERSION,
        "generated_at": datetime.datetime.now().isoformat(timespec="seconds"),
        "project": os.path.basename(os.path.abspath(root)),
        "integration_branch": integration(cfg),
        "current_branch": current_branch(root),
        "head": head,
        "autonomy_level": cfg.get("autonomy_level", 1),
        "workflow": cfg.get("workflow") or "direct",
        "features": features,  # features workflow: one entry per feature, its tasks by id
        "counts": {s: sum(1 for t in tasks if t.state == s) for s in core.STATES},
        "tasks": out_tasks,
        "queue": out_queue,
        # What the runner is doing; its live feed is the JSON Lines file at events_path.
        "runner": {"tasks": runner.get("tasks", {}), "updated": runner.get("updated", ""),
                   "events_path": agentic_run.events_path(root)},
    }


def cmd_export(root, cfg, tasks, queue, args):
    data = json.dumps(export_state(root, cfg, tasks, queue), ensure_ascii=False, indent=2)
    if "--out" in args:
        path = args[args.index("--out") + 1]
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(data + "\n")
        print(f"export: {path}")
    else:
        if hasattr(sys.stdout, "reconfigure"):  # a console may not be UTF-8
            sys.stdout.reconfigure(encoding="utf-8")
        print(data)
    return 0


COMMANDS = {"start": cmd_start, "state": cmd_state, "verify": cmd_verify,
            "tick": cmd_tick, "close": cmd_close, "current": cmd_current,
            "answer": cmd_answer, "export": cmd_export}
