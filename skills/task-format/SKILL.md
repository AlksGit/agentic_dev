---
name: task-format
description: Reference for the agentic task files, task states, Definition of Ready and Done, acceptance-criteria rules, the decision queue and the decisions log. Load it before writing, checking, reviewing or closing a task.
user-invocable: false
---

# Task format

Parameters come from `.claude/agentic.json` in the project: `tasks_dir`, `decisions_log`,
`check_command`. Task files are written in French; front-matter keys stay as below because
`agentic index` and `agentic check` parse them.

## Task file

`<tasks_dir>/TASK-<NNN>-<slug>.md`, id from `agentic next-id`. Delivered tasks move to
`<tasks_dir>/done/`. Never edit `INDEX.md`: `agentic index` writes it.

```markdown
---
id: TASK-014
title: Exporter une session en CSV
state: backlog
depends_on: [TASK-011]
blocked_on: []
branch:
owner:
---
## Contexte
Pourquoi, en trois lignes. Pourquoi chaque dépendance. Décision d'origine s'il y en a une.

## Critères d'acceptation
- [ ] AC1 — 10 000 lignes exportées en moins de 2 s · vérif : auto (`pytest -k large`)
- [ ] AC2 — le fichier s'ouvre avec les accents dans un tableur · vérif : mesure (`pytest -k utf8`, 0 caractère altéré)
- [ ] AC3 — le bouton est dans le menu Session · vérif : humain (ouvrir le menu Session)

## Hors périmètre
- L'import CSV.

## Livré
```

## States

| state | meaning | set by |
|---|---|---|
| backlog | being drafted | PM |
| ready | Definition of Ready met, ACs frozen | PM, after the user's OK |
| in-progress | a dev session works on it, on `branch` | dev or runner |
| review | verification passed, review running | dev |
| blocked | waits for the queue entries listed in `blocked_on` | dev, reviewer, runner |
| done | merged, closed, moved to `done/` | closing step |

`kind: sans-code` (optional) marks work with no diff: checking someone's delivery, ordering
hardware, answering someone. No branch, no dev session, no review; criteria are `humain` or
`mesure`, never `auto`. The PM gathers the evidence, the user ticks, `agentic close` ends it.

`owner`: the git `user.name` of whoever started the task, written by `agentic start`. A task
owned by someone else is theirs: neither the dev nor the PM changes it, and nobody else starts
it.

## Features workflow (`workflow: features`)

The integration branch, and `main`, change only by merge request on the forge (GitLab with
`glab`, GitHub with `gh`), one per feature. A feature is one issue and one branch
(`feature/<issue>-<slug>`) from the integration branch, of about a day to two weeks of work.
- **Small**: one task, worked on the feature branch itself. **Big**: several tasks, each on
  its own branch from the feature branch, merged back into it.
- Every task past `backlog` names its feature in its front matter: `feature: <issue
  number>`. `agentic start` writes `base:`, the branch its diff is read against: the feature branch it merges into, or
  for a small feature the integration branch (its task has nothing to merge).
- Task files, the queue, the registry `features.json` and the decisions log stay local
  (git-ignored, under `.claude/`): never commit them. The issue is what colleagues see.
- The issue's tracking block lists every task and its state. Mandatory: `agentic start`,
  `state`, `close` and `answer` rewrite it; after writing or editing tasks by hand run
  `agentic feature sync <n>`. `agentic check` fails while an issue is behind.
- A feature that changes an interface between components (protocol, pinout, connector, file
  format) is marked `agentic feature set <n> --interface yes`: a colleague checks its merge
  request and merges it.
- Delivery: `agentic feature finish <n>` (every task done), the author's checklist items on
  the feature branch (version, changelog, README status, docs), `agentic feature mr <n>`
  (clean-checkout verification, push, merge request), then with the user's go
  `agentic feature merge <n>`. The integration branch to `main` and releases are never ours.

## Definition of Ready

- Contexte says why, and why each dependency.
- Features workflow: `feature:` names an open feature.
- At least one AC; every AC follows the rules below.
- Hors périmètre is written.
- Every id in `depends_on` exists; every id in `blocked_on` exists in the queue.
- Every input listed under `Entrées :` in Contexte is where it says.
- `agentic check <id>` reports no error.

## Acceptance criteria

1. Written before any code, testable. "Fonctionne bien" is not a criterion.
2. Each declares its method: `auto` (exact command in backticks), `mesure` (command and
   threshold), `humain` (what the user must observe). Prefer `auto`.
3. The developer never ticks their own criteria: `auto` is ticked by the verification step,
   `mesure` by the reviewer reading the number, `humain` by the user.
4. No evidence, not validated. Evidence goes in Livré, one line per AC.
   A `humain` AC also gets a line in Livré's `### À regarder`: where and what to look at.
5. Frozen once `ready`. Changing one is a scope change: user's explicit OK, noted in Contexte.

A task is valid when every AC is proven and the Definition of Done holds.

## Definition of Done

Build and `check_command` green; every AC proven in Livré; diff limited to the task's scope;
review accepted; Livré filled (commits, evidence, deviations).

## Decision queue: `<tasks_dir>/QUEUE.md`

```markdown
## D1 · Stockage : SQLite ou CSV journaliers ?
- débloque : TASK-004, TASK-005
- posée : 2026-03-02 09:08, par pm
- contexte : l'export filtre par période ; le tableau de bord relit l'historique.
- options :
  1. SQLite : requêtes par période simples (recommandé)
  2. CSV journaliers : lisibles sans outil, mais une période = N fichiers
- réponse :
```

- Prefixes: `D` design decision, `V` human AC to observe, `E` escalation (two review
  refusals, budget spent, a rule that blocks), `I` an answer the runner drafted for an issue
  assigned to the user (`débloque : issue #<n>`), to post or not, `M` a feature's merge
  request opened by the runner, to merge once the user ticked its checklist.
- Self-contained: someone must be able to answer without opening a task.
- A question blocks only the tasks that list it in `blocked_on`.
- Only sessions on the main checkout write here. A session in a worktree returns its question
  instead; the runner writes it.
- "Pas encore", alone or as an option that starts so, is no answer: the entry stays open and
  its tasks blocked. By hand, leave `réponse :` empty.
- An answered entry stays, with `réponse :` filled; the answer is copied into each task it
  unblocks, and into the decisions log when it is a design choice.

## Design document (`design_dir`, optional)

Only for what lives long or joins components: a protocol between firmware and app, a board,
a mechanism, a data format, an architecture. Not for a feature inside one component.

```markdown
---
title: Protocole capteur ↔ application
status: brouillon | validé | tel que construit
verified_against: <short commit sha, empty while brouillon>
verified_on: 2026-03-02
tasks: [TASK-004, TASK-007]
---
## But
## Conception
## Écarts connus
Ce que le code fait autrement que ce document, et pourquoi. Vide si aucun.
```

- `brouillon` → `validé` with the user's OK; then code follows it, or the document changes
  first, with the user's OK.
- A task that builds what a document describes names it in Contexte (`Design : <path>`), and
  ends with the document updated: `tel que construit`, `verified_against` the merge commit,
  every divergence under Écarts connus.

## Decisions log entry (`decisions_log`, newest first)

```markdown
## 2026-03-02 · Stockage des mesures en SQLite
- Contexte : …
- Alternatives : …
- Justification : …
- Réversibilité : facile | moyenne | difficile, et pourquoi
- Tâches : TASK-004, TASK-005
```
