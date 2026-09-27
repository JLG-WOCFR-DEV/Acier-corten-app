# PRO115 — équivalence d’un quart de plaque

## Préparation

Objectif : réduire le coût des prochains essais en conservant exactement les éléments du quart X≥0/Y≥0 de PRO113, puis vérifier l’équivalence avec les champs du modèle complet. **Aucun changement de maillage local ni du refus résiduel PRO113.**

[Protocole préalable](../mechanics/PRO115_QUARTER_PROTOCOL.md) : 1 352 éléments C3D20 et 6 608 nœuds, toute l’épaisseur ; 4 CPU, 3 Gio, quatre threads, délai 600 s, une exécution. Tolérance d’équivalence fixée à 10⁻⁴ relatif sur déplacements, composantes de contraintes normalisées par 250 MPa et PEEQ. Ce n’est pas le critère de convergence spatiale de 1 %.

**39 tests ciblés réussis** avant lancement. Contrôles : éléments et positions conservés, volume 100 mm³, charges cohérentes du quart et travail virtuel quadratique, moments non nuls du quart, degrés de liberté des plans de symétrie, reconstruction des vecteurs/tensions avec leurs signes, champs invalides et absence de relance après expiration.

## Reproduction

```sh
.venv/bin/python scripts/run_quarter_plate_diagnostic.py --out artifacts/NOUVEAU_DOSSIER_PRO115
.venv/bin/python scripts/run_quarter_plate_diagnostic.py --out artifacts/NOUVEAU_DOSSIER_PRO115 --run-prepared
.venv/bin/python scripts/run_quarter_plate_diagnostic.py --out artifacts/NOUVEAU_DOSSIER_PRO115 --verify
```

Les deux premières commandes refusent de remplacer une préparation ou un calcul existant. La dernière relit sans solveur, avec les mêmes parseurs ; elle n’est pas une deuxième implémentation du solveur. Dossier préparé : `artifacts/pro115-quarter-2026-09-27/`.

## État

Préparation terminée ; aucun résultat d’équivalence revendiqué à ce stade. Application installée inchangée. Même en cas de succès du quart, convergence spatiale globale et qualification restent non évaluées ; les 1,242 % de PRO113 restent conservés.
