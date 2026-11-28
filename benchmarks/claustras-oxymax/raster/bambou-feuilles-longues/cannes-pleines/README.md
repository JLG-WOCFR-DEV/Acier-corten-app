# Bambou à cannes pleines

Les 20 fentes décoratives des trois cannes sont refermées sur les mêmes contours. La différence géométrique porte uniquement sur ces ouvertures, soit 843,27 mm² de métal ajouté. Les 60 feuilles conservent leur longueur, leur largeur et leur position.

[Comparaison visuelle](comparaison.html) · [SVG à cannes pleines](bambou.svg) · [Résultats du calcul et du contrôle de découpe](comparaison.json)

Plaque de 400 × 400 × 3 mm, acier élastique supposé, gravité normale à la plaque, appuis simples sur ses quatre côtés. Comparaison CalculiX linéaire aux mailles cibles de 3 et 1,5 mm. Sur la maille fine, la flèche maximale passe de 2,19 à 2,01 mm. La masse passe de 1,55 à 1,57 kg. Sur le maillage de 3 mm, lorsque seules les huit fentes de la canne centrale sont refermées, la flèche maximale vaut 2,17 mm.

Contraintes de von Mises dans des rectangles de 30 × 22 mm autour des nœuds. Les coordonnées sont en millimètres depuis le coin supérieur gauche. Chaque moyenne est pondérée par la surface de métal des triangles, en prenant leur contrainte maximale aux points de Gauss.

| Centre x, y | Moyenne avec fentes (MPa) | Moyenne pleine (MPa) | Pic avec fentes (MPa) | Pic plein (MPa) |
|---|---:|---:|---:|---:|
| 128, 144 | 1,47 | 1,24 | 5,53 | 1,68 |
| 106, 241 | 1,96 | 1,60 | 7,50 | 2,04 |
| 148, 333 | 11,17 | 8,69 | 32,13 | 10,24 |

Les valeurs décrivent le comportement sous le poids propre dans ce montage. Un pic près d’une encoche dépend du maillage. La résistance à la rupture et le voile de découpe restent à qualifier.
