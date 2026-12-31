# Bambou avec ChatGPT Image · 2 décembre 2026

Le bloc image de l’application a servi à produire le gabarit et les trois fichiers de retouche. Le même prompt de création a été envoyé à ChatGPT Image une fois seul et une fois avec le gabarit joint. Les deux sorties mesurent 1 254 × 1 254 px. Le gabarit exporté par l’application mesure 533 × 533 px. Il reprend la plaque de 400 × 400 × 3 mm, le cadre de 20 mm et deux réserves de 32 × 28 mm. Le pont demandé mesure 8 mm, l’ouverture minimale 3 mm et la cible d’occultation 50 % ± 5 points. Les seuils de découpe sont ceux du brief et restent provisoires.

L’import avec brief image, sans raccord automatique, a été suivi de l’analyse native des quatre sorties. VTracer a cédé la place au tracé de secours par lignes de pixels sur ces quatre sorties. Le banc compare les SVG relus à dimensions identiques. Les numéros du kit reprennent la liste des constats du contrôle.

## Résultats

| Mesure | Sans gabarit | Avec gabarit | Retouche initiale | Retouche cotée |
| --- | ---: | ---: | ---: | ---: |
| Métal manquant dans le cadre | 5 910,9 mm² | 2 357,4 mm² | 2 364,9 mm² | 2 270,1 mm² |
| Métal manquant dans la réserve en haut à gauche | 4,5 mm² | 11,2 mm² | 11,2 mm² | 5,5 mm² |
| Métal manquant dans la réserve ciblée en bas à droite | 245,1 mm² | 98,6 mm² | 723,0 mm² | 714,1 mm² |
| Occultation | 40,09 % | 37,81 % | 37,72 % | 37,38 % |
| Densité maximale sur la fenêtre d’environ 150 mm | 96,36 m/m² | 83,86 m/m² | 83,72 m/m² | 83,67 m/m² |
| Nombre total de constats | 73 | 65 | 66 | 63 |
| Contrôle géométrique | Refusé | Refusé | Refusé | Refusé |

Avec le gabarit, le cadre présente 60,1 % de métal manquant en moins sur ce tirage. Les réserves demeurent entamées et la densité dépasse le repère provisoire de 60 m/m². Les silhouettes conservent visuellement de longues feuilles effilées. Un seul tirage a été réalisé par condition de génération.

La première retouche visait le constat 64. La deuxième reprend le même dessin, le même repère et le même masque. La consigne inclut cette fois les coordonnées exactes et demande explicitement de remplir la réserve en noir. Les deux retouches réduisent la surface de métal de la réserve ciblée. Le nombre total de constats baisse avec la consigne cotée alors que le défaut demandé s’aggrave. Ce cas montre l’intérêt de vérifier le défaut visé séparément du total.

Le retour de l’export 533 px dans l’import, avant toute retouche IA, modifie déjà **1,13 % de la surface du panneau hors zone** par rapport au tracé du PNG de 1 254 px. Ensuite, par rapport au SVG issu de cet export, les PNG retouchés modifient **1,40 % et 1,45 % du panneau hors zone**. La mesure est une différence symétrique de surface dans le repère du panneau, sans recalage. Ces écarts incluent le retracé des PNG. La réserve est une géométrie cotée et se prête à un remplissage exact dans l’application. Le modèle d’image peut servir à proposer une silhouette.

## Cadre et réserves imposés lors de l’import PNG

Les cinq PNG déjà mesurés ont été réimportés avec le même brief. L’option de renforcement des attaches est restée décochée. Après vectorisation, l’application ajoute le métal manquant du cadre et des réserves par union de surfaces en millimètres. Elle archive le PNG et le tracé brut, puis active le SVG qui applique ces cotes.

| PNG réimporté | Métal ajouté dans les zones cotées | Métal manquant après import | Densité maximale de coupe |
| --- | ---: | ---: | ---: |
| Sans gabarit | 6 119,26 mm² | 0 mm² | 95,41 m/m² |
| Avec gabarit | 2 461,96 mm² | 0 mm² | 83,86 m/m² |
| Retouche initiale | 3 048,10 mm² | 0 mm² | 83,72 m/m² |
| Retouche cotée | 2 947,53 mm² | 0 mm² | 83,87 m/m² |
| Export PNG du dessin avant retouche | 2 603,11 mm² | 0 mm² | 83,17 m/m² |

Les empreintes des PNG concordent avec le relevé précédent. Pour chacun, le tracé brut reproduit la géométrie du SVG précédent. La différence symétrique entre le tracé brut et le SVG analysé hors du cadre et des réserves reste inférieure à 10⁻⁶ mm². La géométrie des feuilles situées hors de ces zones est donc conservée à cette précision.

