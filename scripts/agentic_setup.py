"""agentic setup: install the agentic files in a host project, idempotently.

  agentic setup --integration dev --check "pytest -q" [--tasks-dir tasks]
                [--decisions-log docs/decisions.md] [--build "..."] [--install "npm ci"] [--level 1]
                [--preview "cmd that renders what the user looks at"] [--preview-open FILE|URL] [--shared-remote NAME]
                [--state-remote NAME] [--issues github] [--issue-trusted login,login]
                [--skills django-web,embedded-stm32] [--design docs/design] [--hub pro|perso]
                [--private-names "Client,Product"] [--ci github|gitlab|none] [--ci-stack python|stm32|zephyr|nrf|generic] [--ci-tags "docker"] [--dry-run] [--marketplace|--no-marketplace]
                [--workflow direct|features] [--forge gitlab|github] [--forge-remote NAME]
                [--feature-branch "feature/{issue}-{slug}"] [--template DIR]
                [--last-task-number N]   (numbers an older system used: new tasks start after N)

--workflow features: the integration branch changes only by merge request, one per feature;
the agentic files (.claude/, CLAUDE.md, tasks, queue) stay out of git, and each feature's
issue on the forge shows its tasks. Nothing to commit: they are ignored in .git/info/exclude,
local to this clone, since .gitignore itself changes only by merge request. A project set up
in the direct workflow gets its tasks and decisions log copied under .claude/agentic/; the
tracked originals and every tracked file git now ignores are listed, for the conformity
feature to take out of git. --template: the model repository the project follows
(`agentic conformity` compares the project with it).

Already set up: --integration and --check are not needed; the config gets the settings a
newer version added (with their defaults) and the options given, and keeps everything else.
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


# Deny rules an older setup wrote and the plugin no longer wants: git branch -d deletes only a
# merged branch, the cleanup after a merge.
RETIRED_DENY = ("Bash(git branch -d *)", "Bash(git branch --delete *)")


def merge_settings(current, template, marketplace=True):
    """Add the template's deny rules, marketplace and enabled plugin, drop the retired rules;
    keep everything else."""
    out = json.loads(json.dumps(current))
    deny = out.setdefault("permissions", {}).setdefault("deny", [])
    deny[:] = [rule for rule in deny if rule not in RETIRED_DENY]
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


def as_names(value):
    return [v.strip() for v in value.split(",") if v.strip()]


# option -> (config key, conversion). Only the options given are applied to an existing config.
OPTIONS = {"--integration": ("integration_branch", str), "--tasks-dir": ("tasks_dir", lambda v: v.strip("/")),
           "--decisions-log": ("decisions_log", str), "--check": ("check_command", str),
           "--build": ("build_command", str), "--install": ("install_command", str),
           "--preview": ("preview_command", str), "--preview-open": ("preview_open", str),
           "--shared-remote": ("shared_remote", str), "--state-remote": ("state_remote", str),
           "--skills": ("domain_skills", as_names), "--design": ("design_dir", str),
           "--issues": ("issue_host", str), "--issue-trusted": ("issue_trusted", as_names),
           "--private-names": ("private_names", as_names), "--level": ("autonomy_level", int),
           "--workflow": ("workflow", str), "--forge": ("forge", str), "--forge-remote": ("forge_remote", str),
           "--feature-branch": ("feature_branch", str), "--template": ("conformity_template", str),
           "--ci-tags": ("ci_tags", as_names), "--last-task-number": ("last_task_number", int)}
LOCAL = ".claude/agentic"  # where the features workflow keeps tasks and decisions, git-ignored


def given(args):
    return {key: conv(opt(args, flag)) for flag, (key, conv) in OPTIONS.items() if opt(args, flag) is not None}


def plan(root, args):
    """Return a list of (relative path, action, writer) without touching the disk."""
    cfg_path = os.path.join(root, ".claude", "agentic.json")
    template_cfg = load_json(os.path.join(TEMPLATES, "agentic.json"))
    actions = []
    if os.path.exists(cfg_path):
        # Already set up: add the settings a newer version brought, apply what was asked, keep the rest.
        try:
            current = load_json(cfg_path)
        except ValueError as e:
            raise SystemExit(f"agentic setup: .claude/agentic.json is not valid JSON ({e}). Fix it by hand first.")
        merged = {**{k: v for k, v in template_cfg.items() if k not in current}, **current, **given(args)}
        if merged.get("workflow") == "features" and current.get("workflow") != "features":
            # switching from the direct workflow: tasks and log move to local files, copied
            for key, rel, flag in (("tasks_dir", f"{LOCAL}/tasks", "--tasks-dir"),
                                   ("decisions_log", f"{LOCAL}/decisions.md", "--decisions-log")):
                old = current.get(key) or ""
                if flag in args or not old or old.startswith(LOCAL):
                    continue
                merged[key] = rel
                if os.path.exists(os.path.join(root, old)):
                    copier = copy_tree if os.path.isdir(os.path.join(root, old)) else copy_file
                    actions.append((rel, f"copy {old} ->", lambda p, src=os.path.join(root, old), c=copier: c(src, p)))
        for k, v in template_cfg.items():  # a new sub-setting (runner_budget...) reaches old projects too
            if isinstance(v, dict) and isinstance(merged.get(k), dict):
                merged[k] = {**v, **merged[k]}
        if merged != current:
            added = sorted(set(merged) - set(current))
            changed = sorted(k for k in current if merged[k] != current[k])
            what = ", ".join([f"+{k}" for k in added] + [f"~{k}" for k in changed])
            actions.append((".claude/agentic.json", f"update ({what})", lambda p, c=merged: dump_json(p, c)))
        cfg = merged
    else:
        if not opt(args, "--integration") or not opt(args, "--check"):
            raise SystemExit("agentic setup: --integration and --check are required")
        local = given(args).get("workflow") == "features"
        cfg = {**template_cfg, "tasks_dir": f"{LOCAL}/tasks" if local else "tasks",
               "decisions_log": f"{LOCAL}/decisions.md" if local else "docs/decisions.md",
               "build_command": "", "install_command": "", "preview_command": "", "preview_open": "",
               "shared_remote": "", "state_remote": "", "domain_skills": [], "design_dir": "",
               "issue_host": "", "issue_trusted": [], "autonomy_level": 1, **given(args)}
        actions.append((".claude/agentic.json", "create", lambda p, c=cfg: dump_json(p, c)))
    integration, check = cfg["integration_branch"], cfg["check_command"]
    tasks, log = cfg["tasks_dir"], cfg["decisions_log"]
    ci = opt(args, "--ci", "none")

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
        if not os.path.exists(os.path.join(root, rel)) and not any(rel.startswith(a[0]) for a in actions):
            actions.append((rel, "create", lambda p, c=content: write_text(p, c)))

    ignore = os.path.join(root, ".gitignore")
    text = open(ignore, encoding="utf-8").read() if os.path.exists(ignore) else ""
    lines = [l.strip().strip("/") for l in text.splitlines()]
    want = []
    if ".venv" in (cfg.get("install_command") or "") and ".venv" not in lines:
        want.append(".venv/")
    features = cfg.get("workflow") == "features"
    if features:  # agent files are never shared in the repository
        ignored = ignored_paths(root, [".claude/agentic.json", "CLAUDE.md", ".venv/x"])
        want = [line for line in want if ".venv/x" not in ignored]
        want += [line for line, rel in ((".claude/", ".claude/agentic.json"), ("CLAUDE.md", "CLAUDE.md"))
                 if rel not in ignored]
        exclude = os.path.join(git_common_dir(root), "info", "exclude")
        if want:  # local to this clone: .gitignore changes only by merge request
            text = open(exclude, encoding="utf-8").read() if os.path.exists(exclude) else ""
            new = (text.rstrip("\n") + "\n" if text else "") + "\n".join(want) + "\n"
            actions.append((os.path.relpath(exclude, root).replace(os.sep, "/"), "exclude",
                            lambda p, c=new: write_text(p, c)))
            want = []
    if want:
        new = (text.rstrip("\n") + "\n" if text else "") + "\n".join(want) + "\n"
        actions.append((".gitignore", "append" if text else "create", lambda p, c=new: write_text(p, c)))

    claude_md = os.path.join(root, "CLAUDE.md")
    line = CLAUDE_LINE.format(tasks=tasks)
    existing = open(claude_md, encoding="utf-8").read() if os.path.exists(claude_md) else ""
    if ".claude/agentic.json" not in existing:
        new = (existing.rstrip("\n") + "\n\n" if existing else "# CLAUDE.md\n\n") + line + "\n"
        actions.append(("CLAUDE.md", "append" if existing else "create",
                        lambda p, c=new: write_text(p, c)))

    if ci in ("github", "gitlab"):
        import agentic_ci
        rel, text, warning = agentic_ci.ci_file(ci, cfg, root, opt(args, "--ci-stack", ""))
        path = os.path.join(root, rel)
        if not os.path.exists(path):
            actions.append((rel, "create", lambda p, c=text: write_text(p, c)))
            if warning:
                actions.append((rel, f"note: {warning}", None))
        elif "check" not in open(path, encoding="utf-8").read():
            actions.append((rel, "exists: add the check by hand", None))
    return actions


def copy_tree(src, dst):
    shutil.copytree(src, dst, dirs_exist_ok=True)


def copy_file(src, dst):
    if not os.path.exists(dst):
        shutil.copyfile(src, dst)


def git_common_dir(root):
    import subprocess
    out = subprocess.run(["git", "rev-parse", "--git-common-dir"], cwd=root, capture_output=True, text=True)
    path = out.stdout.strip() or ".git"
    return path if os.path.isabs(path) else os.path.join(root, path)


def tracked_to_untrack(root, cfg_before):
    """Tracked files git now ignores, plus the direct workflow's tracked tasks and log."""
    import subprocess
    def lines(*cmd):
        out = subprocess.run(["git", *cmd], cwd=root, capture_output=True, text=True)
        return [l for l in out.stdout.splitlines() if l.strip()]
    old = [p for p in (cfg_before.get("tasks_dir"), cfg_before.get("decisions_log"))
           if p and not p.startswith(LOCAL)]
    found = lines("ls-files", "-ci", "--exclude-standard") + (lines("ls-files", "--", *old) if old else [])
    tops = []
    for f in dict.fromkeys(found):
        top = next((p for p in old if f == p or f.startswith(p.rstrip("/") + "/")), None)
        top = top or (".claude/" if f.startswith(".claude/") else f)
        if top not in tops:
            tops.append(top)
    return tops


