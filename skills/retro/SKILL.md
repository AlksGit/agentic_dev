---
name: retro
description: Looks back on a finished agentic task and proposes at most one lesson, for the project (CLAUDE.md or a project skill) or for every project (/agentic:lesson). Use after a task is closed, when a task went badly (refused review, failed checks, many sessions, budget question), or when the user says "rétro", "qu'est-ce qu'on retient".
argument-hint: "[TASK-n]"
---

# Rétro d'une tâche

Answer in French. One lesson at most: a retro that lists ten things changes nothing.

## Gather (read only)

1. The task: the argument, else the last task in `<tasks_dir>/done/`. Read its file: Livré,
   every `### Revue`, the Vérification blocks.
2. What it cost: `agentic export`, its `runner.tasks.<id>` (sessions, cost, notes), and the
   `E`, `D`, `budget` questions of `QUEUE.md` that name it.
3. `git log --oneline <integration>` for its commits: fixes after the merge count.

## Find the one lesson

Look for what made the task slower or worse than it had to be:
- a review refused, and why; the same finding twice is the strongest signal;
- a criterion that could not be proven, or was proven by a test that could not fail;
- sessions lost: turns run out, a stalled session, a budget question;
- a question to the user that the task file or the `CLAUDE.md` could have answered;
- a fix on the integration branch after the merge.

Nothing of the kind: say the task went well, in one line, and stop. Do not invent a lesson.

Write the lesson as a rule: imperative, one line, the reason in a second line when it is not
obvious. Then classify it:
- **propre au projet** (a part, a path, a tool, a choice made here) → the host `CLAUDE.md`, or
  a project skill under `.claude/skills/` when it is know-how for one kind of work;
- **générique** (true outside this project) → `/agentic:lesson`;
- **déjà couvert** by the plugin's rules, but not followed → say which rule, no lesson.

## Propose

AskUserQuestion: the lesson, where it goes, and the options `oui` (recommended when the
evidence is a repeated finding), `reformuler`, `non`. Cite the evidence in the question:
the review number, the session count, the cost.

- `oui`, project: on a branch `chore/retro-<id>` from the integration branch, add the line
  where it belongs (one line, next to the rules on the same subject; never a new section for
  one line), commit `Retro <id>: <the rule>`, and ask the user for the merge as `dev` does.
- `oui`, generic: hand over to `/agentic:lesson` with the draft.
- `non`: nothing is written.

End with one line: what was kept, then `Suivant : …` (the next ready task, or `/agentic:decide`).
