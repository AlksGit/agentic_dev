# Distribution, installation, mise à jour, retour d'expérience

Faits tirés de la doc officielle (pages plugins/install, host-marketplace, loading, org,
components, manifest-reference, hooks, github-actions, gitlab-ci-cd), lue le 2026-12-07.

## 1. Ce dépôt est la marketplace

Le dépôt contient le plugin et son `.claude-plugin/marketplace.json`. Un projet hôte ne le
**clone pas** : il l'ajoute comme marketplace par son URL git, et Claude Code garde une copie
en cache. On clone ce dépôt uniquement pour **travailler dessus**.

- Sources acceptées : `owner/repo` GitHub, URL git complète de n'importe quel hébergeur (GitLab
  auto-hébergé compris), chemin local (`./…`). Un dépôt privé passe par les identifiants git
  déjà présents sur le poste (credential helper ou clé SSH) ; Claude Code ne les demande pas.
- Pour travailler sur le plugin et l'essayer tout de suite : ajouter le clone local comme
  marketplace ; le plugin est alors chargé en place, sans cache.

## 2. Installer dans un projet

### Projet neuf ou déjà avancé, sans système d'agents

1. Une fois par poste : `/plugin marketplace add <url-du-dépôt>`.
2. Dans le projet : `claude plugin install agentic@agentic --scope project`.
3. `/agentic:init` (une skill, pas un script : la doc ne prévoit aucun mécanisme pour copier
   des fichiers dans le projet hôte). Elle t'interviewe et écrit :
   - `.claude/agentic.json` (paramètres) et une ligne du `CLAUDE.md` hôte qui y renvoie ;
   - `.claude/settings.json` : `permissions.deny`, `extraKnownMarketplaces` (avec
     `autoUpdate: true`), `enabledPlugins` ;
   - le dossier des tâches et une file de décisions vide ;
   - si le projet a un dépôt distant et une commande de test : propose un fichier de CI
     (section 5).
4. Commit de ces fichiers sur une branche, comme toute autre tâche.

Chaque nouveau clone du projet refait l'étape 2 une fois : la doc confirme que
`enabledPlugins` dans le dépôt n'installe rien tout seul.

### Projet qui a déjà son propre système d'agents

`/agentic:migrate` (**construit**), sur une branche dédiée. Rien n'est écrit dans le projet avant ton accord sur le tableau des règles,
rien n'est supprimé sans ton accord. En mode direct, tout passe par des commits ; en mode
`features`, rien n'est commité. Dans les deux cas, une sauvegarde est prise au départ et
`agentic migration restore` remet le projet comme avant (D-044).

1. **Inventaire** : `.claude/commands/agents/*`, `settings*.json`, backlog, journal de
   décisions, retours de revue, journaux de leçons des spécialistes.
2. **Classement** de chaque ligne des anciens fichiers, vérifié par `agentic migration check`, puis
   par un agent neuf, et présenté sous forme de tableau :

| Catégorie | Devient |
|---|---|
| déjà couvert par le plugin, citation à l'appui | supprimé |
| propre au projet (nom de carte, chemin, choix fait) | `CLAUDE.md` hôte ou skill du projet (`.claude/skills/`) |
| générique, absent du plugin | proposé comme leçon à remonter (section 4) |
| contradictoire avec le plugin | question dans la file : on garde laquelle ? |

3. **Conversion** du backlog en fichiers de tâches par la skill, validée par `agentic check` :
   les formats de backlog varient trop d'un projet à l'autre pour un script. L'ancien id reste
   dans le Contexte de chaque tâche. Journal de décisions conservé tel quel.
4. `/agentic:init` pour la suite, comme un projet neuf.
5. Rapport : ce qui a été repris, supprimé, remonté, et ce qui attend ta décision.

## 3. Mise à jour

- `extraKnownMarketplaces.<nom>.autoUpdate: true` dans le `settings.json` du projet : sans ça,
  une marketplace tierce **ne se met pas à jour seule** (défaut documenté).
- La mise à jour tourne en session interactive, après le premier message, avec un délai
  aléatoire de 10 minutes au plus. Claude Code affiche alors « Plugin updated … Run
  /reload-plugins to apply ». À la main : `claude plugin update agentic@agentic`.
