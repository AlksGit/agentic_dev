# Questions ouvertes

Points que la documentation officielle ne tranche pas clairement. À vérifier (doc, puis essai)
avant de construire ce qui en dépend.

| # | Question | Dépend | Comment trancher |
|---|---|---|---|
| 2 | Quels champs reçoit `SubagentStop`, et peut-on filtrer par type d'agent ? | cocher les critères après revue | doc des hooks, essai |
| 3 | Un subagent au premier plan peut-il poser une question à choix ? | reviewer interactif au niveau 0 | essai |
| 4 | Les tâches planifiées dans le cloud chargent-elles un plugin installé localement ? | runner hors du poste | doc |
| 5 | La sortie de `SessionStart` est-elle recalculée à chaque session, y compris à la reprise ? | hook `status` | essai |
| 6 | Python est-il disponible partout, ou faut-il des scripts sans dépendance (PowerShell, binaire) ? | `bin/`, hooks | inventaire des postes |
| 7 | Une commande lancée en arrière-plan depuis une session survit-elle à sa fermeture ? | lancer le runner via `/agentic:run` | essai |
| 8 | Format du résultat structuré d'une session `claude -p` (livrée / bloquée + question / échec) | runner | `--output-format json` et un schéma à nous |
| 9 | En `claude -p` (runner), le plugin se met-il à jour ? Un worktree est-il un dossier « de confiance », condition pour que `extraKnownMarketplaces` s'applique en `-p` ? | runner | essai |
| 11 | Les valeurs `userConfig` sont stockées dans les réglages utilisateur : sont-elles par projet ou globales ? | paramètres simples | essai |

## Tranchées par essai (2026-12-07)

Essais `claude -p --permission-mode auto --permission-prompts none`, modèle haiku, dans un
dépôt jetable avec un remote local. Coût total inférieur à 0,02 $.

| Question | Résultat |
|---|---|
| Un refus de `guard_git` tient-il en mode auto ? | Oui : `git reset --hard` bloqué par le hook, message transmis au modèle, fichier intact |
| Un `ask` du hook en `claude -p` sans demandes ? | Refusé automatiquement, rien n'est poussé : le runner ne peut pas pousser vers l'intégration seul, comme voulu |
| `Bash(git reset *)` bloque-t-il `git reset` sans argument ? | Oui |

Restent ouverts sur ces points :
- l'`ask` en session interactive en mode auto : à constater à la main (une demande doit
  s'afficher) ;
- l'outil PowerShell n'existe pas en `claude -p` ; en interactif, seules les règles `Bash(...)`
  ont été vérifiées, le hook couvre PowerShell par son matcher ;
- si `python` est absent du poste, le hook échoue sans bloquer : `permissions.deny` reste alors
  la seule couche. À détecter dans `/agentic:init`.
