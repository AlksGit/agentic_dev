"""agentic conformity: compare the project with the model repository it follows.

  agentic conformity [DIR]

DIR, or the `conformity_template` setting: a folder holding the model repository (in a clone of
a team's project template, the folder of the project's kind). Reads only. Lists, for the PM to
frame the conformity feature:
- files and folders of the model missing here (a folder kept by a .gitkeep counts as a folder);
- `## ` sections of the model's README.md and docs/README.md missing from this project's, for
  information only (a section that does not apply is left out);
- lines of the model's .gitignore missing from this project's;
- tracked files the model's .gitignore ignores (agent files, generated files): names only,
  never opened.
In the features workflow it also checks the CI (ci_required): a CI file, and a forge that
refuses to merge a merge request whose pipeline failed.
Exit 1 when something differs, 0 when the project follows the model.
"""
import os
import re
import subprocess
import sys

DOCS = ("README.md", os.path.join("docs", "README.md"))
NOTE = "README sections of the model not here (information: a section that does not apply is left out)"


def model_paths(model):
    """Relative paths of the model: files, and folders kept by a .gitkeep."""
    out = []
    for dirpath, dirs, files in os.walk(model):
        dirs[:] = sorted(d for d in dirs if d != ".git")
        rel_dir = os.path.relpath(dirpath, model)
        for name in sorted(files):
            rel = os.path.normpath(os.path.join(rel_dir, name))
            out.append((os.path.dirname(rel) + os.sep, True) if name == ".gitkeep" else (rel, False))
    return out


def headings(path):
    try:
        with open(path, encoding="utf-8") as f:
            return [m.group(1).strip() for m in re.finditer(r"^##\s+(.+)$", f.read(), re.M)]
    except OSError:
        return []


def ignore_lines(path):
    try:
        with open(path, encoding="utf-8") as f:
            return [l.strip() for l in f if l.strip() and not l.lstrip().startswith("#")]
    except OSError:
        return []


def norm(line):
    return line.strip().rstrip("/").lstrip("/")


def compare(root, model):
    """Return a list of (section, items) where the project differs from the model."""
    missing = [rel.replace(os.sep, "/") for rel, is_dir in model_paths(model)
               if not (os.path.isdir if is_dir else os.path.exists)(os.path.join(root, rel))]
    sections = []
    for rel in DOCS:
        if os.path.exists(os.path.join(model, rel)) and os.path.exists(os.path.join(root, rel)):
            have = {h.lower() for h in headings(os.path.join(root, rel))}
            sections += [f"{rel.replace(os.sep, '/')}: {h}" for h in headings(os.path.join(model, rel))
                         if h.lower() not in have]
    have = {norm(l) for l in ignore_lines(os.path.join(root, ".gitignore"))}
    model_ignore = os.path.join(model, ".gitignore")
    model_lines = ignore_lines(model_ignore)
    ignores = [l for l in model_lines if norm(l) not in have]
    if len(ignores) > 10:  # far from the model: one item, not a page of patterns
        ignores = [f"{len(ignores)} of the model's {len(model_lines)} lines: start from the model's "
                   f".gitignore and keep this project's own rules at its end"]
    tracked = []
    if os.path.exists(model_ignore):
        out = subprocess.run(["git", "ls-files", "-ci", f"--exclude-from={model_ignore}"], cwd=root,
                             capture_output=True, text=True)
        tracked = [l for l in out.stdout.splitlines() if l.strip()]
    return [(title, items) for title, items in (
        ("missing (from the model)", missing),
        (NOTE, sections),
        (".gitignore lines missing", ignores),
        ("tracked, ignored by the model (git rm --cached keeps them on disk)", tracked)) if items]


def ci_items(root, cfg):
    """What the features workflow's CI still lacks."""
    import agentic as core
    if not core.features_mode(cfg) or not cfg.get("ci_required", True):
        return []
    items = []
    workflows = os.path.join(root, ".github", "workflows")
    has_ci = os.path.exists(os.path.join(root, ".gitlab-ci.yml")) or (
        os.path.isdir(workflows) and any(n.endswith((".yml", ".yaml")) for n in os.listdir(workflows)))
    if not has_ci:
        items.append("no CI file: agentic setup --ci <forge> writes one (a feature merges only once its CI is green)")
    try:
        import agentic_feature
        needs = agentic_feature.Forge(root, cfg).merge_needs_pipeline()
    except SystemExit:
        needs = None
    if needs is False:
        items.append("the forge merges a merge request whose pipeline failed: the maintainer turns on "
                     "Settings > Merge requests > Pipelines must succeed")
    gitlab_ci = os.path.join(root, ".gitlab-ci.yml")
    if os.path.exists(gitlab_ci) and needs is not None:
        gap = agentic_feature.Forge(root, cfg).runner_gap(job_tags(gitlab_ci))
        if gap:
            items.append(f"the pipeline would stay pending: {gap}")
    return items


def job_tags(path):
    """The tags of the CI file's jobs, from `tags: [a, b]` lines: the CI agentic writes."""
    with open(path, encoding="utf-8") as f:
        text = f.read()
    tags = set()
    for m in re.finditer(r"^\s+tags:\s*\[([^\]]*)\]", text, re.M):
        tags |= {t.strip().strip("'\"") for t in m.group(1).split(",") if t.strip()}
    return sorted(tags)


def main(root, cfg, args):
    if "-h" in args or "--help" in args:
        print(__doc__.strip())
        return 0
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    model = next((a for a in args if not a.startswith("-")), "") or cfg.get("conformity_template", "")
    if not model:
        raise SystemExit("agentic conformity: no model: give its folder, or set conformity_template "
                         "(agentic setup --template DIR)")
    model = os.path.expanduser(model)
    model = model if os.path.isabs(model) else os.path.join(root, model)
    if not os.path.isdir(model):
        raise SystemExit(f"agentic conformity: {model} is not a folder")
    diff = compare(root, model)
    ci = ci_items(root, cfg)
    if ci:
        diff.append(("CI", ci))
    if not [title for title, _ in diff if title != NOTE]:
        for title, items in diff:
            print(f"{title} ({len(items)}):")
            for item in items:
                print(f"  {item}")
        print(f"conformity: the project follows {model}")
        return 0
    print(f"conformity: compared with {model}")
    for title, items in diff:
        print(f"{title} ({len(items)}):")
        for item in items:
            print(f"  {item}")
    return 1


if __name__ == "__main__":
    import agentic
    root = agentic.project_root()
    sys.exit(main(root, agentic.load_config(root), sys.argv[1:]))
