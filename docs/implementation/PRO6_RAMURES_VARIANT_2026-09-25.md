# PRO-6.2-RAMURES — proposition réversible de simplification

La correction `simplify_contours` est disponible dans les corrections réversibles. Elle prépare une proposition ; l’application et la réanalyse restent des actions distinctes. Le motif original du catalogue est conservé.

## Limites de la transformation

Tolérance explicite entre 0,001 et 0,15 mm, conservation des régions, du nombre d’évidements et des dimensions extérieures, géométrie valide, distance de contour bornée et différence de surface limitée à 0,1 % du métal initial. Ce sont des garde-fous logiciels, pas des tolérances atelier qualifiées. La proposition affiche métal ajouté, métal retiré, écart de contour et nombre de sommets. Aucun résultat mécanique antérieur n’est transféré au dessin modifié.

La transformation utilise `simplify(..., preserve_topology=True)` de Shapely puis des contrôles indépendants dans l’application. Les recettes paramétriques ne prennent pas encore en charge cette opération ; leur ajout est désactivé pour ce choix.

## Preuve sur Ramures

Projet isolé et proposition `proposal-500984dedfc1`, non appliquée. Tolérance demandée : 0,05 mm.

| Mesure | Résultat |
|---|---:|
| Sommets | 1 334 → 1 058 |
| Écart de contour mesuré | 0,049003 mm |
| Surface différente / métal initial | 0,010562 % |
| Métal ajouté / retiré | 22,6727 / 31,3365 mm² |
| Régions / évidements | 1 / 14, inchangés |
| Masse à 3 mm et 7 850 kg/m³ | 12,042530 → 12,042326 kg |
| Relecture DXF | réussie |
| Triangles, maillage 80 mm / local 20 mm | 3 351 |
| Angle minimal | 9,71855° |
| Contrôles de base du maillage | réussis, seuils inchangés |

Politique de taille `background_field`, algorithme 6. L’original reste refusé ; cette preuve porte sur une géométrie différente et explicitement identifiée. Aucun calcul de déplacement, de contrainte ou de convergence de cette variante n’a été réalisé.

## Vérifications

- `pytest -q tests/test_corrections.py tests/test_recipe.py tests/test_mesh_size_policy.py -m 'not docker'` : **38 réussis**. Couverture de la proposition, application sur copie, relecture DXF, conservation de l’épaisseur, annulation exacte, paramètres invalides, absence de changement, limites de surface et de dimensions.
- `npm --prefix desktop run build` : réussi ; avertissement de taille du module 3D conservé.
- Aperçu navigateur : choix de simplification, tolérance visible, disparition des points et poignées spatiales, actions de modification désactivées en mode découverte. Capture conservée. La recette native Tauri et la distribution de cette modification restent à réaliser.

## Preuves et suite

[Résumé mesuré](../../artifacts/pro62-ramures-variant-2026-09-25/summary.json), [interface](../../artifacts/pro62-ramures-variant-2026-09-25/interface.png), [tests](../../artifacts/pro62-ramures-variant-2026-09-25/tests.log), [construction](../../artifacts/pro62-ramures-variant-2026-09-25/build.log). Le dossier contient la proposition, le cas JSON, le SVG, le DXF, le WKT et le maillage.

Prochaine tâche : figer un protocole de convergence borné sur cette variante et conserver son identité distincte du motif original. Puis recette native de prévisualisation, application et annulation.

Plan IA : Sol `high` pour les contrôles géométriques et le maillage, Sol `medium` pour l’interface ; aucune escalade Astra. Modèle, effort et tokens réels non exposés, donc non mesurés.
