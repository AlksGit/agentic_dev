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

## 2. Show, then ask

Pending `V` questions: the user validates by looking, so show first, all at once, in **one**
browser tab. Run `agentic preview --open`, once: it merges every delivery waiting for a
validation into a throwaway worktree, renders it, and serves one validation page (a tab per
view, the questions on the side). It opens the page only when no tab shows it yet; an open
tab reloads by itself.
- Never open a file, page or app yourself, never generate an extra page: every view the user
  needs belongs in `preview_open` (a list). A criterion needs a view that is missing: say so,
  and suggest adding it to `preview_command` and `preview_open`.
- Relay the report: what the page shows, the tasks previewed apart (they conflict with the
  others: say so, it predicts a merge conflict), a failure with its output.
- Then ask every `V` question, its "à regarder" line included.
- No `preview_command`: give, per task, the folder and the command that shows it, and suggest
  setting `preview_command` and `preview_open` in `.claude/agentic.json`.

Up to four questions per AskUserQuestion call, in the sorted order:
- the question as written, its options as written, the recommended one first;
- always a last option "Plus tard", which leaves the entry as it is;
- the user may write a free answer instead; take it as given.

`I` questions (an issue's answer): run `agentic issue show <n>` and show the draft in full,
with the issue's link, before asking. Options as written; a free answer is a correction the
runner redrafts from. Never post or edit the issue yourself: the runner does, after the answer.

`M` questions (a feature's merge request): give its link and say that its checklist is ticked
in the merge request itself, boxes that do not apply struck through. Never tick it yourself,
never merge: the runner runs `agentic feature merge` after the answer, and asks again while a
box is left.

When an option needs context the queue entry lacks, read the tasks it blocks before asking.
Never answer for the user.

## 3. Record

For each answer other than "Plus tard" or "Pas encore" (they leave the entry open, its tasks
blocked; `agentic answer` records nothing for them):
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

`agentic publish --quiet` first: the dashboards see the change (silent; nothing in a project
without `state_remote`).

Two lines: what was answered, what it unblocked. Then the next command:
`Suivant : /agentic:dev <id>` for one freed task; when the runner is running, it picks the
answers up by itself within a few seconds; nothing left to do: say so.
