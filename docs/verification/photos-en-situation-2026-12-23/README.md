# Photos de brise-vues en situation (23 décembre 2026)

**Sur les 11 photos que l’application lisait mal, 5 donnent maintenant un dessin juste en un clic, et 1 un dessin à reprendre dans les branches fines. Les 5 autres restent fausses.** Aucune des 11 ne passe plus sans avertissement ni blocage au réglage par défaut. Suite du [pilote de 60 panneaux](../pilote-brise-vues-2026-12-22/README.md).

## Cause

L’application comparait seulement la luminosité. Dehors, un mur à l’ombre, du bois ou du feuillage sont aussi sombres que le métal : aucun seuil ne les sépare. La couleur, elle, les sépare souvent.

## Ce qui change

- **Trois lectures** ([image_reading.py](../../../src/oxypanel/image_reading.py)) : luminosité, rouge ou vert (rouille devant du feuillage), chaude ou froide (rouille devant un mur gris, ou métal gris devant du bois). La luminosité reste le réglage par défaut, au pixel près.
- **Lectures proposées.** « Comparer le motif » montre jusqu’à quatre vignettes, avec leur seuil. Rien ne change avant un clic. Seule la partie cadrée de l’image compte.
- **Avertissement « Lecture de l’image incertaine ».** Il met la découpe « à faire valider » dans deux cas : au moins 5 % des zones unies sont trop proches du seuil, ou une lecture par la couleur, nette, contredit la luminosité sur au moins 10 % d’entre elles.

## Résultats sur les 60 panneaux redressés

| | Seuil 128 | Première lecture proposée |
|---|---:|---:|
| 49 panneaux déjà fidèles : lecture signalée incertaine | 16 | 0 |
| 49 panneaux déjà fidèles : métal séparé | 13 | 6 |
| 11 photos fausses : lecture signalée incertaine | 10 | 5 |

La onzième, `a39a6`, est bloquée pour métal séparé. À 128, les 16 signalements visent surtout un seuil mal placé : la proposition le corrige.

| Photo | Première proposition | Dessin, jugé à l’œil |
|---|---|---|
| `a8746`, `7374a`, `68220`, `4c534` | Chaude ou froide, inversée | Juste. Restent de petits îlots à retirer ; `4c534` garde l’avertissement, à cause des veines du bois |
| `4061f` | Chaude ou froide | Juste |
| `f5886` | Chaude ou froide | Troncs justes, branches fines coupées ; bloqué pour métal séparé |
| `68614`, `ab02c`, `efc4a` | Couleur | Faux, signalé et bloqué |
| `16a0f` | Rouge ou vert, inversée | Faux, signalé et bloqué. La vignette « Luminosité » est meilleure |
| `a39a6` | Luminosité | Faux : un objet cache le bas du panneau. Bloqué, sans avertissement de lecture |

Les 49 autres restent fidèles, sauf une branche perdue sous un reflet de `fff97`. Détail : [resultats.json](resultats.json).

## Limites

- **Les seuils de l’avertissement ont été réglés sur ces mêmes 60 images.** Leur taux de réussite ailleurs n’est pas connu.
- La couleur d’un JPEG est moins fine que sa luminosité : les bords sont un peu moins nets.
- Ici, les photos de biais ont été redressées avant l’import. L’application le fait [depuis](../photos-de-biais-2026-12-23/README.md).
- Une correction du dessin (pont, trou) crée un SVG : l’avertissement n’y figure plus. Il faut choisir la lecture avant de corriger.
- P4 du pilote est [corrigé depuis](../pilote-brise-vues-2026-12-22/README.md#p4-corrigé-le-23-décembre).

## Niveau de vérification

Parcours Python réel sur les 60 panneaux, dessins contrôlés à l’œil sur vignettes. Fenêtre de comparaison affichée sans écran, en clair et en sombre, avec les réponses du vrai moteur pour `f5886`. [Revu dans l’application installée](../recette-photos-2026-12-23/README.md) le 23 décembre, avec `a8746`. Rejeu : [rejouer.py](rejouer.py).
