# Le cycle d'une tâche

## 1. La tâche

Un fichier par tâche dans le dossier des tâches du projet hôte (paramètre `tasks_dir`). Un index
est **généré** par script, jamais édité à la main. Les tâches livrées vont dans `done/`.

```markdown
---
id: TASK-014
title: Export a session to CSV
state: ready            # backlog | ready | in-progress | review | done | blocked
depends_on: [TASK-011]
blocked_on: []          # ids de la file de décisions (D1, V2, E1…)
branch:
---
## Contexte
Pourquoi cette tâche, en trois lignes. Lien vers la décision d'origine s'il y en a une.

## Critères d'acceptation
- [ ] AC1 — 10 000 lignes exportées en moins de 2 s · vérif : auto (`pytest -k large`)
- [ ] AC2 — les accents s'ouvrent correctement dans un tableur · vérif : auto (`pytest -k utf8`)
- [ ] AC3 — le bouton est dans le menu Session · vérif : humain

## Hors périmètre
- L'import CSV.

## Livré
(rempli à la clôture : commits, preuves de chaque critère, écarts)
```

### États

| État | Signifie | Qui l'y met |
|---|---|---|
| backlog | idée notée, pas encore cadrée | PM |
| ready | Definition of Ready remplie, critères gelés | PM, avec l'accord de l'utilisateur |
| in-progress | une session dev y travaille, sur sa branche | dev (ou runner) |
| review | vérification passée, revue en cours | dev |
| blocked | attend une entrée de la file de décisions (`blocked_on`) | dev, reviewer ou runner |
| done | mergée, clôturée, déplacée dans `done/` | clôture |

**Definition of Ready** : contexte, critères d'acceptation avec méthode de vérification, hors
périmètre, dépendances justifiées, aucune décision ouverte non signalée dans `blocked_on`.

**Definition of Done** (commune, centralisée, jamais recopiée dans les agents) : build et check
natif verts, tests verts, tous les critères prouvés, diff limité au périmètre, revue acceptée,
section « Livré » remplie.

## 2. Les critères d'acceptation

1. **Écrits avant le code**, et testables. « Marche bien » n'est pas un critère.
2. **Chacun déclare sa méthode** : `auto` (une commande), `mesure` (un chiffre et son seuil),
   `humain` (l'utilisateur constate).
3. **Le dev ne coche jamais ses propres critères.** Un `auto` est coché par le hook de
   vérification, un `mesure` par le reviewer au vu du chiffre, un `humain` par l'utilisateur.
4. **Pas de preuve, pas de validation.** La preuve est jointe dans « Livré ».
5. **Gelés à l'état ready.** Les changer ensuite est un changement de périmètre : retour au PM,
   accord de l'utilisateur.

Valide = tous les critères prouvés + Definition of Done.

## 3. Les circuits

| Circuit | Étapes | Quand |
|---|---|---|
| Fonctionnalité | Entrée → Cadrage → Code → Vérif → Revue → Merge → Clôture → Rétro | cas général |
| Correctif | Entrée → Cadrage court → Code → Vérif → Revue → Merge → Clôture | bug, une cause identifiée |
| Sans code | Entrée → Cadrage (`kind: sans-code`) → Preuve (PM) → Validation (utilisateur) → Clôture | vérifier une livraison, commander du matériel, répondre à quelqu'un |
| Décision | Discussion → l'utilisateur tranche → sortie | brainstorm, choix d'architecture |

Une décision a toujours une **sortie** : des tâches, une entrée au journal de décisions, ou
« pas d'action » écrit explicitement.

### Les étapes

- **Entrée** : une demande de l'utilisateur, une rétro, une issue.
- **Cadrage** : le PM explore le code via un subagent en lecture seule, pose ses questions à
  choix, écrit la tâche et ses critères. Fusionne les anciennes étapes « prête ? » et
  « conception » : une seule validation par l'utilisateur.
- **Code** : la branche d'abord (`feat|fix/<task-id>-<slug>` depuis la branche d'intégration),
  les tests d'abord quand c'est possible, petits commits, chemins explicites.
- **Vérif** : le hook `Stop` lance la commande de check du projet ; la session ne peut pas se
  terminer tant qu'elle échoue. Les critères `auto` verts sont cochés avec leur preuve.
- **Revue** : subagent reviewer, contexte neuf, lecture seule. Confronte chaque critère à sa
  preuve, vérifie la DoD, signale des erreurs et pas du style.
- **Merge** : selon le niveau d'autonomie. Tests relancés après merge.
- **Clôture** : section « Livré », fichier déplacé dans `done/`, index régénéré.
- **Rétro** : propose au plus une leçon, à placer dans le `CLAUDE.md` hôte ou une skill.
  L'utilisateur accepte ou refuse.

