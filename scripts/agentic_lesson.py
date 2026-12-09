"""agentic lesson: send a generic lesson to the plugin's repository, as an issue.

  agentic lesson check FILE                         what in the draft names this project
  agentic lesson send FILE --title T [--skill S]    check again, then gh issue create

A lesson leaves the project, often for another organisation's repository: the check is the
rule, not a reminder. It refuses the project's folder and remote names, the names listed in
`private_names`, e-mail addresses and paths of this machine. Sending needs `gh`, logged in.
"""
import json
import os
import re
import subprocess
import sys

import agentic as core

PLUGIN = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FOOTER = "\n\n---\n*Leçon remontée par `/agentic:lesson`, relue avant envoi.*\n"


def plugin_repo():
    """owner/name of the plugin's repository, from plugin.json `repository`."""
    with open(os.path.join(PLUGIN, ".claude-plugin", "plugin.json"), encoding="utf-8") as f:
        url = json.load(f).get("repository", "")
    m = re.search(r"github\.com[:/]([^/]+/[^/]+?)(?:\.git)?/?$", url)
    return m.group(1) if m else ""


def remote_names(root):
    """Owner and repository names of every remote of the project."""
    out = subprocess.run(["git", "remote", "-v"], cwd=root, capture_output=True, text=True)
    names = set()
    for url in re.findall(r"\s(\S+)\s\(fetch\)", out.stdout):
        parts = [p for p in re.split(r"[:/\\]", re.sub(r"\.git/?$", "", url.rstrip("/"))) if p]
        names.update(parts[-2:])  # owner (or parent folder) and repository
    return names


def private_names(root, cfg):
    names = {os.path.basename(os.path.abspath(root))} | remote_names(root)
    names.update(n for n in cfg.get("private_names", []) if n)
    return {n for n in names if len(n) >= 3}


def name_pattern(name):
    """The name with -, _, . or a space between its words, in any case."""
    words = [w for w in re.split(r"[-_.\s]+", name) if w]
    return re.compile(r"(?<![A-Za-z0-9])" + r"[-_.\s]?".join(map(re.escape, words)) + r"(?![A-Za-z0-9])", re.I)


def findings(text, names, home=os.path.expanduser("~")):
    """What in the text points back to the project or the machine, one line each."""
    out = []
    for name in sorted(names, key=str.lower):
        for m in name_pattern(name).finditer(text):
            out.append(f"nom privé « {m.group(0)} » (ligne {text.count(chr(10), 0, m.start()) + 1})")
    for m in re.finditer(r"[\w.+-]+@[\w-]+\.[\w.-]+", text):
        out.append(f"adresse e-mail « {m.group(0)} »")
    for p in {home, home.replace("\\", "/")}:
        if p and p.lower() in text.lower():
            out.append(f"chemin de cette machine « {p} »")
    for m in re.finditer(r"(?<![\w.])(?:[A-Za-z]:[\\/]|/(?:home|Users)/)[^\s`'\"]+", text):
        out.append(f"chemin absolu « {m.group(0)} »")
    return out


def opt(args, name):
    return args[args.index(name) + 1] if name in args and args.index(name) + 1 < len(args) else ""


def cmd_lesson(root, cfg, tasks, queue, args):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if len(args) < 2 or args[0] not in ("check", "send"):
        print("usage: agentic lesson check|send FILE [--title T] [--skill S]", file=sys.stderr)
        return 2
    with open(args[1], encoding="utf-8") as f:
        body = f.read()
    found = findings(body, private_names(root, cfg))
    if found:
        print("lesson: le brouillon nomme ce projet, rien n'est envoyé :")
        for line in found:
            print(f"  - {line}")
        print("Remplace ces noms par des exemples inventés, ou garde la leçon dans le projet.")
        return 1
    if args[0] == "check":
        print("lesson: OK, rien ne nomme ce projet")
        return 0
    title, skill, repo = opt(args, "--title"), opt(args, "--skill"), plugin_repo()
    if not title:
        print("lesson: --title is required", file=sys.stderr)
        return 2
    if findings(title, private_names(root, cfg)):
        print("lesson: le titre nomme ce projet, rien n'est envoyé")
        return 1
    if not repo:
        print("lesson: plugin.json has no GitHub `repository`", file=sys.stderr)
        return 2
    labels = ["lesson"] + ([f"skill:{skill}"] if skill else [])
    for label in labels:  # an issue with a missing label is refused: make sure they exist
        subprocess.run([core.find_gh(), "label", "create", label, "-R", repo, "--force"], capture_output=True)
    cmd = [core.find_gh(), "issue", "create", "-R", repo, "--title", title, "--body", body.rstrip() + FOOTER]
    for label in labels:
        cmd += ["--label", label]
    try:
        out = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    except OSError:
        print("lesson: `gh` is not installed; https://cli.github.com then `gh auth login`", file=sys.stderr)
        return 2
    if out.returncode:
        print(f"lesson: gh refused: {(out.stderr or out.stdout).strip()}", file=sys.stderr)
        return 1
    print(f"lesson: envoyée {out.stdout.strip()}")
    return 0
