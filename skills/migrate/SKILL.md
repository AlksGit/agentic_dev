---
name: migrate
description: Replaces a project's own agent system (custom agent commands, a backlog, a reviewer-feedback file, specialist lesson logs, design documents, possibly in a separate shared repository) by agentic, on a dedicated branch, without losing a rule or a task. Use when the user wants to move an existing project with its own agents to agentic, or when /agentic:init finds an older agent system.
disable-model-invocation: true
---

# Migrate

Talk to the user in French, short. Nothing is written in the project before the user has
accepted the rule table (end of step 2), nothing is deleted without their go.
- Direct workflow: everything happens on a branch `chore/migrate-agentic`, in commits: what git
  tracks can be undone. Files git ignores cannot: never change one without saying so.
- Features workflow: nothing is committed, so git undoes nothing: only the backup does.
- `agentic migration start` takes the backup (branches, git's local settings, files git does not
  track) and names what it does not copy: never change one of those. Never touch
  `.agentic-migration/avant/` nor `refs/agentic/`.
- The user wants to go back: `agentic migration restore` shows the plan, `--yes` applies it, only
  with their go. Say what it leaves: what was pushed, issues created, a hub entry.
- Files outside this repository (a shared repository, a workspace folder, Claude's memory) are
  read, never changed from here.
- A migration moves rules and tasks. It never touches hardware, never runs a project script
  that flashes, deploys or sends, never works on a task.

## 0. Before anything

- One project per code repository, with its own tasks: whoever takes over one repository
  finds all its work there. Claude must be opened in the repository itself: `git rev-parse
  --show-toplevel` equal to the folder Claude was opened in, else stop and say so.
- Uncommitted changes or untracked work files: stop; the user commits or sets them aside.
  A migration never mixes with work in progress.
- The same repository cloned twice on this machine (same remote URL): migrate it once; the
  other clone is either retired or treated as a second person (`--shared-remote`).
- An old system spanning several repositories (firmware, app, hardware, a shared repository
  for the backlog, design and decisions, assembled by a manifest or submodules): this session
  migrates the repository it runs in. The shared repository stays where design documents
  and common decisions live. It may belong to the team and not only to the user, so its items
  stay the reference by default: the tasks link back to them and the shared repository is
  left untouched. Move them only if the user asks (marked there `→ <repo> TASK-n`, in a
  separate change the user makes or approves in that repository); say this default in the
  plan so the user can choose. An item that touches two repositories becomes one task in each, each
  naming the other in Contexte (`Liée : <repo> TASK-n`).
- Code fetched from elsewhere (a manifest's third-party modules, vendored SDKs) is not the
  project: leave it out of everything below.

## 1. Inventory (read only)

Send the `Explore` subagent (read only, never a secrets file: keys, keystores, `.env`,
credentials) over this repository, its parent workspace folder and the shared repository:
- agent prompts: `.claude/commands/**`, `.claude/agents/**`, `.claude/skills/**`. The live
  copy may be untracked (`.claude/` in `.gitignore`) with versioned copies elsewhere (an
  agents repository): read every copy, the live one wins, report the differences;
- every `CLAUDE.md`: the repository's, nested ones, and those of parent folders that are
  not repositories (unversioned: their rules are lost if not placed);
- Claude's memory for this project and its workspace (`~/.claude/projects/<folder path, each
  separator as ->/memory/`): standing rules written as notes are rules too;
- settings: `.claude/settings.json` (hooks and what their scripts do, MCP servers, env) and
  `.claude/settings.local.json` (personal permissions, often absolute paths: kept as they
  are, never committed); `.mcp.json`; scheduled or recurring prompts;
- the backlog: folder, item format, states, id scheme (several schemes happen), the field
  telling which repository or component an item belongs to, links between items (fields or
  free text: "blocked by X"), templates, generated status files and the CI that checks them;
- design documents and their status, the decisions log, review-feedback and lesson logs, a
  bench or inventory file, lists of forbidden words or names;
- branches and worktrees: `git branch -a`, `git worktree list` (worktrees may live outside
  the repository), the old item each work branch serves; remotes and their real names;
- project rules about commits (trailers, wording) and about agents (one at a time, merging
  without asking);
- skills or agents of the project named like the plugin's (`pm`, `dev`, `reviewer`,
  `review`, `status`, `help`): they shadow or confuse the plugin's roles.
Show the inventory as a table: file, what it is, versioned or not, size.

Then `agentic migration start --source <file>`, one `--source` per file outside the usual places
(memory notes, a parent `CLAUDE.md`, a shared repository's prompts, any log holding rules). It
writes `.agentic-migration/sources.txt` (git ignores the folder) and counts the lines to place.

## 2. Place every line

A summary loses rules without anyone seeing it, so the table is checked by a script: every line
of every source gets a destination, with its file and line. Read each source whole, yourself,
from the file towards the table; a long specialist prompt like the others, part by part.

Write `.agentic-migration/rules.jsonl`, one JSON object per line, one behaviour per row
(`agentic migration -h` gives the fields and an example):

| category | When | `to` and `proof` |
|---|---|---|
| `couvert` | the plugin's roles or hooks already do it | the plugin's file, and its exact words |
| `skill` | a domain skill (`${CLAUDE_PLUGIN_ROOT}/skills/*`, « Domain knowledge ») does it, and the project enables it | the skill's file, and its exact words |
| `reglage` | one agent at a time, merging without asking, a budget | the key in `.claude/agentic.json` |
| `projet` | a part, a path, a tool, a choice made, a commit rule | the host `CLAUDE.md`, a doc, or a project skill in `.claude/skills/`, and the words written there |
| `controle` | a ban a machine can check (a name, a file never to touch) | the hook, permission or check step, and its words |
| `question` | contrary to agentic, or an open question of the old system | a `D` entry of the queue |
| `tache` | work left to do | a task |
| `lecon` | generic, absent from agentic | sent later by `/agentic:lesson` |
| `perime` | no longer true, or about another project | `why`; the user confirms |
| `sans-regle` | an introduction, an example, finished work with nothing left | nothing |

What went wrong before, and is now a rule:
- **Covered means the same behaviour.** Open the file and quote the sentence. It says less (a
  test « when possible » against a test at every task), or only forbids a part: split the row,
  the rest is `projet`, `controle` or `question`.
- A skill you do not enable covers nothing. Before writing off a specialist's prompt as another
  tool's, look for what holds whatever the tool (a check after each operation, a clearance) and
  keep that for the tool this project uses.
- Guards: find what protected the released branch, the agent files, `.gitignore`, who chooses
  the next task, when branches are pushed (another machine may depend on it). Each is its own row.
- A domain skill you enable brings its « Refus automatique » list, which refuses reviews. Read it,
  with its references, against this project's code and scripts. Each conflict is a `question`:
  change the project, or leave the skill out.
- Two old files that contradict each other (one role forbids a push, another demands it): a
  `question` quoting both lines. Never pick one, never call the other `perime`.
- A `question` about a guard leaves nothing open meanwhile: the stricter old rule is also a
  `projet` or `controle` row, marked « en attendant D<n> », and goes when the user answers.
- A procedure is kept with its steps, not only its data (how to tell two devices apart, not
  only their serial numbers).
- Open questions, things to test, documents to provide (a questions file, notes): each one still
  open is a `question` or a `tache`. Check against the code and log whether it still is.
- Finished tasks are read too: « Reste », « Plus tard », « non validé », « à mesurer » in one of them is
  a `tache`, unless a later one did it: then `sans-regle`, and say which in `why`.
- What the old files say may be false by now: compare with the code before keeping it.
- A check you propose is run once first: one already red on today's code is reported, not added.

Then, in this order:
1. `agentic migration check` until it reports no problem. Never widen a row or use `sans-regle`
   to silence it: that is the loss it looks for.
2. An independent check: one fresh `general-purpose` subagent, read only, told neither your doubts
   nor your conclusions. Give it the project, `.agentic-migration/`, `${CLAUDE_PLUGIN_ROOT}` and
   this brief: start from the sources, not from the table; find each rule that is lost, reduced,
   wrongly `couvert` or `skill`, wrongly `perime` or `sans-regle`; look for conflicts between the
   enabled skills and the project's code; verify the factual claims; report each finding with its
   file and line, and what was not checked.
3. Verify each finding in the files, correct the rows, run `agentic migration check` again. More
   than five findings were right: a second fresh subagent, once.
4. Show the user, in French: how many rows per category, then in full what is abandoned
   (`perime`), the questions with your recommendation, the settings, the new checks, the work
   found in finished tasks; what the independent check found and what you changed; the path of
   `.agentic-migration/rules.md` for the rest. Say what nobody checked, and that `agentic migration restore` undoes it all.
5. **Stop.** Ask for their go on the table. Nothing is installed before it.

Hooks of the old system: about the old agents (they go with them) or useful on their own (a
check, a fetch of assigned issues): those stay.

## 3. Install

1. Integration branch: ask it first (init's question); create it if missing. Then create
   `chore/migrate-agentic` from it.
2. Read `${CLAUDE_PLUGIN_ROOT}/skills/init/SKILL.md` and follow its sections 1 to 3 on
   `chore/migrate-agentic` (not on the integration branch), skipping its step 1.2, with all
   of its questions, prefilled from the inventory:
   - `--skills`: the domain skills found in step 2;
   - `--tasks-dir`: `tasks`, unless that folder holds something else (old items in another
     format: convert them, or pick another folder);
   - `--decisions-log`: the existing log's path, kept as it is;
   - `--design`: where the design documents live in this repository; in the shared
     repository, leave it empty and add to the host `CLAUDE.md` its remote URL and path
     (never a relative path: runner worktrees live elsewhere);
   - `--private-names`: the old forbidden words, plus client and product names;
   - remotes: their real names; `--hub`: pro or perso; the settings found in step 2.
3. Setup warns when git ignores `.claude/agentic.json` (an old `.claude/` line): change
   `.gitignore` to keep it and `.claude/settings.json`, while the rest of `.claude/` (local
   settings, worktrees) stays ignored.
4. Keep the project's existing permissions and hooks that step 2 kept.

## 4. Convert the backlog

For each open item of the old backlog that belongs to this repository (by its component
field; an ambiguous one: ask), one task file in the agentic format (load
`agentic:task-format`):
- ids: old ids already of the form `TASK-NNN` in this repository keep their number. The highest
  number ever used (open, finished or cancelled items, and `git branch -a`) goes to setup as
  `--last-task-number <n>`: a new task must never take the number of an old one, whose
  branches and commits still bear it. Any other scheme gets `agentic next-id`. Keep a table old id → new id; the old id goes in the
  first line of `## Contexte` (`Ancien id : ABC-012.`), so links survive;
- links: a dependency on an item of this repository becomes `depends_on` through the table;
  on another repository, a `Liée :` line; on a finished item, nothing: say in Contexte that it
  is done;
- finished and cancelled items are not converted: the old backlog file is moved as it is
  (`git mv`) to `<tasks_dir>/done/ancien-backlog.md`, with its reasons and measurements, and the
  links to it are updated;
- states mapped by meaning, not by name: "in progress" with a branch that still exists becomes `in-progress`, its
  branch renamed `feat/task-NNN-<slug>` (`git branch -m`) so the tools find it, `owner` the
  user's `git config user.name`. A branch checked out in another worktree cannot be taken by
  the runner: the user removes that worktree first, or the task stays `ready` with a note;
- an item with no code to write (a purchase, checking a delivery, answering someone):
  `kind: sans-code`, criteria `humain` or `mesure`;
- criteria rewritten as checkable criteria; an item too vague stays `backlog` without
  criteria, and the PM frames it later. Do not invent criteria to make an item `ready`.
Each `tache` row becomes a task, or a criterion of an open one; each `question` row a `D` entry of
`QUEUE.md`. Write the id in the row's `to`.
Then `agentic check` until it passes, and `agentic index`.

## 5. Design documents

When they live in this repository: move them under `design_dir`, keep their text, and set the
front matter of `task-format`: status mapped by meaning (draft → `brouillon`, agreed →
`validé`, as-built → `tel que construit`), `verified_against` and `verified_on` kept if they
exist, never invented. As-built without the commit it was checked against, or a status that is
unclear: `brouillon`, say so, and checking it against the code is a task.

## 6. Retire the old system

First `agentic migration check --landed`: each rule is found in the file that now holds it, each
setting, task and question exists. Red: nothing is removed. Recommend keeping the old files for
the first tasks done with agentic, and say which of their commands have names close to the
plugin's.

Then only after the user's go, item by item: `git rm` the old agent prompts and files whose every
rule landed, and in the same commit the hook and permission entries of
`.claude/settings.json` that call them. Anything with a rule still unplaced stays. Untracked
copies, `settings.local.json` entries, memory notes and files outside this repository are
listed for the user, who removes them; never from here.

## Features workflow

Ask the workflow with the integration branch (init's « Features workflow »). `features`: the
integration branch changes only by merge request and agent files are never versioned, so:
- No `chore/migrate-agentic` branch, no commit: rules go to the local `CLAUDE.md` and
  `.claude/skills/`, tasks to the local `tasks_dir` (setup's default), the log to its local
  path. Setup excludes them from git in this clone.
- Step 4: an open item becomes `backlog`, with no feature yet; the PM groups the items into
  features later. An item in progress on a branch that still exists becomes a feature, with
  the user's OK: `agentic feature start "<titre>" --branch <its branch> [--small]` (the issue is
  created, the branch renamed `feature/<n>-…` and pushed); its task gets `feature: <n>`.
- Step 6: nothing is `git rm`-ed on the integration branch. The old agent files, the tasks and
  logs that were tracked, and every tracked file git now ignores (setup lists them) are taken
  out of git by a task of the conformity feature, with `git rm -r --cached`: they stay on disk.
- Step 7: nothing to merge. `Suivant : /agentic:pm mise en conformité`, which frames that
  feature with `agentic conformity`.

## 7. Report, then merge

Commit each step separately. Report in a table, with the last line of `agentic migration check
--landed`: kept in the `CLAUDE.md`, domain skills
activated, settings set, checks added for forbidden names, moved to a project skill, covered
by agentic, lessons to send, questions in the queue, tasks converted (the old → new id
table, how many `sans-code`, `backlog` and in progress), design documents moved, files
removed, what the user removes by hand, other repositories still to migrate. Then ask for
the merge as `dev` does. `Suivant : /agentic:decide` if questions wait, else
`/agentic:lesson` for the lessons, else `agentic run`.
