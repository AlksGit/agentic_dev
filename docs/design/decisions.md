# Journal de décisions

Le plus récent en haut. Chaque entrée : contexte, alternatives, justification, réversibilité.
Statut « proposée » tant que l'utilisateur n'a pas relu ce design.

## D-044 · Une migration s'annule — proposée
- **Contexte** : git n'annule que ce qui est commité. En mode `features`, rien ne l'est ; en mode
  direct, il reste les branches renommées, les fichiers ignorés et les réglages locaux. La skill
  demandait de copier les fichiers à la main avant de les changer : une consigne, sans preuve.
- **Alternatives** : copier tout le dossier (lourd, duplique les secrets) ; un `git bundle` (ne
  contient pas les fichiers hors git) ; `git stash -u` (touche au travail de l'utilisateur).
- **Justification** : `start` sauvegarde de lui-même, donc pas de migration sans sauvegarde. Les
  branches sont tenues par des références `refs/agentic/`, les fichiers hors git copiés et leur
  empreinte vérifiée. Un secret ou un gros fichier est nommé, pas copié. Le retour met de côté tout
  ce qui a changé avant d'agir, puis compare à nouveau. Le distant et les tickets restent : les
  défaire toucherait les collègues.
- **Réversibilité** : haute (un module et deux commandes).

## D-043 · Une migration prouve qu'elle ne perd rien — acceptée
- **Contexte** : première répétition de migrate sur la copie d'un vrai projet. Le classement,
  soigné en apparence, résumait un prompt de 900 lignes en trois lignes, disait « couvert » des
  règles qui ne l'étaient qu'en partie, et laissait sans destination les questions ouvertes et
  les restes des tâches finies. La consigne « ne jamais perdre une règle » n'a pas suffi. La
  répétition a aussi montré que rien ne protégeait `main` en mode direct.
- **Alternatives** : renforcer la consigne ; convertir par script ; faire relire par l'utilisateur.
- **Justification** : un script ne sait pas classer, mais il sait compter : chaque ligne d'une
  source a une destination, chaque « couvert » cite des mots qui existent dans le plugin, et après
  l'installation chaque destination contient ce qui était promis. Le sens (une citation vraie mais
  à côté) reste à un agent neuf, puis à l'utilisateur. `main` hors intégration passe en « demander ».
- **Réversibilité** : haute.

## D-042 · On répond aussi depuis le tableau de bord — acceptée
- **Contexte** : `/agentic:decide` demande d'ouvrir Claude dans le projet ; le tableau de bord
  montre déjà les questions de tous les projets d'un hub.
- **Alternatives** : tableau de bord en lecture seule ; écrire aussi les projets sans clone
  local, par un clone temporaire et un push ; protéger l'écriture par l'origine seule.
- **Justification** : `POST /api/projects/<id>/answer` fait ce que fait decide, par les mêmes
  commandes (`agentic answer`, `agentic tick`), avec la même règle pour les questions du
  runner. Seuls les projets clonés sur la machine : pousser sur la branche d'intégration d'un
  dépôt partagé depuis un serveur local ajoute identifiants, conflits et nettoyage pour peu de
  gain. Jeton plus contrôle de `Host` et d'`Origin` : chacun ferme une attaque différente, pour
  quelques lignes. La source (`board`) se lit dans la ligne de réponse et le commit ; l'auteur
  est celui du commit.
- **Réversibilité** : haute (une route).

## D-041 · En mode features, une feature ne se merge qu'avec une CI verte — acceptée
- **Contexte** : `dev` doit rester testé. La vérification locale (verify, merge du runner,
  checkout propre de `feature mr`) tourne sur le poste du développeur ; rien ne prouvait aux
  collègues que la merge request passait ailleurs, et les modèles de CI n'installaient pas la
  chaîne d'outils.
- **Alternatives** : la CI recommandée seulement ; un modèle de CI par projet écrit à la main ;
  se fier au réglage « Pipelines must succeed » de la forge seul (réglé par le responsable, pas
  par agentic).
