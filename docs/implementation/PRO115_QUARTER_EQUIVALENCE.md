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

## Résultat et portée

**Équivalence satisfaite pour cette plaque et ce maillage.** Un seul calcul terminé en **160,519 s**, sans avertissement, 80 incréments et pas maximal 0,025. Le modèle complet PRO113 avait pris 1 140,051 s. Ce sont deux durées observées, pas une garantie de gain pour d’autres cas ou machines.

| Contrôle relatif | Sous charge | Après décharge | Tolérance |
|---|---:|---:|---:|
| Vecteur déplacement, tous les nœuds | 1,9425 × 10⁻⁷ | 2,7462 × 10⁻⁷ | 10⁻⁴ |
| Composantes de contrainte / 250 MPa | 4,0000 × 10⁻⁷ | 4,0000 × 10⁻⁷ | 10⁻⁴ |
| PEEQ / maximum commun | 2,7119 × 10⁻⁷ | 2,3962 × 10⁻⁷ | 10⁻⁴ |

La comparaison couvre les **25 029 nœuds** du modèle complet et **146 016 points d’intégration par phase**, reconstruits par réflexion des 36 504 points du quart. Les nœuds responsables du refus spatial PRO113 sont inclus. Les composantes de cisaillement changent de signe selon les réflexions ; les contraintes ne sont pas comparées comme de simples scalaires.

Bilans du quart : erreurs normalisées maximales de force **1,6161 × 10⁻⁷**, de moment **8,3198 × 10⁻⁹**, sous 1 %. La charge résultante −400 N et son moment (−2 000, +2 000, 0) N·mm sont pris en compte. Les composantes libres sur les plans de symétrie ne sont pas artificiellement bloquées.

## Preuves conservées

- [Réextraction](../verification/pro115-quarter/verification.json) identique : nœuds, champs d’intégration, bilans, incréments et conclusion relus avec les mêmes parseurs, sans solveur.
- [Vérification arithmétique indépendante du CSV](../verification/pro115-quarter/csv-verification.json) : 50 058 lignes, couverture complète aux deux phases, différences et normes recalculées.
- [Quatre copies altérées refusées](../verification/pro115-quarter/negative-csv-verification.json), même avec empreinte du CSV renouvelée : position dupliquée, valeur non finie, différence incohérente, promotion abusive du statut global. Originaux inchangés.
- [Résumé conservé](../verification/pro115-quarter/study.json), SHA-256 `4c1f832028be68a817988cd63f80a96d95d1620264e9d23db6c9002039e91437`. Bruts locaux dans `artifacts/pro115-quarter-2026-09-27/`.

```sh
.venv/bin/python scripts/verify_quarter_csv.py --study artifacts/pro115-quarter-2026-09-27/study.json --out artifacts/verification-csv-pro115.json
```

Préparation figée dans `68e2fee`. Session `99174` terminée avec code 0 ; conteneur `f650afce1c48` nettoyé et confirmé absent. Aucun autre solveur lancé lors de la relecture.

## Décision de suite

Utiliser cette réduction uniquement pour les prochains diagnostics de la **même plaque symétrique**, avec leur propre protocole et sans transférer implicitement le résultat aux panneaux ajourés. La réduction ne change pas la discrétisation locale : elle reproduit aussi ses limites.

Prochaine question à isoler : sensibilité temporelle au même maillage du quart, en réduisant le pas maximal de 0,025 à 0,0125, puis comparaison des deux fins de phase. Fixer budget et critères avant ce calcul ; aucun nouveau calcul temporel réalisé ici.

L’équivalence est `within_protocol_tolerance`, mais convergence spatiale globale et qualification restent `not_evaluated`. Les **1,242 % de PRO113** restent conservés. Grandes rotations/plasticité combinées, fatigue et données métier demeurent ouvertes. Installation utilisateur inchangée.
