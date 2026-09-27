# PRO100 — sensibilité du maillage intérieur mesurée

**Un calcul terminé, sans avertissement enregistré, en 699,14 s.** La variation vectorielle maximale est de **0,6282 % sous charge et 0,3634 % après décharge**. Ce résultat satisfait le seuil descriptif de cette paire ; la convergence spatiale globale reste non établie et le refus PRO88 n’est pas effacé.

## Essai et portée

Les essais PRO88 et PRO92 ont examiné séparément les bords et l’épaisseur ; l’intérieur comportait toujours des cellules de 2,5 mm. Le [protocole préalable](../mechanics/PRO100_INTERIOR_PROTOCOL.md) impose leur subdivision complète dans [-7,5 ; 7,5] mm en X/Y, avec les bords et les six couches Z de PRO79 inchangés. Le candidat compte 2 400 éléments contre 1 176 pour la référence. Cette référence permet de respecter le plafond existant ; elle ne vérifie pas l’intérieur du maillage à bords plus fins PRO88.

| Grandeur | Résultat relu |
|---|---:|
| Positions communes | 5 865, soit toutes celles de la référence |
| Nœuds du candidat | 11 613 ; couverture commune 50,50 % |
| Écart vectoriel maximal sous charge | 0,00032205 mm, soit 0,6282 % |
| Écart vectoriel maximal après décharge | 0,000012506 mm, soit 0,3634 % |
| Écart UZ maximal après décharge | 0,000012372 mm, soit 0,3596 % |
| Écart résiduel sur les 17 sondes historiques | 0,2487 % |
| UZ central du candidat sous charge / déchargé | −0,05125641 / −0,003435361 mm |
| Incréments acceptés | 80, pas maximal 0,025 |
| Défauts normalisés forces / moments | 1,1825 × 10⁻⁸ / 3,7711 × 10⁻¹⁷ |

Le maximum vectoriel résiduel est à (-5 ; -3,75 ; -0,5) mm, hors des 17 sondes historiques. La lecture de toutes les positions communes apporte donc une information supplémentaire. Les coordonnées et les différences sont conservées dans le CSV, sans interpolation. La surface calculée comprend 3 842 nœuds et 7 680 triangles ; elle reste un diagnostic, pas une nouvelle vue produit.

## Vérification et conservation

- 19 tests ciblés du lanceur, du maillage et des comparaisons : volume 400 mm³, résultante -1 600 N, travail virtuel quadratique, imbrication, appuis, empreintes, budget et interdiction de relance.
- 7 tests du vérificateur : norme indépendante du vecteur 3-4-5, sorties altérées, non finies, couverture incomplète et promotion de statut refusées.
- `scripts/verify_interior_diagnostic.py` relit les empreintes de toutes les sorties et recalcule les écarts et normalisations des **11 730 lignes CSV**. Aucun solveur dans ce vérificateur.
- Image CalculiX identique à PRO79, 2 CPU, 3 Gio, durée sous les 900 s prévus. Aucun second calcul.
- Sorties brutes : `artifacts/pro100-interior-2026-09-27/`. Étude légère, protocole, journaux et preuves : `docs/verification/pro100-interior/`.

## Conclusion et suite

La sensibilité intérieure mesurée sur cette référence est inférieure à celle observée lors du dernier raffinement des bords. Ces pourcentages proviennent de paires différentes : ils ne sont ni additionnés ni soustraits pour construire une estimation d’erreur globale. Le diagnostic Z de PRO92 et ce diagnostic intérieur ne font pas passer rétroactivement le critère des bords.

Les statuts de convergence globale et de qualification restent `not_evaluated`, le refus des bords PRO88 reste `not_converged`. Un éventuel essai supplémentaire exige une décision et un protocole borné séparés. La vue produit du pli permanent n’est pas livrée. Aucun matériau Corten, montage réel ou durée de vie n’est qualifié.

Reproduction sans calcul : `.venv/bin/python scripts/verify_interior_diagnostic.py --study artifacts/pro100-interior-2026-09-27/study.json --out VERIFICATION.json`.
