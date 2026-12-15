"""agentic command line.

Usage:
  agentic index                         regenerate <tasks_dir>/INDEX.md
  agentic check [ID ...]                check tasks against the Definition of Ready
  agentic next-id                       print the next free task id
  agentic start ID [--fix] [--from ID]  claim a ready task, print the branch commands
  agentic state ID in-progress|review|blocked [--on Q1,Q2]
  agentic verify [ID]                   run build, check and the criteria commands; tick auto
  agentic tick ID ACk --by reviewer|user --evidence "..."
  agentic close ID                      mark done, move to done/, regenerate the index
  agentic current                       print the task id of the current branch
  agentic answer Q "réponse" [--source S] record an answer in QUEUE.md, unblock what it frees
  agentic feature start|list|sync|set|finish|mr|merge   features (workflow features; agentic feature -h)
  agentic conformity [DIR]              what the project lacks against its model repository (conformity_template)
  agentic preview [TASK ...] [--open]   one validation page of the deliveries waiting for the user
  agentic serve [--port N]              serve that page (started by preview --open)
  agentic publish [--quiet]             state on the remote's agentic/state branch (state_remote)
  agentic board [add|list|...]          one dashboard for all the projects of a hub (agentic board -h)
  agentic export [--out FILE]           project state as JSON (the contract for dashboards)
  agentic status                        where the project stands, in a few lines
  agentic lesson check|send FILE ...    a generic lesson for the plugin's repository (anonymity checked)
  agentic issue show N                  the answer the runner drafted for issue N
  agentic setup [options]               install the agentic files in a project (see --help)
  agentic migration start|check         prove that a migration loses no rule (agentic migration -h)
  agentic run [options]                 run ready tasks headless, one claude -p each (see --help)
  agentic install-cli                   put the agentic command on this machine's PATH, once
Python standard library only.
"""
import json
import os
import re
import subprocess
import sys

STATES = ("backlog", "ready", "in-progress", "review", "blocked", "done")
AC_RE = re.compile(r"^- \[(?P<done>[ xX])\] (?P<id>AC\d+) — (?P<text>.+?) · vérif : "
                   r"(?P<method>auto|mesure|humain)(?P<detail>.*)$")
SECTIONS = ("Contexte", "Critères d'acceptation", "Hors périmètre", "Livré")
ID_RE = re.compile(r"^TASK-\d{3,}$")
QUEUE_RE = re.compile(r"^## (?P<id>[DVEIM]\d+) · (?P<question>.+)$")


class Task:
    def __init__(self, path, meta, sections):
        self.path, self.meta, self.sections = path, meta, sections
        self.id = meta.get("id", "")
        self.state = meta.get("state", "")
        self.title = meta.get("title", "")
        # "sans-code": checking a delivery, ordering hardware, answering someone. No branch,
        # no dev session, no review: the PM gathers the evidence, the user validates, closes.
        self.no_code = meta.get("kind", "").strip() == "sans-code"
        self.depends_on = as_list(meta.get("depends_on"))
        self.blocked_on = as_list(meta.get("blocked_on"))
        self.criteria = [m.groupdict() for m in
                         (AC_RE.match(l.strip()) for l in sections.get("Critères d'acceptation", "").splitlines())
                         if m]
        self.bad_ac_lines = [l.strip() for l in sections.get("Critères d'acceptation", "").splitlines()
                             if l.strip().startswith("- [") and not AC_RE.match(l.strip())]


def find_gh(env=None):
    """Path to the GitHub CLI. A program keeps the PATH it started with: gh installed while
    the editor was open is missing from every session it launches. So look in gh's usual
    Windows install folders too; "gh" when nothing is found (the call then fails cleanly)."""
    import shutil
    env = os.environ if env is None else env
    found = shutil.which("gh", path=env.get("PATH"))
    if found:
        return found
    if os.name == "nt":
        for base in (env.get("ProgramFiles"), env.get("ProgramFiles(x86)"),
                     os.path.join(env.get("LOCALAPPDATA", ""), "Programs") if env.get("LOCALAPPDATA") else None):
            if base:
                candidate = os.path.join(base, "GitHub CLI", "gh.exe")
                if os.path.isfile(candidate):
                    return candidate
    return "gh"


def write_json(path, data, tries=40, wait=0.05):
    """Write JSON atomically. On Windows the rename is refused while another process (the
    board, the session hook, `agentic status`) has the file open for reading: retry a while,
    then give up with False rather than crash the caller."""
    import time
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8", newline="\n") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    for attempt in range(tries):
        try:
            os.replace(tmp, path)
            return True
        except PermissionError:
            if attempt == tries - 1:
                return False
            time.sleep(wait)


