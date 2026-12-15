# Réinsertion vectorielle des retouches IA · banc du 15 décembre 2026

La réinsertion vectorielle (P1·5) supprime presque toute la dérive hors masque. Elle ne fait pas accepter davantage de dessins : 3 reprises sur 12 contre 4 sur 12 pour le recompositage pixel du 25 novembre. Les refus restants viennent de ce que l’IA dessine dans le masque (flèche, densité de coupe), pas de ce qu’elle déplace ailleurs.

## Ce qui a été rejoué

Aucune image n’a été générée. Le banc reprend les six dessins restés en défaut lors du [comparatif du 25 novembre](../comparatif-hybride/bilan.md), avec leur masque et les sorties brutes de ChatGPT Image et de ComfyUI archivées pour chaque tour. Les deux parcours partent donc des mêmes images.

- **Pixel (25 novembre) :** pixels de l’IA dans le masque, pixels du dessin source ailleurs, puis nouveau tracé de toute l’image.
- **Vectoriel (ce banc) :** l’image de l’IA est tracée seule. Sa forme n’est gardée que dans le polygone du masque, les contours vectoriels d’origine sont réinsérés à l’extérieur et le cadre de 20 mm est rétabli s’il a été entamé dans le masque (`reinsert_outside_mask`).

La suite est identique dans les deux parcours : même mise en conformité automatique, même contrôle de découpe, même cas CalculiX (400 × 400 × 3 mm à plat, poids propre, appuis simples périphériques, maille de 3 mm). Les critères d’acceptation sont ceux de la campagne : aucun constat, un calcul satisfaisant, une flèche dans la limite du motif et au plus 1 % du panneau modifié hors masque.

Les flèches de référence recalculées sur les dessins de départ sont identiques à celles de la campagne pour cinq dessins. Pour le sixième, 03-bambou, la campagne n’avait pas de valeur (maillage refusé) ; ce banc obtient 0,307 mm.

## Résultats

Le changement hors masque est mesuré sur le SVG final, par rapport au dessin confié à l’IA au premier tour. Un second tour n’est joué que si le premier est refusé, comme dans la campagne.

| Dessin | Moteur | Pixel : tour retenu | Pixel : hors masque | Pixel : flèche (mm) | Vectoriel : tour retenu | Vectoriel : hors masque | Vectoriel : flèche (mm) | Motif du refus vectoriel |
|---|---|---|---:|---:|---|---:|---:|---|
| 02-bambou | chatgpt | 2 · refusé | 2,521 % | 0,123 | 2 · refusé | 0,315 % | 0,121 | CUT_DENSITY |
| 02-bambou | comfy | 2 · refusé | 2,479 % | 0,125 | 2 · refusé | 0,054 % | 0,123 | CUT_DENSITY |
| 02-feuillage | chatgpt | 2 · refusé | 0,561 % | 0,447 | 2 · refusé | 0,049 % | 0,448 | flèche |
| 02-feuillage | comfy | 2 · accepté | 0,560 % | 0,148 | 2 · accepté | 0,061 % | 0,148 | — |
| 02-ramures | chatgpt | 2 · refusé | 0,169 % | 0,189 | 2 · refusé | 0,059 % | 0,189 | OPEN_AREA, flèche |
| 02-ramures | comfy | 2 · refusé | 0,585 % | 0,187 | 2 · refusé | — | — | recomposition refusée par le lecteur SVG (contours tangents) |
| 03-bambou | chatgpt | 2 · refusé | 1,000 % | indéterminé | 2 · refusé | 0,077 % | 0,306 | CUT_DENSITY |
| 03-bambou | comfy | 2 · refusé | 0,751 % | 0,303 | 2 · refusé | 0,098 % | 0,306 | CUT_DENSITY |
| 03-feuillage | chatgpt | 2 · refusé | 0,559 % | 0,178 | 2 · refusé | 0,084 % | indéterminé | diagnostic du solveur non favorable |
| 03-feuillage | comfy | 1 · accepté | 0,573 % | 0,153 | 1 · refusé | 0,146 % | 0,181 | flèche |
| 03-ramures | chatgpt | 1 · accepté | 0,326 % | 0,087 | 1 · accepté | 0,034 % | 0,088 | — |
| 03-ramures | comfy | 2 · accepté | 0,313 % | 0,151 | 2 · accepté | 0,058 % | 0,150 | — |

Sur l’ensemble des tours :

- **Hors masque :** médiane de 0,034 % du panneau en vectoriel contre 0,579 % en pixel. Un seul tour vectoriel dépasse 1 % (02-ramures avec ComfyUI au tour 1, 1,365 %) contre quatre tours pixel.
- **Origine du reste :** la réinsertion elle-même ne change rien hors masque. Ce qui reste vient de la mise en conformité qui suit (raccords, élargissements). Sur 02-ramures/ComfyUI, elle corrige un métal mince et une séparation à l’érosion en débordant du masque.
- **Dérive écartée :** selon les tours, l’IA déplaçait entre 0,8 et 3,5 % du panneau hors masque ; tout cela est rejeté avant le contrôle.
- **Temps de traitement :** tracé, réinsertion et mise en conformité prennent 6,2 s en médiane par tour (14 s au plus) sur cette machine. Le calcul CalculiX s’y ajoute.

## Lecture

1. **Le critère « au plus 1 % hors masque » n’est plus limitant.** Les deux refus pixel pour retouche hors masque (02-bambou, deux moteurs) passent ce critère en vectoriel. Ils restent refusés pour la densité de coupe, que la retouche ne corrige pas.
2. **Un succès pixel disparaît.** 03-feuillage avec ComfyUI était accepté avec une flèche de 0,153 mm pour une limite de 0,157 mm. En vectoriel, la flèche est de 0,181 mm. La dérive hors masque du parcours pixel (0,57 %) rigidifiait le panneau par hasard. L’archive ne contient pas de second tour ComfyUI pour ce dessin, puisque la campagne s’arrêtait au premier succès.
3. **La recomposition vectorielle peut produire des contours tangents** que le lecteur SVG refuse (02-ramures, ComfyUI, tour 2). Le parcours pixel n’a pas ce cas, car il retrace l’image entière. Il faut une petite séparation ou une fusion des contours qui se touchent au bord du masque avant l’écriture du SVG.
4. **Le critère d’adoption de la campagne reste à établir en temps utilisateur.** Il demandait 25 % de gain sur le temps médian des reprises, et ce banc ne rejoue pas la génération d’image. Il établit seulement que la réinsertion tient la contrainte hors masque.

## Rejouer

Depuis la racine du dépôt, dans un nouveau dossier (les calculs CalculiX y restent, hors Git) :

```sh
PYTHONPATH=src .venv/bin/python scripts/benchmark_ai_reinsertion.py /tmp/reinsertion-vectorielle
```

`--only 02-bambou 03-ramures` limite le banc à certains dessins. Le rapport a été produit en deux passes, détaillées dans `passes` : la première s’est arrêtée sur le cas des contours tangents, que le banc enregistre désormais comme un tour refusé. Les modules `ai_retouch`, `conformance`, `cutting_workflow` et `mechanical` ont la même empreinte dans les deux passes ; seul le script du banc diffère (gestion de ce refus et affichage).

[Rapport complet](rapport.json) · [SVG finaux de chaque tour](svg/)
