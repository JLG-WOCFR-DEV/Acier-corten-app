# PRO-6 — Ramures consultable en 3D, avec limites de reproductibilité conservées

Un bouton **Ramures · étude et vue 3D** ouvre maintenant depuis la bibliothèque une vue en lecture seule, disponible dans l’interface navigateur et incluse dans le paquet Linux. Le projet de travail reste monté mais masqué/inactif pendant cette consultation ; le retour ne le remplace pas par les données de démonstration.

La vue montre les champs réels de l’étude `pro62-ramures-force-2026-09-25` : masse **12,042326 kg**, poids de référence **118,0949 N** environ, épaisseur **3 mm**, déplacement maximal **0,881712 mm**, contrainte maximale extraite **3,50896 MPa**. La source précise la simplification à 0,05 mm, la pression expérimentale, les appuis idéaux, les trois niveaux et les 69 positions de comparaison. Les empreintes de l’étude et du dessin sont consultables. Les commandes de déformation ×1 et d’amplification ×204 ont été essayées ; l’échelle est visible. Le pli permanent n’est pas calculé.

Le script `scripts/build_study_preview.py` vérifie le manifeste de l’étude, ceux des niveaux et les identités physiques ; il extrait le champ par le lecteur 3D existant. Il refuse une étude inachevée ou insuffisante. Le JSON de consultation ne crée ni historique ni association à un projet modifiable. Les dimensions, charges, épaisseur, nombre de niveaux et positions sont lus dans les données.

## Échec rencontré dans le parcours installé

Une copie Ramures créée, corrigée et analysée par le worker installé possède le même contour géométrique que la variante étudiée (égalité Shapely, différence de surface nulle), mais un WKT d’empreinte différente après l’application/réanalyse. Les règles d’intégrité empêchent à juste titre de lui attribuer l’étude historique. Une nouvelle étude bornée a donc été exécutée depuis ce projet, avec `force` et les ressources inchangées.

Cette nouvelle étude échoue au niveau 3 : `FACTOR_57`, erreur estimée **1,12247 × 10⁻⁶ > 10⁻⁶**. Le projet et son échec sont conservés dans les artefacts. Le générateur de consultation refuse explicitement d’en faire un exemple vérifié. Les niveaux antérieurs proches ne permettent pas de conclure à une étude convergée.

Ce résultat limite la portée de la réussite précédente : le réglage renforcé fonctionne sur une discrétisation conservée, mais sa robustesse dans le parcours de réanalyse du projet n’est pas établie. La cause exacte du changement de précision reste à isoler ; l’ordre des contours et la numérotation sont des pistes, pas des causes prouvées. Aucun seuil n’a été abaissé, aucune tentative ratée n’a été remplacée.

## Validation et livraison

- 16 tests 3D/intégrité réussis, 1 test Docker désélectionné ; compilation TypeScript/Vite puis construction native réussies.
- Vue navigateur inspectée : panneau ajouré, couleurs et légende MPa, masse, épaisseur, déformée ×1 puis ×204, avertissement de modèle, provenance.
- Nouvelle installation `release-2861922144c44a41` dans `~/.local/opt/acier-corten`, précédente `release-a82764c081fa4d83` conservée. Manifeste vérifié ; empreinte de `preview-ramures.json` conforme au reçu de construction embarqué.
- Pas de recette graphique native réalisée : la présence du binaire et la vérification navigateur ne prouvent pas ce parcours.

[Preuves et refus](../verification/local-evidence/pro63-ramures-project-2026-09-25/verification.json), [vue 3D](../verification/local-evidence/pro63-ramures-project-2026-09-25/ramures-3d.png), [amplification](../verification/local-evidence/pro63-ramures-project-2026-09-25/ramures-amplified.png). Projet isolé, protocole, journal worker, tests, construction et installation dans le même dossier.

Suite : isoler la sensibilité numérique sur le niveau 3 du projet, sans modifier ses charges ou sa géométrie ni relâcher les contrôles. Ne pas multiplier les campagnes identiques. L’accès en lecture seule n’achève pas le parcours de calcul fiable d’un projet modifiable, qui reste ouvert.

Plan IA : Sol `high` pour l’intégrité et le diagnostic, Sol `medium` pour la consultation ; aucune escalade Astra. Modèle/effort et tokens réels non exposés.
