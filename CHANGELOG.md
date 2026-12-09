# Changelog

Une section par version de `plugin.json`, la plus récente en haut. Le hook de début de session
montre à chaque projet les sections parues depuis sa dernière session : une ou deux phrases
chacune, ce qui change pour l'utilisateur.

## 0.3.0
Skills de domaine (`domain_skills`) : `django-web`, `embedded-stm32`, `embedded-zephyr`, suivies
par le dev, posées en questions par le PM, appliquées par le relecteur ; une seule
vérification à la fois par projet ; le PM pèse le risque d'une tâche et liste ses entrées ;
un correctif vient avec son test, un écran modifié avec son aide.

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