def load_cfg(root):
    try:
        return load_json(os.path.join(root, ".claude", "agentic.json"))
    except (OSError, ValueError):
        return {}


def load_cfg_tasks(root, args):
    path = os.path.join(root, ".claude", "agentic.json")
    try:
        return load_json(path).get("tasks_dir", "tasks").strip("/")
    except (OSError, ValueError):
        return (opt(args, "--tasks-dir", "tasks") or "tasks").strip("/")


def ignored_paths(root, rels):
    """The paths among rels that git would ignore (an old system often ignored all of .claude/)."""
    import subprocess
    try:
        out = subprocess.run(["git", "check-ignore", "--no-index", *rels], cwd=root,
                             capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.SubprocessError):
        return []
    return [l.strip() for l in out.stdout.splitlines() if l.strip()]


def main(root, args):
    if "-h" in args or "--help" in args:
        print(__doc__.strip())
        return 0
    before = load_cfg(root)
    actions = plan(root, args)
    if not actions:
        print("agentic setup: nothing to do, the project is already set up")
    for rel, action, writer in actions:
        print(f"{action:8} {rel}")
        if writer and "--dry-run" not in args:
            path = os.path.join(root, rel)
            os.makedirs(os.path.dirname(path) or root, exist_ok=True)
            writer(path)
    features = (given(args).get("workflow") or load_cfg(root).get("workflow")) == "features"
    if features:
        untrack = tracked_to_untrack(root, before)
        if untrack:
            print("tracked, to take out of git in the conformity feature (git rm -r --cached keeps the "
                  "files on disk; the copied task folder and log go for good): " + ", ".join(untrack))
        tasks = load_cfg_tasks(root, args)
        if tasks + "/QUEUE.md" not in ignored_paths(root, [tasks + "/QUEUE.md"]):
            print(f"WARNING: workflow features, but git tracks {tasks}/: task files would reach the "
                  f"merge request. Keep them under .claude/ (tasks_dir), migrate moves them.", file=sys.stderr)
    ignored = [] if features else ignored_paths(root, [".claude/agentic.json", ".claude/settings.json",
                                                       load_cfg_tasks(root, args) + "/QUEUE.md"])
    if ignored:
        print("WARNING: git ignores " + ", ".join(ignored) + ": they would never be committed, and "
              "worktrees and colleagues would not have them. Make .gitignore keep them, e.g. replace "
              "'.claude/' by '.claude/*' then '!.claude/agentic.json' and '!.claude/settings.json'.",
              file=sys.stderr)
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