Sur le bambou généré avec gabarit, l’ajour passe de 62,19 % à 60,65 %. Il reste six fragments de métal détachés et un pic de densité de 83,86 m/m². Les cinq dessins restent refusés. Les alertes liées au cadre et aux réserves ont disparu. [Bambou avec cadre et réserves imposés](bambou-gabarit-impose.svg) · [Mesures et empreintes de la reprise](rapport-gabarit-impose.json)

## Fragments et densité corrigés sur le bambou avec gabarit

La reprise porte sur le bambou de 400 × 400 × 3 mm avec cadre et réserves imposés. Les six fragments se détachaient du motif et totalisaient 0,74 mm². Leur retrait rétablit une pièce d’un seul tenant, avec un effet faible sur la densité. Pour passer sous le repère provisoire de 60 m/m², quinze coupes soustractives à la base de feuilles retirent leurs parties distales. Une petite ramification attenante à la réserve supérieure gauche est également coupée. Les trois cannes restent présentes.

| Contrôle SVG | Avant correction | Fragments seuls retirés | Variante allégée |
| --- | ---: | ---: | ---: |
| Fragments détachés | 6 | 0 | 0 |
| Densité maximale sur la fenêtre de 149,76 mm | 83,86 m/m² | 83,73 m/m² | 59,35 m/m² |
| Longueur totale de coupe | 10,71 m | 10,70 m | 8,48 m |
| Ajour | 60,65 % | 60,65 % | 65,22 % |

Le métal retiré couvre 4,56 % du panneau. La surface ajoutée mesurée est inférieure à 10⁻⁶ mm², et le cadre et les deux réserves restent pleins. La relecture DXF nominale retrouve une pièce et sept ouvertures, avec un écart de contour inférieur à 0,15 mm. Le dessin reste à examiner. Il présente notamment des cols fins, des découpes rapprochées et un ajour supérieur au repère provisoire de 50 %.

[SVG allégé](bambou-allege-densite.svg) · [Rapport avant et après correction](rapport-densite.json) · [Script de rejeu](rejouer-densite.py)

Depuis la racine du dépôt, relancer le contrôle dans un répertoire séparé.

```sh
PYTHONPATH=src .venv/bin/python benchmarks/claustras-oxymax/raster/bambou-gabarit-2026-12-02/rejouer-densite.py /tmp/bambou-densite
```

## Cols et découpes rapprochées corrigés

La correction part du bambou allégé. Les passages trop proches sont ouverts en supprimant des séparations de métal. Pour conserver du feuillage sans recréer de lobes larges reliés par un col fin, neuf tracés de feuilles ou de rameaux sont repris à l’intérieur de la silhouette précédente. Les trois cannes restent visibles. Trois extrémités proches du cadre sont recoupées pour libérer un passage blanc. Les seuils de 8 mm pour les ponts et de 3 mm pour les ouvertures sont repris du brief.

| Contrôle SVG | Bambou allégé | Raccords corrigés |
| --- | ---: | ---: |
| Cols de métal fins détectés | 5 | 0 |
| Constats de découpes rapprochées | 8 | 0 |
| Cols d’ouverture étroits | 1 | 0 |
| Pointes, languettes ou porte-à-faux de métal fin | 11 | 8 |
| Pièces de métal | 1 | 1 |
| Densité maximale de coupe | 59,35 m/m² | 51,20 m/m² |
| Ajour | 65,22 % | 68,08 % |

Le retrait couvre 4 582,16 mm², soit 2,86 % du panneau. L’écart dans le sens d’un ajout est inférieur à 10⁻⁶ mm². L’essai conserve la totalité du cadre et des réserves. La relecture du DXF nominal retrouve une pièce et une ouverture. Il reste quatre pointes d’ouverture et huit zones de métal fin hors cols, ainsi que l’alerte d’ajour. Le dessin reste à examiner selon les seuils provisoires du banc.

[SVG corrigé](bambou-raccords-corriges.svg) · [Rapport avant et après correction](rapport-raccords.json) · [Vérificateur](verifier-raccords.py)

Depuis la racine du dépôt, contrôler à nouveau les deux tracés et la relecture du DXF.

```sh
D=benchmarks/claustras-oxymax/raster/bambou-gabarit-2026-12-02
PYTHONPATH=src .venv/bin/python "$D/verifier-raccords.py" "$D/bambou-raccords-corriges.svg"
```

## Pointes d’ouverture et ajour

Le tracé précédent sert de référence. Quatre dégagements locaux retirent au total 57,93 mm², fragments de retouche compris. Pour atteindre la cible d’occultation, le nouveau dessin prolonge le cadre dans les espaces libres et ajoute 29 683,72 mm² de fond. Le contrôle vérifie un dégagement de 9,9 mm entre ces ajouts et le motif intérieur sur le SVG relu. Le cadre et les deux réserves restent entiers.

