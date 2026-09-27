# PRO118 — discrétisation en épaisseur du quart final

## Préparation vérifiée

**70 tests ciblés réussis** : génération de référence par positions physiques, raffinement imbriqué, charges de surface identiques, quadrature/volume, groupes, réflexion, erreurs et absence de relance. [Preuves](../verification/pro118-quarter-thickness/tests.log).

[Protocole figé](../mechanics/PRO118_QUARTER_THICKNESS_PROTOCOL.md) : toutes les couches Z passent de 8 à 16, X/Y et pas fin inchangés. 3 136 éléments ; une tentative, 4 CPU, 6 Gio, quatre threads, 1 800 s. Critère de déplacement aux deux fins de phase ≤1 % ; aucune qualification ou convergence globale automatique.

## Reproduction

```sh
.venv/bin/python scripts/run_quarter_thickness_diagnostic.py --out artifacts/NOUVEAU_DOSSIER_PRO118
.venv/bin/python scripts/run_quarter_thickness_diagnostic.py --out artifacts/NOUVEAU_DOSSIER_PRO118 --run-prepared
.venv/bin/python scripts/run_quarter_thickness_diagnostic.py --out artifacts/NOUVEAU_DOSSIER_PRO118 --verify
```

Dossier préparé : `artifacts/pro118-quarter-thickness-2026-09-27`. Entrées et sources figées dans le [manifeste](../verification/pro118-quarter-thickness/protocol.json). Tout dossier existant ou calcul déjà tenté est refusé. L'installation est inchangée.

## État

Calcul lancé après le commit préalable `42c95c4`, session 1232, conteneur `33293746ae8b`. Aucun résultat final de solveur déclaré à cette étape.

Une vérification CSV séparée des parseurs solveur a été ajoutée pendant l’exécution : couverture physique complète, normes, normalisation, extrema et cohérence du verdict local. **15 tests ciblés réussis**, dont des données altérées avec empreinte mise à jour et un échec de critère honnêtement conservé. Elle vérifie déjà le CSV de PRO117, sans nouveau calcul ; son contrôle porte sur l’arithmétique et les positions, pas sur une seconde résolution mécanique.
