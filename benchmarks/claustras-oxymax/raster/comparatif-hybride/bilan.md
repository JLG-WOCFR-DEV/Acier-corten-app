# Cinq motifs de claustra · comparatif du 25 novembre 2026

Panneau de 400 × 400 × 3 mm, cadre de 20 mm, ponts de 8 mm et ouvertures de 3 mm. Ces valeurs sont celles du pilote. La simulation CalculiX utilise le poids propre et des appuis simples sur tout le pourtour, pour une maille cible de 3 mm. Les limites de comparaison suivent les cinq SVG de référence et la formule du protocole. Les valeurs numériques de ces limites ont été recalculées pendant la campagne.

## Premiers jets et correction automatique

ChatGPT Image a été sollicité en génération directe avec les cinq briefs archivés. Pour chaque motif, le premier PNG vient de la campagne d’origine et deux nouveaux tirages ont été générés avec le même texte. Le témoin direct ComfyUI comporte un tirage par motif avec Z-Image-Turbo, 512 × 512 pixels, huit pas et la même consigne. Les PNG ChatGPT mesurent 1 254 × 1 254 pixels. La résolution et les effectifs diffèrent.

Les cinq SVG historiques sont identiques, octet par octet, aux cinq références de flèche. Sur les dix nouveaux tirages ChatGPT, sept passent la géométrie et quatre passent aussi la simulation après correction automatique.

| Motif | ChatGPT sans constat après correction | ChatGPT dans tous les critères | Surface modifiée, médiane des 3 | ComfyUI sans constat après correction | Flèche directe ComfyUI / limite (mm) |
|---|---:|---:|---:|---:|---|
| Bambou | 1/3 | 1/3 | 25,4 % | 0/1 | 0,108 / 0,425 |
| Feuillage | 3/3 | 1/3 | 11,6 % | 1/1 | 3,865 / 0,157 |
| Ramures | 2/3 | 1/3 | 28,3 % | 0/1 | indéterminé / 0,151 |
| Treillis | 3/3 | 3/3 | 42,3 % | 0/1 | 0,067 / 0,082 |
| Vagues | 3/3 | 3/3 | 6,0 % | 0/1 | 19,463 / 0,133 |

## Retouches sur les mêmes dessins

Les six dessins encore en défaut après la correction déterministe ont été confiés aux deux moteurs. Le blanc du masque autorise la retouche. Les pixels hors masque sont repris du dessin source avant une nouvelle vectorisation et mise en conformité. La surface changée hors masque est ensuite mesurée sur le SVG final par échantillonnage au centre de 1 024 × 1 024 pixels. Le seuil est 1 % du panneau. Une retouche est acceptée si le contrôle final ne remonte aucun constat, si le maillage et le calcul sont satisfaisants et si la flèche reste dans la limite.

Le parcours ComfyUI utilise un masque de bruit dans le latent, un débruitage de 0,52 et un recompositage. Aucun ControlNet n’était installé. Les workflows, graines, prompts, masques, sorties et empreintes sont archivés.

| Dessin | Moteur | Tours | Résultat | Hors masque au tour retenu | Flèche / limite (mm) | Motif du refus au tour retenu | Temps actif total (s) |
|---|---|---:|---|---:|---|---|---:|
| 02-bambou | chatgpt | 2 | refusé | 2,521 % | 0,123 / 0,425 | retouche hors masque | 162 |
| 02-feuillage | chatgpt | 2 | refusé | 0,561 % | 0,447 / 0,157 | flèche | 116 |
| 02-ramures | chatgpt | 2 | refusé | 0,169 % | 0,189 / 0,151 | OPEN_AREA, flèche | 226 |
| 03-bambou | chatgpt | 2 | refusé | 1,000 % | indéterminé / 0,425 | CUT_DENSITY, Maillage refusé après deux stratégies. Angles minimaux : 3.15665e-05°, 3.15665e-05° ; seuil strictement supérieur à 1°. | 77 |
| 03-feuillage | chatgpt | 2 | refusé | 0,559 % | 0,178 / 0,157 | flèche | 186 |
| 03-ramures | chatgpt | 1 | accepté | 0,326 % | 0,087 / 0,151 | — | 56 |
| 02-bambou | comfy | 2 | refusé | 2,479 % | 0,125 / 0,425 | retouche hors masque | 309 |
| 02-feuillage | comfy | 2 | accepté | 0,560 % | 0,148 / 0,157 | — | 280 |
| 02-ramures | comfy | 2 | refusé | 0,585 % | 0,187 / 0,151 | OPEN_AREA, flèche | 308 |
| 03-bambou | comfy | 2 | refusé | 0,751 % | 0,303 / 0,425 | CUT_DENSITY | 259 |
| 03-feuillage | comfy | 1 | accepté | 0,573 % | 0,153 / 0,157 | — | 148 |
| 03-ramures | comfy | 2 | accepté | 0,313 % | 0,151 / 0,151 | — | 279 |

Les durées actives additionnent l’appel image, le contrôle du dessin et le calcul. L’attente dans la file partagée du GPU, le temps humain et l’ordonnancement entre étapes sont exclus. La médiane pénalisée affecte 900 secondes à chaque échec. La durée murale de certains appels ComfyUI inclut aussi la file et figure à part dans les journaux.
- chatgpt : 1 / 6 reprises acceptées, médiane pénalisée 900 s.
- comfy : 3 / 6 reprises acceptées, médiane pénalisée 590 s.

Avec l’attente effectivement enregistrée dans la file GPU, les deux médianes pénalisées atteignent 900 secondes. Le troisième essai de ramures (tour 2) cumule 906 secondes pour ComfyUI et dépasse le plafond. Les deux feuillages réussissent dans ce décompte (650 et 317 secondes). Le gain de 25 % prévu pour adopter le parcours hybride reste à démontrer en temps utilisateur. L’addition des durées exclut les intervalles entre étapes du banc.

## Pourquoi le trait épaissit

Sur les fichiers d’origine, la comparaison entre le masque binaire et le tracé brut (centre de chaque pixel) donne 0,256 à 1,384 % de pixels différents. Ensuite la correction automatique ajoute le cadre, élargit les liaisons, ferme les petites fentes et raccorde ou supprime des îlots. Les petits bouts de feuilles et les losanges sont ainsi les premiers détails à changer. Les anneaux rouges visibles sur la capture sont les annotations des contrôles.

[Images avant, après tracé et après correction](diagnostic.html) · [Premiers jets des deux moteurs](comparatif.html) · [Mesures par essai](resultats.json) · [Provenance](provenance.json)
