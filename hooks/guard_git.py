"""PreToolUse guard for git commands run through Bash or PowerShell.

Reads the hook payload on stdin. Blocks destructive git (exit 2, reason on stderr),
and asks the user before anything lands on the integration branch (JSON on stdout).
This is a safety net, not a sandbox: permissions.deny in the host project is the
second layer. Only active in a project initialised with .claude/agentic.json: a plugin
installed for the user runs its hooks in every project, and the others did not ask for it.
"""
import json
import os
import re
import shlex
import subprocess
import sys

ALLOW, ASK, DENY = "allow", "ask", "deny"
DEFAULT_INTEGRATION = ("main", "master")


def tokenize(command):
    """Split a shell line into segments of tokens, one per simple command."""
    # A newline separates commands. Inside a quoted string the ';' only changes text we never
    # run; inside a heredoc body it may flag a git line that is not executed (stricter, not looser).
    command = command.replace("\r", "").replace("\n", " ; ")
    try:
        lex = shlex.shlex(command, posix=True, punctuation_chars=";&|()")
        lex.whitespace_split = True
        lex.commenters = ""
        tokens = list(lex)
    except ValueError:  # unbalanced quotes: fall back to a plain split
        tokens = re.findall(r"[;&|()]+|[^\s;&|()]+", command)
    segments, current = [], []
    for tok in tokens:
        if tok and set(tok) <= set(";&|()"):
            if current:
                segments.append(current)
            current = []
        else:
            current.append(tok)
    if current:
        segments.append(current)
    return segments


def is_git(token):
    name = token.replace("\\", "/").rsplit("/", 1)[-1].lower()
    return name in ("git", "git.exe")


def short_flags(args):
    """Letters of every clustered short option, e.g. -df -> {'d', 'f'}."""
    letters = set()
    for a in args:
        if re.fullmatch(r"-[A-Za-z]+", a):
            letters.update(a[1:])
    return letters


def refspec_targets(args):
    """Destination branch names of the positional refspecs of a push."""
    positional = [a for a in args if not a.startswith("-")]
    targets = []
    for spec in positional[1:]:  # positional[0] is the remote
        dst = spec.split(":", 1)[1] if ":" in spec else spec
        dst = dst.lstrip("+")
        if dst.startswith("refs/heads/"):
            dst = dst[len("refs/heads/"):]
        targets.append(dst)
    return positional, targets


def switched_to(args, known):
    """The branches HEAD may be on after `git <args>`, given those it may be on before."""
    if not args or args[0] not in ("checkout", "switch") or "--" in args:
        return known
    for flag in ("-b", "-B", "-c", "-C", "--create", "--orphan"):
        if flag in args[:-1]:
            return (args[args.index(flag) + 1],)
    names = [a for a in args[1:] if not a.startswith("-")]
    return known + (names[0],) if len(names) == 1 else known  # a name, or a file: keep both


