---
name: migrate
description: Replaces a project's own agent system (custom agent commands, a backlog, a reviewer-feedback file, specialist lesson logs) by agentic, on a dedicated branch, without losing a rule or a task. Use when the user wants to move an existing project with its own agents to agentic, or when /agentic:init finds an older agent system.
disable-model-invocation: true
---

# Migrate

Talk to the user in French, short. Everything happens on a branch `chore/migrate-agentic`
from the integration branch, in commits: nothing is lost, everything can be undone. Nothing
is deleted without the user's go.

## 1. Inventory (read only)

Send the `Explore` subagent for, with paths and sizes:
- agent prompts: `.claude/commands/**`, `.claude/agents/**`, `.claude/skills/**`;
- settings: `.claude/settings*.json` (permissions, hooks), the `CLAUDE.md` files;
- the backlog: a backlog or stories folder, a `BACKLOG.md`, sprint files, their state
  vocabulary and their template;
- the decisions log, the reviewer-feedback file, specialist lesson logs, a status file.
Show the inventory as a table: file, what it is, size.

## 2. Classify every rule

Read every prompt and log. Cut it into rules (one behaviour each) and classify each one:

| Catégorie | Devient |
|---|---|
| déjà couvert par agentic | rien : citer la skill ou le hook qui le couvre |
| propre au projet (une pièce, un chemin, un outil, un choix fait) | une ligne du `CLAUDE.md` hôte, ou une skill du projet dans `.claude/skills/` pour un savoir-faire |
| générique, absent d'agentic | une leçon à remonter, plus tard, par `/agentic:lesson` |
| contraire à agentic | une question `D` : on garde laquelle ? |

Show the table to the user, grouped by category, with the source file of each rule. One
AskUserQuestion round on what you are unsure of. Never drop a rule silently: every line of
every prompt ends in one row.

## 3. Install

`/agentic:init` steps 1 to 4, on this branch: configuration, permissions, task folder, queue.
Keep the project's existing permissions and hooks that are not about agents.

## 4. Convert the backlog

For each open item of the old backlog, one task file in the agentic format (load
`agentic:task-format`), through `agentic next-id`:
- the old id in the first line of `## Contexte` (`Ancien id : ABC-012.`), so links survive;
- states mapped by meaning, not by name: done stays out (or goes to `done/` if the user wants
  the history), "in progress" without a branch becomes `ready`;
- criteria rewritten as checkable criteria; an item too vague becomes `backlog`, and the PM
  frames it later. Do not invent criteria to make an item `ready`.
Then `agentic check` until it passes, and `agentic index`.
The decisions log: kept as it is, at the path set as `decisions_log`.

## 5. Retire the old system

Only after the user's go, item by item: `git rm` the old agent prompts and files whose every
rule landed somewhere. Anything with a rule still unplaced stays.

## 6. Report, then merge

Commit each step separately. Report in a table: kept in the `CLAUDE.md`, moved to a project
skill, covered by agentic, lessons to send, questions in the queue, tasks converted, files
removed. Then ask for the merge as `dev` does. `Suivant : /agentic:decide` if questions wait,
else `/agentic:lesson` for the lessons, else `agentic run`.
