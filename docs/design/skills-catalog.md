# Catalogue des skills de savoir-faire

Ce que les variantes contiennent comme savoir de domaine ou préférences, et où ça va. Le savoir
est générique ; tout ce qui nomme un projet, une carte ou un client est retiré.

Une skill de domaine a une description qui commence par « Domain knowledge », et deux
sections lues par les rôles : `## Demander` et `## Refus automatique` (D-033). Le projet les
nomme dans `domain_skills`.

Chaque skill suit la divulgation progressive : un `SKILL.md` court (quand l'utiliser, règles
principales, checklist), et des fichiers de référence chargés à la demande.

| Skill | Contenu | Source |
|---|---|---|
| `django-web` | settings en package, services/selectors, `DecimalField` pour l'argent, migrations jamais retouchées, un code pour plusieurs clients, front HTMX sans SPA, mobile, tests | `CLAUDE.md` et agents d'un projet Django |
| `android-kotlin` | modules JVM testables sans appareil, Bluetooth LE (permissions par version, rythme des scans, GATT sérialisé), service de premier plan, écritures groupées, graphiques décimés, mise en page par taille de fenêtre, traductions testées | deux applis Kotlin/Compose |
| `python-desktop-ui` | pyproject, un moteur et une façade Qt, threads et signaux, textes et thème en tables testées, appareils par numéro de série, faux banc enregistré, pièges Windows, thème sombre et matplotlib QtAgg | outils de banc, notes de préférences |
| `embedded-stm32` | CubeMX (`USER CODE`, un `.ioc` par carte, build CMake), périphériques et timing, mémoire externe, basse consommation et démarrage, FreeRTOS, MISRA | snippets d'un ancien système, historique de firmwares |
| `embedded-zephyr` | `west`, overlays, Kconfig figé, patchs du SDK gardés par le build, nRF5340 double cœur, UARTE rapide, Bluetooth LE (abonnements, accusé applicatif, paramètres mesurés) | snippets d'un ancien système, historique de firmwares |
| `hardware-bench` | inventaire du banc, identifier par numéro de série, prouver la liaison, sauvegarde et relecture, cible muette, compteurs par étape, essais longs et surveillances qui n'en réparent rien | notes de banc et outils de flashage |
| `measurement-analysis` | fréquence mesurée, enregistrements troués refusés, plancher de bruit, témoin simultané, figures qui portent leurs paramètres, contrôleur indépendant | outils d'analyse spectrale, rapports de démo |
| `web-3d-demo` | page three.js en un seul fichier ; références : placement sur un maillage organique, apparence et panneau, capture et publication, édition de longs scripts | dev-meca, parties 1 à 10 et 14 |
| `cad-solidworks` | piloter SOLIDWORKS par la SOLIDWORKS API, échecs silencieux, relire l'arbre, vérifier ce qu'une fonction a produit | dev-meca, partie 11 |
| `mech-design` | conception pour l'assemblage et la fabrication, indépendante de l'outil | dev-meca, partie 12 |
| `pcb-kicad` | chaîne KiCad scriptée, budget de broches, pièces, revue électrique, schéma lisible, règles du fabricant, placement puis routage, sorties ; références : chaîne d'outils, schéma, routage | dev-hard et ses notes |

Toutes sont construites. Pistes : `ble-protocol-design`, `kotlin-multiplatform-desktop`,
`power-measurement`, `data-recording`, une skill PCB pour Altium.

## Ce qui ne devient pas une skill de domaine

- « Travailler avec l'utilisateur » (rapport court en français, des chiffres plutôt que des
  adjectifs, options avec recommandation, mode absence) : déjà dans le socle, tous rôles.
- Les paramètres d'un fabricant (règles de gravure, catalogue de pièces) : paramètre du
  projet hôte, la skill dit seulement où les lire.
- Les sections « reste à faire sur la carte X » : journal du projet, reste dans le projet.

## Préférences personnelles

Le plugin a un seul utilisateur : ses préférences (thème sombre, style des pages de démo) sont
le comportement par défaut des skills, pas une couche à part. On les affine au fil des projets,
par le même circuit que les leçons.
