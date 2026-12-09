# CLAUDE.md — agentic_dev

Ce dépôt construit **agentic**, un plugin Claude Code : un système d'agents réutilisable (PM,
Dev, Review, Status, skills de domaine) avec ses règles, ses hooks et son runner, à
installer dans des projets hôtes. Le design fait foi : `docs/design/` (commencer par README.md).

## Règle absolue : rien d'un projet réel

- Aucun nom de projet, client, produit, carte, branche, composant ou matériel propre à un
  projet. Garder la leçon générique, retirer le nom propre. Inventer les exemples.
- Ce qui dépend du projet devient un paramètre du projet hôte.
- Avant tout commit : relire `git status` et le diff entier en cherchant les noms propres.
  Le hook `.githooks/pre-commit` (`git config core.hooksPath .githooks`) refuse ceux de
  `<git dir>/private-names.txt`, liste locale jamais versionnée : y ajouter tout nouveau nom.

## Sources : `docs/claude/` (local, non versionné)

Variantes copiées de vrais projets : les lire, ne jamais les citer telles quelles ni les
modifier. Les dossiers `worktrees/` ne servent qu'à repérer des patterns (format du backlog, du
journal de décisions, des retours de revue). Dans variant3, le `dev-hard.md` à la racine est
plus récent que celui du worktree.

## Disposition

- `.claude-plugin/` manifeste et marketplace ; `skills/`, `agents/`, `hooks/` : le plugin.
- `tests/` : tests des scripts (`python -m unittest discover -s tests`).
- `docs/design/` : design, journal de décisions, questions ouvertes.

## Comment travailler ici

- Skills et agents sont des prompts : court, impératif, une règle par ligne, la raison quand
  elle n'est pas évidente. Pas de redite entre fichiers ; `SKILL.md` sous 500 lignes.
- Une règle doit être vraie hors de son projet d'origine. Le savoir de domaine va dans une skill
  de savoir-faire, pas dans le socle.
- Une règle qu'on peut faire appliquer (permission, hook) ne reste pas en prose.
- Tout script de hook a ses tests ; les lancer après chaque changement.
- Scripts en Python, bibliothèque standard seulement (portable Windows, pas d'installation).
- Doute sur Claude Code (frontmatter, hooks, settings, plugins) : vérifier dans la doc
  officielle (agent `claude-code-guide`), ne pas répondre de mémoire.
- Un choix structurant s'inscrit dans `docs/design/decisions.md`.
- Français avec l'utilisateur, anglais dans le code et les commits.
- Pas de commit ni de push sans demande explicite.
