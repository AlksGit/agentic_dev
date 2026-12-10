# Tableau de bord multi-projets

Un seul tableau de bord pour tous les projets d'un même monde, avec un sélecteur de projet.
Le tableau de bord lui-même se construit dans son propre dépôt ; ce document fixe ce que le
système d'agents lui fournit et comment les données voyagent.

## 1. Deux hubs, jamais mélangés

| Hub | Projets | Transport | État |
|---|---|---|---|
| Pro | dépôts du serveur git du travail | git (§3) | **à construire en premier** |
| Perso | dépôts personnels, NAS à la maison | dossier partagé sur le NAS, ou petit serveur sur le NAS | plus tard |

Rien d'un projet pro ne passe par un stockage perso, et inversement : titres de tâches,
questions et extraits de commandes sont des informations du projet. Le même tableau de bord
sert les deux ; le hub se choisit au lancement.

## 2. Ce que le tableau de bord lit

Uniquement deux formats, quel que soit le transport :
- l'état : le JSON de `agentic export` (contrat versionné, D-019), qui porte aussi l'état du
  runner ;
- l'activité : les lignes de `events.jsonl` du runner (outils lancés, questions, merges).

Il ne lit jamais les fichiers Markdown des tâches. Changer de transport ne le touche pas.

## 3. Transport pro : une branche d'état par projet

- Chaque projet publie une branche `agentic/state`, orpheline, faite d'**un seul commit
  remplacé** à chaque mise à jour : `state.json` (l'export) et `events.jsonl` (les derniers
  événements, bornés). Aucun historique qui s'accumule, rien sur la branche d'intégration.
- **Qui publie** : le runner, aux moments qui comptent (tâche prise, session lancée ou finie,
  question posée, merge) et au plus une fois par minute pendant une session, avec le dernier
  outil lancé ; les skills `pm`, `decide` et `dev` en fin d'étape, pour que le travail fait à
  la main apparaisse aussi.
- La publication est faite par un script, pas par l'agent : `guard_git` interdit le
  force-push aux sessions, et une branche d'état n'a pas à passer par lui. Elle ne touche ni
  le checkout de l'utilisateur ni l'intégration (plomberie git : `commit-tree` puis push de la
  ref).
- **Qui lit** : `agentic board`, un petit serveur Python local. Il lit la liste des projets
  du hub (une URL de dépôt par ligne, dans un fichier de config de l'utilisateur, hors de tout
  dépôt), fait un `git fetch` de `agentic/state` pour chacun dans un cache local, et sert le
  tableau de bord. Il réutilise les identifiants git déjà configurés : pas de jeton d'API à
  créer, et il passe partout où passe un `git pull`.
- Rafraîchissement : toutes les 30 à 60 s.

## 4. Le direct

- **Projet d'une autre machine** : moins d'une minute de retard, au rythme des publications.
  On voit l'avancement, les questions, les merges et le dernier outil, pas chaque outil.
- **Projet de la machine où tourne le tableau de bord** : vrai direct. `agentic board` lit
  aussi `events.jsonl` du clone local quand il le connaît, outil par outil.

## 5. Le sélecteur

Liste les projets du hub avec : nom, machine qui a publié en dernier, heure de la dernière
publication, compteurs (en cours, questions en attente), et un signe quand le runner tourne.
Un projet silencieux depuis longtemps est grisé, pas caché.

## 6. À construire, dans l'ordre

1. ~~`agentic publish` : écrit et pousse `agentic/state` (tests sur un remote local).~~ Construit.
2. ~~Appels de `publish` depuis le runner et en fin de skill.~~ Construit.
3. ~~`agentic board` : liste des projets, fetch, service des JSON au tableau de bord.~~ Construit.
4. Côté dépôt du tableau de bord : le sélecteur et la lecture via `agentic board`.
5. Plus tard : hub perso sur le NAS ; essai complet sur la machine Linux.

## 7. Tel que construit

- **Publier** : `state_remote` (paramètre du projet) nomme le remote ; vide, `agentic publish`
  ne fait rien, si bien que les skills `pm`, `decide` et `dev` l'appellent en fin d'étape sans
  condition. `state.json` porte en plus `published` : `at`, `by` (`user.name` de git), `machine`.
  Le push est un remplacement avec bail (`--force-with-lease` sur la valeur lue juste avant) ;
  la référence locale est `refs/agentic/state`, hors de la liste des branches.
- **Mode `features` (D-038)** : rien n'est publié, les fichiers d'agents ne vont jamais sur le
  dépôt de l'équipe ; le tableau de bord lit le clone local, et les collègues suivent les
  issues. L'export porte `workflow` et `features` : par feature, `issue`, `title`, `branch`,
  `state` (`open`, `finishing`, `mr`, `merged`), `small`, `interface`, `issue_url`, `mr`,
  `mr_url`, `issue_up_to_date`, `tasks` (ids) et `done` ; chaque tâche porte `feature`.
  Ajouts au contrat v1.
- **Le runner** publie après chaque événement qui compte (prise, début et fin de session,
  question, réponse, merge, attente, arrêt) et une fois par minute pendant une session.
- **Les hubs** : un fichier par hub, `hubs/<hub>.txt`, dans le dossier de config de
  l'utilisateur (`%APPDATA%gentic` sous Windows, `~/.config/agentic` ailleurs,
  `AGENTIC_CONFIG_DIR` pour forcer). Une ligne : `<url git> [<clone local>]`.
  `agentic board add <url | dossier du clone> [--hub pro]` ; un dossier donne l'URL de son
  remote et devient le clone local. Le hub par défaut est `pro`.
- **Le serveur** : `agentic board [--hub pro] [--port 8770] [--refresh 45] [--ui DOSSIER] [--open]`.
  Cache des branches d'état : `%LOCALAPPDATA%genticoard` ou `~/.cache/agentic/board`.
  Un projet avec un clone local sur la machine est lu en direct (fichiers de tâches et
  `events.jsonl`), les autres depuis leur branche d'état.
- **L'API**, pour le dépôt du tableau de bord :
  - `GET /api/projects` : une ligne par projet (`id`, `name`, `url`, `source` local ou remote,
    `counts`, `pending`, `published`, `runner.running`, `runner.last_event`, `error`) ;
  - `GET /api/projects/<id>/state` : l'export (contrat v1) ;
  - `GET /api/projects/<id>/events?n=100` : les derniers événements du runner.
- **Même origine, pas de CORS** : seul 127.0.0.1 écoute, et une page d'un autre site ne peut
  pas lire les données. Le tableau de bord est donc servi par `agentic board` lui-même
  (`--ui <dossier de son build>`). Sans `--ui`, il prend le build rangé dans le dossier de
  données de l'utilisateur (`%LOCALAPPDATA%genticoard-ui`, `~/.local/share/agentic/board-ui`),
  s'il y en a un ; sinon, une simple liste des projets.
