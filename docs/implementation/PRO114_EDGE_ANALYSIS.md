# PRO114 — localisation du refus résiduel

**Le dépassement est localisé, mais reste un refus du critère.** Aucun solveur lancé, aucun maillage modifié, aucun seuil relevé. Analyse des champs complets PRO92/113, après contrôle des preuves et empreintes. Installation inchangée.

## Observations

- Sous charge : aucun nœud commun ne dépasse 1 % ; maximum 0,679304 % au centre de la face inférieure.
- Après décharge : **8 nœuds sur 12 293** dépassent 1 %. Positions `(±9,96875 ; 0 ; ±0,5)` et `(0 ; ±9,96875 ; ±0,5)` mm, soit 0,03125 mm du bord. Écarts 1,166750 % en face inférieure et 1,241866 % en face supérieure.
- Les réflexions X/Y et la permutation X/Y conservent le champ de différence à une variation normalisée maximale de 2,7462 × 10⁻⁷ après décharge. Ce constat porte sur les champs lus ; il ne suffit pas à valider un autre modèle utilisant la symétrie.
- La déformation plastique équivalente (PEEQ) augmente encore pendant la décharge à certains points : 256 points dans PRO92, 728 dans PRO113, sur des maillages différents. Ces comptes ne sont pas directement comparables. Les volumes correspondants estimés par quadrature sont respectivement 0,156196 et 0,131481 mm³. Aucune baisse de PEEQ supérieure à 10⁻¹⁰ détectée.
- Intégrale totale de PEEQ après décharge : 0,007282399 mm³ pour PRO92 et 0,007326123 mm³ pour PRO113. La proximité de ces intégrales ne remplace pas le critère de déplacement ni une convergence locale de la plasticité.

Les huit nœuds ne sont ni supprimés, ni moyennés avec le reste. Aucun pourcentage de volume n’est déduit de leur nombre. Aucune singularité ou cause physique n’est déclarée démontrée par cette localisation.

## Limite importante des bandes de diagnostic

La première lecture (v1) a révélé un problème d’interprétation possible : une bande très fine peut couper les éléments. La v2 ajoute un contrôle indépendant de son volume géométrique, sans changer les données ni les limites de bande.

| Bande depuis l’appui | Volume géométrique | Quadrature PRO92 | Quadrature PRO113 |
|---|---:|---:|---:|
| 0 à 0,03125 mm | 2,496094 mm³ | 3,602961 mm³ (**+44,344 %**) | 2,496094 mm³ |
| >0,03125 à 0,0625 mm | 2,488281 mm³ | 1,381414 mm³ (**−44,483 %**) | 2,488281 mm³ |
| Ensemble jusqu’à 0,0625 mm | 4,984375 mm³ | 4,984375 mm³ | 4,984375 mm³ |

Le total de la plaque reste 400 mm³ dans les deux maillages. L’affectation entière du poids d’un point de Gauss à une bande explique l’écart de volume des deux premières bandes PRO92 ; **il ne s’agit pas d’une perte de métal**. Ne pas interpréter séparément leurs volumes plastifiés comme des mesures géométriques exactes.

Les deux premières bandes cumulées suivent une limite d’éléments commune : volumes plastifiés estimés de 1,591971 mm³ (PRO92) et 1,560042 mm³ (PRO113), intégrales PEEQ de 0,001054001 et 0,001135413 mm³. Ces intégrales restent des estimations, sans comparaison point à point entre les deux maillages.

## Vérifications et reproduction

**32 tests ciblés réussis** : bornes de bandes, pondération des volumes, symétrie vectorielle, champs invalides, phases/points incompatibles et détection d’un volume global correct mais d’une mauvaise répartition locale. Passage v1 à 31 tests conservé séparément.

Le [vérificateur](../verification/pro114-edge-analysis/verification.json) contrôle les empreintes, recompte indépendamment les dépassements depuis le CSV, compare les intégrales cumulées aux résumés historiques et vérifie les volumes géométriques. Quatre copies altérées (compte, volume, phase manquante, bande manquante) sont effectivement refusées ; aucun fichier d’origine modifié. [Cas négatifs](../verification/pro114-edge-analysis/negative-verification.json).

```sh
.venv/bin/python scripts/analyze_combined_edge_fields.py --out artifacts/NOUVEAU_DIAGNOSTIC_PRO114
.venv/bin/python scripts/verify_combined_edge_analysis.py --diagnostic artifacts/NOUVEAU_DIAGNOSTIC_PRO114/diagnostic.json --out artifacts/verification-pro114.json
```

La première commande refuse un dossier existant ; aucune des deux ne lance un solveur. Résultat courant : `artifacts/pro114-edge-analysis-v2-2026-09-27/diagnostic.json`, [copie versionnée](../verification/pro114-edge-analysis/diagnostic.json). Première lecture et sources v1 conservées dans `artifacts/pro114-edge-analysis-2026-09-27/`. [Protocole et complément v2](../mechanics/PRO114_EDGE_ANALYSIS_PROTOCOL.md).

## Prochaine décision : réduire le coût sans supprimer les points difficiles

La symétrie mesurée rend pertinente l’étude d’un **quart de plaque conservant le même maillage local**, à comparer d’abord au modèle complet. Proposition à vérifier : conserver X≥0, Y≥0 et toute l’épaisseur ; déplacement X nul sur X=0, déplacement Y nul sur Y=0 ; faces physiques X=10/Y=10 toujours encastrées. Le manuel CalculiX 2.20 définit les translations 1/2/3 et la prescription par groupes dans [`*BOUNDARY`, §7.4](https://www.dhondt.de/ccx_2.20.pdf#page=377). L’équivalence du quart avec cette plaque est une hypothèse à tester, pas un résultat du manuel ou de PRO114.

Avant usage : vérifier charges et moments du quart, groupes d’appui, parités des déplacements/contraintes et couverture complète après réflexion. Puis une seule comparaison charge/décharge au modèle complet, aux mêmes positions physiques, avec une tolérance de reproductibilité fixée avant lancement. Ne pas masquer les nœuds qui échouent actuellement. Seulement si l’équivalence est démontrée, envisager les essais temporels ou spatiaux bornés avec ce coût réduit.

Cette piste ne change ni les 1,242 % de PRO113, ni les limites relatives aux grandes rotations, à la fatigue et aux données atelier. Aucun essai par quart lancé dans ce lot.
