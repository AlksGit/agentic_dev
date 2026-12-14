"""Features (workflow 'features'): the integration branch moves only by merge request.

  agentic feature start "<title>" [--issue N] [--body FILE] [--branch EXISTING] [--small] [--interface]
  agentic feature list
  agentic feature sync [N]               rewrite the tracking block of the issue(s)
  agentic feature set N [--small yes|no] [--interface yes|no]
  agentic feature finish N               all tasks done: prepare the delivery on the branch
  agentic feature mr N [--body FILE]     clean verification, push, open the merge request
  agentic feature merge N                merge the merge request (the user's go; never an interface change)

A feature is one issue and one branch from the integration branch. A small feature is the
work of one task, on the feature branch itself. A big one is the base of several task
branches, merged back into it. The issue is where colleagues follow the feature: a tracking
block in its description lists the tasks and their states, rewritten at every change. The
task files, the queue and this registry stay local (git-ignored): only code, the issue and
the merge request are shared.

start: --body FILE is the issue's description (the repository's issue template, filled in);
--issue N takes an issue that exists; --branch EXISTING adopts a branch already under way (an
older workflow's): renamed to the feature branch and pushed, its old name left on the remote.
mr: --body FILE is the repository's merge request template, filled in (its boxes ticked only for
what was checked). merge refuses while a box of the merge request is unticked, except under an
"after the merge" heading; a box that does not apply is ticked or struck through (~~text~~). It
also refuses until the forge's CI passed on the verified commit (ci_required, true by default).
"""
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unicodedata

import agentic as core

START, END = "<!-- agentic:suivi -->", "<!-- /agentic:suivi -->"
STATE_LABELS = {"backlog": "à cadrer", "ready": "prête", "in-progress": "en cours", "review": "en revue",
                "blocked": "bloquée", "done": "livrée"}
OPEN = ("open", "finishing")
DEFAULT_BRANCH = "feature/{issue}-{slug}"


def git(cwd, *args, timeout=120):
    out = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, encoding="utf-8",
                         errors="replace", timeout=timeout)
    return out.returncode, (out.stdout + (out.stderr if out.returncode else "")).strip()


def slugify(title, size=40):
    text = unicodedata.normalize("NFKD", title).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", text).strip("-")[:size].strip("-") or "feature"


# ---- registry -------------------------------------------------------------------------

def registry_path(root, cfg):
    return os.path.join(core.tasks_path(root, cfg), "features.json")


def load(root, cfg):
    try:
        with open(registry_path(root, cfg), encoding="utf-8") as f:
            return json.load(f).get("features", {})
    except (OSError, ValueError):
        return {}


def save(root, cfg, features):
    path = registry_path(root, cfg)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    core.write_json(path, {"features": features})


def get(features, number):
    key = str(number).lstrip("#")
    if key not in features:
        raise SystemExit(f"agentic: feature #{key} unknown here (agentic feature list)")
    return key, features[key]


def tasks_of(tasks, key):
    return sorted((t for t in tasks if t.meta.get("feature", "").strip().lstrip("#") == key), key=lambda t: t.id)


def web_url(remote_url):
    """https://host/path of a git remote URL (https, or ssh as git@host:path), '' when unknown."""
    url = remote_url.strip()
    m = re.match(r"^(?:ssh://)?git@([^:/]+)[:/](.+?)(?:\.git)?/?$", url)
    if m:
        return f"https://{m.group(1)}/{m.group(2)}"
    m = re.match(r"^https?://(?:[^@/]+@)?(.+?)(?:\.git)?/?$", url)
    return f"https://{m.group(1)}" if m else ""


def issue_url(base, kind, n):
    return f"{base}/issues/{n}" if kind == "github" else f"{base}/-/issues/{n}" if base else ""


