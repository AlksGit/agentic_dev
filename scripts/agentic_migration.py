"""agentic migration: prove that a migration loses no rule of the older agent system, and undo it.

  agentic migration start [--source PATH ...]   list the files to read in .agentic-migration/sources.txt
  agentic migration check                       every line of every source has a destination
  agentic migration check --landed              ... and every destination holds what was promised
  agentic migration backup                      save what git would lose (`start` does it by itself)
  agentic migration restore [--yes]             show the way back to the backup; --yes takes it

The folder .agentic-migration/ is a working folder, kept out of git by .git/info/exclude. The
session writes rules.jsonl there, one JSON object per line:

  {"source": "CLAUDE.md:12-13", "rule": "one behaviour", "category": "projet",
   "to": "CLAUDE.md", "proof": "exact words found in the destination", "why": ""}

Categories:
  couvert     the plugin already does it: `to` is a file of the plugin, `proof` quotes it
  skill       a domain skill does it: the same, under skills/
  reglage     a setting: `to` is its key in .claude/agentic.json
  projet      a rule of this project: `to` is the host file, `proof` the words written there
  controle    enforced by a hook, a permission or the check: `to` is the file, `proof` quotes it
  lecon       generic, absent from the plugin: sent later with /agentic:lesson
  question    the user decides: `to` is the queue entry (D4), once written
  tache       work left to do: `to` is the task (TASK-012), once written
  perime      no longer true or not about this project: `why` says so, the user confirms
  sans-regle  holds no rule, question or work: an introduction, an example, finished work

`check` also writes rules.md, the table the user reads. Python standard library only.
"""
import json
import os
import re
import sys

import agentic as core
import agentic_backup as saved

FOLDER = ".agentic-migration"
PLUGIN = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MAX_LINES = 12   # a rule is one behaviour: a longer range hides several
MIN_PROOF = 15   # characters: a shorter quote is found anywhere
SKIP_DIRS = {".git", "node_modules", ".venv", "venv", "build", "dist", "worktrees", "__pycache__", FOLDER}
WORK_FILE = re.compile(r"(backlog|question|todo|feedback|lesson|lecon|roadmap).*\.(md|txt)$", re.I)
# category -> its title in rules.md, in the order the user should read them
CATEGORIES = {"perime": "Abandonné, avec ton accord", "question": "Questions pour toi",
              "projet": "Reste une règle du projet", "controle": "Devient un contrôle automatique",
              "reglage": "Devient un réglage agentic", "tache": "Travail à faire, devient une tâche",
              "lecon": "Leçon à remonter à agentic", "skill": "Couvert par une skill de domaine",
              "couvert": "Déjà couvert par agentic", "sans-regle": "Sans règle"}


def discover(root):
    """The older system's files in this repository, versioned or not."""
    found = []
    for folder, dirs, files in os.walk(root):
        dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS
                         and not os.path.exists(os.path.join(folder, d, ".git")))  # another repository
        rel = os.path.relpath(folder, root).replace("\\", "/")
        prompts = re.match(r"(.*/)?\.claude/(commands|agents|skills|rules)(/|$)", rel)
        for name in sorted(files):
            if ((prompts and name.endswith(".md")) or name in ("CLAUDE.md", "CLAUDE.local.md", "AGENTS.md")
                    or (rel in (".", "docs", ".claude") and WORK_FILE.search(name))):
                found.append(name if rel == "." else f"{rel}/{name}")
    return found


def read_lines(path):
    with open(path, encoding="utf-8-sig", errors="replace") as f:
        return f.read().splitlines()


def resolve(root, rel):
    path = os.path.expanduser(rel)
    return path if os.path.isabs(path) else os.path.join(root, path)


def must_place(lines):
    """Numbers of the lines that say something: not blank, a title, a rule or a fence."""
    return {i for i, line in enumerate(lines, 1)
            if re.search(r"[^\W\d_]", line) and not re.match(r"\s*(#{1,6}\s|```|~~~)", line)}


def squash(text):
    return re.sub(r"\s+", " ", text).strip()


