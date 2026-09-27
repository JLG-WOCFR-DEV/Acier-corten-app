# PRO102 — Ramures : maillage reproductible après normalisation des contours

Les deux sources Ramures historiques représentent exactement le même métal, mais les maillages conservés diffèrent : **16 204 contre 16 212 triangles**. Ce n’est donc pas seulement une différence de numérotation. Après normalisation de l’ordre des contours, deux processus Gmsh distincts produisent ici **10 421 nœuds et 16 200 triangles identiques**, avec les mêmes coordonnées, connectivités, groupes d’appui et repère.

## Ce qui a été vérifié

- Inventaires des niveaux 3 historiques et empreintes des sources, cas, maillages et résultats relus.
- Dimensions, épaisseur, matière, charges, appuis, paramètres de maillage et option Code_Aster identiques. Noms/provenance/empreinte de sérialisation restent distincts.
- Géométries topologiquement égales ; différence symétrique de surface nulle, 14 évidements conservés, même WKB normalisé.
- Deux WKT préparés à précision complète, sans arrondi, réparation ni simplification. Les sources originales restent inchangées.
- Deux appels Gmsh 4.15.2, paramètres 20/5 mm, distance 20 mm et champ explicite : environ 2,24 s et 2,23 s. Aucun dépassement, fallback ou troisième maillage.
- Qualité acceptée par les contrôles existants ; angle minimal 20,0982°, au-dessus du seuil inchangé de 1°.
- Relecture directe des tableaux confirme leur égalité, en plus des empreintes. Aucun solveur exécuté.

## Portée et décision

La normalisation donne un résultat reproductible pour cette paire sur l’environnement testé. Cela ne suffit pas à attribuer l’erreur `FACTOR_57` à l’ordre des contours ni à déclarer le nouveau calcul acceptable. Le maillage canonique diffère également de celui de l’étude historique réussie ; aucun résultat mécanique ancien ne lui est attribué.

La prochaine étape numérique utile est un **unique calcul isolé sur le maillage canonique**, avec un protocole séparé, mêmes charges/appuis/matière, option `force`, mêmes ressources et tolérance du solveur. S’il réussit, une étude homogène et un contrat de normalisation versionné resteront nécessaires avant de modifier le parcours de production. S’il échoue, conserver le refus et examiner le conditionnement sans relâcher la tolérance.

Aucun code de production, réglage par défaut, projet ou installation n’a été modifié. Le parcours Ramures modifiable reste non vérifié ; la consultation historique indépendante reste distincte.

[Protocole préalable](../mechanics/PRO102_RAMURES_ORDER_PROTOCOL.md). Script : `scripts/diagnose_ramures_order.py --out DOSSIER_NEUF`, puis `--run-prepared`. Preuves légères : `docs/verification/pro102-ramures-order/`. Bruts : `artifacts/pro102-ramures-order-2026-09-27/`. Un dossier déjà tenté est refusé, même si l’exécution a été interrompue.