def export(root, cfg, tasks):
    """The features for `agentic export`: what the board shows of each, issue and merge request
    links included. Read-only: no forge call."""
    features = load(root, cfg)
    if not features:
        return []
    names = git(root, "remote")[1].split()
    remote = cfg.get("forge_remote") or ("origin" if "origin" in names else (names[0] if names else ""))
    url = git(root, "remote", "get-url", remote)[1] if remote else ""
    kind = cfg.get("forge") or ("github" if "github.com" in url else "gitlab")
    base = web_url(url)
    queue = core.parse_queue(os.path.join(core.tasks_path(root, cfg), "QUEUE.md"))
    out = []
    for key, f in sorted(features.items(), key=lambda kv: int(kv[0])):
        ts = tasks_of(tasks, key)
        out.append({"issue": int(key), "title": f.get("title", ""), "branch": f.get("branch", ""),
                    "state": f.get("state", ""), "small": bool(f.get("small")),
                    "interface": bool(f.get("interface")), "issue_url": issue_url(base, kind, key),
                    "mr": f.get("mr"), "mr_url": f.get("mr_url", ""),
                    "issue_up_to_date": f.get("state") == "merged"
                    or f.get("synced") == digest(render_block(f, ts, queue)),
                    "tasks": [t.id for t in ts], "done": sum(1 for t in ts if t.state == "done")})
    return out


def feature_of_branch(features, branch):
    return next(((k, f) for k, f in features.items() if f.get("branch") == branch), (None, None))


# ---- forge (GitLab with glab, GitHub with gh) -----------------------------------------