### Boucles bornées

- Revue refusée **deux fois** → la tâche passe `blocked`, une question `E…` part dans la file.
  Pas de troisième essai : deux refus pour la même raison signalent un désaccord sur le
  comportement attendu, pas un problème de code.
- Budget de tours ou de coût épuisé → même traitement, question dans la file.
- Une règle ou un hook qui bloque la tâche → le dire et laisser l'utilisateur trancher. Ne
  jamais contourner.

## 4. Les niveaux d'autonomie

| Niveau | L'utilisateur valide | Le reste se fait seul |
|---|---|---|
| 0 Assisté | cadrage, chaque étape, merge | rien |
| 1 Supervisé | cadrage, critères humains, merge | code, vérif, revue, clôture |
| 2 Autonome | cadrage, critères humains | code, vérif, revue, merge si tout est vert, clôture |

**Jamais seul, à aucun niveau** : release, livraison à un client, commande de fabrication,
dépense, toute action irréversible ou visible hors du dépôt.

Le niveau est un paramètre du projet hôte, surchargeable au lancement du runner.

## 5. La file de décisions

Un seul fichier (`<tasks_dir>/QUEUE.md`), une entrée par question.

```markdown
## D1 · Stockage : SQLite ou CSV journaliers ?
- débloque : TASK-004, TASK-005
- posée : 2026-03-02 09:08, par pm
- contexte : l'export filtre par période ; le tableau de bord relit l'historique.
- options :
  1. SQLite : requêtes par période simples, un seul fichier (recommandé)
  2. CSV journaliers : lisibles sans outil, mais une période = N fichiers
- réponse :
```

Préfixes : `D` décision de conception, `V` critère humain à constater, `E` escalade (boucle
bornée atteinte, budget épuisé, règle qui bloque).

- **Chaque question est autonome** : contexte, options, recommandation, ce qu'elle débloque.
  On doit pouvoir répondre sans ouvrir de tâche.
- **Une question ne bloque que les tâches qui la citent** dans `blocked_on`. Tout le reste avance.
- **On répond** avec `/agentic:decide` (questions à choix, triées par nombre de tâches
  débloquées, option « plus tard ») ou en remplissant `réponse :` à la main.
- **Une réponse a une trace** : reportée dans la tâche ; si c'est un choix d'architecture,
  inscrite au journal de décisions du projet.
- **Écrivains** : uniquement les processus qui tournent sur le dépôt principal (PM, decide,
  runner). Une session dans un worktree n'écrit jamais dans la file : elle termine en rendant
  sa question, le runner l'inscrit. Sinon la question resterait dans une copie que personne ne
  lit.

## 6. Le runner (niveaux 1 et 2)

Un script lancé dans un terminal à part (`agentic run`), indépendant de la session de
l'utilisateur.

Boucle (**construit** : `scripts/agentic_run.py`, tests `tests/test_runner.py`) :
1. Choisir une tâche `ready` conforme, dont les dépendances sont `done` et qu'aucune question
   en attente ne retient.
