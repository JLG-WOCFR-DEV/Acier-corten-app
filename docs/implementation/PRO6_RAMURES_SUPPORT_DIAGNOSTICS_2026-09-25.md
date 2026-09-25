# Ramures — diagnostic borné des appuis et de la précision

Le parcours modifiable reste refusé au troisième niveau. Deux essais isolés sur son maillage ont été effectués ; aucun ne justifie de changer la configuration de production. Les seuils, charges, matériau et limites de ressources sont conservés.

## Constats

Les sources géométriquement égales des deux études ne donnent pas le même maillage : l’étude précédente comporte 10 423 nœuds / 16 204 triangles, le projet réanalysé 10 427 nœuds / 16 212 triangles. Il ne s’agit donc pas seulement d’une permutation des numéros. Cette différence ne démontre pas à elle seule la cause du mauvais conditionnement.

| Essai isolé | Résultat réel | Conclusion |
|---|---|---|
| `ELIM_LAGR='OUI'`, distribution centralisée | `FERMETUR_4`, support SuperLU de PETSc absent ; 7,13 s | Fonction indisponible dans l’image, aucune conclusion mécanique |
| `AFFE_CHAR_CINE`, suppression des impositions dualisées | `FACTOR_57`, erreur 1,03091 × 10⁻⁶ > 10⁻⁶ ; 6,79 s | Précision insuffisante ; résultat refusé |

Le second essai impose les six degrés de liberté nuls aux mêmes 526 nœuds du groupe FIXED. Le chargement est conservé séparément. La [documentation officielle AFFE_CHAR_CINE](https://codeaster.gitlab.io/doc/docaster/manuals/man_u/u4/u4.44.03/Op_randes.html) décrit cette imposition par élimination des degrés de liberté. Cet essai n’est pas intégré comme remède : il échoue au contrôle inchangé.

## Correction logicielle

Le diagnostic `solver_feature_unavailable` identifie maintenant l’exception précise `FERMETUR_4` avec PETSc/SuperLU. L’interface l’affiche comme une méthode indisponible. Une simple mention des bibliothèques, un avertissement ou une exception différente restent des erreurs génériques. L’état d’exécution et les contrôles d’intégrité gardent leur priorité ; aucun remplacement de solveur ni changement de précision automatique.

Validation ciblée : **12 tests Python**, **5 tests frontend**, compilation TypeScript/Vite réussie. Les jeux de commandes de production restent inchangés.

## Preuves et suite

- [Essai ELIM_LAGR et classification relue](../verification/local-evidence/pro63-ramures-elimination-2026-09-25/diagnostic-review.json).
- [Essai AFFE_CHAR_CINE et refus de précision](../verification/local-evidence/pro63-ramures-cinematic-2026-09-25/diagnostic-review.json).
- [Comparaison des maillages](../verification/local-evidence/pro63-ramures-elimination-2026-09-25/mesh-comparison.json).

Chaque dossier conserve protocole, différences du jeu de commandes, journaux et empreintes. Les comptes rendus initiaux ne sont pas réécrits : la classification relue est un fichier distinct.

La consultation 3D historique reste indépendante du projet en échec. Avant tout nouvel essai numérique, préparer un cas réduit de conditionnement ou un protocole de comparaison indépendant ; ne pas multiplier les options du solveur ni relâcher `RESI_RELA`. Priorité immédiate : vérification générale et distribution de l’application.

Plan IA : Sol `high` pour le diagnostic mécanique, Sol `medium` pour la classification ; aucune escalade Astra. Modèle, effort et tokens réels non renseignés faute de mesure disponible pour ces tâches.
