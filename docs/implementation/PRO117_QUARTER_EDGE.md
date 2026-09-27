# PRO117 — sensibilité du maillage des bords au pas fin

## Préparation

Un seul raffinement des cellules adjacentes aux appuis : taille extérieure 0,03125 → 0,015625 mm en X/Y. Intérieur et huit couches Z inchangés, pas fin 0,0125 conservé. Quart de 1 568 éléments et 7 605 nœuds ; aucune augmentation du plafond du générateur complet. [Protocole préalable](../mechanics/PRO117_QUARTER_EDGE_PROTOCOL.md).

**49 tests ciblés réussis** avant lancement : reconstruction de la référence par positions physiques malgré renumérotation, imbrication, charges/travail virtuel, volume, groupes de symétrie, couverture réelle après réflexion, limites et absence de relance. Les 25 029 anciennes positions sont conservées parmi les 28 913 positions du candidat réfléchi.

Une exécution à quatre threads, 4 CPU, 3 Gio et 600 s. Seuil inchangé de 1 % sur le déplacement aux deux fins de phase. Contraintes/PEEQ descriptives ; pas de comparaison arbitraire de points de Gauss entre maillages.

## Reproduction

```sh
.venv/bin/python scripts/run_quarter_edge_diagnostic.py --out artifacts/NOUVEAU_DOSSIER_PRO117
.venv/bin/python scripts/run_quarter_edge_diagnostic.py --out artifacts/NOUVEAU_DOSSIER_PRO117 --run-prepared
.venv/bin/python scripts/run_quarter_edge_diagnostic.py --out artifacts/NOUVEAU_DOSSIER_PRO117 --verify
```

Préparation/exécution refusent de remplacer un dossier ou un calcul existant. Relecture sans solveur avec les mêmes parseurs/comparateurs, résumé et CSV recalculés. Dossier préparé : `artifacts/pro117-quarter-edge-2026-09-27/`.

## Résultat observé

Un calcul terminé en **417,559 s**, 160 incréments, sans avertissement du solveur. Conteneur nettoyé. Comparaison des **25 029 positions communes** aux deux fins de phase :

| Grandeur | Sous charge | Après décharge |
|---|---:|---:|
| Écart relatif maximal du vecteur déplacement | 0,053352 % | 0,806799 % |
| Écart relatif maximal de UZ | 0,047300 % | 0,786815 % |

Le critère préalable de déplacement ≤ 1 % est satisfait pour cette paire, à intérieur, épaisseur et pas fixés : `edge_displacement_criterion_met`. Les maxima d'écart se situent à 0,015625 mm de l'appui, sur la face supérieure. Les bilans normalisés restent inférieurs à 4,79×10⁻⁸ pour les forces et 1,99×10⁻⁹ pour les moments.

Les maxima de déformation plastique équivalente évoluent : 0,003662459 → 0,003832515 sous charge et 0,004151263 → 0,004714190 après décharge. Ces valeurs proviennent de positions d'intégration différentes ; le succès sur les déplacements ne prouve pas la convergence de ces maxima.

[Résumé et empreintes](../verification/pro117-quarter-edge/study.json), [relecture](../verification/pro117-quarter-edge/verification.json), [tests](../verification/pro117-quarter-edge/tests.log). Réextraction identique du résumé et du CSV par les mêmes parseurs, sans relancer le solveur ; ce n'est pas une seconde implémentation indépendante. Empreinte du résumé : `ee201111b5c38f58e7b614efc68f3bcca4c09486f9f219d3ebc7db799029eeee`.

## Contrôle CSV séparé

Le vérificateur `verify_quarter_refinement_csv.py`, testé sur 15 cas ciblés, recalcule séparément couverture, normes, échelles et extrema des 50 058 lignes. [Preuve](../verification/pro117-quarter-edge/csv-verification.json). Les chiffres et le verdict local sont cohérents ; ce contrôle ne constitue pas une seconde résolution mécanique.

## Limites et suite

Installation inchangée. Convergence globale et qualification restent non évaluées ; refus historique PRO113 conservé. La sensibilité en épaisseur du maillage final et les références combinant grandes rotations/plasticité restent à établir. Aucun raffinement supplémentaire n'a été lancé automatiquement.