def check_git(args, branch, integration, protected=(), push_free=False, release=()):
    """Return (decision, reason) for one git invocation (args after 'git').
    integration: branches a merge into asks the user first (and a push too, unless push_free).
    protected: branches that change only by merge request, on the forge (features workflow).
    release: main, when the project integrates elsewhere (direct workflow): anything landing there asks."""
    i = 0
    while i < len(args) and args[i].startswith("-"):
        opt = args[i]
        if opt == "-C" or opt.startswith(("--git-dir", "--work-tree")):
            return DENY, ("git -C / --git-dir / --work-tree are blocked: the branch guards read the "
                          "current directory. cd into the repository and run git there.")
        i += 2 if opt == "-c" else 1
    if i >= len(args):
        return ALLOW, ""
    sub, rest = args[i], args[i + 1:]
    flags = short_flags(rest)
    long_ = {a.split("=", 1)[0] for a in rest if a.startswith("--")}
    on_integration = branch in integration
    on_protected = branch in protected
    by_request = (f"'{branch}' changes only by merge request (agentic feature mr): work on a "
                  f"task or feature branch.")

    if sub == "reset":
        return DENY, ("git reset is blocked. To unstage: git restore --staged <path>. "
                      "To undo a commit: git revert <sha>.")
    if sub == "clean":
        return DENY, "git clean is blocked: it deletes untracked files for good. Remove files by name."
    if sub == "rebase":
        return DENY, "git rebase is blocked. Propagate changes by merge."
    if sub == "filter-branch" or (sub == "reflog" and rest[:1] in (["expire"], ["delete"])):
        return DENY, f"git {sub} rewrites history and is blocked."
    if sub == "checkout":
        if "--" in rest or "." in rest or "f" in flags or "--force" in long_:
            return DENY, ("Discarding changes with git checkout is blocked. Ask the user, "
                          "or commit the work on a branch first.")
    if sub == "restore":
        staged_only = ("S" in flags or "--staged" in long_) and not ("W" in flags or "--worktree" in long_)
        if not staged_only:
            return DENY, ("git restore on the working tree discards changes and is blocked. "
                          "git restore --staged <path> is allowed.")
    if sub == "switch" and ("f" in flags or long_ & {"--force", "--discard-changes"}):
        return DENY, "git switch --force discards changes and is blocked."
    # -d deletes a merged branch only (git refuses the others): cleaning up after a merge.
    if sub == "branch" and (flags & set("DfMC") or long_ & {"--force"}):
        return DENY, ("Force-deleting or force-moving a branch is blocked: git branch -d deletes a "
                      "merged branch. Ask the user for the rest.")
    if sub == "stash" and rest[:1] in (["drop"], ["clear"]):
        return DENY, "git stash drop/clear loses work and is blocked."
    if sub == "worktree" and rest[:1] == ["remove"] and ("f" in flags or "--force" in long_):
        return DENY, "git worktree remove --force is blocked: it discards uncommitted work."
    if sub == "add":
        if (flags & {"A", "u"} or long_ & {"--all", "--update", "--no-ignore-removal"}
                or any(a in (".", ":/", ":.", "*", "./") for a in rest)):
            return DENY, "Stage explicit paths: git add <path> <path>. -A, -u and . are blocked."
    if sub == "commit" and ("a" in flags or "--all" in long_):
        return DENY, "git commit -a is blocked. Stage explicit paths with git add <path>, then commit."
    if sub == "commit" and on_protected:
        return DENY, by_request
    if sub == "push":
        forced = ("f" in flags or "d" in flags
                  or any(a.startswith(("--force", "--mirror", "--delete", "--prune")) for a in rest))
        positional, targets = refspec_targets(rest)
        targets = [branch if t in ("HEAD", "@") else t for t in targets]
        if forced or any(s.startswith(("+", ":")) for s in positional[1:]):
            return DENY, "Force-push, mirror and remote deletion are blocked."
        if any(t in protected for t in targets) or (not targets and on_protected):
            return DENY, f"Push to {', '.join(protected)} is refused: they change only by merge request."
        if any(t in release for t in targets) or (not targets and branch in release):
            return ASK, f"Push to {'/'.join(release)}, the released code, needs the user's explicit go."
        if push_free and "--all" not in long_:
            return ALLOW, ""
        if "--all" in long_ or any(t in integration for t in targets) or (not targets and on_integration):
            return ASK, (f"Push to the integration branch ({', '.join(integration)}) "
                         "needs the user's explicit go.")
    if sub == "merge" and on_protected and not long_ & {"--abort", "--continue", "--quit"}:
        return DENY, by_request
    if sub == "merge" and on_integration and not long_ & {"--abort", "--continue", "--quit"}:
        return ASK, f"Merging into the integration branch ({branch}) needs the user's explicit go."
    if branch in release and (sub == "commit" or (sub == "merge" and not long_ & {"--abort", "--continue", "--quit"})):
        return ASK, (f"'{branch}' holds the released code, work lands on '{', '.join(integration)}': "
                     f"a {sub} here needs the user's explicit go.")
    return ALLOW, ""


FEATURE_MERGE = re.compile(r"\bagentic(?:\.cmd|\.py)?\b.*\bfeature\s+merge\b")
RESTORE = re.compile(r"\bagentic(?:\.cmd|\.py)?\b.*\bmigration\s+restore\b.*--yes\b")


