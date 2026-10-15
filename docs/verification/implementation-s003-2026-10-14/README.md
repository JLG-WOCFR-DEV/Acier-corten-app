# S0.03 — Registre et documentation consolidés

Le registre distingue `planned`, `in_progress`, `implemented` et `verified`, avec porte `native`, `human` ou `external`, ainsi que `actual_hours` et `sessions`. Le [tableau](../../product/ETAT_REGISTRE.md) est généré par `scripts/registry_status.py`. Son contrôle est inclus dans la suite Python rapide et le script entre dans le périmètre Ruff.

Le README racine conserve 60 lignes et l’index documentaire 20 : tous leurs liens locaux existent. Les paragraphes de statut répétés ont été remplacés par des liens vers le registre, son tableau et les preuves datées. La roadmap conserve l’ordre de conduite.

Les deux tests de `tests/test_registry_status.py` passent : cohérence/tableau courant et refus des états/portes inconnus. La suite complète précédente les comprend aussi : [1 664 réussites](../implementation-d505-2026-10-14/README.md). Le contrôle du tableau et `git diff --check` passent après mise à jour. Aucun nouveau passage complet n’est nécessaire pour ces seuls documents et métadonnées.

S0.03 passe à `verified` le 15 octobre : le commit poussé `32a4e076006da63ff36b1b85a5af40ac8e442f7c` contient les fichiers du lot et sa [CI](https://github.com/JLG-WOCFR-DEV/Acier-corten-app/actions/runs/38745065931) réussit les sept jobs, dont les deux versions de la suite Python qui contrôlent le registre. Le [relevé](ci-2026-10-15.json) fixe cette preuve. La [CI initiale de S0.02](../implementation-s002-2026-10-14/README.md) concernait un commit antérieur. Aucun temps de mise en œuvre antérieure n’a été mesuré ; `actual_hours` reste inconnu. Une session de consolidation est consignée.

La prochaine opération est la recette native groupée F1.01. U2.06 reste une session humaine séparée, à organiser plus tard.
