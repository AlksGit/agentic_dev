"""Backup before a migration, and the way back. Commands: `agentic migration backup|restore`.

Git holds what is committed. The backup adds what git would lose: the branches and where they
point, git's local config and exclude file, and a copy of every file git does not track. It stays in
.agentic-migration/avant/ and in refs/agentic/, on this machine only.

The way back destroys nothing: what was done since goes to .agentic-migration/apres-<date>/ and
refs/agentic/<date>/apres/. The remote, the issues and the files outside the repository are not touched.
"""
import datetime
import hashlib
import json
import os
import re
import shutil
import subprocess

FOLDER = ".agentic-migration"
MAX_COPY = 2 * 1024 * 1024  # bytes: a larger file is data, only its size and date are kept
SKIP_DIRS = {"node_modules", ".venv", "venv", "build", "dist", "worktrees", "__pycache__", FOLDER}
SECRET = re.compile(r"(^|/)(\.env(\..+)?|[^/]*(credential|secret)[^/]*|[^/]+\.(pem|key|p12|pfx|jks|keystore))$", re.I)
BUSY = ("MERGE_HEAD", "CHERRY_PICK_HEAD", "REVERT_HEAD", "rebase-merge", "rebase-apply", "BISECT_LOG")


def git(root, *args, check=True):
    out = subprocess.run(["git", *args], cwd=root, capture_output=True, text=True, encoding="utf-8",
                         errors="surrogateescape")
    if check and out.returncode:
        raise SystemExit(f"agentic migration: git {args[0]} failed: {out.stderr.strip()}")
    return out.stdout if not out.returncode else ""


def git_file(root, name):
    return os.path.join(root, git(root, "rev-parse", "--git-path", name).strip())


def names(text):
    return [n for n in text.split("\0") if n]


def heads(root):
    out = git(root, "for-each-ref", "--format=%(refname)%00%(objectname)", "refs/heads")
    return dict(line.split("\0") for line in out.splitlines())


def head(root):
    """('refs/heads/x', sha), or ('', sha) when detached."""
    sha = git(root, "rev-parse", "--verify", "-q", "HEAD", check=False).strip()
    if not sha:
        raise SystemExit("agentic migration: the repository has no commit yet, commit the project first")
    return git(root, "symbolic-ref", "-q", "HEAD", check=False).strip(), sha


def refuse_busy(root):
    for name in BUSY:
        if os.path.exists(git_file(root, name)):
            raise SystemExit(f"agentic migration: an operation is in progress in git ({name}), finish it first")


def changed_tracked(root):
    return names(git(root, "diff", "--name-only", "--no-renames", "--ignore-submodules", "-z", "HEAD"))


def untracked(root):
    """Files git does not track, ignored or not, without generated folders and other repositories."""
    keep = []
    for rel in names(git(root, "ls-files", "-o", "-z")):
        if not rel.endswith("/") and not SKIP_DIRS & set(rel.split("/")[:-1]):
            keep.append(rel)
    return sorted(keep)


