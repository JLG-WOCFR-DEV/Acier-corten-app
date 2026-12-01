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

## Fichiers et reprise

- [Brief et prompt de création](brief.json) · [gabarit](gabarit.png)
- [Image source remise à l’IA](drawing.png) · [repère](annotated.png) · [masque](mask.png) · [constat](zone.json)
- [Consigne initiale](consigne-retouche.txt) · [consigne cotée intégrée à l’app](consigne-retouche-cotee.txt)
- [SVG sans gabarit](sans-gabarit.svg) · [avec gabarit](avec-gabarit.svg) · [export réimporté](drawing.svg) · [retouche initiale](retouche.svg) · [retouche cotée](retouche-cotee.svg) · [mesures et empreintes](rapport.json)

Les quatre PNG bruts de ChatGPT Image restent dans ce dossier local sous les noms `sans-gabarit.png`, `avec-gabarit.png`, `retouche.png` et `retouche-cotee.png`. Le rapport inclut leurs empreintes. Dans l’application, reprendre les paramètres de `brief.json`, importer chacun des quatre PNG avec ce brief, laisser l’option de raccords locaux décochée, puis analyser. Le même parcours s’applique à `drawing.png` pour mesurer le seul aller-retour du PNG de retouche.