| Mesure | Avant | Après |
|---|---:|---:|
| Pointes d’ouverture sous le seuil de 3 mm | 4 | 0 |
| Ajour | 68,08 % | 49,56 % |
| Densité maximale sur la fenêtre du banc | 51,20 m/m² | 55,15 m/m² |
| Languettes, pointes ou porte-à-faux de métal fin à examiner | 8 | 7 |
| Longueur de coupe | 7,28 m | 7,98 m |

L’occultation atteint 50,44 % pour une cible de 50 ± 5 %. Les seuils de 50 % d’ajour et de 60 m/m² sont provisoires. Le DXF nominal relu conserve une pièce avec deux ouvertures. Les sept signalements sur le métal fin maintiennent le statut de revue.

[SVG corrigé](bambou-ajour-corrige.svg) · [Rapport du banc](rapport-ajour.json)

```sh
D=benchmarks/claustras-oxymax/raster/bambou-gabarit-2026-12-02
PYTHONPATH=src .venv/bin/python "$D/rejouer-ajour.py" /tmp/bambou-ajour
```

## Fichiers et reprise

- [Brief et prompt de création](brief.json) · [gabarit](gabarit.png)
- [Image source remise à l’IA](drawing.png) · [repère](annotated.png) · [masque](mask.png) · [constat](zone.json)
- [Consigne initiale](consigne-retouche.txt) · [consigne cotée intégrée à l’app](consigne-retouche-cotee.txt)
- [SVG sans gabarit](sans-gabarit.svg) · [avec gabarit](avec-gabarit.svg) · [export réimporté](drawing.svg) · [retouche initiale](retouche.svg) · [retouche cotée](retouche-cotee.svg) · [mesures et empreintes](rapport.json)

Les quatre PNG bruts de ChatGPT Image restent dans ce dossier local sous les noms `sans-gabarit.png`, `avec-gabarit.png`, `retouche.png` et `retouche-cotee.png`. Le rapport inclut leurs empreintes. Avec la version actuelle de l’application, reprendre les paramètres de `brief.json`, importer chacun des quatre PNG avec ce brief, laisser l’option de raccords locaux décochée, puis analyser. Le même parcours s’applique à `drawing.png` pour mesurer le seul aller-retour du PNG de retouche.

Le relevé historique sans cadre imposé correspond au code du commit `096bdd3`.

## Flexion sous le poids propre des sept zones fines

[Déformée 3D et repères](simulation/deformee.png) · [Champs résumés par maillage](simulation/resultats.json) · [Cas de calcul](simulation/cas-reference.json)

Le panneau corrigé de 400 × 400 × 3 mm est couché, en appui simple bilatéral sur tout le pourtour. Le chargement est son seul poids, 18,64 N pour 1,900 kg. Le modèle de coque CalculiX S6 reprend les hypothèses du banc bambou (acier élastique, E = 210 GPa, ν = 0,3, masse volumique de 7 850 kg/m³). L’équilibre des réactions est vérifié sur les trois maillages.

| Zone | Flèche locale maximale (mm) | Position du maximum depuis le coin supérieur gauche (x, y en mm) |
|---:|---:|---:|
| 1 | 1,909 | 114,7 · 23,9 |
| 2 | 2,508 | 365,9 · 25,8 |
| 3 | 1,836 | 156,3 · 45,4 |
| 4 | 1,057 | 63,7 · 150,7 |
| 5 | 1,187 | 235,4 · 176,7 |
| 6 | 0,529 | 373,1 · 175,5 |
| 7 | 0,259 | 229,0 · 292,8 |

Les zones sont les polygones du détecteur sur le SVG nominal, identifiés par leurs points représentatifs et numérotés de haut en bas. Le maximum local porte sur les nœuds de coque du polygone, milieux d’arêtes compris. La carte place les numéros aux maxima. Le maximum du panneau entier est à (366,5 · 25,8) mm. Il varie de 2,5055 à 2,5073 puis 2,5083 mm aux mailles de 3, 2 et 1,5 mm. La descente inclut le mouvement transmis par les cannes. Le contrôle en géométrie non linéaire sur la maille de 3 mm donne 2,5055 mm avec le même chargement.

Le pic global de von Mises est au raccord inférieur gauche vers (48,4 · 379,7) mm. Il passe de 31,53 à 32,75 puis 35,74 MPa. Sa valeur reste sensible au maillage. Le rapport donne aussi, pour chaque zone fine, l’élément de contrainte maximale parmi les triangles ayant leur centre dans la zone, sur les neuf points de Gauss par élément. Cette étude ne qualifie ni la résistance ni la déformation permanente.

Le maillage direct du SVG nominal a échoué sur des sommets presque confondus (angle minimal nul). Le contour utilisé uniquement pour le calcul est simplifié à 0,035 mm avec conservation de la topologie. L’écart de contour mesuré vaut 0,0349 mm et la différence symétrique de surface vaut 17,31 mm². Le calcul utilise les critères de qualité habituels du maillage.

Pour rejouer les trois maillages et le contrôle non linéaire depuis la racine du dépôt, avec l’image Docker CalculiX du projet, lancer dans un répertoire de calcul neuf :

