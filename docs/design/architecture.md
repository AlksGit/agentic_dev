# Architecture

## 1. Forme : un plugin Claude Code

Le système est livré comme un **plugin** (nom provisoire `agentic`), installé depuis une
marketplace locale et activé projet par projet (`enabledPlugins`). Les commandes sont
préfixées : `/agentic:pm`, `/agentic:dev`…

Ce qu'un plugin **ne peut pas** livrer, et comment on compense :

| Manque | Compensation |
|---|---|
| `permissions` | `/agentic:init` écrit les `permissions.deny` dans `.claude/settings.json` du projet hôte |
| `CLAUDE.md` | `/agentic:init` écrit `.claude/agentic.json` (paramètres lus par les hooks et le runner) et ajoute au `CLAUDE.md` hôte une ligne qui y renvoie |
| `hooks`, `permissionMode` dans les agents du plugin | les hooks sont au niveau du plugin (`hooks/hooks.json`) ou dans les skills |

## 2. Disposition proposée

```
.claude-plugin/
  plugin.json            # nom, version, userConfig
  marketplace.json
skills/
  pm/SKILL.md            # cadrage, découpage, critères, brainstorm
  dev/SKILL.md           # la branche d'abord, tests d'abord, self-review
  decide/SKILL.md        # dépiler la file de décisions
  help/SKILL.md          # aide-mémoire des commandes, et laquelle sert maintenant
  status/SKILL.md        # où on en est : montre `agentic status` (haiku)
  init/SKILL.md          # installer dans un projet hôte
  migrate/SKILL.md       # remplacer un système d'agents existant
  lesson/SKILL.md        # remonter une leçon générique en issue
  retro/SKILL.md
  task-format/           # référence : modèle de tâche, DoR, DoD, règles des critères
  <domaine>/             # savoir-faire, voir skills-catalog.md
agents/
  reviewer.md            # lecture seule, contexte neuf
hooks/
  hooks.json
bin/
  agentic                # sur le PATH des commandes de Claude seulement
scripts/
  agentic_launcher.py    # copié par `agentic install-cli` dans ~/.local/bin : la commande
                         # `agentic` de tout terminal, qui retrouve le plugin à chaque lancement
  guards/                # scripts des hooks, avec leurs tests
templates/
  claude-md-block.md     # paramètres à ajouter au CLAUDE.md hôte
  settings.json          # permissions.deny
  task.md, queue.md, decision.md
```

À confirmer : langage des scripts (voir open-questions.md).

## 3. Skill ou subagent

Règle : **skill par défaut**, subagent seulement quand l'isolement rapporte quelque chose.

| Rôle | Forme | Pourquoi |
|---|---|---|
| PM | skill | interactif : pose des questions, ce qu'un subagent ne peut pas |
| Dev | skill | interactif au niveau 0-1 ; dans le runner, chargé par la session `claude -p` |
| Decide | skill | dialogue de questions à choix |
| Reviewer | subagent | contexte neuf (n'a pas vu le code s'écrire), outils en lecture seule |
| Status | skill (`haiku`) + `agentic status` | l'état se calcule sans modèle ; la skill le montre (D-029) |
| Exploration au cadrage | subagent (`Explore` intégré) | lecture seule, ne rapporte que la conclusion |
| Spécialistes (méca, hard) | skill dev + skill de domaine | le rôle reste court, le savoir est chargé à la demande |

Le modèle est fixé par le frontmatter (`model:`), jamais dans la prose.

Pas de plan mode : l'utilisateur travaille en mode auto. Le rôle « explorer sans écrire » est
tenu par le subagent en lecture seule, la validation par une question à choix.

## 4. Faire appliquer les règles

### `permissions.deny` (tient dans tous les modes)

