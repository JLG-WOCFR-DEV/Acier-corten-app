# A4.01 — Contextes des revues de découpe et de dossier

Livraison du 11 octobre 2026 sur l’arbre de travail issu de `61b8fd2`. Le [contrat](../../implementation/REVIEW_CONTEXTS_2026-10-11.md) et la [matrice versionnée](../../implementation/REVIEW_INVALIDATION_V1.json) distinguent contenu géométrique et dossier. Les builders backend sont en lecture seule ; les schemas Effect décodent leurs résultats sans perte.

Le contexte de découpe vérifie la source, le contrat d’import, la révision et les artefacts de **tous les panneaux**. Ses empreintes couvrent réglages, raster/nettoyage, cadrage, brief, géométrie, versions des contrôles et observations. Une révision historique ne peut pas correspondre à des paramètres modifiés avec `dirty=false`. Un brief modifié exige un nouveau contrôle.

Le dossier ajoute pièces, quantités explicites, matière et profil atelier. Une quantité seule périme ce contexte, avec contexte de découpe conservé. Matière hors densité/épaisseur et profil atelier périment uniquement le dossier ; caméra, zoom, thème, HDPI et déplacement du projet ne périment aucune revue.

Une liaison absente, future, rejetée, révoquée, périmée ou incompatible ne correspond jamais à une revue courante. Un panneau rejeté ou non pris en charge bloque la composition. La simple correspondance de contenu conserve toujours `authorizes_export=false` : journal, epochs, révocations et décisions persistées appartiennent à A4.02–A4.07. A4.01 n’expose aucune nouvelle commande, aucun badge validé et ne modifie pas les exports de revue actuels. Les fiches de pliage et rapports sélectionnés restent à ajouter avec un changement versionné du contexte.

## Vérifications

- [Backend](python-tests.log) : **1 166 réussis, un ignoré, 12 désélectionnés**, commande `python -m pytest -q -m 'not docker and not campaign'`. Les **46 nouveaux cas** utilisent de vrais projets/révisions : triptyque, géométrie rejetée au centre, fichiers altérés, paramètres périmés, brief, statuts, matière/profil/quantités, déplacement, affichage et matrice. Les fichiers de test réécrivent explicitement certains rapports et leur référence pour tester les variantes de contexte ; aucune réparation de rapport n’est proposée dans le produit. Aucun solveur Docker ni campagne mécanique.
- [Effect ciblé](effect-context-tests.log) : **trois nouveaux cas**, builders backend réels, décodage complet, structures incompatibles et absence d’autorité d’export. Ces données proviennent des fonctions backend ; aucun transport worker ni clic d’approbation n’est simulé pour revendiquer une action native.
- [Frontend complet](node-tests.log) : **371 réussis**. Le premier passage a signalé le nouveau code `review_context` sans message court ; sa consigne de reprise est ajoutée, avec détails techniques conservés dans Détails. [Journal initial](node-tests-initial.log). Le contrôle backend inclut aussi des statuts géométriques mal structurés, refusés sans rendre la composition éligible.
- [format](format-check.log), [lint](ci-lint-scope.log), [compilation native](native-build.log), [reçu](native-receipt.json), [frontières](boundary-checks.json) et [opérations](operation-checks.json).
- [Contexte réel conservé pour lecture](real-contexts.json), [empreintes des sources](implementation-sources.json), [cohérence](completion-checks.json) et [liens](link-checks.json).

Aucune nouvelle recette navigateur n’est requise pour ces contrats sans changement visuel. L’interface de l’inspecteur et le mode HDPI sont montrés dans les [captures I3.07](../implementation-i307-2026-10-11/README.md). La compilation native ne vaut pas recette de sa fenêtre. U2.06 reste différée par l’utilisateur et requise par les jalons ; aucune session humaine, revue par agent indépendant, CI distante ou acceptation atelier n’est revendiquée.