def as_list(value):
    if value is None:
        return []
    if isinstance(value, list):
        return value
    value = value.strip()
    if value.startswith("[") and value.endswith("]"):
        value = value[1:-1]
    return [v.strip() for v in value.split(",") if v.strip()]


def parse_task(path):
    with open(path, encoding="utf-8") as f:
        text = f.read().replace("\r\n", "\n")
    meta, body = {}, text
    m = re.match(r"^---\n(.*?)\n---\n?(.*)$", text, re.S)
    if m:
        for line in m.group(1).splitlines():
            if ":" in line:
                k, v = line.split(":", 1)
                meta[k.strip()] = v.strip()
        body = m.group(2)
    sections, current = {}, None
    for line in body.splitlines():
        h = re.match(r"^## (.+?)\s*$", line)
        if h:
            current = h.group(1)
            sections[current] = ""
        elif current:
            sections[current] += line + "\n"
    return Task(path, meta, sections)


def parse_queue(path):
    entries = {}
    if not os.path.exists(path):
        return entries
    current = None
    with open(path, encoding="utf-8") as f:
        for line in f:
            h = QUEUE_RE.match(line.strip())
            if h:
                current = h.group("id")
                entries[current] = {"question": h.group("question"), "answer": "", "unblocks": "",
                                    "asked": "", "context": "", "options": []}
            elif current:
                s = line.strip()
                fields = {"- réponse :": "answer", "- débloque :": "unblocks",
                          "- posée :": "asked", "- contexte :": "context"}
                key = next((k for k in fields if s.startswith(k)), None)
                if key:
                    entries[current][fields[key]] = s[len(key):].strip()
                elif re.match(r"^\d+\.\s", s) and line.startswith((" ", "\t")):
                    entries[current]["options"].append(re.sub(r"^\d+\.\s*", "", s))
    return entries


def is_not_yet(answer, options=()):
    """True when the answer only says "ask me later": the question then stays open. Either the
    bare words, or an option of the question that starts with "Pas encore". Free text that goes
    on ("Pas encore assez lisible") is a real answer, and so is an option "Plus tard : ..."."""
    def plain(s):
        return re.sub(r"\s*\(recommandé[^)]*\)\s*$", "", s.strip(), flags=re.I).strip(" .!").lower()
    text = plain(answer)
    if text in ("pas encore", "pas maintenant", "plus tard"):
        return True
    return bool(re.match(r"pas (encore|maintenant)\b", text)) and text in [plain(o) for o in options]


def git_toplevel(cwd=None):
    try:
        out = subprocess.run(["git", "rev-parse", "--show-toplevel"], cwd=cwd, capture_output=True,
                             text=True, timeout=10)
        if out.returncode == 0 and out.stdout.strip():
            return os.path.normpath(out.stdout.strip())
    except (OSError, subprocess.SubprocessError):
        pass
    return ""


def has_config(folder):
    return bool(folder) and os.path.isfile(os.path.join(folder, ".claude", "agentic.json"))


def main_worktree(path):
    """The main checkout of the repository holding path, '' when none is found."""
    try:
        out = subprocess.run(["git", "rev-parse", "--path-format=absolute", "--git-common-dir"], cwd=path,
                             capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.SubprocessError):
        return ""
    common = os.path.normpath(out.stdout.strip()) if out.returncode == 0 and out.stdout.strip() else ""
    return os.path.dirname(common) if os.path.basename(common) == ".git" else ""


def home(root):
    """Where the project's agentic files are. In the main checkout, or in a worktree of a
    project that commits them, root itself. A project whose agentic files stay out of git
    (workflow 'features') has them in its main checkout only: its worktrees read them there."""
    if has_config(root):
        return root
    main = main_worktree(root) if root else ""
    return main if has_config(main) else root


def features_mode(cfg):
    return cfg.get("workflow") == "features"


def tasks_path(root, cfg):
    return os.path.join(home(root), cfg.get("tasks_dir", "tasks"))


def project_root():
    """The agentic project of the repository you are in, before the folder Claude was opened
    in: a workspace holding several repositories (a manifest, submodules) is not the project.
    A worktree stays the root (its code is checked there); home() finds the agentic files."""
    here = git_toplevel()
    if here and (has_config(here) or has_config(main_worktree(here))):
        return here
    return os.environ.get("CLAUDE_PROJECT_DIR") or here or os.getcwd()


def load_config(root):
    path = os.path.join(home(root), ".claude", "agentic.json")
    if not os.path.exists(path):
        raise SystemExit(f"agentic: {path} is missing. Run /agentic:init in this project.")
    with open(path, encoding="utf-8") as f:
        try:
            return json.load(f)
        except ValueError as e:
            raise SystemExit(f"agentic: {path} is not valid JSON ({e}). Fix it by hand; nothing was changed.")