```sh
D=benchmarks/claustras-oxymax/raster/bambou-gabarit-2026-12-02
PYTHONPATH=src .venv/bin/python "$D/simulation/simuler.py" /tmp/bambou-sept-zones
```

## Renfort du raccord inférieur gauche

Sur la variante renforcée, le fond de l’encoche remonte de 15 mm sur le rail inférieur. Deux congés de rayon nominal 4,5 mm assurent la transition. Le renfort ajoute 171 mm² (environ 4 g). Le contrôle de différence géométrique borne tout l’ajout au pied de la canne. Les sept signalements de métal fin subsistent. La relecture du DXF conserve une pièce et deux ouvertures.

Le calcul reprend les mêmes hypothèses, les trois tailles de maille et le contrôle non linéaire de la section précédente. Pour suivre le raccord même si le maximum du panneau change d’emplacement, le comparatif prend le plus grand von Mises aux points de Gauss des éléments dont le centre tombe dans le rectangle x = 40 à 75 mm et y = 355 à 382 mm (origine en haut à gauche).

[SVG renforcé](raccord-inferieur/bambou-renforce.svg) · [Déformée](raccord-inferieur/deformee.png) · [Sept zones et équilibre](raccord-inferieur/resultats.json) · [Pics locaux avant et après](raccord-inferieur/contrainte-locale.json)

Depuis la racine du dépôt, après avoir rejoué la référence dans `/tmp/bambou-sept-zones` :

```sh
R=benchmarks/claustras-oxymax/raster/bambou-gabarit-2026-12-02/raccord-inferieur
PYTHONPATH=src .venv/bin/python "$R/renforcer.py"
PYTHONPATH=src .venv/bin/python "$R/comparer.py" /tmp/bambou-renfort-bas
PYTHONPATH=src .venv/bin/python "$R/contraintes.py" /tmp/bambou-sept-zones /tmp/bambou-renfort-bas
```

Sur les mailles de 3, 2 et 1,5 mm, le pic local après renfort vaut respectivement 14,84, 15,32 et 14,92 MPa. La baisse au raccord se retrouve sur les trois niveaux. Sur la maille fine, le maximum du panneau se déplace vers le pied de la canne centrale (155,6 · 379,7 mm) et vaut 22,74 MPa. La feuille supérieure droite descend de 2,324 mm, contre 2,508 mm auparavant. Le contrôle non linéaire à 3 mm donne 2,321 mm.

## Renfort du pied central

Cette variante part du bambou dont le raccord inférieur gauche est déjà renforcé. Le fond de l’encoche du pied central remonte de 12 mm avec des congés de rayon nominal 4,5 mm. Le renfort ajoute 148,53 mm² de métal (3,50 g). La différence entre les SVG relus se situe entièrement dans le rectangle x = 132 à 164 mm, y = 354 à 381 mm. Les feuilles conservent leur tracé. Le contrôle conserve les sept constats de métal fin et le DXF relu présente une pièce, avec deux ouvertures.

Le rectangle d’extraction des contraintes autour du pied central couvre x = 130 à 196 mm, y = 350 à 382 mm sur les deux variantes. Les appuis, la charge de poids propre, la matière, la méthode de calcul et les trois tailles de maille suivent le protocole précédent.

[SVG renforcé](pied-central/bambou-central.svg) · [Déformée](pied-central/deformee.png) · [Résultats](pied-central/resultats.json) · [Contraintes avant et après](pied-central/contrainte-locale.json)

Pour rejouer depuis la racine du dépôt avec les calculs du premier renfort dans `/tmp/bambou-renfort-bas` :

```sh
D=benchmarks/claustras-oxymax/raster/bambou-gabarit-2026-12-02
PYTHONPATH=src .venv/bin/python "$D/pied-central/rejouer.py" /tmp/bambou-pied-central
PYTHONPATH=src .venv/bin/python "$D/raccord-inferieur/contraintes.py" /tmp/bambou-renfort-bas /tmp/bambou-pied-central --bounds 130 350 196 382
```

Les pics locaux au pied central passent de 22,18 à 9,99 MPa sur la maille de 3 mm, de 22,84 à 10,10 MPa sur celle de 2 mm et de 22,74 à 10,01 MPa sur celle de 1,5 mm. Le maximum global se situe désormais près du raccord gauche (60,9 · 366,5 mm) et vaut 15,17 MPa sur le maillage fin. La flèche maximale passe de 2,324 à 2,191 mm. Le contrôle non linéaire à 3 mm donne 2,189 mm.

## Second renfort du raccord inférieur gauche

Cette variante reprend le pied central renforcé. Le fond de l’encoche gauche remonte de 13 mm supplémentaires, avec deux congés de rayon nominal 4,5 mm. Le contrôle de différence borne l’ajout de 130,94 mm², soit 3,08 g d’acier, au rectangle x = 44 à 73 mm et y = 342 à 370 mm. Les feuilles gardent leur tracé. Le contrôle de découpe retrouve les sept alertes de métal fin, et le DXF relu conserve une pièce avec deux ouvertures.