class Forge:
    """The issue and merge request host, driven by its official CLI. AGENTIC_FORGE_CMD
    replaces the CLI by a script taking the same arguments (tests)."""

    def __init__(self, root, cfg):
        self.root = root
        names = git(root, "remote")[1].split()
        self.remote = cfg.get("forge_remote") or ("origin" if "origin" in names else (names[0] if names else ""))
        if not self.remote:
            raise SystemExit("agentic: no git remote: a feature needs the forge where its issue and merge request live")
        code, self.url = git(root, "remote", "get-url", self.remote)
        if code:
            raise SystemExit(f"agentic: remote '{self.remote}' not found (forge_remote in .claude/agentic.json)")
        self.kind = cfg.get("forge") or ("github" if "github.com" in self.url else "gitlab")
        fake = os.environ.get("AGENTIC_FORGE_CMD")
        if fake:
            self.cmd = [sys.executable, fake, self.kind]
        elif self.kind == "github":
            self.cmd = [core.find_gh()]
        else:
            self.cmd = [shutil.which("glab") or "glab"]
        self.repo = self.url if self.kind == "gitlab" else self.github_repo(self.url)
        m = re.match(r"^(?:\w+://)?(?:[^@/]+@)?([^/:]+)[:/](.+?)(?:\.git)?/?$", self.url)
        self.host, self.path = (m.group(1), m.group(2)) if m else ("", "")

    @staticmethod
    def github_repo(url):
        m = re.search(r"github\.com[:/]([^/]+/[^/]+?)(?:\.git)?/?$", url)
        return m.group(1) if m else url

    def run(self, *args):
        try:
            env = dict(os.environ)
            if self.kind == "gitlab" and self.host:  # glab follows GITLAB_HOST over -R: the remote's host wins
                env["GITLAB_HOST"] = self.host
            out = subprocess.run([*self.cmd, *args], cwd=self.root, capture_output=True, text=True,
                                 encoding="utf-8", errors="replace", timeout=120, env=env)
        except FileNotFoundError:
            tool = "gh" if self.kind == "github" else "glab"
            raise SystemExit(f"agentic: {tool} not found: install it and log in ({tool} auth login)")
        except subprocess.TimeoutExpired:
            raise SystemExit("agentic: the forge did not answer in 120 s")
        if out.returncode:
            raise SystemExit(f"agentic: {' '.join(args[:2])} failed: {(out.stderr or out.stdout).strip()[-400:]}")
        return out.stdout

    @staticmethod
    def number(text, kind):
        m = re.search(rf"/{kind}/(\d+)", text)
        if not m:
            raise SystemExit(f"agentic: no number in the forge's answer: {text.strip()[-200:]}. "
                             f"If it created something, do not run the command again: "
                             f"agentic feature start --issue <number> attaches an existing issue")
        return int(m.group(1))

    def issue_create(self, title, body):
        if self.kind == "github":
            out = self.run("issue", "create", "-R", self.repo, "-t", title, "-b", body)
        else:
            out = self.run("issue", "create", "-R", self.repo, "-t", title, "-d", body, "-y")
        return self.number(out, "(?:issues|work_items)")  # recent GitLab answers /-/work_items/N

    def issue(self, n):
        if self.kind == "github":
            data = json.loads(self.run("issue", "view", str(n), "-R", self.repo, "--json", "title,body"))
            return data.get("title", ""), data.get("body") or ""
        data = json.loads(self.run("issue", "view", str(n), "-R", self.repo, "-F", "json"))
        return data.get("title", ""), data.get("description") or ""

    def issue_set_body(self, n, body):
        if self.kind == "github":
            self.run("issue", "edit", str(n), "-R", self.repo, "--body", body)
        else:
            self.run("issue", "update", str(n), "-R", self.repo, "-d", body)

    def mr_create(self, source, target, title, body):
        if self.kind == "github":
            out = self.run("pr", "create", "-R", self.repo, "--head", source, "--base", target, "-t", title, "-b", body)
            return self.number(out, "pull"), out.strip().splitlines()[-1]
        out = self.run("mr", "create", "-R", self.repo, "-s", source, "-b", target, "-t", title, "-d", body,
                       "-y", "--remove-source-branch")
        return self.number(out, "merge_requests"), out.strip().splitlines()[-1]

    def mr_body(self, n):
        if self.kind == "github":
            return json.loads(self.run("pr", "view", str(n), "-R", self.repo, "--json", "body")).get("body") or ""
        return json.loads(self.run("mr", "view", str(n), "-R", self.repo, "-F", "json")).get("description") or ""

    def mr_pipeline(self, n):
        """(status, sha) of the merge request's CI: success, running, failed, or none."""
        if self.kind == "github":
            data = json.loads(self.run("pr", "view", str(n), "-R", self.repo, "--json",
                                       "statusCheckRollup,headRefOid"))
            checks = data.get("statusCheckRollup") or []
            states = [(c.get("conclusion") or c.get("state") or c.get("status") or "").upper() for c in checks]
            if not states:
                return "none", data.get("headRefOid", "")
            if any(s in ("FAILURE", "ERROR", "CANCELLED", "TIMED_OUT", "ACTION_REQUIRED") for s in states):
                return "failed", data.get("headRefOid", "")
            if all(s in ("SUCCESS", "NEUTRAL", "SKIPPED") for s in states):
                return "success", data.get("headRefOid", "")
            return "running", data.get("headRefOid", "")
        data = json.loads(self.run("mr", "view", str(n), "-R", self.repo, "-F", "json"))
        pipeline = data.get("head_pipeline") or data.get("pipeline") or {}
        status = (pipeline.get("status") or "none").lower()
        if status in ("failed", "canceled", "canceling"):
            status = "failed"
        elif status not in ("success", "none", "skipped"):
            status = "running"
        return ("none" if status == "skipped" else status), pipeline.get("sha") or ""

    def merge_needs_pipeline(self):
        """Whether the forge refuses a merge whose pipeline failed (GitLab project setting),
        None when it cannot be read."""
        if self.kind != "gitlab":
            return None
        if not self.host:
            return None
        from urllib.parse import quote
        try:
            data = json.loads(self.run("api", "--hostname", self.host, f"projects/{quote(self.path, safe='')}"))
        except (SystemExit, ValueError):
            return None
        return bool(data.get("only_allow_merge_if_pipeline_succeeds"))

    def runner_gap(self, tags):
        """Why no runner of the GitLab project would take a job with these tags, '' when one
        would, None when it cannot be read (no rights, another forge)."""
        if self.kind != "gitlab" or not self.host:
            return None
        from urllib.parse import quote
        try:
            listed = json.loads(self.run("api", "--hostname", self.host,
                                         f"projects/{quote(self.path, safe='')}/runners?status=online"))
            runners = [json.loads(self.run("api", "--hostname", self.host, f"runners/{r['id']}"))
                       for r in listed if not r.get("paused") and r.get("active", True)]
        except (SystemExit, ValueError, KeyError, TypeError):
            return None
        want = set(tags)
        if any((want <= set(r.get("tag_list") or [])) if want else r.get("run_untagged") for r in runners):
            return ""
        offered = sorted({t for r in runners for t in r.get("tag_list") or []})
        if not runners:
            return "no runner is online for this project"
        if want:
            return f"no online runner has the tags {sorted(want)}; their tags: {', '.join(offered) or 'none'}"
        return ("no online runner takes a job without tags; their tags: " + (", ".join(offered) or "none")
                + " (agentic setup --ci-tags, or tags: in the CI file)")

    def issue_close(self, n):
        self.run("issue", "close", str(n), "-R", self.repo)

    def mr_merge(self, n, sha):
        if self.kind == "github":
            self.run("pr", "merge", str(n), "-R", self.repo, "--merge", "--delete-branch", "--match-head-commit", sha)
        else:
            self.run("mr", "merge", str(n), "-R", self.repo, "-y", "--auto-merge=false", "--sha", sha,
                     "--remove-source-branch")