- **On incrémente `version` dans `plugin.json` à chaque release**, avec sa section dans
  `CHANGELOG.md` (`## x.y.z`, une ou deux phrases pour l'utilisateur). Sans changement de version,
  de nouveaux commits ne sont pas pris (« already at the latest version »).
- Aucun hook n'existe pour « plugin mis à jour ». On le fait nous-mêmes : le hook
  `SessionStart` compare la version chargée à la dernière vue par ce projet (gardée dans
  `${CLAUDE_PLUGIN_DATA}`, qui survit aux mises à jour) et affiche les entrées du `CHANGELOG`
  entre les deux (**construit** : `hooks/session_status.py`), par exemple :
  `agentic 1.4.0 : cad-solidworks — une leçon sur les plans de révolution.`
- Le runner tourne en `claude -p` : la mise à jour automatique y est à vérifier (voir
  open-questions.md). Par défaut il utilise la version déjà installée.

## 4. Remonter une leçon

Une leçon naît dans un projet (un spécialiste apprend quelque chose sur SolidWorks, KiCad…) et
doit profiter aux autres.

```
projet hôte                         ce dépôt                       autres projets
retro / spécialiste
  └─ /agentic:lesson ──issue──▶ label lesson, skill:<nom>
     (anonymisée, validée            └─ tâche → dev → revue
      par toi avant envoi)                 └─ release 1.4.0 ──auto-update──▶ SessionStart affiche
                                              CHANGELOG                       la leçon reçue
```

Règles :
- **Classer d'abord** : propre au projet → reste dans le projet ; générique → issue.
- **Anonymiser** : pas de nom de projet, client, carte, pièce. `agentic lesson check` refuse
  le nom du dossier du projet, les noms de ses remotes (propriétaire et dépôt), la liste
  `private_names` de `.claude/agentic.json`, les adresses e-mail et les chemins de la machine ;
  `agentic lesson send` refait la vérification avant `gh issue create`. **Construit**, avec
  `/agentic:retro` (une leçon au plus par tâche) et `/agentic:lesson`.
- **Tu valides le texte avant l'envoi** : une issue sort du poste, c'est une action visible.
- **La notification arrive à la release, pas à l'issue.** Une issue n'est qu'une proposition ;
  les autres projets ne reçoivent que ce qui a été intégré, relu et versionné.
- Ce dépôt traite ses issues avec son propre système (on mange notre propre cuisine).

Le dépôt cible est le champ `repository` de `plugin.json`. Ce dépôt est sur GitHub (privé) :
envoi par `gh issue create`, depuis n'importe quel projet
hôte, qu'il soit sur GitHub ou GitLab. Chaque poste a donc besoin d'un accès à ce dépôt
(`gh auth login` ou clé SSH), y compris les postes où l'on ne travaille que sur GitLab.

Une leçon née dans un projet professionnel part vers un dépôt personnel : l'anonymisation y
est obligatoire, pas une politesse. En cas de doute sur ce qu'une leçon révèle, elle reste
dans le projet.

## 5. CI

### Dans ce dépôt (GitHub Actions)
- À chaque push : tests des scripts de hooks ; validation du plugin (`claude plugin validate`) ;
  limites de taille (SKILL.md < 500 lignes) ; frontmatter valide.
- Vérification des noms propres : un hook git local (pre-commit) avec une liste **non
  versionnée**, puisque la liste elle-même contiendrait les noms.
- Évaluations des skills (`claude plugin eval`) : coûtent des tokens, donc à la release ou à
  la demande, pas à chaque push.

### Dans un projet hôte, « quand c'est nécessaire »
- Nécessaire dès qu'il y a un dépôt distant et une commande de test. `/agentic:init` propose
  alors un fichier de CI qui lance `check_command` sur chaque push et sur la branche
  d'intégration. Deux modèles, choisis d'après le dépôt distant du projet : GitHub Actions (projets
  personnels) et GitLab CI (projets professionnels).
- C'est un **deuxième filet**, pas le premier : au niveau 2, le runner ne merge que si le check
  local est vert ; la CI rattrape ce qui dépend de l'environnement.
- Plus tard, en option : Claude dans la CI (`anthropics/claude-code-action`, qui sait installer
  un plugin ; intégration GitLab en bêta, installation de plugin non documentée).
