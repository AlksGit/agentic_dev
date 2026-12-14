---
name: help
description: Lists the agentic commands and says which one fits now. Use when the user asks what the commands are, what to type next, how the agent system works, or seems lost ("c'est quoi déjà la commande", "je fais quoi maintenant").
---

# Aide-mémoire agentic

Answer in French. Show this table, then the "Maintenant" line.

| Tu veux… | Tape |
|---|---|
| installer le système dans ce projet | `/agentic:init` |
| remplacer l'ancien système d'agents du projet | `/agentic:migrate` |
| une idée, cadrer, brainstormer, découper en tâches | `/agentic:pm <ton idée>` |
| coder une tâche avec moi | `/agentic:dev TASK-<n>` |
| répondre aux questions en attente | `/agentic:decide`, ou les boutons du tableau de bord (`agentic board`) pour un projet cloné sur la machine |
| savoir où on en est | `/agentic:status` |
| un travail sans code (vérifier une livraison, commander, répondre) | `/agentic:pm` (tâche sans code) |
| tirer la leçon d'une tâche finie | `/agentic:retro` |
| envoyer une leçon générique au dépôt du système | `/agentic:lesson` |
| revoir cette liste | `/agentic:help` |
| (mode features) livrer une feature finie par merge request | `/agentic:dev` puis « livre la feature <n> » |
| (mode features) mettre le dépôt au modèle de l'équipe | `/agentic:pm mise en conformité` (`agentic conformity` liste les écarts) |

Pour enchaîner les tâches prêtes sans toi, dans un second terminal : `agentic run`. It stops
when only the user can unblock the work and says which questions wait. Run
`agentic run --how` first and show the lines it prints: when the command is not installed on
this machine yet, they say so and give the one-time `agentic install-cli`.

Rappelle aussi : pas besoin de retenir les commandes. Décrire ce qu'on veut suffit, et chaque
étape se termine en donnant la commande suivante. `/agentic:` puis Tab liste tout.

## Maintenant

If `.claude/agentic.json` exists, read `tasks_dir` from it, then look at that folder:
- unanswered entries in `QUEUE.md` → suggest `/agentic:decide` and say how many;
- a task `in-progress` on the current branch → `/agentic:dev <id>`;
- several tasks `ready` → the runner (`agentic run --how`); one → `/agentic:dev <id>`. With
  `workflow: features` the runner also prepares each finished feature's merge request and
  asks before merging it (an `M` question);
- `workflow: features`, no runner, and a feature whose tasks are all done (`agentic feature
  list`) → `/agentic:dev`, to deliver it;
- otherwise → `/agentic:pm`.

If the file does not exist → `/agentic:init`.

End with exactly one line: `Maintenant : <commande> — <raison en une phrase>`.
Read only; never write a file from this skill.