`git reset`, `git clean`, `git checkout --`, `git branch -D` (`-d`, qui ne supprime qu'une branche mergée, est permis), `git stash drop`,
`git push --force` et `-f`, `git rebase`, push vers la branche d'intégration.

### Hooks

| Hook | Événement | Effet |
|---|---|---|
| `session_status` | SessionStart | dans un projet agentic, hors sessions du runner : `agentic status` dans le contexte de Claude et, au début ou à la reprise, affiché à l'utilisateur ; les sections du `CHANGELOG` parues depuis la dernière session du projet. **Construit** |
| `guard_git` | PreToolUse `Bash\|PowerShell` | dans un projet agentic seulement (`.claude/agentic.json`) : bloque git destructif, `git add -A` / `.`, `commit -a`, `git -C` ; demande (`ask`) avant push ou merge vers l'intégration. **Construit**, avec ses tests |
| `branch_first` | PreToolUse `Edit\|Write\|MultiEdit\|NotebookEdit` | bloque l'écriture sur la branche d'intégration, sauf dans `tasks_dir` et `decisions_log`. **Construit** |
| `verify_on_stop` | Stop | sur une branche de tâche en revue : relance `agentic verify` si le code a changé depuis la dernière vérification verte, et bloque la fin si elle échoue. **Construit** |

Chaque hook passe par `sh hooks/run <script>.py`, qui prend `python` sous Windows et `python3`
ailleurs (D-032). Un hook bloque en sortant avec le code 2 et un message qui dit **quoi faire à la place**.
Chaque script de hook a ses tests.

Le hook `Stop` est neutralisé par Claude Code après 8 blocages consécutifs : le runner traite
ce cas comme un échec et escalade.

## 5. Paramètres du projet hôte

Dans `.claude/agentic.json` du projet hôte, versionné (modèle : `templates/agentic.json`).
Un fichier plutôt que le `CLAUDE.md` : les hooks et le runner doivent le lire sans interpréter
de la prose. `userConfig` ne convient pas : ses valeurs sont rangées dans les réglages de
l'utilisateur, pas du projet.

| Paramètre | Exemple inventé |
|---|---|
| `integration_branch` | `dev` |
| `tasks_dir` | `tasks/` |
| `decisions_log` | `docs/decisions.md` |
| `check_command` | `pytest -q` |
| `build_command` | `make` |
| `delivery_language` | `fr` |
| `autonomy_level` | `1` |
| `runner_budget` | 40 tours, 3 $ par tâche |
| `private_names` | noms à ne jamais laisser sortir du projet (leçons remontées) |
| `domain_skills` | skills de savoir-faire du projet (`django-web`, `embedded-stm32`…) : le dev les suit, le PM pose leurs questions « Demander », le relecteur refuse leur liste « Refus automatique » |
| `design_dir` | vide par défaut ; un dossier pour les documents de design (`brouillon → validé → tel que construit`, `verified_against`) : le PM les écrit quand le travail joint des composants, le relecteur refuse un diff qui contredit un document validé (D-035) |
| `exclusive_checks` | `true` par défaut : une seule vérification à la fois par projet, tous worktrees confondus (verrou dans le dossier git commun) |
| `workflow` | `direct` par défaut ; `features` : l'intégration ne bouge que par merge request, une par feature, et les fichiers agentic restent hors de git (D-038) |
| `forge`, `forge_remote` | `gitlab` ou `github`, et le remote où vivent issues et merge requests ; vides : déduits du remote |
| `feature_branch` | `feature/{issue}-{slug}` |
| `conformity_template` | vide par défaut ; le dossier du dépôt modèle que le projet suit : `agentic conformity` en liste les écarts (D-039) |
| `ci_required` | `true` par défaut ; en mode `features`, `agentic feature merge` attend un pipeline vert sur le commit vérifié (D-041) |
| `last_task_number` | absent par défaut ; le plus grand numéro utilisé par l'ancien système : les nouvelles tâches commencent après (D-043) |
| `ci_tags` | vide par défaut ; les tags du job de CI GitLab, quand les runners de l'instance ne prennent que des jobs tagués |

En mode `features`, ce fichier, les tâches et la file ne sont pas versionnés : ils vivent dans
le checkout principal, et les worktrees les y lisent.

## 6. Installation et mise à jour

Voir [distribution.md](distribution.md). `/agentic:init` est une skill : la doc ne prévoit
aucun mécanisme de plugin pour copier des fichiers dans le projet hôte.

## 7. Outils intégrés à réutiliser plutôt qu'à réécrire

`/code-review` (avec la consigne « pas de style »), `/verify`, `/batch`, `claude plugin eval`
pour tester les skills, `/skill-doctor`.
