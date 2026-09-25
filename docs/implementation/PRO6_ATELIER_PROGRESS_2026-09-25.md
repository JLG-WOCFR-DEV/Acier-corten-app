# PRO-6.2 — Bilan final de la campagne initiale

25 septembre 2026. Le [protocole figé](PRO6_ATELIER_PROTOCOL_2026-09-25.md) a été exécuté jusqu’au bout. **Une référence satisfait les critères ; trois motifs ajourés restent insuffisamment vérifiés.** Ce bilan clôt cette campagne, pas la vérification mécanique de toute la bibliothèque.

## Résultats et portée

Même cas physique : 900 × 1 800 × 3 mm, acier expérimental, encastrement périphérique idéal, pression +10 Pa sur le métal restant, poids propre non appliqué. Code_Aster seul. Les masses indiquées ne signifient pas que la gravité a été appliquée.

| Motif | Niveaux terminés / tentés | Masse du dernier calcul terminé | Déplacement maximal correspondant | Conclusion de l’étude |
|---|---:|---:|---:|---|
| Plaque pleine | 3 / 3 | 38,151 kg | 0,0320078 mm | Critères numériques satisfaits |
| Frondes | 2 / 3 | 33,3555 kg | 0,0323162 mm | Insuffisante : plafond de triangles dépassé au niveau 3 |
| Fentes | 2 / 3 | 28,7083 kg | 0,0821011 mm | Insuffisante : précision du solveur refusée au niveau 3 |
| Ramures | 0 / 1 | — | — | Refus du maillage avec les deux stratégies |

Les valeurs de Frondes et Fentes sont **partielles**, issues du niveau 2 ; elles ne remplacent pas le niveau 3 échoué. Deux niveaux proches ne satisfont pas le protocole qui en exige trois. Aucun résultat n’est revendiqué pour Ramures.

Plaque pleine : dernière variation du déplacement maximal 0,00531 %, variation du champ échantillonné 0,02601 %, résidus normalisés des forces/moments inférieurs à 0,000002 %. Maximum de von Mises du dernier calcul : 0,4001008617 MPa. La convergence des déplacements ne prouve pas celle des maxima de contraintes.

Le champ est comparé sur la grille physique existante de 13 × 13 positions ; cette grille peut sous-échantillonner les ramifications fines. Aucun accord entre solveurs ni aucune qualification d’un panneau réel n’est déduit de cette campagne. Le pli permanent, le flambement et la fatigue ne sont pas calculés ici.

## Causes observées, sans relâchement des seuils

- **Frondes :** Gmsh a produit 217 556 triangles au niveau 3, au-delà du plafond de 200 000. Aucun solveur n’a été lancé pour ce niveau. Journal : `frondes/aster/level-3/mesh-attempt-1/process.log`.
- **Fentes :** Code_Aster signale `FACTOR_57` : erreur du système linéaire 1,38593 × 10⁻⁶ pour une limite `RESI_RELA` de 10⁻⁶. Il ne s’agit pas d’un dépassement du délai ni d’un résultat final utilisable. La cause profonde reste à isoler ; le message ne démontre pas à lui seul une instabilité physique. Preuve : `fentes/aster/level-3/decks/aster/panel.mess`.
- **Ramures :** angles minimaux de 0,13626° puis 0,14523°, pour un seuil strictement supérieur à 1°. La couverture de surface est correcte ; elle ne compense pas les triangles trop aplatis. Preuves : `ramures/aster/level-1/mesh-attempt-{1,2}/quality.json`. La localisation géométrique du défaut reste à produire.

Les messages génériques actuels du moteur masquent ces précisions ; une tâche dédiée de restitution des diagnostics précède la prochaine campagne.

## Preuves et coût mesuré

Les quatre manifestes d’étude et les dix manifestes de niveau ont été relus par l’agrégateur. Huit exécutions du solveur ont eu lieu : sept terminées, une refusée. Deux autres niveaux ont été arrêtés au maillage. Temps cumulés : **733,13 s de solveur**, **816,39 s pour les niveaux complets**, soit environ 13,61 minutes hors préparation de campagne et travail de développement.

- [Synthèse HTML et rapports liés](../../artifacts/pro62-atelier-2026-09-25/index.html).
- [Résultats structurés](../../artifacts/pro62-atelier-2026-09-25/summary.json).
- [Bilan avec empreintes et diagnostics](PRO6_ATELIER_PROGRESS_2026-09-25.json).

Quatre tests du script réussissent : sources/paramètres figés, refus d’entrée modifiée, préservation des sorties existantes et comparaison correcte des vecteurs JSON. Une fausse incompatibilité tuple Python/tableau JSON a été corrigée dans l’agrégateur. La synthèse finale a été régénérée **sans relancer les solveurs** ; aucune entrée ni tolérance n’a changé. `script-at-launch.py` correspond à l’empreinte de préparation. Le journal brut conserve les anciennes synthèses erronées ; `summary.json` et le présent bilan les remplacent pour la lecture des résultats. Le point intermédiaire est conservé dans `progress-intermediate.json`.

## Piste de réduction du coût, pas encore validée mécaniquement

Deux essais de maillage seul ont isolé le champ de taille des autres sources de raffinement, dans des processus distincts. Aux mêmes tailles nominales du niveau 3 :

| Géométrie | Maillage de production | Essai de champ isolé | Vérification disponible |
|---|---:|---:|---|
| Pleine | 92 810 triangles | 10 554 | Couverture et qualité géométriques ; mécanique non exécutée |
| Frondes | 217 556 triangles, refusé | 26 560 | Couverture et qualité géométriques ; mécanique non exécutée |

Les options de production restent inchangées. Ces réductions ne prouvent pas une précision mécanique équivalente. Le [manuel Gmsh](https://gmsh.info/doc/texinfo/#Specifying-mesh-element-sizes) décrit la propagation des tailles de bord et les options permettant d’isoler le champ de taille.

Preuves séparées : `artifacts/pro62-size-field-probe-2026-09-25/experiment.json`, `comparison.json` et `artifacts/pro62-frondes-size-field-probe-2026-09-25/experiment.json`.

## Suite et affectation IA

La [séquence révisée du plan IA](../product/PLAN_IA_EFFORT_2026-09-25.md#5-prochaine-séquence-révisée-après-la-campagne-réelle) distingue restitution des diagnostics (Sol medium), vérification du champ de taille (Sol high), précision de Fentes et localisation des défauts de Ramures (Sol high), puis synthèse des résultats déjà vérifiés (Luna low).

Aucune escalade Astra demandée : les causes immédiates sont identifiées et des essais ciblés restent disponibles. Modèle/effort réels et coût en tokens non exposés, conservés à `null`. Recette native Tauri, Mac ARM, SSH réel et qualification physique restent ouverts.
