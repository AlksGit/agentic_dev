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
| `web-3d-demo` | pages de démo three.js en un seul fichier : contraintes d'un artefact publié (pas d'import map, tout inliné, 16 Mo), build en un IIFE, performances (BVH), formes (boîtes arrondies, tubes à rayon variable, biseaux), matériaux qui disent la fonction, éclairage d'environnement sans bloom, panneau soigné (contrôles segmentés, clic pour inspecter, barre d'échelle, mode présentation, bilingue, puce de version), capture headless déterministe, livraison zippée | dev-meca, parties 1, 3, 7 à 10, 14 |
| `web-3d-demo/organic-placement` | poser des pièces sur un maillage organique : raycast, normale moyennée, courbes continues, dégagements, coques moulées | dev-meca, parties 2, 4 à 6 |
| `cad-solidworks` | piloter SolidWorks par COM : liaison tardive ou précoce, échecs silencieux, relire l'arbre au lieu de deviner, vérifier ce qu'une fonction a produit, assemblages par plans, révolutions, splines | dev-meca, partie 11 |
| `mech-design` | concevoir pour l'assemblage et la fabrication : visserie avant le reste, familles de pièces, découpage dicté par le procédé, liaisons réglables et glissières, mesurer ce qu'on annonce | dev-meca, partie 12 |
| `pcb-kicad` | chaîne KiCad scriptée sous Windows, budget de broches, revue électrique, schéma lisible par un humain, règles du fabricant, placement puis routage depuis une carte neuve à chaque fois | dev-hard, parties 1 à 4 |
| `django-web` | **construite** : settings en package, services/selectors, `DecimalField` pour l'argent, migrations jamais retouchées, un code pour plusieurs clients (échelle réglage → module → option → fichier propre), front HTMX sans SPA, mobile, tests (bout en bout souvent opt-in, un pytest à la fois) | `CLAUDE.md` et agents d'un projet Django |
| `embedded-stm32` | **construite** : zones `USER CODE` de CubeMX, `.ioc` seul pour les périphériques, build sans l'IDE, C sur microcontrôleur (volatile, timeouts, retours HAL), FreeRTOS, MISRA | snippets d'un ancien système |
| `embedded-zephyr` | **construite** : `west`, overlays devicetree, Kconfig, logging, work queues, Bluetooth LE sur nRF | snippets d'un ancien système |
| `android-kotlin` | à construire : Kotlin, Jetpack Compose, Gradle, tablette et smartphone | à recueillir |
| `python-desktop-ui` | applications PySide6 au thème sombre `qdarkstyle`, graphiques matplotlib (backend QtAgg), choix d'un port série qui affiche le périphérique réel et pas seulement `COMx` | notes de préférences Python, `CLAUDE.md` d'un projet |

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
