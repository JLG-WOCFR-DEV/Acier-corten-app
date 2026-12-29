# PRO-6.2-DIAG — Causes d’échec explicites

25 septembre 2026. Implémentation et logique vérifiées ; recette graphique native restante.

Les nouvelles tentatives enregistrent un diagnostic structuré : code, cause, action proposée, valeurs observées et chemins des preuves. Le diagnostic remonte du runner au calcul puis à l’étude. Les rapports HTML affichent la cause et les liens relatifs vers les journaux/mesures ; les données sont échappées, les liens externes et traversées de répertoire refusés. L’interface traduit les codes connus en titres distincts et renvoie au rapport détaillé existant.

Cas couverts : plafond de triangles, refus de qualité après deux stratégies, processus Gmsh inconnu, précision Code_Aster FACTOR_57, processus solveur tué et sorties refusées. Un code inconnu conserve le diagnostic générique. Un résultat illisible reste prioritaire sur le diagnostic ; aucune erreur n’est transformée en réussite. Une erreur FACTOR_57 n’est reconnue que si le message et ses deux valeurs finies concordent. Le code 137 reste une indication de mémoire possible, pas une cause certaine.

Vérifications :

- 44 tests Python : diagnostics, orchestration, mécanique et script de campagne.
- 5 tests frontend de présentation des erreurs ; compilation TypeScript/Vite réussie.
- Relecture des trois échecs de la campagne réelle : Frondes → `mesh_resource_limit`, Fentes → `solver_precision_refused`, Ramures → `mesh_quality_refused`. [Preuve de relecture](../../artifacts/pro62-diagnostics-2026-09-25/replay.json).
- Propagation testée jusqu’au rapport d’étude et existence du journal lié ; arrêt après le premier niveau échoué ; nettoyage du conteneur testé avec runner simulé.

Aucun nouveau calcul solveur. Aucun ancien manifeste ni résultat modifié. Les anciens rapports conservent leurs messages historiques ; la relecture diagnostique ci-dessus est un artefact séparé. Le binaire installé n’a pas été reconstruit/réinstallé avec cette évolution. La compilation produit un avertissement de taille du chunk 3D, sans échec.

Affectation prévue Sol medium ; modèle/effort réels non exposés. Aucune escalade Astra. Prochaine tâche scientifique : politique de champ de taille et protocole séparé, avant toute adoption en production.

Mise à jour du 29 décembre 2026 : Code_Aster `FACTOR_11` (matrice singulière ou presque singulière) devient `solver_matrix_singular`, avec le nœud et la composante du pivot. Ce refus, observé sur `ramures` et `ramures-dense` ([détail](../mechanics/CONTOUR_DETAIL_V1.md)), tombait dans le diagnostic générique. Le message ne reprend pas le conseil du solveur de relâcher `NPREC` ; les règles d’acceptation ne changent pas.

Le même jour, trois diagnostics s’ajoutent avec la [résolution itérative](../mechanics/ASTER_ITERATIVE_V1.md) : `solver_not_converged`, `supports_insufficient` et `panel_in_pieces`. Les deux derniers arrêtent le calcul avant tout solveur.

Mise à jour ultérieure : [construction et installation de test effectuées](PRO6_INSTALLED_2026-09-25.md). Le worker installé et le catalogue ont été vérifiés ; le parcours natif reste ouvert.