def load_tasks(tasks_dir):
    tasks = []
    for sub in ("", "done"):
        d = os.path.join(tasks_dir, sub)
        if not os.path.isdir(d):
            continue
        for name in sorted(os.listdir(d)):
            if name.startswith("TASK-") and name.endswith(".md"):
                tasks.append(parse_task(os.path.join(d, name)))
    return tasks


def check_task(task, all_ids, queue):
    """Return the list of Definition of Ready errors for one task."""
    errors = []
    if not ID_RE.match(task.id):
        errors.append(f"id '{task.id}' is not TASK-NNN")
    elif not os.path.basename(task.path).startswith(task.id + "-"):
        errors.append(f"file name should start with '{task.id}-'")
    if not task.title:
        errors.append("title is empty")
    if task.state not in STATES:
        errors.append(f"state '{task.state}' is not one of {', '.join(STATES)}")
    for s in SECTIONS:
        if s not in task.sections:
            errors.append(f"section '## {s}' is missing")
    if not task.sections.get("Contexte", "").strip():
        errors.append("Contexte is empty")
    draft = task.state == "backlog"  # still being framed: criteria and scope come later
    if not draft and not task.sections.get("Hors périmètre", "").strip():
        errors.append("Hors périmètre is empty: write what the task does not do")
    if not draft and not task.criteria:
        errors.append("no acceptance criterion in the expected form "
                      "'- [ ] AC1 — <texte> · vérif : auto|mesure|humain (...)'")
    for line in task.bad_ac_lines:
        errors.append(f"criterion not in the expected form: {line}")
    seen = set()
    for ac in task.criteria:
        if ac["id"] in seen:
            errors.append(f"{ac['id']} appears twice")
        seen.add(ac["id"])
        detail = ac["detail"].strip()
        if task.no_code and ac["method"] == "auto":
            errors.append(f"{ac['id']}: a task without code has no verification run; use humain or mesure")
        if ac["method"] in ("auto", "mesure") and "`" not in detail:
            errors.append(f"{ac['id']}: method {ac['method']} needs the exact command in backticks")
        if ac["method"] == "humain" and not detail:
            errors.append(f"{ac['id']}: method humain needs what to observe, in parentheses")
    for dep in task.depends_on:
        if dep not in all_ids:
            errors.append(f"depends_on: {dep} does not exist")
        if dep == task.id:
            errors.append("depends_on: a task cannot depend on itself")
    for q in task.blocked_on:
        if q not in queue:
            errors.append(f"blocked_on: {q} is not in QUEUE.md")
    if task.state == "blocked" and not task.blocked_on:
        errors.append("state is blocked but blocked_on is empty")
    return errors


def find_cycles(tasks):
    graph = {t.id: t.depends_on for t in tasks}
    cycles, state = [], {}

    def visit(node, stack):
        state[node] = 1
        for nxt in graph.get(node, []):
            if state.get(nxt) == 1:
                cycles.append(stack[stack.index(nxt):] + [nxt] if nxt in stack else [node, nxt])
            elif nxt in graph and not state.get(nxt):
                visit(nxt, stack + [nxt])
        state[node] = 2

    for n in graph:
        if not state.get(n):
            visit(n, [n])
    return cycles


def next_id(tasks, last_used=0):
    """last_used: the highest number an older system used (`last_task_number`): its finished
    tasks have no file here, but their branches, commits and documents still name them."""
    nums = [int(t.id.split("-")[1]) for t in tasks if ID_RE.match(t.id)]
    return f"TASK-{max([int(last_used or 0), *nums]) + 1:03d}"


def unblocks_of(entry):
    return [x.strip() for x in entry.get("unblocks", "").split(",") if x.strip()]


def waits_for(task, tasks, queue):
    """Unfinished dependencies, then pending questions that name the task, in blocked_on
    or in their 'débloque' line (the runner records questions there only)."""
    by_id = {t.id: t for t in tasks}
    pending = [k for k, v in queue.items() if not v["answer"]]
    waits = [d for d in task.depends_on if by_id.get(d) and by_id[d].state != "done"]
    waits += [q for q in task.blocked_on if q in pending]
    waits += [q for q in pending if q not in waits and task.id in unblocks_of(queue[q])]
    return waits