# ---- tracking block -------------------------------------------------------------------

def render_block(feature, tasks, queue):
    lines = [START, "### Suivi", ""]
    pending = {k for k, v in queue.items() if not v["answer"]}
    for t in tasks:
        label = STATE_LABELS.get(t.state, t.state)
        waits = [q for q in t.blocked_on if q in pending]
        if waits:
            label += f" (attend {', '.join(waits)})"
        box = "x" if t.state == "done" else " "
        lines.append(f"- [{box}] {t.id} · {t.title} · {label}")
    if not tasks:
        lines.append("_Tâches pas encore cadrées._")
    done = sum(1 for t in tasks if t.state == "done")
    status = {"open": "en cours", "finishing": "livraison en préparation", "mr": "merge request ouverte",
              "merged": "mergée"}.get(feature.get("state"), feature.get("state", ""))
    summary = f"{done}/{len(tasks)} tâches livrées · {status}"
    if feature.get("mr_url"):
        summary += f" · {feature['mr_url']}"
    if feature.get("interface"):
        summary += " · change une interface entre composants : vérification par un collègue"
    lines += ["", summary, "", "_Mis à jour par agentic._", END]
    return "\n".join(lines)


def with_block(body, block):
    pattern = re.compile(re.escape(START) + r".*?" + re.escape(END), re.S)
    if pattern.search(body or ""):
        return pattern.sub(lambda _: block, body, count=1)
    return ((body or "").rstrip("\n") + "\n\n" if (body or "").strip() else "") + block + "\n"


def digest(block):
    return hashlib.sha1(block.encode("utf-8")).hexdigest()


def sync(root, cfg, tasks, queue, key, features=None, forge=None):
    """Rewrite the issue's tracking block. Returns '' when done, else why it was not."""
    features = load(root, cfg) if features is None else features
    feature = features[key]
    block = render_block(feature, tasks_of(tasks, key), queue)
    try:
        forge = forge or Forge(root, cfg)
        _, body = forge.issue(int(key))
        forge.issue_set_body(int(key), with_block(body, block))
    except SystemExit as e:
        return str(e)
    feature["synced"] = digest(block)
    save(root, cfg, features)
    return ""


def sync_for(root, cfg, task_ids, queue):
    """After a task changed: the issues of their features follow. A failure is said, never
    hidden: `agentic check` keeps failing until `agentic feature sync` succeeds."""
    if not core.features_mode(cfg):
        return
    tasks = core.load_tasks(core.tasks_path(root, cfg))
    features = load(root, cfg)
    keys = {t.meta.get("feature", "").strip().lstrip("#") for t in tasks if t.id in task_ids}
    for key in sorted(k for k in keys if k in features):
        reason = sync(root, cfg, tasks, queue, key, features)
        if reason:
            print(f"WARNING: issue #{key} not updated ({reason}). Its tracking is mandatory: "
                  f"agentic feature sync {key}", file=sys.stderr)


def check_lines(root, cfg, tasks):
    """Definition of Ready additions of the features workflow."""
    features = load(root, cfg)
    all_tasks = core.load_tasks(core.tasks_path(root, cfg))
    queue = core.parse_queue(os.path.join(core.tasks_path(root, cfg), "QUEUE.md"))
    out = []
    for t in tasks:
        key = t.meta.get("feature", "").strip().lstrip("#")
        if t.state == "done" or (t.state == "backlog" and not key):
            continue
        if not key:
            out.append(f"{t.id}: no feature (feature: <issue number>), needed once framed; "
                       f"agentic feature start creates one")
        elif key not in features:
            out.append(f"{t.id}: feature #{key} unknown here (agentic feature list)")
    for key, f in features.items():
        if f.get("state") == "merged":
            continue
        if f.get("synced") != digest(render_block(f, tasks_of(all_tasks, key), queue)):
            out.append(f"feature #{key}: its issue does not show the current tasks: agentic feature sync {key}")
    return out


# ---- commands -------------------------------------------------------------------------

def integration(cfg):
    value = cfg.get("integration_branch") or "main"
    return value if isinstance(value, str) else value[0]


