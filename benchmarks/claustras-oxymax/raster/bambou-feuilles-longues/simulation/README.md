# Flexion du bambou à 60 feuilles

[Vue 3D orientable et cartes](simulation-3d.html) · [Déformée 3D](deformee.png) · [Flèche et contraintes](zones.png)

La plaque de 400 × 400 × 3 mm est couchée sur quatre appuis simples périphériques bilatéraux. Le seul chargement est la gravité, à 9,80665 m/s² perpendiculairement à la tôle. Le modèle utilise un acier élastique de module 210 GPa et de masse volumique 7 850 kg/m³. Son poids calculé vaut 15,195 N pour 1,549 kg. La somme des réactions verticales vaut 15,195 N sur le maillage fin.

La pointe de la feuille qui part vers le haut et la droite du bouquet médian de la canne droite descend de 2,193 mm. Sa position initiale est x = 317,9 mm, y = 135,7 mm depuis le coin supérieur gauche. Le point de flèche maximale est calculé sur tous les nœuds de la coque. Le rendu interpole les déplacements entre les sommets de chaque triangle. Les couleurs donnent des millimètres réels, quel que soit le facteur d’amplification choisi.

| Maille cible (mm) | Triangles | Flèche maximale (mm) | Pic local de von Mises (MPa) |
|---:|---:|---:|---:|
| 3,0 | 40,687 | 2,1913 | 33,5 |
| 2,0 | 60,764 | 2,1921 | 32,0 |
| 1,5 | 88,682 | 2,1928 | 34,1 |

La flèche varie de 0,029 % entre les deux derniers maillages. Un calcul indépendant en géométrie non linéaire sur la maille de 3 mm donne 2,1912 mm.

Sur le maillage fin, la zone de 20 × 20 mm la plus sollicitée en moyenne se situe entre x = 140 et 160 mm, y = 360 et 380 mm. Sa contrainte moyenne vaut 11,2 MPa. Pour cette comparaison, chaque triangle contribue par son maximum de von Mises aux points de Gauss, pondéré par sa surface. Le triangle est affecté au carré contenant son centre. Seuls les carrés contenant au moins 30 mm² de métal participent au classement. Les pics très locaux dépendent du maillage. La loi élastique et les appuis idéalisés limitent la portée du résultat à la flexion sous poids propre.

Les trois cas portent l’empreinte du [SVG original](../bambou.svg). Les empreintes du maillage, du fichier de champs CalculiX et de l’image du solveur figurent dans les [résultats](resultats.json). Le calcul non linéaire est consigné [séparément](non-lineaire.json).

Depuis la racine du dépôt, pour rejouer le calcul fin dans un dossier neuf avec l’image Docker CalculiX du projet :

```sh
.venv/bin/oxypanel mechanical-run --solver calculix --case benchmarks/claustras-oxymax/raster/bambou-feuilles-longues/cas-1.5.json --out /tmp/bambou-longues-1.5
```