def quoted(path, proof):
    if not os.path.isfile(path):
        return False
    with open(path, encoding="utf-8", errors="replace") as f:
        return squash(proof) in squash(f.read())


def parse_source(text):
    m = re.match(r"^(?P<path>.+?):(?P<a>\d+)(?:-(?P<b>\d+))?$", text.strip())
    return (m["path"], int(m["a"]), int(m["b"] or m["a"])) if m else None


def check_row(row, root, landed, places):
    """What is wrong with one row, [] when nothing is."""
    errors, cat = [], row.get("category", "")
    to, proof = str(row.get("to") or ""), str(row.get("proof") or "")
    if cat not in CATEGORIES:
        return [f"category '{cat}' is not one of {', '.join(CATEGORIES)}"]
    if cat != "sans-regle" and not str(row.get("rule") or "").strip():
        errors.append("rule is empty")
    if cat == "perime" and not str(row.get("why") or "").strip():
        errors.append("perime needs why")
    if cat in ("couvert", "skill"):
        path = os.path.normpath(os.path.join(PLUGIN, to))
        inside = to and not os.path.isabs(to) and path.startswith(PLUGIN + os.sep)
        if not inside or (cat == "skill" and not to.replace("\\", "/").startswith("skills/")):
            errors.append(f"to '{to}' is not a {'skill' if cat == 'skill' else 'file of the plugin'}")
        elif len(squash(proof)) < MIN_PROOF:
            errors.append("proof must quote the sentence of the plugin that covers the rule")
        elif not quoted(path, proof):
            errors.append(f"proof not found in {to}: « {squash(proof)[:80]} »")
    if cat in ("projet", "controle", "reglage") and not to:
        errors.append(f"{cat} needs to")
    if landed and not errors:
        if cat in ("projet", "controle"):
            if len(squash(proof)) < MIN_PROOF or not quoted(resolve(root, to), proof):
                errors.append(f"not landed: proof not found in {to}")
        elif cat == "reglage" and to not in places["settings"]:
            errors.append(f"not landed: no setting '{to}' in .claude/agentic.json")
        elif cat in ("question", "tache") and to not in places["ids"]:
            errors.append(f"not landed: '{to}' is neither a task nor a queue entry")
    return errors


def check(root, landed=False):
    """(errors, rows) of the migration in progress."""
    folder = os.path.join(root, FOLDER)
    listed = os.path.join(folder, "sources.txt")
    if not os.path.isfile(listed):
        raise SystemExit("agentic migration: run `agentic migration start` first")
    sources = [s.strip() for s in read_lines(listed) if s.strip() and not s.startswith("#")]
    errors = [] if landed else [f"{s}: found in the project, absent from sources.txt"
                                for s in discover(root) if s not in sources]
    texts = {}
    for s in sources:
        if os.path.isfile(resolve(root, s)):
            texts[s] = read_lines(resolve(root, s))
        elif not landed:  # retired by the migration itself, once landed
            errors.append(f"{s}: source not found")
    rows, placed = [], {s: set() for s in sources}
    path = os.path.join(folder, "rules.jsonl")
    places = {"settings": {}, "ids": set()}
    if landed:
        cfg = core.load_config(root)
        tasks_dir = core.tasks_path(root, cfg)
        places = {"settings": cfg, "ids": {t.id for t in core.load_tasks(tasks_dir)}
                  | set(core.parse_queue(os.path.join(tasks_dir, "QUEUE.md")))}
    for n, line in enumerate(read_lines(path) if os.path.isfile(path) else [], 1):
        if not line.strip():
            continue
        try:
            row = json.loads(line)
            where = row["source"] if isinstance(row["source"], list) else [row["source"]]
        except (ValueError, KeyError, TypeError) as e:
            errors.append(f"rules.jsonl:{n}: not a valid row ({type(e).__name__}: {e})")
            continue
        rows.append(row)
        errors += [f"rules.jsonl:{n}: {e}" for e in check_row(row, root, landed, places)]
        for item in where:
            ref = parse_source(str(item))
            if not ref or ref[0] not in placed:
                errors.append(f"rules.jsonl:{n}: source '{item}' is not <file of sources.txt>:<line>[-<line>]")
                continue
            name, a, b = ref
            if b < a or a < 1 or (name in texts and not landed and b > len(texts[name])):
                errors.append(f"rules.jsonl:{n}: {item} is outside the file")
                continue
            if row.get("category") != "sans-regle" and b - a + 1 > MAX_LINES:
                errors.append(f"rules.jsonl:{n}: {item} spans {b - a + 1} lines: cut it, one behaviour per row")
            placed[name].update(range(a, b + 1))
    if not landed:  # afterwards the sources have changed: their line numbers mean nothing
        for s, lines in texts.items():
            for i in sorted(must_place(lines) - placed[s]):
                errors.append(f"{s}:{i}: no destination: {squash(lines[i - 1])[:100]}")
    return errors, rows