def flag(args, name):
    return args[args.index(name) + 1] if name in args and args.index(name) + 1 < len(args) else None


def yes(value):
    return str(value).strip().lower() in ("yes", "oui", "true", "1", "on")


def issue_template(root, cfg=None):
    """The issue template for a feature: the repository's, else its model's (before the
    conformity feature brings it)."""
    model = (cfg or {}).get("conformity_template") or ""
    for base in (root, model):
        for rel in (".gitlab/issue_templates/Feature.md", ".github/ISSUE_TEMPLATE/feature.md"):
            if base and os.path.isfile(os.path.join(base, rel)):
                return rel if base == root else os.path.normpath(os.path.join(base, rel))
    return ""


AFTER_MERGE = re.compile(r"^#+.*\b(apr[eè]s (le )?merge|after (the )?merge)", re.I | re.M)


def unticked(body):
    """The boxes of a merge request left unticked, except those of an "after the merge" part."""
    out, after = [], False
    for line in (body or "").splitlines():
        if line.lstrip().startswith("#"):
            after = bool(AFTER_MERGE.match(line.strip()))
            continue
        m = re.match(r"\s*[-*] \[ \]\s*(.*)", line)
        if m and not after and not m.group(1).strip().startswith("~~"):
            out.append(m.group(1).strip())
    return out


def cmd_start(root, cfg, tasks, queue, args):
    valued = ("--issue", "--body", "--branch")
    title = next((a for i, a in enumerate(args)
                  if not a.startswith("--") and not (i and args[i - 1] in valued)), "")
    usage = 'usage: agentic feature start "<title>" [--issue N] [--body FILE] [--branch EXISTING] [--small] [--interface]'
    adopt = flag(args, "--branch")
    if adopt and git(root, "rev-parse", "--verify", "-q", f"refs/heads/{adopt}")[0]:
        raise SystemExit(f"agentic: no local branch {adopt} to adopt (git branch -a)")
    forge = Forge(root, cfg)
    if flag(args, "--issue"):
        number = int(flag(args, "--issue").lstrip("#"))
        issue_title, _ = forge.issue(number)
        title = title or issue_title
    else:
        if not title:
            raise SystemExit(usage)
        body = ""
        if flag(args, "--body"):
            with open(flag(args, "--body"), encoding="utf-8") as fh:
                body = fh.read()
        elif issue_template(root, cfg):
            print(f"note: {issue_template(root, cfg)} exists: fill it in and pass it with --body next time")
        number = forge.issue_create(title, with_block(body, render_block({"state": "open"}, [], {})))
    features = load(root, cfg)
    key = str(number)
    if key in features and features[key].get("state") != "merged":
        raise SystemExit(f"agentic: feature #{key} already exists, branch {features[key]['branch']}")
    branch = (cfg.get("feature_branch") or DEFAULT_BRANCH).format(issue=number, slug=slugify(title))
    integ = integration(cfg)
    code, _ = git(root, "fetch", "-q", forge.remote, integ)
    base = f"{forge.remote}/{integ}" if code == 0 else integ
    if adopt and adopt != branch:
        code, out = git(root, "branch", "-m", adopt, branch)
        if code:
            raise SystemExit(f"agentic: issue #{key} created, but {adopt} not renamed to {branch}: {out}. "
                             f"Free it (git worktree list), then agentic feature start --issue {key} --branch {adopt}")
        base = adopt
    elif git(root, "rev-parse", "--verify", "-q", f"refs/heads/{branch}")[0] != 0:
        code, out = git(root, "branch", "--no-track", branch, base)
        if code:
            raise SystemExit(f"agentic: cannot create {branch} from {base}: {out}")
    code, out = git(root, "push", "-q", "-u", forge.remote, branch)
    if code:
        raise SystemExit(f"agentic: {branch} created but not pushed: {out}")
    features[key] = {"title": title, "branch": branch, "base": integ, "small": "--small" in args,
                     "interface": "--interface" in args, "state": "open", "mr": None, "mr_url": "", "synced": ""}
    save(root, cfg, features)
    reason = sync(root, cfg, tasks, queue, key, features, forge)
    print(f"feature #{key}: {title}")
    print(f"  branch {branch} {'renamed from' if adopt else 'from'} {base}, pushed to {forge.remote}")
    if adopt and git(root, "rev-parse", "--verify", "-q", f"refs/remotes/{forge.remote}/{adopt}")[0] == 0:
        print(f"  {adopt} is still on {forge.remote}: the user deletes it once nobody uses it")
    print(f"  {'small: its one task works on this branch' if '--small' in args else 'big: its tasks branch from it'}")
    if reason:
        print(f"WARNING: issue #{key} not updated ({reason}): agentic feature sync {key}", file=sys.stderr)
        return 1
    return 0


