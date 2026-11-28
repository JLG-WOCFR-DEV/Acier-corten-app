# Bambou à feuilles longues

[Comparer les silhouettes et les pointes](comparaison.html) · [Ouvrir le SVG en millimètres](bambou.svg)

Le nouveau tracé reprend directement les contours du PNG original au seuil de gris 128. Les retouches concernent les fentes des cannes, le raccord d’une feuille détachée et les attaches de branches. Les congés aux jonctions sont limités à leur voisinage et conservent les ouvertures. Le cadre mesure 20 mm sur une plaque de 400 × 400 × 3 mm.

## Fidélité au dessin

Le contrôle superpose les SVG et le masque original sur la grille native de 1 254 × 1 254 pixels, sans déplacer les feuilles. À l’intérieur du cadre, les pixels différents représentent 1,32 % de la surface, contre 33,20 % pour la version précédente. Sur le panneau entier, cadre compris, ces écarts atteignent respectivement 10,45 % et 36,24 %. Le cadre original est plus mince.

Les 60 zones de feuilles sont définies par trois repères chacune, de l’attache à la pointe. Le contrôle mesure le recouvrement du métal sur la partie libre et la portée de la pointe dans la direction de la feuille. Dans chacune des 60 zones, l’intersection couvre au moins 98 % de l’union des silhouettes et la portée varie de moins de 0,46 mm. Ces mesures comparent des dessins sur une grille de 0,319 mm par pixel.

## Banc de découpe

Le rejeu standard depuis le PNG reproduit l’empreinte du tracé historique à attaches locales. Le second contrôle relit le SVG final avec le même brief, dont un pont et une ouverture minimum de 3 mm. La géométrie forme une seule pièce. Le contrôle trouve 110 alertes, dont 67 sur le métal mince, 22 sur les pointes d’ouverture, neuf sur les découpes rapprochées et neuf sur les cols d’ouverture. Les trois autres concernent la séparation à l’érosion, la densité de coupe et l’ajour global. La densité locale atteint 112,65 m/m² pour un seuil provisoire de 60 m/m² et l’ajour atteint 58,88 % pour un seuil provisoire de 50 %. Le verdict pour cette géométrie est « À faire valider ». La confirmation de découpe par Oxymax reste ouverte. La [simulation sous poids propre](simulation/README.md) utilise ce tracé à l’identique.

[Rapport complet et positions des alertes](rapport.json) · [Rejeu du banc PNG](rejeu-png.json)

Depuis la racine du dépôt, cette commande contrôle de nouveau le fichier final, la variante précédente et les 60 repères du PNG.

```sh
.venv/bin/python benchmarks/claustras-oxymax/raster/bambou-feuilles-longues/verifier.py
```
