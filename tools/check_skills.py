"""Static checks on the plugin's prompts, run by CI next to `claude plugin validate`.

- every skill: frontmatter with `name` equal to its folder and a `description`; SKILL.md
  under 500 lines; every `references/x.md` it names exists, and none is over 250 lines;
- every agent: `name` and `description`.
Exit 1 with one line per problem.
"""
import glob
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def frontmatter(path):
    with open(path, encoding="utf-8") as f:
        text = f.read().replace("\r\n", "\n")
    m = re.match(r"^---\n(.*?)\n---\n(.*)$", text, re.S)
    if not m:
        return None, text
    return dict(re.findall(r"^(\w[\w-]*):\s*(.*)$", m.group(1), re.M)), m.group(2)


def problems(root=ROOT):
    out = []
    for path in sorted(glob.glob(os.path.join(root, "skills", "*", "SKILL.md"))):
        rel = os.path.relpath(path, root).replace("\\", "/")
        meta, body = frontmatter(path)
        folder = os.path.basename(os.path.dirname(path))
        if meta is None:
            out.append(f"{rel}: no frontmatter")
            continue
        if meta.get("name") != folder:
            out.append(f"{rel}: name '{meta.get('name')}' is not the folder name '{folder}'")
        if not meta.get("description"):
            out.append(f"{rel}: no description")
        if body.count("\n") >= 500:
            out.append(f"{rel}: {body.count(chr(10))} lines, the limit is 500")
        for ref in sorted(set(re.findall(r"`(references/[\w.-]+\.md)`", body))):
            if not os.path.isfile(os.path.join(os.path.dirname(path), ref)):
                out.append(f"{rel}: names {ref}, which does not exist")
        for ref in glob.glob(os.path.join(os.path.dirname(path), "references", "*.md")):
            with open(ref, encoding="utf-8") as f:
                n = sum(1 for _ in f)
            if n > 250:
                out.append(f"{os.path.relpath(ref, root)}: {n} lines, the limit is 250")
    for path in sorted(glob.glob(os.path.join(root, "agents", "*.md"))):
        meta, _ = frontmatter(path)
        rel = os.path.relpath(path, root).replace("\\", "/")
        if not meta or not meta.get("name") or not meta.get("description"):
            out.append(f"{rel}: needs name and description in its frontmatter")
    return out


if __name__ == "__main__":
    found = problems()
    for line in found:
        print(line)
    sys.exit(1 if found else 0)
