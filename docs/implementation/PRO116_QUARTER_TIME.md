# PRO116 — sensibilité au pas du chargement

## Préparation

Un seul changement par rapport au quart PRO115 : pas initial/maximal de 0,0125 au lieu de 0,025, soit 160 incréments prévus contre 80. Topologie copiée à l’identique, charges/appuis/matériau inchangés ; uniquement deux lignes du jeu d’entrée modifiées. [Protocole préalable](../mechanics/PRO116_QUARTER_TIME_PROTOCOL.md).

**42 tests ciblés réussis** avant lancement : isolation du pas, refus de résultats ou phases invalides, exigence conjointe déplacement/PEEQ, limites et absence de relance, charges/symétries du quart et comparaison des champs.

Ressources fixées : une exécution, quatre threads, 4 CPU, 3 Gio et 600 s. Seuil de sensibilité temporelle 1 % aux deux fins de phase sur le déplacement et PEEQ ; contraintes descriptives. Aucun changement du critère spatial, de l’installation ou de la qualification.

## Reproduction

```sh
.venv/bin/python scripts/run_quarter_time_diagnostic.py --out artifacts/NOUVEAU_DOSSIER_PRO116
.venv/bin/python scripts/run_quarter_time_diagnostic.py --out artifacts/NOUVEAU_DOSSIER_PRO116 --run-prepared
.venv/bin/python scripts/run_quarter_time_diagnostic.py --out artifacts/NOUVEAU_DOSSIER_PRO116 --verify
```

Préparation/exécution refusent de remplacer un dossier ou un calcul antérieur. La relecture recalcule le résumé et le CSV depuis les bruts avec les mêmes parseurs, sans solveur. Dossier préparé : `artifacts/pro116-quarter-time-2026-09-27/`.

## État

Préparation terminée ; aucun résultat temporel déclaré à cette étape. Le refus spatial PRO113 de 1,242 % reste conservé.
