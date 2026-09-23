# Contrat — études de variantes d'épaisseur

Date : 22 septembre 2026. Objet distinct de `MechanicalStudy`, qui reste l'étude de convergence d'un seul cas.

## Objet

`VariantStudy` version 1, dossier `variant-studies/<id>/`. Une géométrie copiée, un cas de base, un cas par épaisseur, un solveur, un mode `run` ou `study`. Les références restent relatives au projet. Une valeur absente est `null` avec une raison.

Épaisseurs : 2 à 8 nombres finis, strictement positifs, distincts, ordre conservé. Défaut proposé `[1, 1.5, 2, 3]` mm. Une liste invalide est refusée.

Seule l'épaisseur change. Module, Poisson, masse volumique, appuis, pression et vecteur de gravité restent ceux du cas figé. La force de poids est recalculée avec l'épaisseur. La configuration active du projet n'est pas modifiée pour enchaîner les variantes.

## Exécution

File séquentielle. Coût maximal annoncé avant lancement : nombre de variantes × niveaux autorisés (`1` en calcul isolé, `mesh.max_levels` en étude). Limites solveur initiales conservées (2 CPU, 3 Go, 360 s). Le délai Gmsh reste distinct.

Un écrivain par projet. Annulation entre les variantes et pendant un calcul. Pas de reprise automatique. Une reprise explicite crée une nouvelle tentative et conserve les résultats déjà réussis. Un lot partiel n'est pas un lot complet. Un processus absent à la réouverture passe le lot en `interrupted`.

`compare_studies` compare deux solveurs au même cas physique, épaisseur comprise. Il n'est pas le comparateur d'épaisseurs.

## États

Exécution, vérification numérique et qualification physique restent séparés. La qualification de ces lots est `not_evaluated`. σ/fy est absent, avec raison, si la limite manque ou si l'épaisseur sort de sa plage. La contrainte calculée est conservée. Une alerte élastique ne prédit ni un pli permanent ni une durée de vie.

Les maxima Aster aux faces et l'enveloppe de Gauss CalculiX gardent leur méthode. Leur égalité n'est pas exigée.
