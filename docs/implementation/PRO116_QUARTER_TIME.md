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

## Résultat vérifié

**Critères temporels satisfaits aux deux états finaux.** Une exécution terminée en **319,320 s**, sans avertissement solveur. Les 160 incréments au pas maximal 0,0125 sont présents ; charge et décharge complètes.

| Écart entre pas 0,025 et 0,0125 | Sous charge | Après décharge | Critère |
|---|---:|---:|---|
| Déplacement vectoriel maximal normalisé | 0,018784 % | **0,271128 %** | ≤1 % |
| PEEQ maximale normalisée | **0,677058 %** | 0,531477 % | ≤1 % |
| Composante de contrainte / 250 MPa | 0,462640 % | 0,462880 % | Descriptif |

Déplacements comparés aux 25 029 positions de la plaque reconstituée, dont les positions près des appuis. PEEQ et contraintes comparées aux mêmes 36 504 points de Gauss du quart, sans interpolation. Maximum de différence nodale après décharge situé au centre de la face inférieure.

Erreur normalisée maximale des bilans : forces 1,7675 × 10⁻⁸, moments 2,5835 × 10⁻⁹. Déplacement central Z avec le pas fin : −0,05146214 mm sous charge, −0,003631581 mm après décharge. Observation complémentaire des deux fins de phase : aucune baisse de PEEQ, 188 points du quart augmentent de plus de 10⁻¹⁰ pendant la décharge. Cette observation ne fournit pas l’instant d’apparition entre les deux sorties.

## Preuves et limites

La [réextraction](../verification/pro116-quarter-time/verification.json) retrouve exactement le résumé et le CSV de 50 058 lignes depuis les bruts, avec les mêmes parseurs et comparateurs. Aucun solveur lancé lors de cette relecture ; elle ne constitue pas une seconde implémentation indépendante de la mécanique. Les [observations aux fins de phase](../verification/pro116-quarter-time/endpoint-observation.json) sont conservées séparément.

[Résumé versionné](../verification/pro116-quarter-time/study.json), SHA-256 `99c964b7a0bc60068c36524f736e365edd7162946865d9846c88ff66f1f87767`. Bruts locaux dans `artifacts/pro116-quarter-time-2026-09-27/`. Préparation figée dans `7031d0e`. Session `11035` terminée avec code 0 ; conteneur `b9e99571892a` nettoyé et confirmé absent.

Statut limité : `endpoint_temporal_criterion_met` pour deux pas, ce maillage et les deux états finaux. Les champs intermédiaires ne sont pas déclarés vérifiés. Le refus spatial PRO113 de **1,242 %** reste conservé ; l’erreur temporelle ne lui est ni soustraite ni additionnée pour fabriquer une conclusion favorable. Convergence spatiale globale et qualification restent `not_evaluated`. Installation utilisateur inchangée.

## Prochaine question à isoler

Un seul raffinement des cellules les plus proches des appuis, en conservant **le pas fin 0,0125 de PRO116**, l’intérieur et les huit couches Z, permettrait de mesurer la sensibilité restante aux bords. Comparer au quart PRO116 ; ne pas mélanger un nouveau pas avec un nouveau maillage dans la même comparaison.

Le prochain protocole devra fixer la topologie imbriquée, vérifier les charges et la couverture des positions communes, et conserver un budget borné. Aucun nouveau maillage exécuté dans ce lot. La sensibilité en épaisseur sur le maillage final, les grandes rotations/plasticité combinées et les données physiques restent ouvertes.