Le calcul reprend les trois tailles de maille et les appuis du cas précédent, sous le poids propre de chaque variante. Le pic local de von Mises est extrait dans le même voisinage sur les deux variantes, entre x = 40 et 75 mm et y = 335 et 382 mm.

[SVG renforcé](raccord-gauche-affine/bambou-gauche.svg) · [Déformée](raccord-gauche-affine/deformee.png) · [Résultats par maillage](raccord-gauche-affine/resultats.json) · [Pics locaux avant et après](raccord-gauche-affine/contrainte-locale.json)

Depuis la racine du dépôt, après avoir rejoué la référence dans `/tmp/bambou-pied-central` :

```sh
D=benchmarks/claustras-oxymax/raster/bambou-gabarit-2026-12-02
TRAVAIL=$(mktemp -d "$HOME/.cache/bambou-second-renfort-gauche-XXXXXX")
PYTHONPATH=src .venv/bin/python "$D/raccord-gauche-affine/rejouer.py" "$TRAVAIL"
PYTHONPATH=src .venv/bin/python "$D/raccord-inferieur/contraintes.py" /tmp/bambou-pied-central "$TRAVAIL" --bounds 40 335 75 382
```

Les pics locaux passent de 15,04 à 13,23 MPa sur la maille de 3 mm, de 15,53 à 12,89 MPa sur celle de 2 mm et de 15,17 à 12,93 MPa sur celle de 1,5 mm. Le pic global sur la maille fine est de 13,73 MPa, à proximité de la jonction suivante avec le rail inférieur (86,8 · 379,4 mm). La flèche de la feuille supérieure droite passe de 2,191 à 2,123 mm. Le contrôle non linéaire à 3 mm donne 2,122 mm. La simplification du contour pour le calcul présente un écart maximal de 0,0349 mm par rapport au SVG de découpe.

## Renfort de la jonction suivante avec le rail inférieur

La variante reprend les renforts précédents et remonte de 7 mm le fond de l’encoche située près de x = 87 mm, avec des congés de rayon nominal 4,5 mm. Les 79,92 mm² ajoutés représentent 1,88 g d’acier. Le contrôle de différence borne l’ajout au pied de la canne dans le rectangle x = 82 à 104 mm et y = 357 à 381 mm. Les feuilles gardent leur tracé. Le contrôle de découpe retrouve les sept alertes de métal fin, et le DXF relu conserve une pièce avec deux ouvertures.

Le calcul reprend les appuis, les propriétés de l’acier et les trois tailles de maille du cas précédent. La charge correspond au poids propre de chaque variante. Le pic local de von Mises est extrait entre x = 80 et 105 mm et y = 350 et 382 mm sur les deux variantes. Cette fenêtre couvre les deux bords de l’encoche.

[SVG renforcé](jonction-rail-inferieur/bambou-rail.svg) · [Déformée](jonction-rail-inferieur/deformee.png) · [Résultats par maillage](jonction-rail-inferieur/resultats.json) · [Pics locaux avant et après](jonction-rail-inferieur/contrainte-locale.json)

Depuis la racine du dépôt, après avoir rejoué la référence dans `$REFERENCE` :

```sh
D=benchmarks/claustras-oxymax/raster/bambou-gabarit-2026-12-02
TRAVAIL=$(mktemp -d "$HOME/.cache/bambou-rail-XXXXXX")
PYTHONPATH=src .venv/bin/python "$D/jonction-rail-inferieur/rejouer.py" "$TRAVAIL"
PYTHONPATH=src .venv/bin/python "$D/raccord-inferieur/contraintes.py" "$REFERENCE" "$TRAVAIL" --bounds 80 350 105 382
```

Les pics locaux passent de 13,13 à 8,14 MPa sur la maille de 3 mm, de 13,14 à 8,08 MPa sur celle de 2 mm et de 13,73 à 8,07 MPa sur celle de 1,5 mm. Le pic global se situe désormais au raccord gauche, vers (64,2 · 349,4) mm sur la maille fine, et vaut 13,19 MPa. La baisse globale vaut 4 % sur la maille fine et dépend de la taille de maille. La flèche de la feuille supérieure droite passe de 2,123 à 2,063 mm. Le contrôle non linéaire à 3 mm donne 2,062 mm. L’écart maximal entre le contour simplifié et le SVG de découpe vaut 0,0349 mm.

## Troisième renfort du raccord inférieur gauche

