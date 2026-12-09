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

| `ble-protocol-design` | protocole applicatif sur GATT : document de format versionné, un message par notification, commandes acquittées, accusé applicatif et reprise, horloge et boot id, budget de débit, sécurité, tests | firmwares et appli, web |
| `inter-mcu-link` | liaison entre deux MCU ou cœurs : COBS/SLIP et CRC catalogué, timeouts mesurés, accusés, boot id, DMA, compteurs des deux côtés | firmwares, web |
| `data-recording` | enregistrer de bout en bout : compteurs par étape, brut d'abord, enregistrements avec CRC, flash sans mise à jour en place, SQLite WAL, exports auto-décrits, horodatage | firmwares, appli, outils, web |
| `sensor-driver` | pilote de capteur numérique : cœur portable, datasheet, relecture de config, FIFO, conversion, modèle hôte, récupération du bus | firmwares, web |
| `power-measurement` | budget par état puis mesure, instruments et leurs pièges, marqueurs, moyenne sur cycles, batterie | notes de banc, web |
| `hardware-bring-up` | première mise sous tension : ordre fixe, limite de courant, horloges, port de debug, boot report, audit du brochage contre le schéma, fiche par carte | notes d'analyse, web |
| `kotlin-multiplatform-desktop` | modules JVM partagés avec une appli Compose Desktop, Gradle, packaging MSI, BLE et série sur PC, tests hors écran | appli Kotlin, web |
| `pcb-altium` | Altium vu par un agent : ne jamais écrire ses fichiers, lire les sorties, versionner, OutJob, publication, revue depuis les sorties, liste de changements | dossier matériel, web |

Toutes sont construites.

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
