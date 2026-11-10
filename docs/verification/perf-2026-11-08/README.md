# Analyse plus rapide et matière prise en compte — 8 novembre 2026

Plan établi le 7 novembre avec Codex (deux tours, puis une relecture du code livré), à partir de mesures sur la machine de développement. Ce compte rendu couvre les deux premiers lots. Pour les lots suivants, voir [§4](#4-suite-convenue).

## 1. Le constat de départ

Les budgets de performance passaient tous, mais ils ne chronomètrent que `geometry.analyze()` sur des grilles de 3 000 et 6 669 trous. Or le motif le plus dense du catalogue en compte 240.

Mesure de bout en bout sur `atelier-gradient` (220 trous), commande `analyze` envoyée à un worker préchauffé, comme le fait l'application :

| Étape (cProfile, 4,84 s au total) | Durée |
|---|---:|
| Contrôles géométriques (`geometry.analyze`) | 0,35 s |
| **Comparaison du DXF relu, `hausdorff_distance` global** | **2,87 s** |
| Relecture du DXF (`read_dxf`, ezdxf) | 0,99 s sous profileur, 0,29 s sans |
| Lecture du SVG, planéité, fichiers, instantané | le reste |

La distance de Hausdorff entre deux frontières de 10 785 et 14 532 points compare chaque sommet à tous les segments de l'autre frontière.

## 2. Lot 1 : un changement de matière rend l'analyse à refaire

**Défaut reproduit** sur une copie de projet réel. Passer E de 210 000 à 105 000 MPa laissait `dirty=false`. Or le rapport d'analyse reprend la matière du projet : `project_rules` lui transmet `material`, utilisé par `flatness`. La flèche, les ratios de résistance, les constats et le verdict restaient donc ceux de l'ancienne matière, présentés comme courants.

**Correction** (`projects._configure`, `_analysed_material`) : changer ce que le rapport reprend de la matière rend l'analyse à refaire. Les champs concernés sont le nom cité, E, la densité, la limite élastique, sa source et sa plage d'épaisseur. Le coefficient de Poisson n'y entre pas : seuls les calculs par éléments finis le lisent.

**Conséquences voulues :**

- **Avant nouvelle analyse :** les revues de découpe et de dossier sont fermées, et le calcul mécanique est refusé (« Analyser la version actuelle »).
- **Après nouvelle analyse :** elle crée une révision, et la revue de découpe est à refaire. Un test (`test_material_and_workshop_profile_change_only_dossier`) garantissait l'inverse pour un changement de E. Il est scindé :
  - un changement que l'analyse ignore (Poisson) ne touche toujours que le dossier ;
  - un changement de E ferme les deux revues jusqu'à la nouvelle analyse.
- **Études de variantes :** la préparation de leurs tests relance l'analyse après avoir changé la matière.

**Tests :**

- E/2 donne une flèche ×2 ; une limite élastique /2 donne un ratio ×2 ;
- le renommage est cité par le nouveau rapport ;
- Poisson seul garde l'analyse.

## 3. Lot 2 : comparaison DXF par contour

`dxf.compare` apparie d'abord chaque contour d'origine à un contour relu : le plus proche de son premier sommet, sans doublon. Il prend ensuite le plus grand écart des paires. Sur un appariement un pour un de tous les contours, ce maximum majore la distance entre les frontières entières, quel que soit l'appariement : une mauvaise paire ne peut que gonfler l'écart, jamais faire accepter.

- **Valeur sous la tolérance :** le fichier est accepté avec cette borne.
- **Sinon, ou sans appariement possible :** contours en nombre différent, doublon, relecture invalide. **La distance globale exacte décide, comme avant.** Un refus publie donc toujours la valeur exacte.
- **Gardes inchangées :** validité, topologie et différence d'aire.

| Vérification | Résultat |
|---|---|
| Catalogue entier, avec et sans arcs, relecture exacte et relectures décalées de 0,1 et 1 mm | **222 cas, aucune décision différente** de l'ancien calcul ; la borne publiée égale la distance exacte dans tous les cas |
| Tests ajoutés (`test_dxf_export.py`) | borne = distance exacte sur un trou déplacé ; aucun appariement si les contours diffèrent en nombre ; repli exact quand la borne ne peut pas accepter ; trou déplacé de 1 mm refusé avec sa distance exacte |
| Corpus DXF existant | 51 tests réussis |
| Comparaison sur `atelier-gradient` | 2,855 s → 0,019 s |

## Nouveau budget de bout en bout

`test_real_motif_analysis_budget` mesure ce que l'utilisateur attend sur `atelier-gradient`. Le projet est créé hors chronomètre. Chaque mesure envoie une commande native (enveloppe, identifiant, contexte attendu, donc journal et reçus compris) à un worker préchauffé neuf, jusqu'à sa sortie. On retient la médiane de trois. **Budget : 1,5 s.**

| Mesure (`pytest -n 0 -m budget`) | Avant | Après |
|---|---:|---:|
| **Commande `analyze`, `atelier-gradient`** | **4,23 s** | **1,11 à 1,22 s** (médianes de trois) |
| Analyse 3 000 trous, `analyze()` seul | 1,72 s | 1,80 à 1,94 s |
| Analyse 6 669 trous, `analyze()` seul | 4,12 s | 4,13 à 4,47 s |

Les mesures « après » ont été prises avec une charge de 1,3 à 6 (Codex travaillait en parallèle) ; les grilles synthétiques ne bougent pas, comme attendu.

## 4. Suite convenue

| Lot | État |
|---|---|
| 3. Relecture DXF plus rapide | **Reporté**, d'un commun accord : `read_dxf` prend 0,29 s, et l'objectif « analyse complète < 1,5 s » est déjà tenu. |
| 4. Diagnostic Gmsh/Docker hors du chemin d'ouverture | **Fait**, voir [§6](#6-lot-4--le-diagnostic-après-louverture). |
| 5. Recette native sur un binaire reconstruit | À faire avec l'utilisateur : 8 lignes sur 34 aujourd'hui. |
| Cache de réanalyse, transport binaire de la 3D, optimisation des grilles synthétiques | Reportés : à environ 1 s par analyse réelle, leur gain n'est plus démontré. |
| Remontage 3D à chaque changement de finition, projets avec exports | À mesurer avant toute promesse. |

Autre piste repérée en chemin, non mesurée : l'aperçu des corrections (`corrections.py:43`, `:75`) et le nettoyage des images (`raster_cleanup.py:60`, `:93`) calculent eux aussi des distances de Hausdorff globales.

## 5. Vérifications

- **Suite Python rapide :** 2 162 réussis, 1 ignoré et 4 échecs au premier passage. Trois échecs venaient du lot 1, les tests ci-dessus sont adaptés. Le quatrième, `test_optional_mechanics_is_not_an_examination_precondition`, passe seul deux fois sur deux, et le passage complet avait lieu pendant que Codex tournait. **Passage final, au repos : 2 168 réussis, 1 ignoré, aucun échec** (171 s).
- **Ruff :** réussi.
- **Frontend :** inchangé.
- **Relecture de Codex :** il a relevé deux écarts, tous deux corrigés.
  - Le budget contournait le journal natif : la mesure passe désormais par l'enveloppe native.
  - Le nom de la matière restait périmé dans le rapport : il entre désormais dans l'invalidation.

## 6. Lot 4 : le diagnostic après l'ouverture

Au démarrage natif, l'application attendait le diagnostic de la machine (Gmsh, Docker, images des solveurs) avant d'ouvrir la bibliothèque et le projet demandé. Chaque sonde accepte jusqu'à 15 s. Le moteur ne sert qu'une requête à la fois : le diagnostic ne peut donc pas tourner en même temps que l'ouverture.

- **Ordre** (`shell/startup.ts`, appelé par `App.tsx`) : bibliothèque, puis projet demandé, puis diagnostic. Il n'est pas attendu par l'ouverture, et il tourne même si l'ouverture échoue, mais plus une fois la fenêtre fermée. Pendant qu'il tourne, les actions restent désactivées, comme pendant toute requête : seul l'état des solveurs arrive après le projet.
- **Sondes en parallèle** (`doctor.py`) : Gmsh à côté de la chaîne Docker, puis les deux images ensemble. Le pire cas passe de quatre attentes de 15 s à deux. Mesure ici : 0,42 s → 0,17 à 0,22 s.
- **Tests :**
  - `tests/startup.test.mjs`, avec un faux moteur à une requête à la fois qui refuse tout chevauchement : un diagnostic retardé de 1,5 s laisse l'ouverture sous 100 ms, et l'ordre est bibliothèque, projet, diagnostic. Deux autres cas : ouverture en échec, fenêtre fermée.
  - `tests/test_doctor.py` : quatre sondes de 0,3 s finissent en moins de 0,9 s.
- **Non vérifié :** le démarrage dans le binaire Tauri ; la séquence est testée en Node, pas dans la fenêtre native.