def digest(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def describe(root, rel):
    """How a file is kept: its hash when it can be copied, else its size and date."""
    path = os.path.join(root, rel)
    real = os.path.realpath(path)
    inside = os.path.normcase(real) == os.path.normcase(os.path.join(os.path.realpath(root), os.path.normpath(rel)))
    if not os.path.isfile(path):
        return {"why": "lien cassé"}
    stat = os.stat(path)
    why = ("lien" if not inside else "secret" if SECRET.search(rel) else "gros fichier" if stat.st_size > MAX_COPY else "")
    return {"why": why, "size": stat.st_size, "mtime": stat.st_mtime_ns} if why else {"sha256": digest(path)}


def copy(src, dst):
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    shutil.copy2(src, dst)


def paths(root):
    return os.path.join(root, FOLDER, "avant")


def load(root):
    try:
        with open(os.path.join(paths(root), "etat.json"), encoding="utf-8", errors="surrogateescape") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def stamp(root):
    base = now = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    n = 1
    while os.path.exists(os.path.join(root, FOLDER, f"apres-{now}")) or git(root, "for-each-ref", f"refs/agentic/{now}"):
        n += 1
        now = f"{base}-{n}"
    return now


def exclude_folder(root):
    """Keep the working folder out of git."""
    path = git_file(root, "info/exclude")
    data = b""
    if os.path.exists(path):
        with open(path, "rb") as f:
            data = f.read()
    if f"{FOLDER}/".encode() not in data.splitlines():
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as f:
            f.write(data + (b"\n" if data and not data.endswith(b"\n") else b"") + f"{FOLDER}/\n".encode())


def backup(root):
    refuse_busy(root)
    ref, sha = head(root)
    dirty = changed_tracked(root)
    if dirty:
        raise SystemExit("agentic migration: uncommitted changes, commit them or set them aside first: "
                         + ", ".join(dirty[:10]))
    folder, date = paths(root), stamp(root)
    if os.path.exists(folder):  # never overwritten
        os.rename(folder, f"{folder}-remplace-{date}")
    for name in ("config", "info/exclude"):
        if os.path.exists(git_file(root, name)):
            copy(git_file(root, name), os.path.join(folder, "git", name))
    exclude_folder(root)
    files = {rel: describe(root, rel) for rel in untracked(root)}
    for rel, kept in files.items():
        if "sha256" in kept:
            copy(os.path.join(root, rel), os.path.join(folder, "fichiers", rel))
            if digest(os.path.join(folder, "fichiers", rel)) != kept["sha256"]:
                raise SystemExit(f"agentic migration: {rel} changed while it was copied, start again")
    branches = heads(root)
    for name, tip in {**branches, "HEAD": sha}.items():  # git never prunes what a ref holds
        git(root, "update-ref", f"refs/agentic/{date}/avant/{name.removeprefix('refs/heads/')}", tip)
    state = {"date": date, "branch": ref, "head": sha, "heads": branches, "files": files}
    with open(os.path.join(folder, "etat.json"), "w", encoding="utf-8", errors="surrogateescape", newline="\n") as f:
        json.dump(state, f, ensure_ascii=False, indent=1)  # last: without it the backup does not count
    return state


def report(state):
    copied = sum("sha256" in k for k in state["files"].values())
    print(f"sauvegarde : {FOLDER}/avant ({state['date']}), {len(state['heads'])} branche(s), "
          f"{copied} fichier(s) hors git copié(s)")
    for rel, kept in state["files"].items():
        if kept.get("why"):
            print(f"  non copié ({kept['why']}) : {rel}")
    print("  dossiers générés (build, node_modules, venv...) : non copiés")


def same(root, state):
    return (head(root) == (state["branch"], state["head"]) and heads(root) == state["heads"]
            and not changed_tracked(root) and {r: describe(root, r) for r in untracked(root)} == state["files"])


def ensure(root):
    """The backup `start` relies on: taken again as long as nothing is installed."""
    state = load(root)
    if state and (os.path.exists(os.path.join(root, ".claude", "agentic.json")) or same(root, state)):
        return state
    return backup(root)


def agentic_zone(root):
    """Where a migration creates files: those go away with it."""
    zone = [".claude/", "CLAUDE.md"]
    try:
        with open(os.path.join(root, ".claude", "agentic.json"), encoding="utf-8") as f:
            cfg = json.load(f)
        zone += [cfg["tasks_dir"].strip("/") + "/"] if cfg.get("tasks_dir") else []
        zone += [cfg["decisions_log"]] if cfg.get("decisions_log") else []
    except (OSError, ValueError, AttributeError):
        pass
    return zone


def saved_git_file(root, name):
    """What git's own file held, plus the line that hides the working folder."""
    saved, want = os.path.join(paths(root), "git", name), b""
    if os.path.exists(saved):
        with open(saved, "rb") as f:
            want = f.read()
    if name == "info/exclude" and f"{FOLDER}/".encode() not in want.splitlines():
        want += (b"\n" if want and not want.endswith(b"\n") else b"") + f"{FOLDER}/\n".encode()
    return want


def git_file_changed(root, name):
    path = git_file(root, name)
    if not os.path.exists(path):
        return True
    with open(path, "rb") as f:
        return f.read() != saved_git_file(root, name)


def prune(root, rel):
    """Remove the folders left empty, up to the root."""
    while rel and not os.listdir(os.path.join(root, rel)):
        os.rmdir(os.path.join(root, rel))
        rel = os.path.dirname(rel)


def compare(root, state):
    """What separates the repository from the backup."""
    ref, sha = head(root)
    now, files = heads(root), untracked(root)
    tracked_before = set(names(git(root, "ls-tree", "-r", "--name-only", "-z", state["head"])))
    zone = agentic_zone(root)
    new = [f for f in files if f not in state["files"]]
    in_zone = [f for f in new if any(f == z or (z.endswith("/") and f.startswith(z)) for z in zone)]
    differ = [f for f, kept in state["files"].items() if describe(root, f) != kept]
    return {"head": (ref, sha) != (state["branch"], state["head"]),
            "gone": {n: s for n, s in now.items() if n not in state["heads"]},
            "moved": {n: s for n, s in state["heads"].items() if now.get(n) != s},
            "dirty": changed_tracked(root),
            "back": [f for f in differ if "sha256" in state["files"][f]],
            "lost": [f for f in differ if "sha256" not in state["files"][f]],
            "aside": sorted(set(in_zone) | (set(new) & tracked_before)),
            "left": [f for f in new if f not in in_zone and f not in tracked_before],
            "git": [n for n in ("config", "info/exclude") if git_file_changed(root, n)]}


def show(diff, state):
    short = lambda items: ", ".join(i.removeprefix("refs/heads/") for i in list(items)[:8]) + (
        f"... ({len(items)} en tout)" if len(items) > 8 else "")
    where = state["branch"].removeprefix("refs/heads/") or state["head"][:10]
    lines = [(diff["head"], f"revenir sur {where} ({state['head'][:10]})"),
             (diff["gone"], "branches créées depuis, gardées de côté : " + short(diff["gone"])),
             (diff["moved"], "branches remises où elles étaient : " + short(diff["moved"])),
             (diff["dirty"], "modifications non commitées, gardées de côté : " + short(diff["dirty"])),
             (diff["aside"], "fichiers ajoutés depuis, gardés de côté : " + short(diff["aside"])),
             (diff["back"], "fichiers hors git remis comme avant : " + short(diff["back"])),
             (diff["git"], "réglages locaux de git remis comme avant : " + short(diff["git"])),
             (diff["left"], "fichiers sans rapport ajoutés depuis, laissés en place : " + short(diff["left"])),
             (diff["lost"], "ATTENTION, changés depuis et jamais copiés, laissés tels quels : " + short(diff["lost"]))]
    for wanted, text in lines:
        if wanted:
            print(f"- {text}")


def pending(diff):
    return any(diff[k] for k in ("head", "gone", "moved", "dirty", "aside", "back", "git"))


def elsewhere(root, refs):
    """Branches among refs that another worktree has checked out."""
    here, found = os.path.normcase(os.path.realpath(root)), []
    for block in git(root, "worktree", "list", "--porcelain").split("\n\n"):
        path = re.search(r"^worktree (.+)$", block, re.M)
        ref = re.search(r"^branch (.+)$", block, re.M)
        if path and ref and ref[1] in refs and os.path.normcase(os.path.realpath(path[1])) != here:
            found.append(f"{ref[1].removeprefix('refs/heads/')} ({path[1]})")
    return found


def restore(root, apply):
    state = load(root)
    if not state:
        raise SystemExit("agentic migration: no backup in this project, nothing to go back to")
    refuse_busy(root)
    diff = compare(root, state)
    print(f"retour à l'état du {state['date']} :")
    show(diff, state)
    if not pending(diff):
        print("rien à faire : le projet est comme avant")
        return 0
    taken = elsewhere(root, set(diff["gone"]) | set(diff["moved"]))
    if taken:
        raise SystemExit("agentic migration: branches open in another worktree, remove it first: " + ", ".join(taken))
    if not apply:
        print("rien n'est encore changé ; pour le faire : agentic migration restore --yes")
        return 0
    date = stamp(root)
    after = os.path.join(root, FOLDER, f"apres-{date}")
    # 1. put aside what exists now, all of it, before changing anything
    for name, tip in {**heads(root), "HEAD": head(root)[1]}.items():
        git(root, "update-ref", f"refs/agentic/{date}/apres/{name.removeprefix('refs/heads/')}", tip)
    for rel in diff["dirty"] + diff["aside"] + diff["back"]:
        if os.path.isfile(os.path.join(root, rel)):
            copy(os.path.join(root, rel), os.path.join(after, "fichiers", rel))
    for name in diff["git"]:
        if os.path.exists(git_file(root, name)):
            copy(git_file(root, name), os.path.join(after, "git", name))
    # 2. go back
    for rel in diff["aside"]:
        os.remove(os.path.join(root, rel))
        prune(root, os.path.dirname(rel))
    git(root, "-c", f"core.hooksPath={os.devnull}", "checkout", "-q", "-f", "--detach", state["head"])
    for name in diff["gone"]:  # first: `x` cannot be created while `x/y` exists
        git(root, "update-ref", "-d", name)
    for name, tip in diff["moved"].items():
        git(root, "update-ref", name, tip)
    if state["branch"]:
        git(root, "symbolic-ref", "HEAD", state["branch"])
    for name in diff["git"]:
        with open(git_file(root, name), "wb") as f:
            f.write(saved_git_file(root, name))
    for rel in state["files"]:
        if "sha256" in state["files"][rel] and describe(root, rel) != state["files"][rel]:
            copy(os.path.join(paths(root), "fichiers", rel), os.path.join(root, rel))
    # 3. prove it
    rest = compare(root, state)
    print(f"ce qui a été fait depuis est gardé : {FOLDER}/apres-{date} et refs/agentic/{date}/apres")
    if pending(rest):
        print("ÉCHEC, il reste des différences :")
        show(rest, state)
        return 1
    print("vérifié : branches, fichiers suivis et fichiers copiés sont comme avant")
    print("pas touchés : le dépôt distant, les tickets, le tableau de bord (agentic board remove)")
    return 0