La variante reprend le renfort de la jonction suivante avec le rail. Le fond de l’encoche gauche remonte de 13 mm supplémentaires, avec deux congés de rayon nominal 4,5 mm. Les 132,35 mm² ajoutés représentent 3,12 g d’acier. La comparaison des SVG relus borne les ajouts au rectangle x = 44 à 73 mm et y = 333,9 à 358 mm. Les feuilles gardent leur tracé. Le contrôle de découpe retrouve les sept alertes de métal fin, et le DXF relu conserve une pièce avec deux ouvertures.

Le calcul reprend les trois tailles de maille et les appuis du cas précédent, sous le poids propre de chaque variante. Le pic local de von Mises est extrait dans le même voisinage sur les deux variantes, entre x = 40 et 75 mm et y = 320 et 382 mm.

[SVG renforcé](raccord-gauche-troisieme/bambou-gauche.svg) · [Déformée](raccord-gauche-troisieme/deformee.png) · [Résultats par maillage](raccord-gauche-troisieme/resultats.json) · [Pics locaux avant et après](raccord-gauche-troisieme/contrainte-locale.json)

Depuis la racine du dépôt, après avoir rejoué la référence dans `$REFERENCE` :

```sh
D=benchmarks/claustras-oxymax/raster/bambou-gabarit-2026-12-02
TRAVAIL=$(mktemp -d "$HOME/.cache/bambou-gauche-3-XXXXXX")
PYTHONPATH=src .venv/bin/python "$D/raccord-gauche-troisieme/rejouer.py" "$TRAVAIL"
PYTHONPATH=src .venv/bin/python "$D/raccord-inferieur/contraintes.py" "$REFERENCE" "$TRAVAIL" --bounds 40 320 75 382
```

Le premier tracé, dont les congés s’étendaient jusqu’à y = 328 mm, donnait 13,62 MPa à la limite supérieure de la retouche sur la maille fine. Le tracé retenu limite les congés au voisinage de l’encoche. Les pics locaux passent de 13,59 à 11,60 MPa sur la maille de 3 mm, de 13,13 à 11,71 MPa sur celle de 2 mm et de 13,19 à 11,60 MPa sur celle de 1,5 mm. Sur la maille fine, le pic global atteint 11,72 MPa vers (320,3 · 380,1) mm, à droite sur le rail inférieur. La localisation du pic global dépend de la taille de maille. La flèche de la feuille supérieure droite passe de 2,063 à 2,021 mm. Le contrôle non linéaire à 3 mm donne 2,020 mm. L’écart maximal entre le contour simplifié et le SVG de découpe vaut 0,0349 mm.

## Renfort du raccord inférieur droit

Cette variante reprend le troisième renfort gauche et remonte de 11 mm le fond de l’encoche droite, avec des congés de rayon nominal 4,5 mm. Les 137,04 mm² ajoutés représentent 3,23 g d’acier. La comparaison des SVG relus borne les ajouts au rectangle x = 308 à 337 mm et y = 363,5 à 381 mm. Les feuilles gardent leur tracé. Le contrôle de découpe retrouve les sept alertes de métal fin, et le DXF relu conserve une pièce avec deux ouvertures.

Le calcul reprend les appuis, les propriétés de l’acier et les trois tailles de maille du cas précédent. La charge correspond au poids propre de chaque variante. Le pic local de von Mises est extrait entre x = 300 et 344 mm et y = 356 et 382 mm sur les deux variantes.

[SVG renforcé](raccord-inferieur-droit/bambou-droit.svg) · [Déformée](raccord-inferieur-droit/deformee.png) · [Résultats par maillage](raccord-inferieur-droit/resultats.json) · [Pics locaux avant et après](raccord-inferieur-droit/contrainte-locale.json)

Depuis la racine du dépôt, après avoir rejoué la référence dans `$REFERENCE` :

```sh
D=benchmarks/claustras-oxymax/raster/bambou-gabarit-2026-12-02
TRAVAIL=$(mktemp -d "$HOME/.cache/bambou-droit-XXXXXX")
PYTHONPATH=src .venv/bin/python "$D/raccord-inferieur-droit/rejouer.py" "$TRAVAIL"
PYTHONPATH=src .venv/bin/python "$D/raccord-inferieur/contraintes.py" "$REFERENCE" "$TRAVAIL" --bounds 300 356 344 382
```

Les pics locaux passent de 11,30 à 3,81 MPa sur la maille de 3 mm, de 9,98 à 3,83 MPa sur celle de 2 mm et de 11,72 à 3,89 MPa sur celle de 1,5 mm. Le pic global se situe au raccord gauche sur les trois mailles. Il vaut 11,56 MPa sur la maille fine, vers (61,0 · 338,3) mm. La flèche de la feuille supérieure droite passe de 2,021 à 2,006 mm. Le contrôle non linéaire à 3 mm donne 2,004 mm. L’écart maximal entre le contour simplifié et le SVG de découpe vaut 0,0349 mm.

## Quatrième renfort du raccord inférieur gauche

