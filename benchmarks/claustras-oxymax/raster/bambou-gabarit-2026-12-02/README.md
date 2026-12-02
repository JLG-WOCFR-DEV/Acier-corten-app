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
