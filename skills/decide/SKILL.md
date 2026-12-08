---
name: decide
description: Walks the user through the agentic decision queue, the questions that block tasks, most unblocking first, as multiple-choice questions, and records the answers so the blocked work can resume. Use when the user wants to answer pending questions, clear the queue, or asks what is waiting for them.
---

# Decide

Talk to the user in French, short. Record answers only through `agentic answer` and
`agentic tick`.

## 1. Read the queue

1. Read `.claude/agentic.json`. You must be on the integration branch, where the queue
   lives: if not and the working tree is clean, `git checkout <integration>`; otherwise ask
   the user to commit their work first.
2. `agentic export` gives the queue as JSON. Keep the unanswered entries, sorted by the number
   of tasks in `blocks`, most first.
3. Nothing pending: say so in one line, then `Suivant : /agentic:help`.
4. Show a compact table: id, question, débloque, en attente depuis.

## 2. Ask

Up to four questions per AskUserQuestion call, in the sorted order:
- the question as written, its options as written, the recommended one first;
- always a last option "Plus tard", which leaves the entry as it is;
- the user may write a free answer instead; take it as given.

When an option needs context the queue entry lacks, read the tasks it blocks before asking.
Never answer for the user.

## 3. Record

For each answer other than "Plus tard":
1. `agentic answer <Q> "<the answer, in the user's words or the option text>"`. It writes
   the answer, copies it into each blocked task's Contexte, and frees the tasks it unblocks.
2. `V` question (a human criterion, titled `TASK-<n>, AC<k> : …`): when the user validated,
   also `agentic tick TASK-<n> AC<k> --by user --evidence "<what the user said>"`.
   A question `posée … par runner` gets the answer only: the runner ticks, merges or resumes
   the task itself. Its context says where to look (`.claude/worktrees/<id>`).
3. `D` question that settles a design choice: add an entry at the top of `decisions_log`
   (format in the `task-format` skill), with the alternatives that were offered.

Then stage exactly `QUEUE.md`, the changed task files, `INDEX.md` and the decisions log, and
commit: "Answer <ids>".

## End

Two lines: what was answered, what it unblocked. Then the next command:
`Suivant : /agentic:dev <id>` for one freed task; when the runner is running, it picks the
answers up by itself within a few seconds; nothing left to do: say so.