def cmd_list(root, cfg, tasks, queue, args):
    features = load(root, cfg)
    if not features:
        print("no feature yet: agentic feature start \"<title>\"")
    for key, f in sorted(features.items(), key=lambda kv: int(kv[0])):
        ts = tasks_of(tasks, key)
        done = sum(1 for t in ts if t.state == "done")
        tags = [f["state"], "small" if f.get("small") else "big"] + (["interface"] if f.get("interface") else [])
        print(f"#{key:<5} {f['branch']:40} {done}/{len(ts)} done · {', '.join(tags)} · {f['title']}")
    return 0


def cmd_sync(root, cfg, tasks, queue, args):
    features = load(root, cfg)
    keys = [get(features, args[0])[0]] if args else [k for k, f in features.items() if f.get("state") != "merged"]
    failed = 0
    for key in keys:
        reason = sync(root, cfg, tasks, queue, key, features)
        print(f"#{key}: {'issue updated' if not reason else 'NOT updated: ' + reason}")
        failed += bool(reason)
    return 1 if failed else 0


def cmd_set(root, cfg, tasks, queue, args):
    if not args:
        raise SystemExit("usage: agentic feature set N [--small yes|no] [--interface yes|no]")
    features = load(root, cfg)
    key, f = get(features, args[0])
    for name in ("small", "interface"):
        value = flag(args, f"--{name}")
        if value is not None:
            if name == "small" and yes(value) and any(t.meta.get("branch") and t.meta["branch"] != f["branch"]
                                                       for t in tasks_of(tasks, key)):
                raise SystemExit(f"agentic: #{key} already has task branches: it stays big")
            f[name] = yes(value)
    save(root, cfg, features)
    reason = sync(root, cfg, tasks, queue, key, features)
    print(f"#{key}: small={f['small']} interface={f['interface']}" + (f" (issue NOT updated: {reason})" if reason else ""))
    return 1 if reason else 0


def cmd_finish(root, cfg, tasks, queue, args):
    if not args:
        raise SystemExit("usage: agentic feature finish N")
    features = load(root, cfg)
    key, f = get(features, args[0])
    if f["state"] not in OPEN:
        raise SystemExit(f"agentic: #{key} is '{f['state']}'")
    ts = tasks_of(tasks, key)
    if not ts:
        raise SystemExit(f"agentic: #{key} has no task: nothing to deliver")
    left = [f"{t.id} ({t.state})" for t in ts if t.state != "done"]
    if left:
        raise SystemExit(f"agentic: #{key} still has tasks to finish: {', '.join(left)}")
    f["state"] = "finishing"
    save(root, cfg, features)
    reason = sync(root, cfg, tasks, queue, key, features)
    remote = Forge(root, cfg).remote
    print(f"#{key}: every task is done; prepare the delivery on {f['branch']}:")
    print(f"  git checkout {f['branch']}")
    print(f"  git fetch {remote}, then git merge {remote}/{f['base']}   (conflicts are solved on this branch)")
    print("  then, on this branch, what the merge request checklist asks of the author: version number,")
    print("  changelog line, status table of the README, technical docs. Commit each.")
    print(f"  agentic feature mr {key}")
    if reason:
        print(f"WARNING: issue #{key} not updated ({reason}): agentic feature sync {key}", file=sys.stderr)
    return 0


def mr_template(root):
    for rel in (".gitlab/merge_request_templates/Default.md", ".github/pull_request_template.md",
                ".github/PULL_REQUEST_TEMPLATE.md"):
        path = os.path.join(root, rel)
        if os.path.isfile(path):
            with open(path, encoding="utf-8") as fh:
                return fh.read().strip()
    return ""


