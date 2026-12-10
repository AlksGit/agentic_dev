# Changelog

Une section par version de `plugin.json`, la plus récente en haut. Le hook de début de session
montre à chaque projet les sections parues depuis sa dernière session : une ou deux phrases
chacune, ce qui change pour l'utilisateur.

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