Cette variante reprend le renfort du raccord droit et remonte de 12 mm le fond de l’encoche gauche, avec des congés de rayon nominal 4,5 mm. Les 126,36 mm² ajoutés représentent 2,98 g d’acier. La comparaison des SVG relus borne les ajouts au rectangle x = 44 à 73 mm et y = 319,5 à 342 mm. Les feuilles gardent leur tracé. Le contrôle de découpe retrouve les sept alertes de métal fin, et le DXF relu conserve une pièce avec deux ouvertures.

Le calcul reprend les appuis, les propriétés de l’acier et les trois tailles de maille du cas précédent. La charge correspond au poids propre de chaque variante. Le pic local de von Mises est extrait entre x = 40 et 75 mm et y = 310 et 382 mm sur les deux variantes.

[SVG renforcé](raccord-gauche-quatrieme/bambou-gauche.svg) · [Déformée](raccord-gauche-quatrieme/deformee.png) · [Résultats par maillage](raccord-gauche-quatrieme/resultats.json) · [Pics locaux avant et après](raccord-gauche-quatrieme/contrainte-locale.json)

Depuis la racine du dépôt, après avoir rejoué la référence dans `$REFERENCE` :

```sh
D=benchmarks/claustras-oxymax/raster/bambou-gabarit-2026-12-02
TRAVAIL=$(mktemp -d "$HOME/.cache/bambou-gauche-4-XXXXXX")
PYTHONPATH=src .venv/bin/python "$D/raccord-gauche-quatrieme/rejouer.py" "$TRAVAIL"
PYTHONPATH=src .venv/bin/python "$D/raccord-inferieur/contraintes.py" "$REFERENCE" "$TRAVAIL" --bounds 40 310 75 382
```

Le premier tracé coupait le congé à y = 321,5 mm et portait le pic à 16,08 MPa sur la maille fine. Le tracé retenu prolonge le congé jusqu’à son raccordement au contour initial. Les pics locaux passent de 11,58 à 11,19 MPa sur la maille de 3 mm, de 11,69 à 10,93 MPa sur celle de 2 mm et de 11,56 à 11,04 MPa sur celle de 1,5 mm. Le pic global reste au raccord gauche sur les trois mailles. Sur la plus fine, il remonte vers (59,4 · 324,3) mm. La flèche de la feuille supérieure droite passe de 2,006 à 1,983 mm. Le contrôle non linéaire à 3 mm donne 1,982 mm. L’écart maximal entre le contour simplifié et le SVG de découpe vaut 0,0349 mm.

## Cinquième renfort du raccord inférieur gauche

Cette variante remonte de 12 mm le fond de l’encoche gauche. Les congés de rayon nominal 4,5 mm rejoignent le contour de la canne. L’ajout de 146,58 mm² représente 3,45 g d’acier. La comparaison des SVG relus borne les ajouts au rectangle x = 38 à 73 mm et y = 310,08 à 330 mm. Les feuilles gardent leur tracé. Le contrôle de découpe retrouve les sept alertes de métal fin, et le DXF relu conserve une pièce avec deux ouvertures.

Le calcul reprend les appuis, les propriétés de l’acier et les trois tailles de maille du cas précédent. La charge correspond au poids propre de chaque variante. Le pic local de von Mises est extrait entre x = 35 et 75 mm et y = 300 et 382 mm sur les deux variantes.

[SVG renforcé](raccord-gauche-cinquieme/bambou-gauche.svg) · [Déformée](raccord-gauche-cinquieme/deformee.png) · [Résultats par maillage](raccord-gauche-cinquieme/resultats.json) · [Pics locaux avant et après](raccord-gauche-cinquieme/contrainte-locale.json)

Depuis la racine du dépôt, après avoir rejoué la référence dans `$REFERENCE` :

```sh
D=benchmarks/claustras-oxymax/raster/bambou-gabarit-2026-12-02
TRAVAIL=$(mktemp -d "$HOME/.cache/bambou-gauche-5-XXXXXX")
PYTHONPATH=src .venv/bin/python "$D/raccord-gauche-cinquieme/rejouer.py" "$TRAVAIL"
PYTHONPATH=src .venv/bin/python "$D/raccord-inferieur/contraintes.py" "$REFERENCE" "$TRAVAIL" --bounds 35 300 75 382
```

Les pics locaux passent de 11,19 à 8,80 MPa sur la maille de 3 mm, de 10,93 à 8,75 MPa sur celle de 2 mm et de 11,04 à 8,87 MPa sur celle de 1,5 mm. Le pic global quitte le raccord gauche sur les trois mailles. Il se situe près du rail supérieur droit sur la maille fine, à (376,1 · 20,2) mm et 10,49 MPa. Sur les deux autres mailles, il est plus bas, vers (148,2 · 364,8) mm, à environ 10,53 MPa. La flèche de la feuille supérieure droite passe de 1,983 à 1,967 mm. Le contrôle non linéaire à 3 mm donne 1,966 mm. L’écart maximal entre le contour simplifié et le SVG de découpe vaut 0,0349 mm.