def clean_verification(root, cfg, branch):
    """Install, build and check the branch tip in a fresh worktree, as a clone would."""
    import agentic_work as work
    code, common = git(root, "rev-parse", "--path-format=absolute", "--git-common-dir")
    base = os.path.join(common, "agentic") if code == 0 else tempfile.gettempdir()
    os.makedirs(base, exist_ok=True)
    wt = tempfile.mkdtemp(prefix="clean-", dir=base)
    os.rmdir(wt)
    code, out = git(root, "worktree", "add", "-q", "--detach", wt, branch)
    if code:
        return False, [f"worktree: {out}"]
    results = []
    try:
        with work.CheckLock(root):
            for label in ("install_command", "build_command", "check_command"):
                cmd = cfg.get(label)
                if not cmd:
                    continue
                rc, lines = work.run_shell(cmd, wt)
                results.append(f"{label.split('_')[0]} `{cmd}` : {'OK' if rc == 0 else f'ÉCHEC (code {rc})'}")
                if rc:
                    return False, results + lines[-15:]
        return True, results
    finally:
        git(root, "worktree", "remove", "--force", wt)
        shutil.rmtree(wt, ignore_errors=True)


def cmd_mr(root, cfg, tasks, queue, args):
    if not args:
        raise SystemExit("usage: agentic feature mr N")
    features = load(root, cfg)
    key, f = get(features, args[0])
    if f["state"] not in ("finishing", "mr"):
        raise SystemExit(f"agentic: #{key} is '{f['state']}': agentic feature finish {key} first")
    forge = Forge(root, cfg)
    branch, integ = f["branch"], f["base"]
    git(root, "fetch", "-q", forge.remote, integ)
    target = f"{forge.remote}/{integ}"
    if git(root, "rev-parse", "--verify", "-q", target)[0] == 0 and \
            git(root, "merge-base", "--is-ancestor", target, branch)[0] != 0:
        raise SystemExit(f"agentic: {branch} lacks commits of {target}: git checkout {branch}, "
                         f"git merge {target}, then again")
    ok, lines = clean_verification(root, cfg, branch)
    for line in lines:
        print(f"  {line}")
    if not ok:
        print(f"#{key}: verification from a clean checkout FAILED: no merge request")
        return 1
    code, out = git(root, "push", "-q", forge.remote, branch)
    if code:
        raise SystemExit(f"agentic: push of {branch} refused: {out}")
    sha = git(root, "rev-parse", "--short", branch)[1]
    ts = tasks_of(tasks, key)
    done = "\n".join(f"- {t.id} · {t.title}" for t in ts)
    checked = "\n".join(f"  - {l}" for l in lines) or "  - (no command configured)"
    body = (f"Closes #{key}\n\n## Vérifié avant la merge request\n\n"
            f"- branche à jour avec `{integ}`\n- depuis un checkout propre, commit {sha} :\n{checked}\n\n"
            f"## Tâches livrées\n\n{done}\n")
    if flag(args, "--body"):
        with open(flag(args, "--body"), encoding="utf-8") as fh:
            template = fh.read().strip()
    else:
        template = mr_template(root)
    if template:  # the template, filled in, as it is: its own headings
        body += f"\n{template}\n"
    if f.get("interface"):
        body += "\n> Change une interface entre composants : vérification par un collègue avant le merge.\n"
    if f.get("mr"):  # already open: the push updated it, the new tip is verified
        number, url = f["mr"], f["mr_url"]
    else:
        number, url = forge.mr_create(branch, integ, f["title"], body)
    f.update(state="mr", mr=number, mr_url=url, mr_sha=git(root, "rev-parse", branch)[1])
    save(root, cfg, features)
    reason = sync(root, cfg, tasks, queue, key, features, forge)
    print(f"#{key}: merge request {url}")
    if f.get("interface"):
        print("  interface between components: a colleague checks it and merges it, not agentic")
    else:
        print(f"  the author ticks the checklist; then, with the user's go: agentic feature merge {key}")
    if reason:
        print(f"WARNING: issue #{key} not updated ({reason}): agentic feature sync {key}", file=sys.stderr)
    return 0


