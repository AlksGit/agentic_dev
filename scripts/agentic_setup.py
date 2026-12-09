"""agentic setup: install the agentic files in a host project, idempotently.

  agentic setup --integration dev --check "pytest -q" [--tasks-dir tasks]
                [--decisions-log docs/decisions.md] [--build "..."] [--install "npm ci"] [--level 1]
                [--preview "cmd that renders what the user looks at"] [--preview-open FILE|URL] [--shared-remote NAME]
                [--state-remote NAME] [--issues github] [--issue-trusted login,login]
                [--skills django-web,embedded-stm32] [--design docs/design] [--hub pro|perso] [--ci github|gitlab|none] [--dry-run] [--marketplace|--no-marketplace]

Never overwrites: existing files are kept, settings.json is merged (deny rules and
marketplace added), CLAUDE.md gets one line appended if it does not mention agentic yet.
Prints every file it creates or changes. The marketplace entry is added only when the
plugin itself was installed from a marketplace (not loaded with --plugin-dir).
"""
import json
import os
import shutil
import sys

PLUGIN = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TEMPLATES = os.path.join(PLUGIN, "templates")
CLAUDE_LINE = ("Ce projet utilise le système d'agents agentic : paramètres dans `.claude/agentic.json`, "
               "tâches dans `{tasks}/`. `/agentic:help` liste les commandes.")


def opt(args, name, default=None):
    return args[args.index(name) + 1] if name in args and args.index(name) + 1 < len(args) else default


def load_json(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def write_text(path, text):
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)


def dump_json(path, data):
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(data, ensure_ascii=False, indent=2) + "\n")


def installed_from_marketplace():
    """False when the plugin runs from a working copy (--plugin-dir, or a marketplace added from
    a local clone, loaded in place): then the project
    must not also declare the marketplace, or two copies of the plugin would load."""
    parts = os.path.normcase(PLUGIN).replace("\\", "/").split("/")
    return "plugins" in parts and "cache" in parts


def merge_settings(current, template, marketplace=True):
    """Add the template's deny rules, marketplace and enabled plugin; keep everything else."""
    out = json.loads(json.dumps(current))
    deny = out.setdefault("permissions", {}).setdefault("deny", [])
    for rule in template["permissions"]["deny"]:
        if rule not in deny:
            deny.append(rule)
    if not marketplace:
        return out
    out.setdefault("extraKnownMarketplaces", {}).update(
        {k: v for k, v in template["extraKnownMarketplaces"].items() if k not in out["extraKnownMarketplaces"]})
    out.setdefault("enabledPlugins", {}).update(
        {k: v for k, v in template["enabledPlugins"].items() if k not in out["enabledPlugins"]})
    return out


def plan(root, args):
    """Return a list of (relative path, action, writer) without touching the disk."""
    integration = opt(args, "--integration")
    check = opt(args, "--check")
    if not integration or not check:
        raise SystemExit("agentic setup: --integration and --check are required")
    tasks = opt(args, "--tasks-dir", "tasks").strip("/")
    log = opt(args, "--decisions-log", "docs/decisions.md")
    ci = opt(args, "--ci", "none")
    actions = []

    cfg_path = os.path.join(root, ".claude", "agentic.json")
    if not os.path.exists(cfg_path):
        cfg = load_json(os.path.join(TEMPLATES, "agentic.json"))
        cfg.update({"integration_branch": integration, "tasks_dir": tasks, "decisions_log": log,
                    "check_command": check, "build_command": opt(args, "--build", ""),
                    "install_command": opt(args, "--install", ""),
                    "preview_command": opt(args, "--preview", ""), "preview_open": opt(args, "--preview-open", ""),
                    "shared_remote": opt(args, "--shared-remote", ""),
                    "state_remote": opt(args, "--state-remote", ""),
                    "domain_skills": [s.strip() for s in opt(args, "--skills", "").split(",") if s.strip()],
                    "design_dir": opt(args, "--design", ""),
                    "issue_host": opt(args, "--issues", ""),
                    "issue_trusted": [t.strip() for t in opt(args, "--issue-trusted", "").split(",") if t.strip()],
                    "autonomy_level": int(opt(args, "--level", "1"))})
        actions.append((".claude/agentic.json", "create", lambda p, c=cfg: dump_json(p, c)))

    set_path = os.path.join(root, ".claude", "settings.json")
    template = load_json(os.path.join(TEMPLATES, "settings.json"))
    current = load_json(set_path) if os.path.exists(set_path) else {}
    marketplace = installed_from_marketplace() if "--marketplace" not in args else True
    if "--no-marketplace" in args:
        marketplace = False
    merged = merge_settings(current, template, marketplace)
    if merged != current:
        actions.append((".claude/settings.json", "merge" if current else "create",
                        lambda p, m=merged: dump_json(p, m)))

    for rel, content in ((f"{tasks}/QUEUE.md", "# File de décisions\n"),
                         (f"{tasks}/done/.gitkeep", ""),
                         (log, "# Journal de décisions\n\nLe plus récent en haut.\n")):
        if not os.path.exists(os.path.join(root, rel)):
            actions.append((rel, "create", lambda p, c=content: write_text(p, c)))

    claude_md = os.path.join(root, "CLAUDE.md")
    line = CLAUDE_LINE.format(tasks=tasks)
    existing = open(claude_md, encoding="utf-8").read() if os.path.exists(claude_md) else ""
    if "agentic" not in existing:
        new = (existing.rstrip("\n") + "\n\n" if existing else "# CLAUDE.md\n\n") + line + "\n"
        actions.append(("CLAUDE.md", "append" if existing else "create",
                        lambda p, c=new: write_text(p, c)))

    ci_files = {"github": (".github/workflows/agentic-check.yml", "ci-github.yml"),
                "gitlab": (".gitlab-ci.yml", "ci-gitlab.yml")}
    if ci in ci_files:
        rel, src = ci_files[ci]
        path = os.path.join(root, rel)
        if not os.path.exists(path):
            text = open(os.path.join(TEMPLATES, src), encoding="utf-8").read()
            text = text.replace("{{CHECK}}", check).replace("{{BRANCH}}", integration)
            actions.append((rel, "create", lambda p, c=text: write_text(p, c)))
        elif "agentic-check" not in open(path, encoding="utf-8").read():
            actions.append((rel, "exists: add the check by hand", None))
    return actions


def main(root, args):
    if "-h" in args or "--help" in args:
        print(__doc__.strip())
        return 0
    actions = plan(root, args)
    if not actions:
        print("agentic setup: nothing to do, the project is already set up")
    for rel, action, writer in actions:
        print(f"{action:8} {rel}")
        if writer and "--dry-run" not in args:
            path = os.path.join(root, rel)
            os.makedirs(os.path.dirname(path) or root, exist_ok=True)
            writer(path)
    hub = opt(args, "--hub", "")
    if hub and "--dry-run" not in args:
        import agentic_board
        try:
            print(agentic_board.add(root, hub))
        except SystemExit as e:  # no remote yet: the project works, only the dashboard waits
            print(f"dashboard: not added ({e}); later: agentic board add {root} --hub {hub}")
    if not installed_from_marketplace() and "--marketplace" not in args:
        print("note: plugin loaded from a working copy, marketplace not declared in settings.json")
    if shutil.which("python") is None and shutil.which("python3") is None:
        print("WARNING: python is not on PATH: the agentic hooks will not run.", file=sys.stderr)
    return 0
