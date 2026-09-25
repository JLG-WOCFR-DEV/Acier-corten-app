# Contrat de surface solide expérimentale, version 1

`ExperimentalSolidSurface` est un export de diagnostic en lecture seule. Ce n'est pas un `VerifiedStudyPreview`, ni le `ViewData` de coque utilisé actuellement dans l'application. Un consommateur ne doit pas le convertir implicitement en résultat vérifié ou l'attacher au projet ouvert.

## Indexation et unités

`surface.node_ids[i]`, `surface.positions_mm[i]` et `states[k].displacements_mm[i]` désignent le même nœud. Chaque position et déplacement contient trois composantes XYZ dans le repère global du calcul. Les triangles référencent ces tableaux par indices à partir de zéro. Les positions sont celles de la géométrie initiale ; pour une amplification explicite `a`, un sommet affiché vaut `position + a × déplacement`. Les valeurs du contrat et les nombres affichés dans une légende ne doivent pas être multipliés par cette amplification.

Le repère du cas de référence a son plan médian à Z=0 ; les deux faces sont à Z=−0,5 et +0,5 mm. Une pression positive agit sur la face supérieure vers −Z. Les faces latérales sont encastrées sur toute leur épaisseur. Le cas de référence fait 20 × 20 × 1 mm, sans ajourage. Son matériau est fictif ; le contrat ne lui attribue pas une masse volumique certifiée.

La peau C3D20 conserve les huit nœuds de chaque face extérieure. Chaque face est découpée en six triangles utilisant exclusivement ces nœuds. Cette représentation facettisée conserve les milieux d'arête mais n'évalue pas exactement les fonctions de forme quadratiques entre les nœuds. Elle ne crée pas de centre de face ni de valeur interpolée présentée comme un résultat solveur.

## États et limites

Deux états réels sont exportés : `loaded` à t=1 et `unloaded` à t=2. Ces temps sont des paramètres de chargement, pas des secondes de fatigue. `computed_times` énumère les incréments dont les champs nodaux complets ont été contrôlés dans le brut ; il ne signifie pas que tous ces champs figurent dans `states`. Un curseur de consultation doit utiliser uniquement les états effectivement présents, sans animation physique inventée entre eux.

`max_surface_displacement_mm` est la norme maximale sur les nœuds de surface ; ce n'est pas une valeur maximale dans tout le volume. `center_midplane_z_mm` est le déplacement Z d'un nœud intérieur de référence et peut donc différer des valeurs de surface.

Les contraintes et la plasticité aux points d'intégration restent dans leur représentation séparée. Aucun lissage ou extrapolation vers les sommets n'est défini ici. Le rendu ne doit pas fabriquer une carte de contraintes à partir des seuls déplacements.

`spatial_convergence_status=not_converged` et `qualification_status=not_evaluated` restent visibles. La réussite de l'extraction signifie que les données sont complètes et identiques à la référence sur les anciennes sorties, pas que le pli d'un panneau réel est prédit avec une précision acquise. L'accès à une étude présentée comme vérifiée doit rester fermé.

## Provenance et consommation

Le fichier est produit uniquement après réussite du solveur, concordance des empreintes d'entrée et d'image, vérification des champs complets, des sondes, des appuis et des bilans. Le consommateur local doit d'abord lire `summary.json`, exiger `extraction_status=complete_compatible` et comparer `surface_sha256` au fichier lu. La seule présence de `surface.json` ne suffit jamais, notamment après une relecture échouée. Les empreintes dans `provenance` relient la scène aux entrées et aux sorties brutes exactes ; elles ne constituent pas une signature de qualification.

Pour PRO79, les tests contrôlent indépendamment la surface totale de 880 mm², le volume orienté de 400 mm³, les paires d'arêtes orientées opposées et la présence de tous les nœuds de bord sur un maillage uniforme et un maillage localement raffiné.