def tidy(root, remote, base, branches):
    """After the merge: the local integration branch catches up with the forge, and the
    feature's branches, merged, are deleted (the convention deletes a merged feature branch).
    `git branch -d` keeps any branch that is not merged; a dirty checkout is left as it is."""
    git(root, "fetch", "-q", "--prune", remote)
    gone = list(dict.fromkeys(b for b in branches if b and b != base))
    current = git(root, "rev-parse", "--abbrev-ref", "HEAD")[1]
    if current in gone and not git(root, "status", "--porcelain", "--untracked-files=no")[1]:
        git(root, "checkout", "-q", base)
        current = git(root, "rev-parse", "--abbrev-ref", "HEAD")[1]
    if current == base:
        code, _ = git(root, "merge", "-q", "--ff-only", f"{remote}/{base}")
    else:
        code, _ = git(root, "fetch", "-q", remote, f"{base}:{base}")
    print(f"  local {base}: {'up to date with ' + remote if code == 0 else 'not moved (git pull --ff-only ' + remote + ' ' + base + ')'}")
    deleted, kept = [], []
    for b in gone:
        if git(root, "rev-parse", "--verify", "-q", f"refs/heads/{b}")[0]:
            continue
        (deleted if b != current and git(root, "branch", "-q", "-d", b)[0] == 0 else kept).append(b)
    if deleted:
        print(f"  deleted, merged: {', '.join(deleted)}")
    if kept:
        print(f"  kept: {', '.join(kept)} (checked out or not merged; the user decides)")


def cmd_merge(root, cfg, tasks, queue, args):
    if not args:
        raise SystemExit("usage: agentic feature merge N")
    features = load(root, cfg)
    key, f = get(features, args[0])
    if f["state"] != "mr" or not f.get("mr"):
        raise SystemExit(f"agentic: #{key} has no open merge request (agentic feature mr {key})")
    if f.get("interface"):
        raise SystemExit(f"agentic: #{key} changes an interface between components: a colleague checks and merges it")
    sha = git(root, "rev-parse", f["branch"])[1]
    if sha != f.get("mr_sha"):
        raise SystemExit(f"agentic: {f['branch']} moved since its merge request was verified: "
                         f"agentic feature mr {key} verifies and pushes it again")
    forge = Forge(root, cfg)
    left = unticked(forge.mr_body(f["mr"]))
    if left:  # the author ticks the checklist before merging
        shown = "\n".join(f"  - [ ] {item}" for item in left[:8]) + ("\n  ..." if len(left) > 8 else "")
        raise SystemExit(f"agentic: {len(left)} box(es) of the merge request unticked:\n{shown}\n"
                         f"Tick them in {f['mr_url']} (or strike through, ~~text~~, what does not apply), then again.")
    if cfg.get("ci_required", True):
        status, tested = forge.mr_pipeline(f["mr"])
        if tested and not sha.startswith(tested) and not tested.startswith(sha):
            status = "running"  # the pipeline shown is an older commit's: the new one is coming
        if status != "success":
            why = {"none": "no CI ran for it: the repository needs a CI file (agentic setup --ci <forge>), "
                           "which the conformity feature brings",
                   "running": "its CI is still running: merge once it is green",
                   "failed": "its CI failed: fix it on the branch, then agentic feature mr again"}[status]
            raise SystemExit(f"agentic: merge request of #{key} not merged: {why} ({f['mr_url']})")
    forge.mr_merge(f["mr"], sha)
    f["state"] = "merged"
    save(root, cfg, features)
    reason = sync(root, cfg, tasks, queue, key, features, forge)
    try:  # "Closes #n" acts only on the default branch: close it here, whatever that branch is
        forge.issue_close(int(key))
    except SystemExit as e:
        reason = reason or str(e)
    print(f"#{key}: merged into {f['base']}, issue closed")
    tidy(root, forge.remote, f["base"], [t.meta.get("branch", "") for t in tasks_of(tasks, key)] + [f["branch"]])
    if reason:
        print(f"WARNING: issue #{key} ({reason}): close it and agentic feature sync {key}", file=sys.stderr)
    return 0


COMMANDS = {"start": cmd_start, "list": cmd_list, "sync": cmd_sync, "set": cmd_set, "finish": cmd_finish,
            "mr": cmd_mr, "merge": cmd_merge}


def cmd_feature(root, cfg, tasks, queue, args):
    if not args or args[0] in ("-h", "--help") or args[0] not in COMMANDS:
        print(__doc__.strip())
        return 0 if args and args[0] in ("-h", "--help") else 2
    if not core.features_mode(cfg):
        raise SystemExit("agentic: features need \"workflow\": \"features\" in .claude/agentic.json "
                         "(agentic setup --workflow features)")
    return COMMANDS[args[0]](root, cfg, tasks, queue, args[1:])
