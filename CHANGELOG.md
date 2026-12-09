# Changelog

Une section par version de `plugin.json`, la plus récente en haut. Le hook de début de session
montre à chaque projet les sections parues depuis sa dernière session : une ou deux phrases
chacune, ce qui change pour l'utilisateur.

## 0.2.0
`/agentic:status` et un état du projet affiché au début de chaque session ; le relecteur lit
la branche d'intégration dans la config ; `agentic board` trouve tout seul le build du tableau
de bord ; les hooks tournent aussi sous Linux sans `python` (Kubuntu : `python3`).

## 0.1.0
Première version : PM, dev, relecteur, file de décisions, runner, page de validation, prise
partagée, publication de l'état et tableau de bord multi-projets.