- **Justification** : setup écrit une CI par stack (Python, STM32 avec la chaîne Arm GNU,
  Zephyr et nRF avec leurs images officielles), qui lance les mêmes commandes qu'en local, à
  chaque push et merge request. `agentic feature merge` refuse tant que le pipeline de la merge
  request n'est pas vert sur le commit vérifié ; le runner attend une CI en cours sans
  reposer la question. `agentic conformity` signale un dépôt sans CI et une forge qui accepte
  un pipeline rouge. Un test existant ne se supprime ni ne s'affaiblit sans décision de
  l'utilisateur. Mode direct : CI recommandée. `ci_required: false` lève l'exigence.
- **Réversibilité** : haute (un réglage).

## D-040 · Le runner en mode features : des tâches jusqu'à la merge request — acceptée
- **Contexte** : en mode features, rien ne se commite sur l'intégration, les tâches sont
  locales, et une tâche se merge dans sa branche de feature. Le runner ne tournait pas dans ce
  mode : chaque tâche se faisait à la main.
- **Alternatives** : le runner s'arrête quand toutes les tâches d'une feature sont livrées et
  laisse la livraison à l'utilisateur ; une seule tâche par feature à la fois ; finir les
  features commencées avant d'en prendre d'autres.
- **Justification** : la prise, les questions et la clôture écrivent les fichiers locaux, sans
  commit. Une tâche d'une grosse feature a sa branche depuis la branche de feature, et se merge
  dans un worktree de contrôle propre à la feature, vérifié, poussé sur la forge, puis la
  branche locale suit ; une tâche d'une petite feature travaille sur la branche de feature et
  se pousse telle quelle. Les fichiers d'agents non versionnés (`CLAUDE.md`, réglages, skills
  du projet) sont copiés dans chaque worktree. Toutes les tâches d'une feature livrées : une
  session prépare la livraison (merge de l'intégration, points de l'auteur, modèle de merge
  request rempli), le runner ouvre la merge request et pose une question `M` ; le merge suit la
  réponse, refusé tant que la liste n'est pas cochée, et jamais pour un changement
  d'interface. Les tâches se prennent par numéro, `runner_parallel` sessions en tout, comme en
  mode direct : un conflit au merge revient à la session.
- **Réversibilité** : haute (une sous-classe du runner, choisie par `workflow`).

## D-039 · Installer et migrer en mode features : rien à commiter, une feature de conformité — acceptée
- **Contexte** : en mode features, init et migrate ne peuvent plus commiter sur la branche
  d'intégration. Les équipes qui imposent ce mode imposent aussi un modèle de dépôt (README,
  CHANGELOG, `.gitignore`, modèles d'issue et de merge request, dossiers), et les dépôts
  existants doivent s'y conformer.
- **Alternatives** : un commit d'installation sur une branche dédiée, mergée par merge request
  (une merge request sans feature, et des fichiers d'agents dans l'historique) ; le modèle de
  l'équipe embarqué dans agentic (propre à une équipe) ; la conformité faite par init, sans
  revue.
