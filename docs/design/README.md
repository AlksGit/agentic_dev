# Design du système d'agents

État : **proposition**, rien n'est encore construit. Ce dossier décrit ce qu'on veut construire,
pas ce qui existe.

| Fichier | Contenu |
|---|---|
| [workflow.md](workflow.md) | Le cycle d'une tâche : circuits, étapes, critères d'acceptation, niveaux d'autonomie, file de décisions, runner, travail en parallèle |
| [architecture.md](architecture.md) | Comment c'est construit : plugin Claude Code, skills, subagents, hooks, permissions, installation dans un projet hôte |
| [distribution.md](distribution.md) | Installer dans un projet neuf ou migrer un projet existant, mise à jour, remonter une leçon, CI |
| [board.md](board.md) | Tableau de bord multi-projets : hubs pro et perso, branche d'état, `agentic board`, sélecteur |
| [collaboration.md](collaboration.md) | Plusieurs personnes sur un projet : prise de tâche partagée, conversations par issues attribuées |
| [skills-catalog.md](skills-catalog.md) | Les skills de savoir-faire tirées des spécialistes et de tes préférences |
| [decisions.md](decisions.md) | Journal des choix structurants, le plus récent en haut |
| [open-questions.md](open-questions.md) | Ce que la doc officielle ne tranche pas, à vérifier avant de construire |

Une illustration interactive du cycle (diagramme et deux simulations dans le terminal) a été
publiée comme artefact privé pendant la conception ; ce dossier fait foi en cas d'écart.

## En une page

- **Une tâche = un fichier**, avec des critères d'acceptation écrits avant le code, testables,
  chacun avec sa méthode de vérification. Une tâche est valide quand tous ses critères sont
  prouvés et que la Definition of Done commune est remplie.
- **Quatre circuits** : fonctionnalité, correctif, travail sans code, décision.
- **Trois niveaux d'autonomie** : l'utilisateur choisit où il intervient. Certaines actions ne
  se font jamais seules (release, livraison client, commande, argent, irréversible).
- **Pas de plan mode** : l'utilisateur reste en mode auto ; l'exploration se fait par un
  subagent en lecture seule, la validation par une question.
- **Un runner** enchaîne les tâches prêtes, une session `claude -p` par tâche dans son
  worktree. Ce qui demande l'utilisateur va dans une **file de décisions** ; seules les tâches
  qui en dépendent attendent.
- **Les règles qu'on peut faire appliquer le sont** : `permissions.deny` et hooks, pas de la
  prose.
- **Livré comme un plugin Claude Code**, paramétré par le `CLAUDE.md` du projet hôte.
