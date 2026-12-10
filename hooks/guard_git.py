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


def check_git(args, branch, integration):
    """Return (decision, reason) for one git invocation (args after 'git')."""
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
    if sub == "branch" and (flags & set("dDfMC") or long_ & {"--delete", "--force"}):
        return DENY, "Deleting or force-moving a branch is blocked. Ask the user."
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
    if sub == "push":
        forced = ("f" in flags or "d" in flags
                  or any(a.startswith(("--force", "--mirror", "--delete", "--prune")) for a in rest))
        positional, targets = refspec_targets(rest)
        targets = [branch if t in ("HEAD", "@") else t for t in targets]
        if forced or any(s.startswith(("+", ":")) for s in positional[1:]):
            return DENY, "Force-push, mirror and remote deletion are blocked."
        if "--all" in long_ or any(t in integration for t in targets) or (not targets and on_integration):
            return ASK, (f"Push to the integration branch ({', '.join(integration)}) "
                         "needs the user's explicit go.")
    if sub == "merge" and on_integration and not long_ & {"--abort", "--continue", "--quit"}:
        return ASK, f"Merging into the integration branch ({branch}) needs the user's explicit go."
    return ALLOW, ""


def evaluate(command, branch, integration):
    """Strictest decision over every git invocation in a command line."""
    order = {ALLOW: 0, ASK: 1, DENY: 2}
    result = (ALLOW, "")
    for seg in tokenize(command):
        for k, tok in enumerate(seg):
            if is_git(tok):
                decision = check_git(seg[k + 1:], branch, integration)
                if order[decision[0]] > order[result[0]]:
                    result = decision
                break
    return result


def integration_branches(project_dir):
    path = os.path.join(project_dir or ".", ".claude", "agentic.json")
    try:
        with open(path, encoding="utf-8") as f:
            value = json.load(f).get("integration_branch")
        if value:
            return (value,) if isinstance(value, str) else tuple(value)
    except (OSError, ValueError):
        pass
    return DEFAULT_INTEGRATION


def toplevel(cwd):
    try:
        out = subprocess.run(["git", "rev-parse", "--show-toplevel"], cwd=cwd or None,
                             capture_output=True, text=True, timeout=5)
        return out.stdout.strip() if out.returncode == 0 else ""
    except (OSError, subprocess.SubprocessError):
        return ""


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
    if "git" not in command:
        return 0
    cwd = payload.get("cwd") or os.getcwd()
    project = os.environ.get("CLAUDE_PROJECT_DIR") or cwd
    if not any(os.path.exists(os.path.join(d, ".claude", "agentic.json")) for d in (project, toplevel(cwd)) if d):
        return 0
    here = toplevel(cwd)
    if here and os.path.exists(os.path.join(here, ".claude", "agentic.json")):
        project = here  # a repository inside the folder Claude was opened in: its own settings
    decision, reason = evaluate(command, current_branch(cwd), integration_branches(project))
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
