"""Stands in for `claude -p` in the runner tests.

Reads the prompt on stdin and acts on the task named there, in the current worktree, as
the dev skill would in runner mode. What it does is set by a line in the task's Contexte:
  fake: deliver   commit a file, verify, go to review, record an accepted review
  fake: block     ask a question, unless the Contexte already holds a Décision
  fake: fail      stop without a result line, unless relaunched
  fake: shared    deliver, also writing shared.txt, so that two such branches conflict
  fake: broken    claim delivery while the criterion fails, every time
  fake: long      run out of turns after committing part of the work, then deliver
  fake: spin      run out of turns without doing anything, every time
  (an issue)      a prompt asking for an answer to an issue gets a draft back
  (a delivery)    a prompt preparing a feature's delivery: a changelog commit, then the
                  filled merge request template where the prompt says
  fake: leftover  deliver, leaving a process running that holds the output pipe (its pid in
                  leftover.pid, outside the worktree)
"""
import json
import os
import re
import subprocess
import sys

SCRIPT = os.environ["AGENTIC_SCRIPT"]


def emit(**event):
    print(json.dumps(event), flush=True)


def run(*args):
    return subprocess.run(list(args), capture_output=True, text=True, encoding="utf-8")


def agentic(*args):
    return run(sys.executable, SCRIPT, *args)


def finish(result, subtype="success"):
    emit(type="result", subtype=subtype, result=f"Done.\n{result}", total_cost_usd=0.01, num_turns=3)


def draft(prompt):
    """An issue's answer: records how it was launched, then writes the draft."""
    with open(os.path.join("..", "..", "..", "issue-args.json"), "w", encoding="utf-8") as f:
        json.dump(sys.argv[1:], f)
    emit(type="system", subtype="init")
    asked = re.search(r"asks: (.*)", prompt)
    body = "La fonction lit le fichier une seule fois." + (f" Corrigé : {asked.group(1)}" if asked else "")
    finish("<<<AGENTIC-DRAFT" + chr(10) + body + chr(10) + "AGENTIC-DRAFT>>>")


def tasks_dir():
    """tasks/ in the worktree, or the main checkout's local folder (features workflow)."""
    if os.path.isdir("tasks"):
        return "tasks"
    common = run("git", "rev-parse", "--path-format=absolute", "--git-common-dir").stdout.strip()
    return os.path.join(os.path.dirname(common), ".claude", "agentic", "tasks")


def delivery(prompt):
    emit(type="system", subtype="init")
    with open("CHANGELOG.md", "a", encoding="utf-8") as f:
        f.write("- delivered\n")
    run("git", "add", "CHANGELOG.md")
    run("git", "commit", "-q", "-m", "Add the changelog line")
    body = re.search(r"filled in, to (.+?)\.\s*$", prompt, re.M).group(1)
    with open(body, "w", encoding="utf-8") as f:
        f.write("## Forme\n\n- [x] Issue liée\n- [ ] Version attribuée\n")
    finish("AGENTIC-RESULT: delivered")


def main():
    prompt = sys.stdin.read()
    if "<<<AGENTIC-DRAFT" in prompt:
        draft(prompt)
        return
    if re.search(r"delivery\s+of feature #", prompt):
        delivery(prompt)
        return
    tid = re.search(r"TASK-\d+", prompt).group(0)
    emit(type="system", subtype="init")
    folder = tasks_dir()
    path = next(os.path.join(folder, n) for n in os.listdir(folder) if n.startswith(tid + "-"))
    with open(path, encoding="utf-8") as f:
        text = f.read()
    mode = re.search(r"^fake: (\w+)", text, re.M).group(1)
    if mode == "block" and "Décision" not in text:
        finish("AGENTIC-RESULT: blocked | Thème sombre ou clair ? | Sombre (recommandé) | Clair")
        return
    if mode == "leftover":  # a server started for a test and never stopped
        child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(120)"])
        with open(os.path.join("..", "..", "..", "leftover.pid"), "w") as f:
            f.write(str(child.pid))
    if mode == "spin":
        finish("", "error_max_turns")
        return
    if mode == "long" and "ran out of turns" not in prompt:
        with open(f"{tid}.part", "w", encoding="utf-8") as f:
            f.write("half\n")
        run("git", "add", f"{tid}.part")
        run("git", "commit", "-q", "-m", f"Start implementing {tid}")
        finish("", "error_max_turns")
        return
    if mode == "fail" and "relaunched you" not in prompt:
        finish("I could not finish.")
        return
    name = f"{tid}.wrong" if mode == "broken" else f"{tid}.txt"
    emit(type="assistant", message={"content": [
        {"type": "tool_use", "name": "Write", "input": {"file_path": name}}]})
    with open(name, "a", encoding="utf-8") as f:
        f.write("work\n")
    os.makedirs("__pycache__", exist_ok=True)  # an untracked leftover, as real test runs leave
    with open(os.path.join("__pycache__", "x.pyc"), "w") as f:
        f.write("cache")
    if mode == "shared":  # every such task writes the same file: their branches conflict
        with open("shared.txt", "w", encoding="utf-8") as f:
            f.write(f"{tid}\n")
        run("git", "add", "shared.txt")
    run("git", "add", name)
    run("git", "commit", "-q", "-m", f"Implement {tid}")
    agentic("state", tid, "in-progress")
    agentic("verify", tid)
    agentic("state", tid, "review")
    with open(path, encoding="utf-8") as f:
        text = f.read()
    n = len(re.findall(r"^### Revue \d+", text, re.M)) + 1
    if "## Revue" not in text:
        if "vérif : humain" in text:
            text = text.rstrip("\n") + "\n\n### À regarder\n- AC2 : en haut à gauche, la survoler\n"
        text = text.rstrip("\n") + "\n\n## Revue\n"
    text = text.rstrip("\n") + f"\n\n### Revue {n} — acceptée\nRien à redire.\n"
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    run("git", "add", path)
    run("git", "commit", "-q", "-m", f"Review {tid}")
    finish("AGENTIC-RESULT: delivered")


if __name__ == "__main__":
    main()
