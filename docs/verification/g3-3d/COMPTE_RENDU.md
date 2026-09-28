# G3 — vue 3D du calcul Plein déjà terminé, 28 septembre 2026

Fenêtre de `release-a815ed6fceb140f7`. Projet `plein-20260928-053206-mtq12ubh`, révision `revision-82ec2eaa9b2a`, calcul affiché `calculation-460bd96cbd8d`. Aucun nouveau solveur. Le second calcul du même projet a les mêmes grandeurs.

## Ce qui correspond au fichier

| Grandeur | `run.json` | Fenêtre |
|---|---|---|
| Épaisseur | 2 mm | 2 mm |
| Masse | 6,3585 kg | 6,359 kg |
| Poids à 9,80665 m/s² | 62,36 N | 62,36 N |
| Déplacement maximal | 0,0067887 mm | 0,006789 mm |
| von Mises maximal | 0,2159 MPa | légende 0 · 0,108 · 0,2159 MPa |

La face +Z est colorée, axe X rouge, Y vert, Z bleu. Légende : « Contrainte équivalente de von Mises · MPa ». Le texte dit que les couleurs ne sont pas un verdict de résistance et que la qualification physique n’est pas évaluée.

Captions lues : « Géométrie non déformée », « Déformée élastique ×1 · épaisseur réelle », « Déformée élastique ×1 000 · épaisseur réelle ». Captures : `face-x1.png`, `amplifiee-x1000.png`.

Coupe : « Plan Z = -0,09695 mm. La face coupée n’est pas une contrainte calculée. » La page indique « Résistance matière non évaluée · pli permanent non calculé ». L’option « Rapport à la limite élastique » est inactive. Aucune fatigue n’est annoncée.

Le journal du processus, avec une demande de vieux OpenGL, contient encore `Vue3D` `kind=result`, `solver=aster`, `status=rendered`, 938 triangles. Le message « La vue 3D nécessite WebGL 2 » n’est pas apparu. Le nom du processeur graphique n’est pas dans ce journal.

## Non établi

- La sonde n’a pas renvoyé de valeur sur la face colorée. Un clic a seulement affiché « Aucune face de métal visible à cet endroit. »
- `Alt+1` n’a pas montré l’onglet géométrie. Le canevas est focusable et nommé.
- Aucun lecteur d’écran n’est installé (`orca` absent).
- `text-scaling-factor` 2,0 laisse le bouton Bibliothèque à 91 × 32 px, comme à 1,0. Le réglage a été remis à 1,0. Ce n’est pas un essai de texte à 200 %.

Deux brouillons ouverts par erreur pendant la séance, Chevrons et Sous le seuil, ont été supprimés. Le projet Plein n’a pas été réécrit.
