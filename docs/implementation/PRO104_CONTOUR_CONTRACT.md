# PRO104 — ordre des contours explicite et traçable

Le moteur accepte désormais `mesh.contour_order="canonical_v1"`, selon le [contrat versionné](../mechanics/CONTOUR_ORDER_V1.md). Les anciens cas conservent leur JSON, leur identité et leur ordre de contours. L’option n’est pas activée par défaut et aucune interface ou installation n’est modifiée dans ce lot.

Le worker normalise l’ordre avant le changement de repère, vérifie la conservation de la géométrie et enregistre les empreintes, versions et contours transmis à Gmsh. Les projets et variantes conservent le choix ; changer de politique rend la sélection historique distincte de la configuration active. Une politique par défaut explicitement écrite et son omission restent équivalentes.

## Preuves

- **76 tests ciblés réussis, 5 exclus** : contrat mécanique, normalisation, Gmsh réel, raffinement Aster, projets, variantes et comparaisons. Les exclusions sont les tests marqués Docker/campagne. [Journal](../verification/pro104-contour-contract/tests.log).
- Deux polygones synthétiques identiques avec points de départ, sens et ordre de trous différents produisent le même maillage ; les groupes extérieurs/découpes restent séparés. Les coordonnées décimales sont conservées. Une normalisation simulée supprimant les trous est refusée.
- Les deux références Ramures historiques ont été relues après vérification des empreintes PRO102. Passage par `MechanicalCase.load`, `read_geometry`, sauvegarde WKT comme `run_case`, puis `make_mesh` avec l’option : **10 421 nœuds, 16 200 triangles**, mêmes coordonnées, connectivité, groupes et repère que PRO102 pour chacune. [Preuves et versions](../verification/pro104-contour-contract/ramures.json).
- **Aucun calcul solveur**, aucune modification des projets sources. Bruts locaux : `artifacts/pro104-contour-contract-2026-09-27/`.

Commande de tests :

```sh
.venv/bin/python -m pytest tests/test_contour_order.py tests/test_mesh_size_policy.py tests/test_aster_refinement.py tests/test_mesh_regressions.py tests/test_projects.py tests/test_variant_study.py tests/test_project_variants.py tests/test_project_comparison.py tests/test_comparison_presentation.py -q -m 'not docker and not campaign'
```

La reproductibilité du maillage et le succès isolé PRO103 justifient une étude homogène des niveaux de raffinement, avec option explicite et paramètres figés. Ils ne démontrent pas encore la convergence de Ramures et ne remplacent pas l’étude projet échouée. La version installée demeure `release-6a59cb4ef75c45d7`.
