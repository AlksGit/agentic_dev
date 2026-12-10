---
name: migrate
description: Replaces a project's own agent system (custom agent commands, a backlog, a reviewer-feedback file, specialist lesson logs, design documents, possibly in a separate shared repository) by agentic, on a dedicated branch, without losing a rule or a task. Use when the user wants to move an existing project with its own agents to agentic, or when /agentic:init finds an older agent system.
disable-model-invocation: true
---

# Migrate

Talk to the user in French, short. Everything happens on a branch `chore/migrate-agentic`
from the integration branch, in commits: nothing is lost, everything can be undone. Nothing
is deleted without the user's go.

## 0. One repository at a time

agentic runs one project per code repository, with its own tasks: whoever takes over one
repository finds all its work there. When the old system spans several repositories (a
firmware, an app, a hardware folder, and a shared repository holding the backlog, design and
decisions, sometimes assembled by a `repo` manifest or submodules):
- migrate each code repository separately, in its own session, starting where the user works
  now; this session handles the repository it runs in;
- the shared repository stays the home of the design documents and the decisions common to
  all; it may become an agentic project of its own for the work with no code (`kind:
  sans-code`: purchases, deliveries to check, coordination) — ask;
- an old task that touches two repositories becomes one task in each, each naming the other in
  Contexte (`Liée : <repo> TASK-n`).

## 1. Inventory (read only)

Send the `Explore` subagent for, with paths and sizes, in this repository and in the shared
one if there is one:
- agent prompts: `.claude/commands/**`, `.claude/agents/**`, `.claude/skills/**`;
- settings: `.claude/settings*.json` (permissions, hooks), the `CLAUDE.md` files;
- the backlog: a backlog or stories folder, a `BACKLOG.md`, sprint files, their states, their
  template, a component field telling which repository an item belongs to;
- design documents and their status (draft, agreed, as-built), the decisions log;
- the reviewer-feedback file, specialist lesson logs, a status file, a bench file;
- a list of forbidden words or names (a product that must not appear in another one's code);
- branches of work in progress: `git branch -a`, with the old item each one serves.
Show the inventory as a table: file, what it is, size.

## 2. Classify every rule

Read every prompt and log. Cut it into rules (one behaviour each) and classify each one:

| Catégorie | Devient |
|---|---|
| déjà couvert par le socle agentic | rien : citer la skill ou le hook qui le couvre |
| savoir de domaine couvert par une skill de domaine (`${CLAUDE_PLUGIN_ROOT}/skills/*`, description « Domain knowledge ») | rien, la skill est activée dans `domain_skills` ; citer la skill |
| propre au projet (une pièce, un chemin, un outil, un choix fait) | une ligne du `CLAUDE.md` hôte, ou une skill du projet dans `.claude/skills/` pour un savoir-faire |
| générique, absent d'agentic | une leçon à remonter, plus tard, par `/agentic:lesson` |
| contraire à agentic | une question `D` : on garde laquelle ? |

Show the table to the user, grouped by category, with the source file of each rule. One
AskUserQuestion round on what you are unsure of. Never drop a rule silently: every line of
every prompt ends in one row.

## 3. Install

Run `/agentic:init` sections 1 to 3 on this branch, all of its questions included (domain
skills from step 2, design documents, dashboard and hub, private names), with these answers
prefilled from the inventory:
- `--skills`: the domain skills found in step 2;
- `--design`: where the design documents will live; in the shared repository, leave it empty
  and add one line to the host `CLAUDE.md` giving their path;
- `--private-names`: the old list of forbidden words, plus the client and product names;
- `--hub`: pro or perso, as for every project.
Keep the project's existing permissions and hooks that are not about agents.

## 4. Convert the backlog

For each open item of the old backlog that belongs to this repository, one task file in the
agentic format (load `agentic:task-format`), through `agentic next-id`:
- the old id in the first line of `## Contexte` (`Ancien id : ABC-012.`), so links survive;
- states mapped by meaning, not by name: done stays out (or goes to `done/` if the user wants
  the history); "in progress" with a branch that still exists becomes `in-progress` with that
  `branch`; without a branch, `ready`;
- an item with no code to write (a purchase, checking a delivery, answering someone):
  `kind: sans-code`, criteria `humain` or `mesure`;
- criteria rewritten as checkable criteria; an item too vague becomes `backlog`, and the PM
  frames it later. Do not invent criteria to make an item `ready`.
Then `agentic check` until it passes, and `agentic index`.
The decisions log: kept as it is, at the path set as `decisions_log`.

## 5. Design documents

When they live in this repository: move them under `design_dir`, keep their text, and set the
front matter of `task-format`: status mapped by meaning (draft → `brouillon`, agreed →
`validé`, as-built → `tel que construit`), `verified_against` and `verified_on` kept if they
exist, else empty, never invented. A document whose status is unclear: `brouillon`, and say so.

## 6. Retire the old system

Only after the user's go, item by item: `git rm` the old agent prompts and files whose every
rule landed somewhere. Anything with a rule still unplaced stays. Files in the shared
repository are never removed from here.

## 7. Report, then merge

Commit each step separately. Report in a table: kept in the `CLAUDE.md`, domain skills
activated, moved to a project skill, covered by agentic, lessons to send, questions in the
queue, tasks converted (and how many `sans-code` and in progress), design documents moved,
files removed, other repositories still to migrate. Then ask for the merge as `dev` does.
`Suivant : /agentic:decide` if questions wait, else `/agentic:lesson` for the lessons, else
`agentic run`.