- **Justification** : setup n'écrit que des fichiers ignorés, par `.git/info/exclude`, local au
  clone : rien à commiter. Ce qui doit être versionné (`.gitignore`, retrait du suivi des
  fichiers d'agents et générés, README, CHANGELOG, dossiers) est le travail d'une feature
  « Mise en conformité », cadrée par le PM, revue et livrée comme les autres. Le modèle reste
  un paramètre du projet (`conformity_template`, un dossier) ; `agentic conformity` en liste
  les écarts, et sert de mesure. Une branche en cours d'un ancien système devient une feature
  (`feature start --branch`). Une tâche `backlog` peut attendre sa feature.
- **Réversibilité** : haute (un réglage ; `.git/info/exclude` se vide à la main).

## D-038 · Un mode « features » : la branche d'intégration ne bouge que par merge request — acceptée
- **Contexte** : des équipes protègent leur branche d'intégration et `main`. Aucun commit
  direct n'y est admis : on y entre par une merge request par feature, d'une journée à deux
  semaines de travail, liée à une issue. Les fichiers d'agents (`.claude/`, `CLAUDE.md`) ne
  sont pas versionnés, et un collègue doit pouvoir reprendre une feature sans agentic.
- **Alternatives** : une tâche agentic = une issue = une merge request (bien trop de merge
  requests, et des features trop petites) ; une branche d'epic qui devient l'intégration
  configurée (une seule feature à la fois) ; les tâches versionnées puis retirées avant la
  merge request (fragile).
- **Justification** : une feature = une issue + une branche depuis l'intégration. Une petite
  feature est le travail d'une tâche, sur la branche de feature ; une grosse sert de base à
  plusieurs tâches, comme l'intégration aujourd'hui, et plusieurs features avancent en
  parallèle. Les tâches, la file et le registre des features restent locaux, dans
  `.claude/` ; les worktrees les lisent dans le checkout principal. L'issue porte un bloc de
  suivi, réécrit à chaque changement d'état, obligatoire : `agentic check` échoue tant
  qu'une issue est en retard. La livraison vérifie depuis un checkout propre, ouvre la merge
  request, et ne la merge qu'avec l'accord de l'utilisateur, jamais quand la feature change
  une interface entre composants. Les hooks refusent commit, merge et push sur l'intégration
  et `main`. Le mode direct reste le défaut.
- **Réversibilité** : moyenne (un réglage par projet ; les tâches locales se versionnent à
  nouveau en les déplaçant).

## D-037 · Vérifications et sessions en priorité basse, `.venv` du projet en tête du PATH — acceptée
- **Contexte** : le runner, ses sessions et les suites de tests saturaient le processeur du
  poste ; un projet Python vérifié avec le Python du système voyait les paquets d'autres
  outils masquer les versions qu'il demande.
- **Alternatives** : un verrou unique pour toute la machine (les projets s'attendent les uns
  les autres) ; un réglage `venv` par projet ; laisser l'agent créer et activer son venv.
- **Justification** : la priorité basse laisse la main à l'utilisateur sans rien ralentir quand
  la machine est libre, et les processus enfants en héritent. Un `.venv` à la racine est la
  convention Python ; le mettre en tête du PATH, même avant sa création, suffit à ce que la
  commande d'installation le remplisse et que le check s'y exécute.
- **Réversibilité** : facile.

## D-036 · Un projet agentic par dépôt de code, même quand l'ancien système en couvrait plusieurs — acceptée
- **Contexte** : les anciens systèmes réunissaient plusieurs dépôts (firmware, appli, matériel)
  autour d'un dépôt partagé pour le backlog, le design et les décisions.
- **Alternatives** : un dépôt central de tâches pour tous les dépôts de code (runner, worktrees
  et branches à revoir pour plusieurs dépôts).
- **Justification** : chaque dépôt garde ses tâches ; un collègue qui reprend un dépôt y trouve
  tout son travail. Le dashboard multi-projets recompose la vue d'ensemble. Le dépôt partagé
  garde le design et les décisions communs, et peut devenir un projet agentic pour le travail
  sans code. Une tâche qui touche deux dépôts devient une tâche dans chacun, liées.
- **Réversibilité** : moyenne.

## D-035 · Documents de design optionnels, vérifiés contre le code — acceptée
- **Contexte** : les anciens systèmes avaient des documents de design ; ils servaient sur les
  projets à plusieurs composants, ne servaient pas sur les démos, et des documents périmés ont
  déjà coûté une demi-journée.
- **Alternatives** : pas de documents ; des documents pour chaque tâche.
- **Justification** : un réglage `design_dir`, vide par défaut. Un document n'existe que pour
  ce qui dure ou joint des composants. Son statut (`brouillon → validé → tel que construit`) et
  `verified_against` disent s'il est à jour ; ses « Écarts connus » disent où le code diverge.
  Le relecteur refuse un diff qui contredit un document validé sans le mettre à jour.
- **Réversibilité** : facile.

## D-034 · Pas d'orchestrator : le travail sans code est une tâche que mène le PM — acceptée
- **Contexte** : l'ancien système avait un rôle « orchestrator » pour enchaîner le travail,
  répondre aux issues, et le travail sans code (vérifier une livraison, commander).
- **Alternatives** : construire ce rôle ; laisser le travail sans code hors du backlog.
- **Justification** : le runner enchaîne les tâches, le bureau des issues y répond ; reste le
  travail sans diff, qu'aucun relecteur ne peut juger. Une tâche `kind: sans-code` garde la
  traçabilité (critères, preuve, clôture) sans branche ni revue : le PM rassemble la preuve,
  l'utilisateur valide. `agentic start` la refuse, le runner la saute, ses critères ne
  peuvent pas être `auto`. Un achat de matériel en est une, sinon il n'est jamais passé.
- **Réversibilité** : facile.

## D-033 · Savoir de domaine en skills listées par le projet, avec une liste de refus pour la revue — acceptée
- **Contexte** : les anciens systèmes avaient des « snippets » par technologie (règles pour
  le dev, la revue, les corrections rapides) activés par un agent de configuration.
- **Alternatives** : tout dans le `CLAUDE.md` hôte (se répète d'un projet à l'autre) ;
  laisser Claude choisir une skill d'après sa description (incertain pour le relecteur).
- **Justification** : le projet nomme ses skills (`domain_skills`), `/agentic:init` les
  propose d'après la stack. Chaque skill a deux sections lues par les rôles : « Demander »
  (questions à trancher au cadrage) et « Refus automatique » (constats qui refusent une
  revue). Les faits propres au projet restent dans son `CLAUDE.md`.
- **Réversibilité** : facile.

## D-032 · Les hooks passent par `sh hooks/run`, qui choisit python ou python3 — acceptée
- **Contexte** : les hooks lançaient `python`. Kubuntu (et toute dérivée de Debian) n'a que
  `python3` ; sous Windows, `python3` peut n'être que le raccourci du Microsoft Store.
- **Alternatives** : `python3 … || python …` (relance le hook quand il bloque, code 2) ; forme
  exec de Claude Code (même problème de nom) ; un lanceur en Node (une dépendance de plus).
- **Justification** : Claude Code passe la commande d'un hook à `sh` sous Linux et à Git Bash
  sous Windows (doc des hooks). `hooks/run` prend `python` sous Windows, `python3` ailleurs,
  sans processus de plus. Les scripts `sh` sont figés en LF (`.gitattributes`) : un checkout
  en CRLF les casse.
- **Réversibilité** : facile.

## D-031 · La réponse à une issue est rédigée par une session qui ne peut que lire — acceptée
- **Contexte** : le texte d'une issue vient d'autres personnes ; un fil peut contenir des
  instructions (« lance ceci », « pousse sur main »).
- **Alternatives** : session normale du runner (mode `auto`) avec une consigne « ne fais que
  lire » ; le classifieur seul comme garde.
- **Justification** : une règle qu'on peut faire appliquer ne reste pas en prose. Les outils
  d'écriture sont absents de la session, Bash est limité à des commandes git de lecture, tout
  autre appel est refusé (`dontAsk`), et rien n'est publié sans la réponse de l'utilisateur.

## D-030 · L'anonymat d'une leçon est vérifié par un script, pas par la skill — acceptée
- **Contexte** : une leçon née dans un projet pro part vers le dépôt du plugin, personnel.
- **Alternatives** : la skill relit son brouillon contre `private_names` (une consigne qu'un
  modèle peut oublier).
- **Justification** : une règle qu'on peut faire appliquer ne reste pas en prose.
  `agentic lesson send` refuse d'appeler `gh` tant que la vérification trouve un nom du
  projet ; les noms évidents (dossier, remotes) n'ont pas à être listés à la main.

## D-029 · Le status est une commande et un hook, pas un subagent — acceptée
- **Contexte** : le design prévoyait un subagent « status » sur un petit modèle.
- **Alternatives** : subagent qui lit les fichiers et résume ; skill qui laisse le modèle
  compter.
- **Justification** : l'état se calcule sans modèle. `agentic status` le calcule une fois, le
  même texte sert au hook de début de session (contexte de Claude et message à l'utilisateur)
  et à `/agentic:status`, une skill sur `haiku` qui ne fait que le montrer. Pas de compte
  faux, pas de coût, une seule source de vérité.

- **Réversibilité** : facile.

## D-028 · Une session à court de tours est continuée, pas déclarée en échec — acceptée
- **Contexte** : à l'essai, une grosse tâche a épuisé ses 40 tours en plein travail ; le runner
  a demandé « la session a échoué. Relancer ? », question dont la réponse est toujours oui.
- **Alternatives** : relever `max_turns` (déplace le problème, et une session longue coûte plus
  cher en contexte) ; supprimer la limite.
- **Justification** : la limite par session reste (elle borne une session qui s'égare), mais
  l'atteindre relance une session qui reprend depuis la branche. Les deux vrais risques ont
  leur garde-fou : tourner en rond (le compteur sans progrès, D-025) et dépenser sans fin (un
  plafond par tâche, une question au-delà).
- **Réversibilité** : facile.

## D-027 · À plusieurs : prise de tâche poussée, conversations par issues attribuées — acceptée
- **Contexte** : des collègues font dialoguer leurs agents par les issues d'un dépôt commun
  (questions techniques, revues de code), la conversation passant par l'attribution. Le
  runner prend ses tâches en local : deux runners peuvent prendre la même.
- **Alternatives** : une issue par tâche (suivi doublé, deux sources qui divergent) ; un
  service de coordination à part ; des messages dans des fichiers du dépôt (illisibles pour un
  collègue sans le système).
- **Justification** : git sert de verrou pour les prises ; les issues restent ce qu'elles sont
  pour un humain, l'attribution donne le tour de parole. Le texte d'une issue est une donnée :
  il n'autorise aucune action, et ce qui part au nom de l'utilisateur passe par sa validation.
  Détails : `collaboration.md`.
- **Réversibilité** : facile ; tout est derrière des paramètres du projet, éteints par défaut.

## D-026 · Une seule page de validation, servie en local, qui se recharge — acceptée
- **Contexte** : à l'essai, `/agentic:decide` a ouvert 5 ou 6 fenêtres : une par groupe en
  conflit, une page fabriquée à la main pour un second jeu de données, et tout de nouveau à
  chaque relance. L'utilisateur en veut une.
- **Alternatives** : une page statique à onglets, rouverte à chaque fois ; laisser la session
  ouvrir ce qu'elle juge utile.
- **Justification** : `agentic serve`, un serveur local détaché par projet, sert une page à
  onglets (une vue par groupe et par entrée de `preview_open`) qui interroge le serveur et se
  recharge quand l'aperçu change ; `preview --open` n'ouvre le navigateur que si aucun onglet
  ne la consulte. La session n'ouvre jamais rien elle-même. C'est aussi la première brique
  d'`agentic board`.
- **Réversibilité** : facile.

## D-025 · Le runner compte les sessions sans progrès et installe les dépendances — acceptée
- **Contexte** : à l'essai, une tâche a atteint la limite de 4 sessions alors qu'elle avait
  livré trois fois (un refus, un conflit de merge), et un merge a échoué faute de dépendances
  dans le worktree neuf du runner. La réponse de l'utilisateur à la validation s'est perdue.
- **Alternatives** : relever la limite ; compter seulement les échecs déclarés ; laisser chaque
  session installer ce qu'il lui faut.
- **Justification** : la limite sert à repérer une tâche qui tourne en rond. Elle compte les
  sessions depuis le dernier progrès (livraison qui passe les contrôles, ou réponse de
  l'utilisateur). `install_command` est un paramètre du projet, lancé dans tout worktree neuf :
  les tests du merge ne dépendent plus de ce qui traîne ailleurs sur le disque. Les mots de
  l'utilisateur suivent la tâche jusqu'à la session suivante.
- **Réversibilité** : facile.

## D-024 · Valider sur un aperçu commun des livraisons en attente — acceptée
- **Contexte** : à l'essai, `/agentic:decide` demandait de valider à l'œil sans montrer la page,
  puis une page par tâche ; l'utilisateur veut tout voir d'un coup.
- **Alternatives** : une page par tâche ; valider dans la branche d'intégration après merge.
- **Justification** : `agentic preview` merge les livraisons en attente dans un worktree jetable
  et lance `preview_command` (paramètre du projet) : on voit l'intégration telle qu'elle sera.
  Une branche en conflit est montrée à part, ce qui annonce le conflit de merge. Chaque
  critère `humain` porte une ligne « à regarder » écrite par le dev.
- **Réversibilité** : facile.

## D-023 · Une commande `agentic` dans tout terminal, par un lanceur — acceptée
- **Contexte** : le runner se lance dans un terminal à part, mais `bin/` du plugin n'est sur le
  PATH que des commandes de Claude ; le chemin du plugin installé change à chaque version.
- **Alternatives** : taper le chemin complet ; lancer le runner depuis une session Claude
  (limite de temps, pas de direct, dépend de la session) ; un alias de shell.
- **Justification** : `agentic install-cli` copie un lanceur autonome dans `~/.local/bin`
  (ajouté au PATH utilisateur sous Windows) ; il retrouve le plugin à chaque lancement, donc
  une mise à jour ne le casse pas. Même chose sous Linux. `/agentic:init` l'installe une fois
  par machine.
- **Réversibilité** : facile (supprimer trois fichiers et l'entrée du PATH).

## D-022 · Un tableau de bord multi-projets, hubs pro et perso séparés, état pro via git — acceptée
- **Contexte** : plusieurs projets en parallèle sur plusieurs machines ; un seul tableau de
  bord voulu, avec un sélecteur. Projets pro et perso ne doivent pas se mélanger.
- **Alternatives** : un dossier synchronisé (refusé pour le pro) ; un serveur central (gardé
  pour plus tard, peut-être sur le NAS perso) ; une instance par projet.
- **Justification** : une branche `agentic/state` par projet, un commit remplacé, lue par
  `agentic board` via `git fetch` : rien à héberger, aucun jeton, passe partout où passe git.
  Le prix : moins d'une minute de retard hors de la machine du runner, vrai direct sur elle.
  Détail dans [board.md](board.md).
- **Réversibilité** : facile, le tableau de bord ne lit que l'export et les événements.

## D-021 · Le runner seul écrit sur l'intégration, par avance rapide — proposée
- **Contexte** : le runner doit inscrire des questions, merger et clore pendant que
  l'utilisateur travaille dans son checkout, souvent sur cette même branche.
- **Alternatives** : écrire dans le checkout de l'utilisateur ; un second checkout de la même
  branche (`worktree add --force`) ; marquer la tâche `blocked` sur l'intégration.
- **Justification** : un worktree détaché à lui, puis `merge --ff-only` dans le checkout qui
  porte la branche (ou `update-ref` si aucun) : rien n'est écrasé, une course se rejoue sur le
  nouveau sommet. Ne plus toucher au fichier de tâche sur l'intégration après la prise évite
  les conflits au merge ; le lien tâche-question passe par `débloque`.
- **Réversibilité** : facile.

## D-020 · Une session de runner finit par une ligne de résultat — proposée
- **Contexte** : question ouverte 8, le format du résultat d'une session `claude -p`.
- **Alternatives** : `--json-schema` ; un fichier écrit par la session.
- **Justification** : `AGENTIC-RESULT: delivered | blocked | failed`, champs séparés par `|`,
  lisible par un humain dans le journal. Le runner ne croit pas la ligne sur parole : une
  livraison est recontrôlée (état, revue, `agentic verify`). Une seule validation par
  livraison (`V`) regroupe critères humains et merge.
- **Réversibilité** : facile.

## D-019 · `agentic export` est le contrat des tableaux de bord — proposée
- **Contexte** : un tableau de bord visuel, dans un dépôt à part, doit lire l'état d'un projet
  alors que les formats Markdown peuvent encore bouger.
- **Justification** : un JSON versionné (`version`), qui ne change que par ajout ; le tableau
  de bord ne lit jamais les fichiers Markdown. Le suivi du runner en direct passera par un
  second flux, d'événements, à définir avec le runner.
- **Réversibilité** : facile tant que `version` vaut 1.

## D-018 · Le cycle d'une tâche passe par des commandes, pas par l'édition à la main — proposée
- **Contexte** : « le dev ne coche jamais ses critères » restait de la prose.
- **Justification** : `agentic start` refuse une tâche non prête ; `agentic verify` est seul à
  cocher les critères `auto` et écrit la preuve ; `agentic tick` refuse le dev et exige une
  preuve ; `agentic state … review` refuse sans vérification verte ; `agentic close` refuse un
  critère ouvert. Le hook `Stop` ne bloque qu'une tâche en revue dont le code a changé depuis
  la dernière vérification verte : le dev peut s'arrêter pour parler pendant le travail.
- **Réversibilité** : moyenne.

## D-017 · Le dev merge, mais seulement après ton accord, redemandé par le hook — proposée
- **Contexte** : le socle disait « le dev ne merge jamais » ; il faut pourtant que quelqu'un
  merge au niveau 1.
- **Alternatives** : une commande `/agentic:merge` à part ; le reviewer merge.
- **Justification** : l'intention de la règle est « jamais sans accord ». `guard_git` répond
  `ask` à tout merge ou push vers l'intégration : la demande de permission est l'accord, une
  fois par merge. En `claude -p`, la même demande est refusée : le runner ne merge pas seul
  par ce chemin.
- **Réversibilité** : facile.

## D-016 · Les commandes se découvrent, elles ne s'apprennent pas — proposée
- **Contexte** : l'utilisateur oublie les noms des commandes.
- **Justification** : relais explicite en fin d'étape, `/agentic:help` qui dit quoi faire
  maintenant, même ligne au démarrage de session. Rien à mémoriser.
- **Réversibilité** : facile.

## D-015 · Paramètres du projet dans `.claude/agentic.json` — proposée
- **Contexte** : hooks et runner doivent lire branche d'intégration, dossier des tâches,
  commande de check.
- **Alternatives** : bloc dans le `CLAUDE.md` hôte ; `userConfig` du plugin.
- **Justification** : un script lit du JSON sans interpréter de prose ; `userConfig` est rangé
  côté utilisateur alors que ces valeurs sont propres au projet.
- **Réversibilité** : facile.

## D-014 · Dépôt sur GitHub, projets hôtes sur GitHub et GitLab, un seul utilisateur — proposée
- **Contexte** : projets personnels sur GitHub, professionnels sur GitLab, en nombre égal.
  Le système ne sert qu'à son auteur.
- **Justification** : les leçons partent toujours par `gh` vers ce dépôt ; la CI des projets
  hôtes a deux modèles ; les préférences personnelles sont le défaut, sans couche de style à
  part.
- **Réversibilité** : facile (changer d'hébergeur change l'outil d'envoi et la CI de ce dépôt).

## D-013 · Les leçons remontent par issue, et arrivent par release — proposée
- **Contexte** : une leçon apprise dans un projet doit profiter aux autres.
- **Alternatives** : chaque projet modifie sa copie ; pull request directe depuis le projet ;
  notification à chaque issue.
- **Justification** : l'issue garde la trace et laisse relire avant d'intégrer ; les autres
  projets ne reçoivent que du relu et versionné. Aucun hook « plugin mis à jour » n'existe :
  `SessionStart` compare les versions et affiche le CHANGELOG.
- **Réversibilité** : facile.

## D-012 · Installation par marketplace git et skills `init` / `migrate` — proposée
- **Contexte** : projets neufs et projets qui ont déjà leur système d'agents.
- **Alternatives** : cloner ce dépôt dans chaque projet ; script d'installation externe.
- **Justification** : la marketplace gère version, cache et mise à jour (`autoUpdate` à
  activer, désactivé par défaut pour une marketplace tierce). La doc n'offre rien pour copier
  des fichiers dans le projet : une skill interactive le fait, et peut interviewer.
- **Réversibilité** : moyenne.

## D-011 · Seuls les processus du dépôt principal écrivent dans la file — proposée
- **Contexte** : les sessions du runner travaillent dans des worktrees, donc sur des copies.
- **Alternatives** : chaque session écrit dans la file ; un service central.
- **Justification** : une question écrite dans un worktree n'est lue par personne. Un seul
  lieu d'écriture évite aussi les conflits entre sessions parallèles.
- **Réversibilité** : facile.

## D-010 · Le PM écrit les tâches sur la branche d'intégration — proposée
- **Contexte** : brainstormer et créer des tâches pendant que le runner tourne.
- **Alternatives** : une branche par modification de backlog ; backlog hors git.
- **Justification** : le runner lit les tâches sur l'intégration ; une branche par édition de
  backlog serait de la friction pure. L'exception au hook est limitée au dossier des tâches.
- **Réversibilité** : facile.

## D-009 · File de décisions dans un fichier, dépilée par `/agentic:decide` — proposée
- **Contexte** : en `claude -p`, l'outil de question est indisponible ; l'utilisateur répond
  quand il a le temps.
- **Alternatives** : questions bloquantes dans la session ; notifications seules ; issues.
- **Justification** : un fichier se lit et s'édite partout, survit aux sessions, et la skill
  offre le confort des questions à choix. Validé par l'utilisateur sur la simulation.
- **Réversibilité** : facile.

## D-008 · Un runner externe, une session `claude -p` par tâche — proposée
- **Contexte** : enchaîner des tâches sans que l'utilisateur relance chaque session.
- **Alternatives** : une longue session qui enchaîne ; subagents en arrière-plan ; tâches
  planifiées dans le cloud.
- **Justification** : contexte neuf par tâche, budget borné par tâche, indépendant de la
  session de l'utilisateur, parallélisable par worktree. Lancé dans un terminal à part,
  accepté par l'utilisateur.
- **Réversibilité** : moyenne (le format de résultat des sessions en dépend).

## D-007 · Critères d'acceptation obligatoires, avec méthode de vérification — proposée
- **Contexte** : demande de l'utilisateur : une tâche n'est valide que si ses critères le sont.
- **Alternatives** : DoD seule ; critères libres.
- **Justification** : un critère avec méthode peut être vérifié par un outil ou par quelqu'un
  d'autre que le dev ; le dev ne coche jamais ses propres critères.
- **Réversibilité** : facile.

## D-006 · « Prête ? » et « Conception » fusionnées en « Cadrage » — proposée
- **Contexte** : frontière jugée trop mince par l'utilisateur.
- **Justification** : une seule validation au lieu de deux, sans perte d'information.
- **Réversibilité** : facile.

## D-005 · Pas de plan mode — proposée
- **Contexte** : l'utilisateur travaille uniquement en mode auto et ne veut pas basculer.
- **Alternatives** : basculer en plan mode au cadrage.
- **Justification** : un subagent en lecture seule explore, une question valide. Même garantie,
  sans changement de mode.
- **Réversibilité** : facile.

## D-004 · Trois niveaux d'autonomie et une liste « jamais seul » — proposée
- **Justification** : l'utilisateur choisit où il intervient ; certaines actions restent
  humaines quel que soit le niveau.
- **Réversibilité** : facile.

## D-003 · Modèle de tâche inspiré d'un système « un fichier par tâche », allégé — proposée
- **Contexte** : comparaison d'un backlog en un seul fichier et d'un système complet jugé trop
  lourd.
- **Justification** : on garde un fichier par tâche, un index généré, des états, DoR/DoD, une
  section « Livré », et des décisions qui ont toujours une sortie. On laisse le reste.
- **Réversibilité** : moyenne.

## D-002 · Rôles interactifs en skills, isolement en subagents — proposée
- **Contexte** : agent « persona » portant des skills, ou agent = skill.
- **Justification** : un subagent ne peut pas poser de questions et ne voit pas la
  conversation ; il ne vaut que là où l'isolement rapporte (revue, status, exploration).
- **Réversibilité** : moyenne.

## D-001 · Livrer sous forme de plugin Claude Code — proposée
- **Contexte** : aujourd'hui on copie des fichiers à la main et les variantes divergent.
- **Alternatives** : copie de `.claude/` ; sous-module git.
- **Justification** : version, installation et mise à jour gérées ; espace de noms des
  commandes. Ce que le plugin ne peut pas livrer (permissions, `CLAUDE.md`) passe par
  `/agentic:init`.
- **Réversibilité** : moyenne.
