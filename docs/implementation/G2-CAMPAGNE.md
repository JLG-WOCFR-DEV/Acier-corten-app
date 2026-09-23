# Campagne G2 — protocole fixé avant calcul

Ce document fige les entrées de la campagne de convergence du comparateur. Aucun solveur de cette campagne n'a été lancé pour le produire. Les seuils sont ceux de [PROTOCOL.md](../mechanics/PROTOCOL.md). Ils ne sont pas assouplis.

## Versions

Le code de départ est le commit qui introduit ce fichier, après la recette G1. Le manifeste de chaque exécution devra recopier `git rev-parse HEAD` au lancement. Une exécution dont le code a changé ensuite n'est pas réutilisée.

Empreintes des entrées déjà versionnées :

| Fichier | sha256 |
|---|---|
| `examples/mechanical/perforated.json` | `a97315e3560e7bceeca26bac524bab1a3438685dea10bb029b1ae5273be0b1e6` |
| `examples/02-round-holes.svg` | `7392bbf04c3f70e0dabffbf41638ce0d01384964b2beb26f9e57621cd94f678b` |
| `examples/mechanical/square.json` | `b0bb5c6513a7d99f1694c46300cdfe1f2997c8fef7fcb5f92297e65e99799a34` |

`square.json` est une plaque 300 × 300 mm simplement appuyée. `perforated.json` est une plaque 300 × 600 mm encastrée. Ces deux cas historiques ne forment pas la paire compatible de G2.3.

## Paire compatible

Les deux géométries partagent tout sauf le motif :

- Format extérieur 300 × 600 mm, une pièce, repère source SVG Y descendant.
- Pleine : rectangle de ce format, sans évidement.
- Ajourée : `examples/mechanical/perforated.json`, source `examples/02-round-holes.svg`.
- Appui : pourtour encastré. Épaisseurs étudiées séparément : 1, 1,5, 2 et 3 mm.
- Pression 10⁻⁵ MPa vers +Z, gravité nulle. Le poids propre n'est pas ajouté à cette série.
- Matière : acier élastique générique expérimental du cas, E 210 000 MPa, ν 0,3, ρ 7 850 kg/m³, fy absente, qualification expérimentale. Ce n'est pas l'acier acheté.
- Maille : taille initiale 50 mm, 3 niveaux, 4e niveau seulement si le 3e n'a pas atteint le critère et sans dépasser `max_levels`. Ressources inchangées : 200 000 triangles, 120 s Gmsh, 2 CPU, 3 072 Mio, 360 s solveur.
- Avant le premier solveur, le contrôle doit refuser la campagne si les deux contours extérieurs normalisés ne couvrent pas le même rectangle 300 × 600 mm.

Chaque épaisseur a son propre dossier d'étude Code_Aster. Aucun champ n'est interpolé entre épaisseurs. La même pression n'implique pas la même force de poids propre ; ici la gravité est nulle, donc le poids propre calculé est nul et la masse affichée reste distincte de la charge.

## Reproduction IF1.7, avant la campagne

L'étude historique Aster 2 et 3 mm du journal IF1.7-R1 est `not_converged` malgré une exécution terminée. La reproduction utilise une plaque 100 × 80 mm, maille de projet 50 mm, Code_Aster, épaisseurs 2 et 3 mm, et les mêmes seuils. Elle sert à retrouver la courbe ou à distinguer maille grossière, référence incompatible et erreur de code. Son résultat historique n'est pas présenté comme la campagne convergée.

## Seuils et lectures

| Grandeur | Seuil |
|---|---:|
| Résidu global de forces | ≤ 1 % |
| Résidu global de moments | ≤ 1 % |
| Déplacement maximal, deux derniers niveaux | ≤ 1 % |
| Champ échantillonné / déplacement maximal | ≤ 1 % |
| Comparaison entre solveurs, dans le domaine du protocole | ≤ 5 % |

Positions d'observation : grille 13 × 13 du protocole, hors évidements, interpolation linéaire sur les sommets. Code_Aster : contraintes de face DKT. CalculiX, pour au moins deux épaisseurs par géométrie : déplacements aux mêmes positions physiques ; contraintes S6 de Gauss décrites sans seuil de 5 % sur les pics.

`completed` n'est pas `satisfactory`. `satisfactory` sur un calcul isolé n'est pas une convergence. `converged` n'est écrit que pour une étude dont les critères de déplacement sont atteints. Une divergence n'est pas un flambement. Aucune loi en t⁻³ n'est imposée.

## Hors campagne

CalculiX sur cette paire vient après les études Aster, pas à leur place. La qualification physique reste `not_evaluated`. Les alertes élastiques et l'absence de certificat matière ne prédisent ni la résistance, ni le pli permanent, ni la fatigue.

## Résultats mesurés le 23 septembre 2026

Les seuils ci-dessus n'ont pas été modifiés. Le dossier `artifacts/grok-suite/G2-20260923/` est produit par `scripts/run_g2_campaign.py` au commit `8a9706e`, puis complété après interruption sans relancer une étude dont `study.json` était `completed`. Le résumé est `summary.json`, les tableaux sont dans `index.html`.

| Étude | Exécution | Statut numérique | Niveaux | Dernier écart déplacement / champ |
|---|---|---|---:|---|
| IF1.7 Aster 2 et 3 mm, 100 × 80 mm | terminée | `not_converged` | 4 | 2,42 % / 4,28 % |
| Aster pleine et ajourée, 1 / 1,5 / 2 / 3 mm | terminée | `satisfactory` | 3 | au plus 0,26 % / 0,48 % |
| CalculiX pleine, 1 et 3 mm | terminée | `not_converged` | 4 | 0,98 % / 1,22 % et 0,84 % / 1,08 % |
| CalculiX ajourée, 1 et 3 mm | terminée | `satisfactory` | 4 et 3 | 0,64 % / 0,64 % et 0,74 % / 0,85 % |

Les déplacements maximaux IF1.7 coïncident avec ceux du 22 septembre aux quatre tailles de maille. Le rapport des déplacements les plus fins, 2 mm sur 3 mm, vaut 3,375, soit (3/2)³. Le pourtour est encastré : la formule de Navier ne sert pas de critère. Le blocage est l'écart entre les deux derniers maillages d'une plaque petite devant la maille initiale de 50 mm.

Sur la paire 300 × 600 mm, le rapport des déplacements Aster 1 mm / 3 mm vaut 27,0 pour les deux géométries. Les masses suivent l'épaisseur : 1,413 à 4,239 kg pour le plein de 180 000 mm², et 1,252 à 3,757 kg pour l'ajouré de 159 533 mm². Les bilans de forces et de moments passent. `satisfactory` n'est écrit que pour ces études-là.

Les comparaisons de déplacement, aux mêmes positions physiques, donnent 149 points ajourés et 169 points pleins. L'ajouré 1 et 3 mm est `satisfactory`, avec un écart inférieur à 0,8 %. Le plein est `insufficient` parce que l'étude CalculiX n'est pas convergée ; l'écart de déplacement mesuré reste inférieur à 1 %, donc en dessous du seuil de 5 % entre solveurs. Les pics de contrainte ne sont pas jugés par ce seuil : faces DKT d'un côté, enveloppe de Gauss S6 de l'autre. Exemple à 1 mm plein : 0,395 MPa et 0,298 MPa.
