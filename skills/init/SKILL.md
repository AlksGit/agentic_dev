---
name: init
description: Installs the agentic system in the current project, new or already advanced. Interviews the user for the integration branch, the check command, CI and autonomy level, then writes the configuration, permissions, task folder and decision queue. Use when the user wants to set up, install or start using agentic in a project.
disable-model-invocation: true
---

# Init

Talk to the user in French, short. Write files only through `agentic setup`, except the
host `CLAUDE.md` lines, written before setup runs.

## 1. Look before asking

0. `git rev-parse --show-toplevel` is not the folder Claude was opened in (a workspace holding
   several repositories): stop. agentic is installed per repository: open Claude in it.
1. `.claude/agentic.json` exists: the project is already set up; go to « Already set up ».
2. An older agent system (`.claude/commands/agents/`, a backlog file, a reviewer-feedback
   file): stop and give `/agentic:migrate`, which installs while keeping its rules and tasks.
   Skip this step when migrate sent you here.
3. Collect facts, without asking: `git status`, branches, `git remote -v` (GitHub or GitLab;
   the remote's real name, which is not always `origin`: use it in every `--*-remote`),
   whether there are commits, uncommitted changes (installing never mixes with them). If there is code, send the `Explore` subagent to find the
   language, the test framework and the command that runs the tests.
4. `python --version`: missing means the hooks cannot run; say so plainly.
5. The install command, from the lockfile or manifest: `npm ci`, `pip install -r
   requirements.txt`, `uv sync`… The runner runs it in every fresh worktree, so that tests
   find their dependencies (`--install`). Ask only when it is unclear; none needed: leave it.
   Python: always a virtual environment in the worktree, never the system Python, whose
   user packages can hide the version the project needs: `python -m venv .venv && python -m
   pip install -e ".[dev]"` (or `-r requirements.txt`), and `.venv/` in `.gitignore`. Every
   check and session puts `.venv` first on the PATH, so the check stays `python -m pytest`.

## 2. Ask (AskUserQuestion, at most 4 questions per call: three rounds)

Round 1: domain skills, integration branch, check command (and build command), autonomy level,
and the workflow when the project may follow a team convention (« Features workflow » below).
Round 2: CI, design documents, dashboard (remote and hub), names to keep private.
Round 3, only when relevant: several people (shared remote), issues, preview.

- Domain skills: the plugin's skills whose description starts with « Domain knowledge » (list
  `${CLAUDE_PLUGIN_ROOT}/skills/`). Propose those whose stack you found (multiSelect,
  recommended ones marked). The roles load them: the dev follows them, the reviewer refuses
  what they forbid. A stack with no skill: say so; its rules go in the host `CLAUDE.md`.

- Integration branch: an existing `dev` or `develop` if there is one, else `main`
  (recommended for a solo project); offer to create `dev`.
- Check command: the one you found first, marked recommended. It must run without a human
  and fail on a failing test. Run it once before proposing it: on Windows commands run in
  `cmd`, where `./gradlew` is `gradlew`. A test that needs a device, an emulator or a probe
  stays out of it. A project with no code yet: the command the stack will use.
- Build command (`--build`), when building is a separate step the check does not do
  (`west build`, `cmake --build`, a firmware image): it runs before the check.
- CI: only if there is a remote; GitHub Actions or GitLab CI according to the remote.
  Recommended in the direct workflow, required in the features workflow (a feature merges
  only once its CI is green). Setup writes a file that installs the stack's toolchain and runs
  the install, build and check commands; the stack is guessed from the domain skills and the
  repository, or given (`--ci-stack python|stm32|zephyr|nrf|generic`). Show the file: a
  command that only works on Windows has to change for the CI's Linux. On GitLab, ask
  whether the instance's runners need a tag (`--ci-tags docker`); `agentic conformity` says
  so when no online runner would take the job.
- Autonomy level: 1 (recommended: you validate framing, human criteria and merges), 0, or 2.
- Several people with their own agents on this repository: the remote they share
  (`--shared-remote origin`). Claims are then pushed there, so two runners never take the same
  task: the integration branch must accept direct pushes (not protected to merge requests
  only). Alone: none. Two clones of the same repository on one machine count as two people.
- Colleagues who talk to the user's agents through issues assigned to them (GitHub only for
  now): `--issues github --issue-trusted <their logins, comma-separated>`. The runner drafts an
  answer to every issue assigned to the user, which the user approves in `/agentic:decide`
  before it is posted. Only the listed logins are answered. Alone, or no GitHub: none.
- Design documents (`--design <dir>`): worth it when the project joins components (firmware
  and app, a board, a mechanism, a protocol) or will live long; recommend `docs/design`. A
  demo, a tool, a single app: none.
- Show this project on the multi-project dashboard (`agentic board`): the remote to publish
  its state to (`--state-remote origin`), on its own `agentic/state` branch, and the hub it
  belongs to, `pro` or `perso` (`--hub <name>`): setup adds it to that hub's list, so it is on
  the dashboard at once. No remote: none.

- Names that must never leave the project (a client, a product, a codename): lessons sent
  to the plugin are refused when they contain one (`--private-names "A,B"`). None: skip.

