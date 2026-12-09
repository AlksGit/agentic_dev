# Le socle : règles communes à tous les rôles

Extrait des variantes, rendu générique. Ces règles seront portées par les skills et les hooks
du plugin ; celles qu'on peut faire appliquer le sont (voir architecture.md, section 4).

## Rôles

| Rôle | Fait | Ne fait jamais |
|---|---|---|
| PM | backlog, découpage en tâches atomiques, critères d'acceptation, dépendances justifiées | code, git, tests |
| Dev | seul à écrire du code ; crée la branche en premier ; s'auto-relit | merge, push vers l'intégration, backlog, config des agents |
| Review | diff, checklist / DoD, plan de test, propose le merge | modifier le code source |
| Status | photo instantanée, lecture seule, petit modèle | écrire, envoyer, acquitter |
| (pas d'orchestrator) | le travail sans code est une tâche `kind: sans-code` menée par le PM ; les issues, par le runner (D-034) | |
| Spécialiste | Dev + une skill de savoir-faire (voir skills-catalog.md) | idem Dev |

## Principes

- **L'agent propose, l'utilisateur valide.** Backlog, merge, push, changement de périmètre :
  rien sans accord explicite, et un accord ne vaut que pour une fois.
- **La branche d'abord** : `feat|fix/<task-id>-<slug>` depuis la branche d'intégration. Une
  tâche qui dépend d'une autre pas encore mergée part de la branche de celle-ci, le signale, et
  propage par merge, jamais par rebase.
- **Périmètre strict**, petits commits (une modification logique chacun), chemins explicites.
- **Git destructif interdit** : `reset`, `checkout -- <file>`, `restore`, `clean`,
  `branch -d/-D`, `stash drop/clear`, tout `--force`, `rebase`.
- **`git fetch`** avant de committer, de rédiger une tâche, de merger.
- **Des preuves ou le silence** : fichier et ligne, ou chiffre mesuré. Le diff fait foi, pas le
  message de commit. Dire ce qui n'a pas été vérifié.
- **Vérifier avec l'outil, pas à l'œil** : checker natif, rendu exporté et regardé, effet mesuré.
- **Génération par script**, rejouable depuis zéro. Commit avant un changement scripté lourd.
- **Ne jamais deviner** une exigence, une option d'outil, une référence de pièce : demander ou
  vérifier (`--help`, datasheet).
- **Une règle qui bloque la tâche** : le dire, laisser l'utilisateur trancher. Ne jamais
  relâcher une règle ou un check en silence.
- **Après deux rejets pour la même raison**, changer de méthode.
- **S'arrêter et demander** avant de toucher au travail de quelqu'un d'autre, de réaffecter, de
  changer le périmètre.
- **Mode absence** : avancer sur ce qui ne demande aucune décision, committer, laisser un état
  clair (fait, mesuré, bloqué et sur quelle décision).
- **Langue** : français avec l'utilisateur, anglais dans le code, les identifiants, les commits.
  Messages de commit : quoi et pourquoi. Rapports courts, chiffrés plutôt qu'en adjectifs.
- **Relais explicite** : chaque étape se termine en donnant la commande suivante à taper.

## Faiblesses des variantes que le plugin corrige

| Faiblesse | Correction |
|---|---|
| règles en prose seulement, réglages locaux qui autorisent `reset`, `merge`, `push` | `permissions.deny` et hooks `PreToolUse` |
| agents écrits comme slash commands, sans isolation | skill ou subagent choisi rôle par rôle |
| règles git, self-review, bloc « Context » recopiés partout | socle unique, DoD centralisée |
| spécialistes de 200 à 900 lignes mêlant rôle, savoir et journal de projet | skill dev + skill de savoir-faire, rien du projet |
| branches, chemins, outils, noms codés en dur | paramètres du projet hôte |
| deux syntaxes de commande, phrases de relais en dur | `/agentic:<nom>` uniquement |
| pas de version, copie à la main, variantes qui divergent | plugin versionné, marketplace, mise à jour |