def evaluate(command, branch, integration, protected=(), push_free=False, release=()):
    """Strictest decision over every git invocation in a command line."""
    order = {ALLOW: 0, ASK: 1, DENY: 2}
    result = (ALLOW, "")
    if FEATURE_MERGE.search(command):
        result = (ASK, "Merging a feature's merge request into the integration branch needs the user's explicit go.")
    if RESTORE.search(command):
        result = (ASK, "Undoing the migration puts every branch and file back, it needs the user's explicit go.")
    branches = (branch,)
    for seg in tokenize(command):
        for k, tok in enumerate(seg):
            if is_git(tok):
                for b in branches:
                    decision = check_git(seg[k + 1:], b, integration, protected, push_free, release)
                    if order[decision[0]] > order[result[0]]:
                        result = decision
                branches = switched_to(seg[k + 1:], branches)  # `git checkout main && git merge x`
                break
    return result


def load_cfg(project_dir):
    try:
        with open(os.path.join(project_dir or ".", ".claude", "agentic.json"), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def integration_branches(project_dir, cfg=None):
    value = (load_cfg(project_dir) if cfg is None else cfg).get("integration_branch")
    if value:
        return (value,) if isinstance(value, str) else tuple(value)
    return DEFAULT_INTEGRATION


def branch_rules(project_dir, cwd):
    """(integration, protected, push_free) for the project. In the features workflow the
    integration branch and main change only by merge request; the open feature branches are
    where task branches merge (with the user's go), and they are pushed freely."""
    cfg = load_cfg(project_dir)
    integ = integration_branches(project_dir, cfg)
    if cfg.get("workflow") != "features":
        return integ, (), False
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))
    import agentic_feature
    features = agentic_feature.load(cwd or project_dir, cfg)
    feature_branches = tuple(f["branch"] for f in features.values() if f.get("state") != "merged")
    protected = integ + tuple(b for b in ("main", "master") if b not in integ)
    return feature_branches, protected, True


def release_branches(integration, protected):
    """main and master in the direct workflow, when work is integrated on another branch."""
    if protected or any(b in integration for b in DEFAULT_INTEGRATION):
        return ()
    return DEFAULT_INTEGRATION


def toplevel(cwd):
    try:
        out = subprocess.run(["git", "rev-parse", "--show-toplevel"], cwd=cwd or None,
                             capture_output=True, text=True, timeout=5)
        return out.stdout.strip() if out.returncode == 0 else ""
    except (OSError, subprocess.SubprocessError):
        return ""


def main_worktree(path):
    try:
        out = subprocess.run(["git", "rev-parse", "--path-format=absolute", "--git-common-dir"], cwd=path,
                             capture_output=True, text=True, timeout=5)
    except (OSError, subprocess.SubprocessError):
        return ""
    common = os.path.normpath(out.stdout.strip()) if out.returncode == 0 and out.stdout.strip() else ""
    return os.path.dirname(common) if os.path.basename(common) == ".git" else ""


def current_branch(cwd):
    try:
        out = subprocess.run(["git", "rev-parse", "--abbrev-ref", "HEAD"], cwd=cwd or None,
                             capture_output=True, text=True, timeout=5)
        return out.stdout.strip() if out.returncode == 0 else ""
    except (OSError, subprocess.SubprocessError):
        return ""


def main():
    payload = json.load(sys.stdin)
    command = (payload.get("tool_input") or {}).get("command") or ""
    if not any(word in command for word in ("git", "feature", "migration")):
        return 0
    cwd = payload.get("cwd") or os.getcwd()
    project = os.environ.get("CLAUDE_PROJECT_DIR") or cwd
    here = toplevel(cwd)
    main_checkout = main_worktree(here) if here else ""
    if not any(os.path.exists(os.path.join(d, ".claude", "agentic.json")) for d in (project, here, main_checkout) if d):
        return 0
    if here and os.path.exists(os.path.join(here, ".claude", "agentic.json")):
        project = here  # a repository inside the folder Claude was opened in: its own settings
    elif main_checkout and os.path.exists(os.path.join(main_checkout, ".claude", "agentic.json")):
        project = main_checkout  # a worktree of a project whose agentic files stay out of git
    integration, protected, push_free = branch_rules(project, cwd)
    decision, reason = evaluate(command, current_branch(cwd), integration, protected, push_free,
                                release_branches(integration, protected))
    if decision == DENY:
        print(f"agentic guard_git: {reason}", file=sys.stderr)
        return 2
    if decision == ASK:
        print(json.dumps({"hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "ask",
            "permissionDecisionReason": f"agentic guard_git: {reason}"}}))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as exc:  # never fail silently, never block on our own bug
        print(f"agentic guard_git: internal error, command not checked: {exc}", file=sys.stderr)
        sys.exit(1)