When the project produces something to look at (a page, an app, a plot), a second short round:
the preview command, which renders it without a human (`--preview`), and the file or URL to
open (`--preview-open`). `/agentic:decide` shows every delivery waiting for a validation
through it, on one page. No such output yet: leave both empty; the PM sets them later.

## 3. Install

1. No commit yet: commit nothing of the user's; setup files will form the first commit.
2. Integration branch missing: create it from the current branch.
3. Run, on the integration branch:
   `agentic setup --integration <b> --check "<cmd>" --install "<cmd>" --ci <github|gitlab|none> --level <n>`
   plus `--preview "<cmd>" --preview-open <file>` and `--shared-remote <name>`, `--state-remote <name>`, `--issues github --issue-trusted <logins>`, `--skills <names>`, `--design <dir>`, `--hub <pro|perso>`, `--private-names "<a,b>"` when answered. Several views (a normal and
   a large data set): afterwards, make `preview_open` a list in `.claude/agentic.json`.
   Show its output. It never overwrites; a line saying a file exists is for the user to see.
4. `agentic index`.
5. Run the check command once and report the result. Red on an empty project is expected;
   say so instead of hiding it.
6. Stage exactly the paths setup printed, plus the index, and commit:
   "Install the agentic agent system".
7. `agentic install-cli --check`. Not OK: run `agentic install-cli`, once per machine. It
   puts `agentic` on the user's PATH, so `agentic run` works in any terminal. Relay its lines
   as printed: the full path works at once in any terminal, as does a terminal opened outside
   VS Code. Never tell the user to restart VS Code.
8. `claude plugin list --json`: no enabled entry whose `id` starts with `agentic@` means this
   session loaded the plugin with `--plugin-dir`, so a plain `claude` will not have it. Give
   the user the two commands that install it for good from where it is loaded now
   (`${CLAUDE_PLUGIN_ROOT}`): `claude plugin marketplace add <that folder>`, then
   `claude plugin install agentic@agentic`. A local folder is loaded in place: no copy to update.

## Features workflow

Ask it when the dashboard hub is `pro` or the remote is a team's: « Le dépôt suit une
convention d'équipe (intégration et `main` protégées, une issue et une merge request par
feature) ? ». Yes: `features` (recommended for pro), and in place of the matching steps above:
1. Forge: `glab auth status` (GitLab) or `gh auth status` (GitHub). Not logged in: give the
   login command and stop.
2. On the remote: the integration branch and `main` exist (`git ls-remote --heads <remote>`),
   and the integration branch is the default (`git ls-remote --symref <remote> HEAD`).
   Otherwise stop: creating, renaming, protecting branches and the default branch belong to
   the repository's maintainer (often a team script), never to agentic.
3. The model repository the team's projects follow, if there is one: ask its folder on this
   machine (in a clone of the team's template, the folder of this kind of project) →
   `--template <folder>`.
4. Setup: `--workflow features --forge <gitlab|github> --forge-remote <name> --integration
   <b> --template <folder>`, without `--ci`, `--shared-remote`, `--state-remote`. Setup writes
   only files git ignores, through `.git/info/exclude`, local to this clone: nothing to commit,
   so skip steps 3.1, 3.2 and 3.6. The CI file is versioned: it is a task of the conformity
   feature, which `agentic conformity` lists, with the forge setting that refuses a merge
   whose pipeline failed (the maintainer's).
5. `agentic conformity` (with a model) and setup's `tracked, to take out of git` line say what
   the repository lacks. Something listed: the next step is the conformity feature,
   `/agentic:pm mise en conformité`, which frames it; never create the feature here.

## Already set up

A newer plugin brings settings and files the project does not have yet. Never reinstall.
1. On the integration branch, with no uncommitted change: `agentic setup --dry-run`. Its lines
   list what it would add: new settings with their defaults (`update (+key, …)`), deny rules
   (`merge .claude/settings.json`), missing files.
2. Ask only about what is unset or new, in one round: empty `domain_skills` (propose from the
   stack); no `design_dir`; empty `private_names`; the project absent from both
   `agentic board list --hub pro` and `--hub perso` (the dashboard: remote and hub); a Python
   `install_command` without `.venv` (propose the venv one of section 1).
   A project in the direct workflow that must now follow a team convention: the checks of
   « Features workflow » steps 1 to 3, then `agentic setup --workflow features --forge …
   --forge-remote … --template …`: it copies the tasks and the log under `.claude/agentic/`,
   commits nothing, and lists what the conformity feature takes out of git.
3. Nothing listed and nothing to ask: say the project is up to date and stop. Otherwise
   `agentic setup` with only the options answered (`--skills`, `--design`, `--hub`,
   `--private-names`, `--install`…): it keeps every other setting. Show its output, stage
   exactly the paths it printed, and commit: "Update the agentic settings".
4. Then sections 3.7 and 3.8 (the command on the PATH, the plugin installed for good).

## End

Say what was installed in three lines, and what was not checked. Then:
`Suivant : /agentic:pm <ce que tu veux construire>`, or in the features workflow with something
to bring into line: `Suivant : /agentic:pm mise en conformité`.
