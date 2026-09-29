# R5 — bibliothèque, texte à 200 % et aperçu

Écran traité : la bibliothèque des motifs. Aucun solveur. `ETAT_LIVRAISON.md` n’est pas modifié. Le release installé `release-58ba79ab89a0432c` n’est pas remplacé.

La page a été mesurée dans Chromium, sur l’application servie en local, à 1280×720, à 1280×560, puis avec une police utilisateur doublée. `orca` n’est pas installé. La compétence Impeccable n’est pas disponible : la méthode de remplacement est la mesure des tailles calculées et des rectangles visibles.

## Avant

Ouvrir Ramures laissait l’aperçu plus haut que la fenêtre. À 1280×720, l’image commençait à 612 px et la mention du bas, « Création de projet disponible dans l’application installée », occupait 1 421–1 461 px. L’épaisseur, la masse volumique et cette mention n’étaient pas à l’écran. Le panneau ne défilait pas en interne. Échap laissait l’aperçu ouvert.

La racine imposait `font-size: 13px`. Doubler la police utilisateur portait la racine à 26 px, mais le titre restait à 32 px et « Voir le motif » à 12 px.

## Après

La racine vaut `81.25%` de la police utilisateur : 13 px quand celle-ci est à 16 px, 26 px quand elle est doublée. Les textes de la bibliothèque sont en `rem`. Le titre passe de 32,0 px à 64,0 px, « Voir le motif » de 12,0 px à 24,0 px, et le titre de l’aperçu de 18,0 px à 36,0 px. Aucun débordement horizontal.

L’aperçu est limité à la hauteur de la fenêtre. L’image, les unités et la commande du bas restent dans la zone visible ; les explications défilent entre les deux. Échap ferme l’aperçu avant de quitter la bibliothèque et rend le focus à « Voir Ramures ». Une boîte de dialogue ouverte, comme les commandes, garde Échap.

| Situation | Commande visible | Épaisseur et kg/m³ | Image |
|---|---|---|---|
| 1280×720, police habituelle | 650–689 px | oui, « 7 850 kg/m³ » entier | 92–222 px |
| 1280×560 | 490–529 px | oui | 92–193 px |
| 1280×720, texte 200 % | 558–677 px | oui, sans recouvrement | 114–243 px |

À la police habituelle, le titre reste 32,0 px et le bouton 12,0 px.

## Limites

La barre du haut conserve des tailles en pixels : elle ne suit pas encore le doublement du texte. Cette livraison ne couvre ni l’atelier ni les résultats. Le lecteur d’écran n’a pas été essayé. Mac exclu. La fenêtre du release installé n’a pas été rouverte : la preuve est la page de cette révision, pas `release-58ba79ab89a0432c`.
