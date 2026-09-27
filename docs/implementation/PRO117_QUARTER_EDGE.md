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

## État

Préparation terminée ; aucun résultat de raffinement déclaré à cette étape. Installation inchangée. Convergence globale et qualification restent non évaluées ; refus historique PRO113 conservé.
