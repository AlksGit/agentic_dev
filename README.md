# agentic

Un système d'agents pour Claude Code, livré comme plugin : un PM qui cadre et découpe en tâches
avec critères d'acceptation, un dev qui code sur sa branche, une revue indépendante, une file
de décisions qui regroupe tout ce qui t'attend, un runner qui enchaîne les tâches prêtes, et des
hooks qui empêchent le git destructif.

État : **en construction**. Disponible : `/agentic:help`, `/agentic:init`, `/agentic:pm`, `/agentic:dev` avec le subagent
`reviewer`, `/agentic:decide`,
les hooks `guard_git`, `branch_first` et `verify_on_stop`, et la commande `agentic`
(`agentic help`). Le reste est
décrit dans [docs/design/](docs/design/README.md).

## Installer dans un projet

Une fois par poste (il faut un accès git à ce dépôt : `gh auth login` ou clé SSH) :

```
/plugin marketplace add AlksGit/agentic_dev
```

Dans le projet :

```
claude plugin install agentic@agentic --scope project
```

puis, dans `claude` : `/agentic:init` pour un projet sans système d'agents, ou
`/agentic:migrate` pour remplacer un système existant (à venir).

Chaque nouveau clone du projet refait `claude plugin install` une fois.

`/agentic:init` installe aussi, une fois par machine, la commande `agentic` dans
`~/.local/bin` (ajouté au PATH utilisateur sous Windows ; ligne à ajouter au profil du shell
sous Linux, affichée). Elle retrouve le plugin à chaque lancement : une mise à jour ne la
casse pas. À la main : `agentic install-cli`, ou depuis un clone
`python <clone>/scripts/agentic.py install-cli`.

## Utiliser un clone de ce dépôt

Une fois par poste, installer le plugin depuis le clone, pour soi (portée utilisateur) :

```
claude plugin marketplace add <chemin-du-clone>/agentic_dev
claude plugin install agentic@agentic
```

Un simple `claude` le charge alors dans tous les projets, **sur place** depuis le clone : une
modification du plugin est prise au lancement suivant (ou par `/reload-plugins`), sans
réinstaller. Puis `/agentic:init` dans le projet. Pour un essai d'une session seulement :
`claude --plugin-dir <chemin-du-clone>/agentic_dev`. Dans ces deux modes, `setup` ne déclare pas
la marketplace dans le projet, pour ne pas charger le plugin deux fois.

## Les commandes

Pas besoin de les retenir : `/agentic:help` les liste et dit laquelle sert maintenant.

| Commande | Pour |
|---|---|
| `/agentic:init`, `/agentic:migrate` | installer, remplacer un ancien système |
| `/agentic:pm` | cadrer, brainstormer, découper |
| `/agentic:dev TASK-n` | coder une tâche |
| `/agentic:decide` | répondre à la file de décisions |
| `/agentic:status` | où on en est |
| `/agentic:orchestrator` | travail sans code |
| `/agentic:retro`, `/agentic:lesson` | tirer et remonter une leçon |
| `agentic run` (second terminal) | enchaîner les tâches prêtes |

## Ce que fait `guard_git`

Sur chaque commande Bash ou PowerShell :
- **bloque** `reset`, `clean`, `rebase`, `checkout --`/`.`, `restore` hors `--staged`,
  suppression de branche, `stash drop/clear`, tout force-push, `add -A/-u/.`, `commit -a`,
  `git -C` ;
- **te demande** avant un push ou un merge vers la branche d'intégration (lue dans
  `.claude/agentic.json`, par défaut `main` ou `master`).

C'est un filet, pas un bac à sable : les `permissions.deny` de `templates/settings.json` en
sont la seconde couche.

## Développer le plugin

```
python -m unittest discover -s tests -v
claude plugin validate .
```

Pour l'essayer sans publier : `/plugin marketplace add ./` depuis un clone local.
