# PRO102 — ordre des contours et reproductibilité Ramures

Protocole avant nouveaux maillages, 27 septembre 2026. Aucun solveur mécanique.

Comparer les niveaux 3 conservés de `pro62-ramures-force-2026-09-25/ramures-variant/aster` (réussi) et du projet `pro63-ramures-project-2026-09-25/project/calculations/calculation-7dc2cca08d6f/result` (refus FACTOR_57). Vérifier leurs inventaires. Les fichiers sources ont des empreintes différentes, les maillages 16 204 et 16 212 triangles ; ne pas supposer une simple renumérotation.

1. Vérifier les mêmes dimensions, matière, épaisseur, charges, appuis, paramètres de maillage et réglage Code_Aster. Conserver les différences de nom, provenance et sérialisation séparément.
2. Comparer les géométries, surfaces, trous et séquences de contours. Normaliser uniquement l’ordre et le sens des anneaux avec Shapely, sans arrondir ni simplifier. Exiger l’égalité topologique et la même représentation WKB normalisée.
3. Préparer deux nouveaux WKT normalisés à précision complète. Les sources historiques restent intactes, leurs empreintes ne deviennent pas interchangeables pour les résultats.
4. Deux processus Gmsh distincts au maximum, même version locale, paramètres historiques du niveau 3 (20/5 mm, distance 20 mm, algorithme 6, champ de taille explicite, 200 000 triangles maximum, 120 s par processus). Aucun fallback ni nouvelle tentative.
5. Comparer coordonnées, connectivités, groupes et repère des deux maillages, hors temps d’exécution. Conserver les contrôles de qualité existants, dont angle minimal > 1°, sans seuil modifié. Publier nombres, empreintes et qualité ; un échec reste un résultat.

Deux maillages canoniques identiques démontrent seulement la reproductibilité de cette paire sur cet environnement. Ils n’expliquent pas à eux seuls l’erreur de résolution FACTOR_57 et ne valident pas un nouveau résultat mécanique. Aucune activation automatique en production ni remplacement de l’étude historique du projet. Un éventuel calcul du cas canonique exige un protocole séparé.
