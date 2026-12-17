# Changelog

Une section par version de `plugin.json`, la plus récente en haut. Le hook de début de session
montre à chaque projet les sections parues depuis sa dernière session : une ou deux phrases
chacune, ce qui change pour l'utilisateur.

## 0.12.0
- Une migration s'annule : `agentic migration start` sauvegarde d'abord les branches, les réglages
  locaux de git et les fichiers que git ne suit pas. `agentic migration restore` montre ce qui
  reviendrait en arrière, `--yes` le fait après ton accord, puis vérifie que tout est comme avant.
  Le travail fait depuis est gardé de côté, rien n'est effacé. Le dépôt distant et les tickets ne
  sont pas touchés.

## 0.11.0
- `/agentic:migrate` ne peut plus perdre une règle en silence : chaque ligne de l'ancien système
  reçoit une destination, `agentic migration check` le vérifie (« déjà couvert » doit citer la
  phrase d'agentic), un agent neuf recontrôle, puis il s'arrête pour ton accord. Les questions
  ouvertes et les restes des tâches finies sont repris ; les anciens numéros ne resservent pas.
  Deux anciennes règles qui se contredisent deviennent une question, et la plus stricte
  s'applique jusqu'à ta réponse.
- Mode direct avec une branche d'intégration autre que `main` : tout commit, merge ou push sur
  `main` demande maintenant ton accord. Avant, il passait sans question.
- Le garde-fou git suit un changement de branche dans la même ligne
  (`git checkout main && git merge …`).

## 0.10.4
- Répondre « Pas encore » (ou « Plus tard ») à une question la laisse ouverte, et la tâche
  attend toujours. Avant, la question se fermait et le runner démarrait la tâche.

## 0.10.3
- `agentic board` n'affiche plus de trace d'erreur quand le navigateur coupe une connexion
  (page rechargée ou fermée pendant la réponse) ; les vraies erreurs restent affichées.

## 0.10.2
- Pendant une session, une commande qui tourne depuis plus de 2 minutes (ou une longue
  réflexion) donne un signe de vie : « TASK-n : npm test (depuis 5 min) » dans le terminal
  du runner, dans `agentic status` et dans le board (`runner.doing`). Un runner qui travaille
  ne passe plus pour bloqué.
- `git branch -d` est permis : il ne supprime qu'une branche mergée, le ménage après un merge.
  `-D`, `--force`, `-M` et `-C` restent bloqués. `agentic setup` retire l'ancienne règle des
  projets existants.
- Le skill dev : dans un projet avec un environnement virtuel, toute commande Python passe
  par lui (leçon d'une rétro).

## 0.10.1
- Le hook de fin de session ne meurt plus en silence sur une vérification longue : il a
  25 minutes (sur les 30 que Claude Code lui laisse). Au-delà, ou si une autre vérification
  tient le verrou, il demande à la session de lancer `agentic verify` elle-même, sans rien
  inscrire dans la tâche. Avant, Claude Code tuait le hook et la session finissait sans
  vérification.
- Le réglage `generated_paths`, lu par rien, disparaît du modèle de configuration.

## 0.10.0
Répondre depuis le tableau de bord. `agentic board` accepte une réponse à une question de la
file (`POST /api/projects/<id>/answer`), comme `/agentic:decide` : réponse écrite, tâches
libérées, critère coché pour une question `V` validée hors runner, commit
`Answer <id> (board)`, publish. Seulement pour un projet cloné sur la machine ; protégé par
un jeton et des contrôles d'hôte et d'origine. `agentic answer --source` note d'où vient la
réponse ; un verrou de file évite deux écritures à la fois. Le contrat est dans
`docs/design/board.md`, section 7.

## 0.9.1
Retours du premier essai réel du runner en mode `features`.
- `glab` parle à l'hôte du remote même quand `GITLAB_HOST` vise une autre instance : la
  merge request ne s'ouvrait pas.
- `agentic setup --ci-tags` tague le job de CI GitLab, et `agentic conformity` signale un
  pipeline qui resterait en attente faute de runner en ligne pour ses tags.
- Le PM ne fait plus d'un pipeline vert un critère de tâche : une branche de tâche n'est pas
  poussée, et le merge de la feature attend déjà le pipeline de la merge request.
- Le runner donne à chaque session le chemin de son fichier de tâche.
- Un runner au repos donne signe de vie toutes les 5 minutes : `agentic status` ne le dit plus
  arrêté au bout de 10 minutes d'attente.
- En mode `features`, ni les commits ni la merge request ne nomment l'outil ; la liste de la
  merge request est signée par toi, pas par la session.

## 0.9.0
CI et régressions. `agentic setup --ci` écrit une CI qui installe la chaîne d'outils de la
stack (Python, STM32, Zephyr, nRF ; `--ci-stack` pour la choisir) et lance les commandes
d'installation, de build et de check du projet. En mode `features`, la CI est exigée :
`agentic feature merge` attend un pipeline vert sur le commit vérifié, et le runner patiente
pendant que la CI tourne. `agentic conformity` signale un dépôt sans CI et une forge qui
laisse merger un pipeline rouge. Le reviewer refuse un test existant supprimé ou affaibli sans
ta décision.

## 0.8.0
`agentic run` tourne en mode `features`. Il prend les tâches par numéro, toutes features
confondues. Il merge chaque tâche dans sa branche de feature, la vérifie et la pousse, sans
jamais toucher à l'intégration ni à `main`. Quand toutes les tâches d'une feature sont
livrées, une session prépare la livraison et le runner ouvre la merge request. Puis il pose
une question `M` : tu coches la liste dans la merge request, et il merge après ta réponse.

## 0.7.2
Runner : il relit `.claude/agentic.json` à chaque tour et à chaque merge, donc une commande
d'installation ou de check corrigée sur la branche d'intégration s'applique sans le relancer.
`claude` introuvable un instant (une mise à jour qui le remplace) : trois nouveaux essais à une
minute d'intervalle avant de poser une question. `python -m venv .venv && …` ne recrée plus
un venv qui existe : sous Windows, le Python du venv ne peut pas se remplacer lui-même.

## 0.7.1
Mode `features`, après l'essai de la conformité : `agentic feature merge` refuse tant que la
liste de vérification de la merge request a des cases non cochées (hors « après le merge » ;
une case sans objet se barre). Le dev remplit le modèle de merge request (`feature mr
--body`), sans titre ajouté, et n'y coche que ce qu'il a vérifié. Les sections du README
absentes ne sont plus un écart pour `agentic conformity` (une section sans objet se
supprime). Le modèle d'issue est pris dans `conformity_template` tant que le dépôt n'en a pas.

## 0.7.0
Mode `features`, installation et migration : `/agentic:init` et `/agentic:migrate` ne commitent
plus rien, les fichiers agentic sont exclus localement (`.git/info/exclude`). Un projet en mode
direct passe en features avec `agentic setup --workflow features`. Nouveau : `agentic
conformity` liste ce que le dépôt n'a pas de son modèle d'équipe (`conformity_template`), et
`/agentic:pm mise en conformité` en fait une feature. `agentic feature start` prend le modèle
d'issue rempli (`--body`) et adopte une branche en cours (`--branch`). Une tâche `backlog`
peut attendre sa feature.

## 0.6.3
Mode `features` : après le merge d'une feature, `agentic feature merge` remet la branche
d'intégration locale à jour, s'y place si le checkout est propre, et supprime les branches de
la feature et de ses tâches, mergées.

## 0.6.2
Mode `features`, corrigé après un essai sur un vrai GitLab : le numéro d'une issue créée est
lu aussi dans les adresses `work_items` ; la tâche d'une petite feature est relue contre la
branche d'intégration (son diff n'est plus vide) ; `agentic feature merge` ferme l'issue
lui-même et remet la branche d'intégration locale à jour.

## 0.6.1
Mode `features` : `agentic export` donne au tableau de bord la liste des features (état,
tâches, liens vers l'issue et la merge request, issue pas à jour). `agentic publish` ne publie
rien dans ce mode : le tableau de bord lit le clone local.

## 0.6.0
Mode `features` (`agentic setup --workflow features`) pour les équipes dont la branche
d'intégration ne bouge que par merge request : une issue et une branche par feature, les
tâches en partent ou y travaillent directement, et le suivi des tâches s'écrit dans l'issue.
`agentic feature start|finish|mr|merge` mène la feature jusqu'à sa merge request. Les tâches
et la file restent locales ; les hooks refusent commit, merge et push sur l'intégration et
`main`. Pas encore pour `agentic run`.

## 0.5.3
- Le runner reprend une tâche qu'il avait prise juste avant d'être arrêté (pendant
  l'installation de la worktree, par exemple) : elle ne reste plus en cours sans que personne
  la fasse.

## 0.5.2
Relecture d'init et de migrate face à de vrais projets multi-dépôts.
- `/agentic:migrate` : lit init par son chemin (plus de boucle), part d'un arbre propre, un
  dépôt à la fois et une seule fois par dépôt ; inventorie aussi les prompts non versionnés,
  les `CLAUDE.md` hors dépôt, la mémoire de Claude, les hooks, les worktrees externes et les
  noms de remotes ; garde les numéros `TASK-NNN`, traduit les dépendances, renomme les
  branches en cours ; un interdit vérifiable devient une vérification ; les items du
  dépôt partagé y restent par défaut comme référence (les déplacer seulement sur demande).
- `/agentic:init` : refuse un dossier qui n'est pas le dépôt, demande la commande de build,
  essaie le check avant de le proposer ; en mise à jour, applique tout ce que setup propose et
  commite tout ce qu'il a écrit.
- `agentic check` n'exige ni critères ni hors-périmètre d'une tâche `backlog`.
- La commande agentic et le hook git prennent le dépôt où l'on est, avant le dossier ouvert.
- `agentic setup` : signale une config ou un `.claude/` ignorés par git, ajoute `.venv/` au
  `.gitignore`, complète les sous-réglages, cite la commande dans le YAML de la CI.
- Le dev lance `agentic:reviewer` par son nom complet.
- Le runner n'est plus bloqué par un `INDEX.md` régénéré et non commité dans ton dossier : il
  le remet à sa version commitée (il est généré) et avance ta branche.

## 0.5.1
Les vérifications, les commandes d'installation et les sessions du runner tournent en priorité
basse : le poste reste réactif. Un `.venv` à la racine du projet ou du worktree passe en tête du
PATH de ces commandes ; `/agentic:init` le propose pour tout projet Python.
`hardware-bench` : les sorties enregistrées sont `-text` dans `.gitattributes`.

## 0.5.0
`/agentic:init` met à jour un projet déjà installé : il ne pose que les questions nouvelles
(skills de domaine, design, hub, noms privés) et garde le reste. `/agentic:migrate` active les
skills de domaine, reprend les documents de design, les tâches sans code et en cours, la liste
de noms interdits, et traite un ancien système à plusieurs dépôts dépôt par dépôt.
Le hook branch-first laisse écrire les documents de design (`design_dir`) sur la branche d'intégration.

## 0.4.1
`/agentic:init` demande le hub du dashboard (`pro` ou `perso`) et y inscrit le projet ;
`gh` est trouvé même absent du PATH ; plus de « redémarre VS Code » pour la commande agentic.

## 0.4.0
Huit skills de domaine de plus : `ble-protocol-design`, `inter-mcu-link`, `data-recording`,
`sensor-driver`, `power-measurement`, `hardware-bring-up`, `kotlin-multiplatform-desktop`,
`pcb-altium`. Une tâche peut être `kind: sans-code` (le PM la mène, pas de branche ni de
revue) ; plus d'orchestrator. Documents de design optionnels (`design_dir`), que le relecteur
confronte au code.

## 0.3.1
Les skills de domaine sont vérifiées contre les sources officielles et à jour (Android 16,
KiCad 10, Django 6, CubeIDE 2, NCS sans Partition Manager, three.js récent) ; le détail est
dans des fichiers de référence chargés à la demande.

## 0.3.0
Skills de domaine (`domain_skills`), suivies par le dev, posées en questions par le PM,
appliquées par le relecteur : `django-web`, `android-kotlin`, `python-desktop-ui`,
`embedded-stm32`, `embedded-zephyr`, `hardware-bench`, `measurement-analysis`, `web-3d-demo`,
`cad-solidworks`, `mech-design`, `pcb-kicad` ; une seule
vérification à la fois par projet ; le PM pèse le risque d'une tâche et liste ses entrées ;
un correctif vient avec son test, un écran modifié avec son aide ; le dev dit ce qu'il n'a pas
vérifié dans le même message, les tests qui touchent du matériel restent hors du contrôle.

## 0.2.0
`/agentic:status` et un état du projet affiché au début de chaque session ; `/agentic:retro`,
`/agentic:lesson` (envoi refusé tant que le brouillon nomme le projet) et `/agentic:migrate` ;
le runner prépare les réponses aux issues qui te sont attribuées (`issue_host`), publiées
après ton accord ; le relecteur lit
la branche d'intégration dans la config ; `agentic board` trouve tout seul le build du tableau
de bord ; les hooks tournent aussi sous Linux sans `python` (Kubuntu : `python3`).

## 0.1.0
Première version : PM, dev, relecteur, file de décisions, runner, page de validation, prise
partagée, publication de l'état et tableau de bord multi-projets.
