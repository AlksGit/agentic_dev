---
name: lesson
description: Sends a generic lesson learned in this project to the agentic plugin's repository, as a GitHub issue, after an anonymity check and the user's go. Use when a retro found a lesson true for every project, or when the user says "remonte cette leçon", "il faudrait que le système sache ça".
argument-hint: "[the lesson, or nothing to take the retro's]"
---

# Remonter une leçon

Answer in French. The issue leaves the project for another repository, maybe another
organisation's: anonymity is a rule, not a courtesy. In doubt, the lesson stays in the project.

1. **Generic?** True outside this project, with another product, client or board. If it
   needs this project's names to make sense, it belongs to the host `CLAUDE.md`: say so, stop.
2. **Draft**, in a file outside the repository (the session's scratch folder):
   - `### Constat` : what happened, with invented names (`la carte A`, `un capteur`, `TASK-n`);
   - `### Règle proposée` : the rule, imperative, one line, and its reason;
   - `### Où` : the skill or hook it belongs to (`dev`, `pm`, `reviewer`, `runner`, a domain
     skill), or `socle`.
   No paths, no names of the project, the client, a part, a colleague; no code copied from
   the project.
3. **Check**: `agentic lesson check <file>`. It refuses the project's folder and remote names,
   `private_names` from `.claude/agentic.json`, e-mails and paths. Refused: rewrite what it
   lists, check again. Never work around it.
4. **Go**: show the title and the full text, then AskUserQuestion `envoyer` / `modifier` /
   `garder dans le projet`. Only an explicit `envoyer` sends.
5. **Send**: `agentic lesson send <file> --title "<title>" --skill <where>`. It checks again,
   then opens the issue in the plugin's repository with the labels `lesson` and `skill:<where>`.
   `gh` missing or not logged in: give `gh auth login`, stop.
6. One line: the issue's link. The lesson reaches the other projects only once it is built
   into a release: the issue is a proposal.
