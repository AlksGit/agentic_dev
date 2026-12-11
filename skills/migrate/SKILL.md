---
name: migrate
description: Replaces a project's own agent system (custom agent commands, a backlog, a reviewer-feedback file, specialist lesson logs, design documents, possibly in a separate shared repository) by agentic, on a dedicated branch, without losing a rule or a task. Use when the user wants to move an existing project with its own agents to agentic, or when /agentic:init finds an older agent system.
disable-model-invocation: true
---

# Migrate

Talk to the user in French, short. Everything happens on a branch `chore/migrate-agentic`,
in commits: nothing is lost, everything can be undone. Nothing is deleted without the user's
go. Files outside this repository (a shared repository, a workspace folder, Claude's memory)
are read, never changed from here.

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

## 2. Classify every rule

Read every prompt, CLAUDE.md, memory note and log. Cut it into rules (one behaviour each)
and classify each one:

| Catégorie | Devient |
|---|---|
| déjà couvert par le socle agentic | rien : citer la skill ou le hook qui le couvre |
| savoir de domaine couvert par une skill de domaine (`${CLAUDE_PLUGIN_ROOT}/skills/*`, description « Domain knowledge ») | rien, la skill est activée dans `domain_skills` ; citer la skill |
| réglage agentic (un seul agent à la fois, fusion sans demander, budget) | la valeur dans `.claude/agentic.json` : `runner_parallel`, `autonomy_level`, `runner_budget` |
| propre au projet (une pièce, un chemin, un outil, un choix fait, une règle de commit) | une ligne du `CLAUDE.md` hôte, ou une skill du projet dans `.claude/skills/` pour un savoir-faire |
| interdit qu'on peut vérifier (un nom de produit à ne jamais écrire dans un autre, un fichier à ne pas toucher) | une vérification qui échoue : un hook de pre-commit ou une étape du check, en plus de `private_names` (qui ne protège que les leçons) |
| générique, absent d'agentic | une leçon à remonter, plus tard, par `/agentic:lesson` |
| contraire à agentic | une question `D` : on garde laquelle ? |

Hooks of the old system: about the old agents (they go with them) or useful on their own (a
check, a fetch of assigned issues): those stay. Show the table to the user, grouped by
category, with the source of each rule. One AskUserQuestion round on what you are unsure
of. Never drop a rule silently: every line of every prompt and note ends in one row.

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
- ids: old ids already of the form `TASK-NNN` in this repository keep their number; any
  other scheme gets `agentic next-id`. Keep a table old id → new id; the old id goes in the
  first line of `## Contexte` (`Ancien id : ABC-012.`), so links survive;
- links: a dependency on an item of this repository becomes `depends_on` through the table;
  on another repository, a `Liée :` line;
- states mapped by meaning, not by name: done stays out (or goes to `done/` if the user wants
  the history); "in progress" with a branch that still exists becomes `in-progress`, its
  branch renamed `feat/task-NNN-<slug>` (`git branch -m`) so the tools find it, `owner` the
  user's `git config user.name`. A branch checked out in another worktree cannot be taken by
  the runner: the user removes that worktree first, or the task stays `ready` with a note;
- an item with no code to write (a purchase, checking a delivery, answering someone):
  `kind: sans-code`, criteria `humain` or `mesure`;
- criteria rewritten as checkable criteria; an item too vague stays `backlog` without
  criteria, and the PM frames it later. Do not invent criteria to make an item `ready`.
Then `agentic check` until it passes, and `agentic index`.

## 5. Design documents

When they live in this repository: move them under `design_dir`, keep their text, and set the
front matter of `task-format`: status mapped by meaning (draft → `brouillon`, agreed →
`validé`, as-built → `tel que construit`), `verified_against` and `verified_on` kept if they
exist, else empty, never invented. A document whose status is unclear: `brouillon`, and say so.

## 6. Retire the old system

Only after the user's go, item by item: `git rm` the old agent prompts and files whose every
rule landed somewhere, and in the same commit the hook and permission entries of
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

Commit each step separately. Report in a table: kept in the `CLAUDE.md`, domain skills
activated, settings set, checks added for forbidden names, moved to a project skill, covered
by agentic, lessons to send, questions in the queue, tasks converted (the old → new id
table, how many `sans-code`, `backlog` and in progress), design documents moved, files
removed, what the user removes by hand, other repositories still to migrate. Then ask for
the merge as `dev` does. `Suivant : /agentic:decide` if questions wait, else
`/agentic:lesson` for the lessons, else `agentic run`.