def render(rows, errors):
    cell = lambda v: squash(", ".join(v) if isinstance(v, list) else str(v or "")).replace("|", "\\|") or "—"
    out = ["# Ce que devient chaque règle", "",
           "Généré par `agentic migration check`. Ne pas éditer à la main.", ""]
    if errors:
        out += [f"**Incomplet : {len(errors)} problème(s) à régler avant de valider.**", ""]
    out += ["| Catégorie | Nombre |", "|---|---|"]
    groups = {c: [r for r in rows if r.get("category") == c] for c in CATEGORIES}
    out += [f"| {title} | {len(groups[c])} |" for c, title in CATEGORIES.items()]
    for c, title in CATEGORIES.items():
        if groups[c]:
            out += ["", f"## {title}", "", "| Source | Règle | Destination | Preuve ou raison |", "|---|---|---|---|"]
            out += [f"| {cell(r.get('source'))} | {cell(r.get('rule'))} | {cell(r.get('to'))} | "
                    f"{cell(r.get('why') or r.get('proof'))} |" for r in groups[c]]
    return "\n".join(out) + "\n"


def start(root, extra):
    folder = os.path.join(root, FOLDER)
    saved.report(saved.ensure(root))
    listed = os.path.join(folder, "sources.txt")
    known = [s for s in read_lines(listed) if s.strip()] if os.path.exists(listed) else []
    for s in extra:
        if not os.path.isfile(resolve(root, s)):
            raise SystemExit(f"agentic migration: no such file: {s}")
    sources = list(dict.fromkeys(known + discover(root) + [s.replace("\\", "/") for s in extra]))
    with open(listed, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(sources) + "\n")
    for s in sources:
        if os.path.isfile(resolve(root, s)):
            print(f"{len(must_place(read_lines(resolve(root, s)))):5} lines to place  {s}")
    print(f"sources: {FOLDER}/sources.txt ; rows go in {FOLDER}/rules.jsonl")
    return 0


def main(root, args):
    if not args or args[0] in ("-h", "--help") or args[0] not in ("start", "check", "backup", "restore"):
        print(__doc__.strip())
        return 0 if args and args[0] in ("-h", "--help") else 1
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # a file name never stops a way back
    root = core.git_toplevel()
    if not root:
        raise SystemExit("agentic migration: not a git repository")
    if args[0] == "backup":
        saved.report(saved.backup(root))
        return 0
    if args[0] == "restore":
        return saved.restore(root, "--yes" in args)
    if args[0] == "start":
        extra = [args[i + 1] for i, a in enumerate(args[:-1]) if a == "--source"]
        return start(root, extra)
    landed = "--landed" in args
    errors, rows = check(root, landed)
    with open(os.path.join(root, FOLDER, "rules.md"), "w", encoding="utf-8", newline="\n") as f:
        f.write(render(rows, errors))
    for e in errors[:60]:
        print(e)
    if len(errors) > 60:
        print(f"... and {len(errors) - 60} more")
    print(f"{len(rows)} rows, {len(errors)} problem(s); table: {FOLDER}/rules.md")
    return 1 if errors else 0