## Renfort du raccord supérieur droit

Un congé de rayon nominal 4,5 mm arrondit la jonction au rail supérieur droit, près de x = 376 mm. La comparaison des SVG relus borne les 1,37 mm² ajoutés au rectangle x = 372 à 383 mm et y = 19 à 24 mm, à l’écart du contour des feuilles. Les sept alertes de métal fin subsistent. Le DXF relu conserve une pièce avec deux ouvertures.

Le calcul reprend les appuis, les propriétés de l’acier et les trois tailles de maille du cas précédent. La charge correspond au poids propre de chaque variante. Le pic local de von Mises est extrait entre x = 369 et 386 mm et y = 17 et 33 mm sur les deux variantes.

[SVG renforcé](raccord-superieur-droit/bambou-sup-droit.svg) · [Déformée](raccord-superieur-droit/deformee.png) · [Résultats par maillage](raccord-superieur-droit/resultats.json) · [Pics locaux avant et après](raccord-superieur-droit/contrainte-locale.json)

Depuis la racine du dépôt, après avoir rejoué la référence dans `$REFERENCE` :

```sh
D=benchmarks/claustras-oxymax/raster/bambou-gabarit-2026-12-02
TRAVAIL=$(mktemp -d "$HOME/.cache/bambou-sup-droit-XXXXXX")
PYTHONPATH=src .venv/bin/python "$D/raccord-superieur-droit/rejouer.py" "$TRAVAIL"
PYTHONPATH=src .venv/bin/python "$D/raccord-inferieur/contraintes.py" "$REFERENCE" "$TRAVAIL" --bounds 369 17 386 33
```

Les pics locaux passent de 8,64 à 8,39 MPa sur la maille de 3 mm, de 8,78 à 8,39 MPa sur celle de 2 mm et de 10,49 à 8,44 MPa sur celle de 1,5 mm. Le gain varie selon la maille. Le pic global se situe vers (148,2 · 365,0) mm sur la maille fine, à 10,40 MPa. La flèche de la feuille supérieure droite vaut 1,967 mm avant et après à la précision du millième. Le contrôle non linéaire à 3 mm donne 1,966 mm. L’écart maximal entre le contour simplifié et le SVG de découpe vaut 0,0349 mm.

## Second renfort du raccord inférieur central

Cette variante reprend le renfort du raccord supérieur droit et remonte de 12 mm le fond de l’encoche du pied central (de y = 368 à y = 356 mm), avec deux congés de rayon nominal 4,5 mm non tronqués. Les 135,20 mm² ajoutés représentent 3,19 g d’acier. La comparaison des SVG relus borne tout l’ajout au rectangle x = 133,8 à 152 mm et y = 349,85 à 370 mm, sans retrait et sans modifier le contour des feuilles. Les sept alertes de métal fin subsistent ; en franchissant localement le diamètre du noyau morphologique de 40 mm à la base, la canne centrale déclenche un signalement `CANTILEVER` dans l’indicateur rapide. Le DXF relu conserve une pièce avec deux ouvertures.

Le calcul reprend les appuis, les propriétés de l’acier et les trois tailles de maille du cas précédent, sous le poids propre de chaque variante. Le pic local de von Mises est extrait entre x = 130 et 165 mm et y = 335 et 382 mm sur les deux variantes.

[SVG renforcé](raccord-inferieur-central/bambou-central.svg) · [Déformée](raccord-inferieur-central/deformee.png) · [Résultats par maillage](raccord-inferieur-central/resultats.json) · [Pics locaux avant et après](raccord-inferieur-central/contrainte-locale.json)

Depuis la racine du dépôt, après avoir rejoué la référence dans `$REFERENCE` :

```sh
D=benchmarks/claustras-oxymax/raster/bambou-gabarit-2026-12-02
TRAVAIL=$(mktemp -d "$HOME/.cache/bambou-central-2-XXXXXX")
PYTHONPATH=src .venv/bin/python "$D/raccord-inferieur-central/rejouer.py" "$TRAVAIL"
PYTHONPATH=src .venv/bin/python "$D/raccord-inferieur/contraintes.py" "$REFERENCE" "$TRAVAIL" --bounds 130 335 165 382
```

Les pics locaux passent de 10,53 à 9,59 MPa sur la maille de 3 mm (-8,9 %), de 10,53 à 9,70 MPa sur celle de 2 mm (-7,9 %) et de 10,40 à 9,79 MPa sur celle de 1,5 mm (-5,9 %). Le pic global reste sur ce nouveau congé, vers (144,2 · 352,8) mm sur la maille fine. La flèche maximale de la feuille supérieure droite passe de 1,967 à 1,875 mm (-4,7 %). Le contrôle non linéaire à 3 mm donne 1,874 mm. L’écart maximal entre le contour simplifié et le SVG de découpe vaut 0,0349 mm.