def render_index(tasks, queue):
    pending = {k: v for k, v in queue.items() if not v["answer"]}
    lines = ["# Tâches", "", "Généré par `agentic index`. Ne pas éditer à la main.", ""]
    done = sum(1 for t in tasks if t.state == "done")
    lines.append(f"{len(tasks)} tâches · {done} livrées · {len(pending)} questions en attente "
                 f"dans [QUEUE.md](QUEUE.md)")
    labels = {"in-progress": "En cours", "review": "En revue", "blocked": "Bloquées",
              "ready": "Prêtes", "backlog": "Backlog", "done": "Livrées"}
    for state in ("in-progress", "review", "blocked", "ready", "backlog", "done"):
        group = [t for t in tasks if t.state == state]
        if not group:
            continue
        lines += ["", f"## {labels[state]} ({len(group)})", "",
                  "| Tâche | Titre | Dépend de | Attend | Critères |", "|---|---|---|---|---|"]
        for t in group:
            waits = waits_for(t, tasks, queue)
            ticked = sum(1 for a in t.criteria if a["done"] in "xX")
            rel = os.path.relpath(t.path, os.path.dirname(os.path.dirname(t.path))
                                  if state == "done" else os.path.dirname(t.path)).replace("\\", "/")
            lines.append(f"| [{t.id}]({rel}) | {t.title} | {', '.join(t.depends_on) or '—'} | "
                         f"{', '.join(waits) or '—'} | {ticked}/{len(t.criteria)} |")
    return "\n".join(lines) + "\n"


def main(argv):
    if not argv or argv[0] in ("-h", "--help", "help"):
        print(__doc__.strip())
        return 0
    root = project_root()
    if argv[0] == "setup":
        import agentic_setup
        return agentic_setup.main(root, argv[1:])
    if argv[0] == "install-cli":
        import agentic_install
        return agentic_install.main(argv[1:])
    if argv[0] == "migration":  # before the project has an agentic.json
        import agentic_migration
        return agentic_migration.main(root, argv[1:])
    if argv[0] == "board":  # the user's hubs, not one project
        import agentic_board
        return agentic_board.main(argv[1:])
    cfg = load_config(root)
    if argv[0] == "run":
        import agentic_run
        return agentic_run.main(root, cfg, argv[1:])
    if argv[0] == "serve":
        import agentic_serve
        return agentic_serve.main(root, cfg, argv[1:])
    tasks_dir = tasks_path(root, cfg)
    tasks = load_tasks(tasks_dir)
    queue = parse_queue(os.path.join(tasks_dir, "QUEUE.md"))
    cmd = argv[0]
    if cmd == "status":
        import agentic_status
        return agentic_status.cmd_status(root, cfg, tasks, queue, argv[1:])
    if cmd == "lesson":
        import agentic_lesson
        return agentic_lesson.cmd_lesson(root, cfg, tasks, queue, argv[1:])
    if cmd == "issue":
        import agentic_issues
        return agentic_issues.cmd_issue(root, cfg, tasks, queue, argv[1:])
    if cmd == "publish":
        import agentic_publish
        return agentic_publish.cmd_publish(root, cfg, tasks, queue, argv[1:])
    if cmd == "preview":
        import agentic_preview
        return agentic_preview.cmd_preview(root, cfg, tasks, queue, argv[1:])
    if cmd == "conformity":
        import agentic_conformity
        return agentic_conformity.main(root, cfg, argv[1:])
    if cmd == "feature":
        import agentic_feature
        return agentic_feature.cmd_feature(root, cfg, tasks, queue, argv[1:])
    if cmd == "next-id":
        print(next_id(tasks, cfg.get("last_task_number")))
        return 0
    if cmd == "index":
        os.makedirs(tasks_dir, exist_ok=True)
        with open(os.path.join(tasks_dir, "INDEX.md"), "w", encoding="utf-8", newline="\n") as f:
            f.write(render_index(tasks, queue))
        print(f"INDEX.md: {len(tasks)} tâches")
        return 0
    if cmd == "check":
        ids = {t.id for t in tasks}
        dup = sorted({t.id for t in tasks if [u.id for u in tasks].count(t.id) > 1})
        wanted = [t for t in tasks if not argv[1:] or t.id in argv[1:]]
        missing = [i for i in argv[1:] if i not in ids]
        failed = 0
        for i in missing:
            print(f"{i}: no such task")
            failed += 1
        for t in wanted:
            errors = check_task(t, ids, queue)
            if t.id in dup:
                errors.append(f"id {t.id} is used by more than one file")
            for e in errors:
                print(f"{t.id or t.path}: {e}")
            failed += bool(errors)
        for cycle in find_cycles(tasks):
            print(f"dependency cycle: {' -> '.join(cycle)}")
            failed += 1
        if features_mode(cfg):
            import agentic_feature
            for line in agentic_feature.check_lines(root, cfg, wanted):
                print(line)
                failed += 1
        if not failed:
            print(f"OK: {len(wanted)} tâche(s) conformes")
        return 1 if failed else 0
    import agentic_work  # late import: agentic_work imports this module
    if cmd in agentic_work.COMMANDS:
        return agentic_work.COMMANDS[cmd](root, cfg, tasks, queue, argv[1:])
    print(f"agentic: unknown command '{cmd}'. See: agentic help", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
