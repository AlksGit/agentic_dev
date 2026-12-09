"""Refuse a commit whose added lines contain a private name.

The names come from a file that is never committed: `<git dir>/private-names.txt`, one name
per line, `#` for comments. Matching ignores case and stops at word edges, so a name inside a
longer word ("heig" in "height") does not count.

Usage: python tools/check_names.py [--all]   (--all scans every tracked file, not the staged diff)
Installed as a pre-commit hook by `git config core.hooksPath .githooks`.
"""
import os
import re
import subprocess
import sys


def git(*args):
    return subprocess.run(["git", *args], capture_output=True, text=True, encoding="utf-8",
                          errors="replace").stdout


def names_file():
    return os.path.join(git("rev-parse", "--git-common-dir").strip(), "private-names.txt")


def load_names(path):
    if not os.path.isfile(path):
        return []
    with open(path, encoding="utf-8") as f:
        return [line.strip() for line in f if line.strip() and not line.lstrip().startswith("#")]


def pattern(names):
    if not names:
        return None
    alts = "|".join(re.escape(n) for n in sorted(names, key=len, reverse=True))
    return re.compile(rf"(?<![\w]){'(?:' + alts + ')'}(?![\w])", re.I)


def staged_lines():
    """(file, line) for every line the staged diff adds."""
    current = None
    for line in git("diff", "--cached", "-U0", "--no-color").splitlines():
        if line.startswith("+++ "):
            current = line[6:] if line.startswith("+++ b/") else None
        elif line.startswith("+") and current:
            yield current, line[1:]


def tracked_lines():
    for path in git("ls-files").splitlines():
        try:
            with open(path, encoding="utf-8") as f:
                for text in f:
                    yield path, text.rstrip("\n")
        except (OSError, UnicodeDecodeError):
            continue


def findings(lines, rx):
    return [(path, text.strip()[:120], m.group(0)) for path, text in lines for m in [rx.search(text)] if m]


def main(argv):
    names = load_names(names_file())
    if not names:
        print(f"check_names: no list at {names_file()}, nothing checked.", file=sys.stderr)
        return 0
    rx = pattern(names)
    hits = findings(tracked_lines() if "--all" in argv else staged_lines(), rx)
    for path, text, name in hits:
        print(f"{path}: « {name} » — {text}", file=sys.stderr)
    if hits:
        print(f"check_names: {len(hits)} private name(s) found; remove them before committing.",
              file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