2. La prendre (`Start TASK-n` sur l'intégration), créer sa branche et son worktree
   `.claude/worktrees/<id>` ; lancer `claude -p --permission-mode auto --permission-prompts none
   --output-format stream-json --max-turns N --max-budget-usd X` avec la skill dev en « mode
   runner ».
3. Lire la dernière ligne de la session : `AGENTIC-RESULT: delivered | blocked | failed`.
4. **Livrée** : le runner contrôle lui-même (revue acceptée, `agentic verify` vert, critères
   `mesure` jugés). Puis une question `V` par livraison : critères `humain` à observer, et le
   merge en dessous du niveau 2. Oui → il coche, merge, relance build et check sur le merge,
   clôt la tâche, retire le worktree et la branche. Non → la remarque repart au dev.
   Pour valider, l'utilisateur **voit tout d'un coup** : `agentic preview` merge toutes les
   livraisons en attente dans un worktree jetable (`_preview`), lance `preview_command` (un
   paramètre du projet). Tout tient dans **une seule page de validation, dans un seul onglet** :
   un onglet de page par vue (`preview_open` peut en lister plusieurs, par exemple une fixture
   normale et une grande), les questions en marge. Un petit serveur local la sert
   (`agentic serve`, détaché, il s'arrête seul quand plus rien ne le consulte) ; un onglet déjà
   ouvert se recharge à chaque nouvel aperçu, aucune fenêtre ne s'ajoute. Une branche en
   conflit avec les autres est montrée à part, ce qui annonce le conflit de merge. Chaque
   critère `humain` porte une ligne « à regarder », écrite par le dev dans Livré.
   **Bloquée** → question `D` avec les options du dev ; la réponse est écrite dans la Contexte
   de la tâche, sur sa branche, et la session reprend. **Échec** → question `E` : relancer ou
   reprendre la main.
5. Recommencer, jusqu'à `--parallel` sessions en même temps. Après `--max-sessions` sessions
   **de suite sans progrès**, il demande avant de relancer. Un progrès, c'est une livraison
   qui passe ses contrôles, ou une réponse de l'utilisateur : reprendre après un refus ou un
   conflit n'est pas tourner en rond. La réponse de l'utilisateur (validation, relance) est
   transmise mot pour mot à la session suivante.
   Une session qui épuise ses tours ou son budget en plein travail n'est pas un échec : une
   nouvelle session reprend où elle s'est arrêtée, sans question ; un commit ou une modification
   sur la branche compte comme un progrès. Au-delà de `runner_budget.task_max_usd` (15 $ par
   défaut) dépensés sur une tâche, le runner demande une fois avant de continuer.
   Tout ce qu'une session lance (serveur de test, watcher) s'arrête avec elle : la session tourne
   dans un job Windows, ou un groupe de processus ailleurs, que le runner tue à sa fin. Sinon un
   reste garde un port, verrouille le worktree, ou tient ouverte la sortie de la session.
6. Un worktree neuf n'a pas les dépendances : `install_command` (`npm ci`…) est lancée à la
   création du worktree d'une tâche, avant les tests d'un merge et avant l'aperçu.

Le runner seul écrit sur l'intégration après la prise, depuis son propre worktree détaché
(`.claude/worktrees/_integration`), et publie par avance rapide : le checkout de l'utilisateur
avance comme un `git pull`, jamais remis à zéro. Un changement local qui serait écrasé retarde
la publication ; le runner le dit et réessaie. La branche de tâche n'est jamais modifiée sur
l'intégration après la prise, ce qui évite les conflits sur le fichier de tâche : la question
porte le lien (`débloque : TASK-n`), et l'index comme l'export le lisent.

Quand plus rien n'est faisable sans l'utilisateur, le runner **le dit** (avec un bip), liste
les questions en attente et **regarde la branche d'intégration** toutes les `--poll` secondes :
une réponse commitée par `/agentic:decide` ou une nouvelle tâche `ready` repart sans relance.

État propre au runner, dans `<git common dir>/agentic/runner/` (non versionné, hors des
worktrees) : `state.json` (statut, sessions, coût par tâche), `events.jsonl` (flux en direct :
outils lancés, questions, merges, pour le tableau de bord) et `logs/` (une session par
fichier, sortie `stream-json` brute). `agentic export` en donne l'état et le chemin du flux.

Pas encore : pousser les branches vers le remote, notification système, lancement depuis une
session (`/agentic:run`, question ouverte 7).

## 7. Travailler pendant que le runner tourne

L'utilisateur peut brainstormer avec le PM dans sa session pendant que le runner code ailleurs.

- Au démarrage, le hook `SessionStart` affiche ce qui tourne et la file en attente.
- Un brainstorm n'écrit rien tant que l'utilisateur ne l'a pas demandé (circuit Décision).
- Ce que le PM peut toucher dépend de l'état :

| État | Le PM peut |
|---|---|
| backlog | tout : créer, modifier, supprimer |
| ready, pas encore prise | modifier avec accord ; le runner prend la nouvelle version |
| in-progress, review | rien directement ; proposer de l'arrêter, le runner la met en `blocked`, le PM la corrige, elle repart |
| done | rien ; une correction devient une nouvelle tâche |

- Le PM écrit sur la branche d'intégration **uniquement** dans le dossier des tâches : seule
  exception au hook « la branche d'abord ».

## 8. Ne pas avoir à retenir les commandes

- Chaque étape se termine en donnant **la commande suivante à taper** (relais explicite).
- `/agentic:help` liste les commandes et dit laquelle sert maintenant, d'après l'état du
  projet (file en attente, tâche en cours, tâche prête).
- Le hook `SessionStart` termine l'état du projet par la même ligne « Maintenant : … ».
- Décrire ce qu'on veut suffit : les skills se déclenchent sur leur description.

## 9. Traçabilité

| Trace | Contient | Où |
|---|---|---|
| Tâche | quoi, critères, preuves, livré | `<tasks_dir>/TASK-*.md` |
| File de décisions | ce qui attend l'utilisateur | `<tasks_dir>/QUEUE.md` |
| Journal de décisions | contexte, alternatives, justification, réversibilité ; le plus récent en haut | paramètre du projet hôte |
| Retours de revue | symptôme, cause, correctif, critère de validation | dans la tâche, section revue |
| Commits | quoi et pourquoi, une modification logique chacun | git |
