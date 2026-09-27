# PRO116 — sensibilité au pas sur le quart vérifié

Protocole établi avant lancement. Une seule exécution, même maillage du quart PRO115 et mêmes conditions physiques. Aucun changement des critères spatiaux ou de la qualification.

## Changement isolé

Copier octet pour octet la topologie de PRO115. Dans son jeu d'entrée CalculiX, remplacer uniquement les deux lignes de pas `0.025, 1, 0.00001, 0.025` par `0.0125, 1, 0.00001, 0.0125`. Conserver charges, appuis, loi matière fictive, géométrie, 1 352 éléments, toute l'épaisseur et sorties aux seules fins des étapes. Le pseudo-temps décrit le chargement ; ce n'est pas une durée physique ni un nombre de cycles.

Vérifier étude, preuve, bruts et sources PRO115 avant préparation ; enregistrer les nouvelles empreintes. Exiger 160 incréments acceptés au pas maximal 0,0125 contre 80 à 0,025. Les temps finaux 1 et 2 restent identiques. Aucune interpolation d'instants ou remplissage de sorties manquantes.

## Comparaison fixée

Bilans de forces et moments du quart ≤1 %, avec les mêmes échelles 400 N et 8 000 N·mm. Contraintes de symétrie et d'encastrement vérifiées ; sorties nodales et 27 points d'intégration par élément complètes et finies.

Comparer les déplacements des deux calculs, reconstruits par réflexion aux **25 029 positions** du modèle complet, en conservant les nœuds proches des appuis. Normaliser le maximum vectoriel par la plus grande amplitude commune, avec plancher 10⁻⁶ mm. **Critère ≤1 % aux deux fins de phase.**

Comparer la PEEQ aux **36 504 points d'intégration du quart**, mêmes identifiants et mêmes coordonnées aux deux phases. Maximum de différence normalisé par le maximum commun de PEEQ, plancher 10⁻¹⁰. **Critère ≤1 % aux deux fins de phase**, comme dans le protocole temporel antérieur PRO78, avec une couverture désormais complète du quart. Les contraintes sont rapportées composante par composante avec l'échelle 250 MPa ; elles restent descriptives, sans qualification de leurs maxima locaux.

Les deux critères doivent passer pour `endpoint_temporal_criterion_met`. Un dépassement donne `insufficient`, une extraction manquante reste non évaluée ou refusée. Il s'agit d'une sensibilité entre deux pas sur ce maillage aux deux états finaux ; les champs intermédiaires ne sont pas déclarés vérifiés.

## Budget et limites

Une tentative à 4 CPU, 3 Gio, quatre threads explicites, image CalculiX locale identique, **600 s maximum**. Aucun téléchargement, aucun élargissement automatique du délai et aucun deuxième pas ajouté après résultat. Le quart de référence avait pris 160,519 s ; doubler le nombre d'incréments ne garantit pas une durée proportionnelle.

Relire résumé et CSV depuis les bruts, sans relancer le solveur. Quel que soit le résultat temporel, conserver le refus spatial PRO113 de 1,242 %, `global_spatial_convergence_status = not_evaluated` et `qualification_status = not_evaluated`. Pas d'installation ou de nouveau verdict utilisateur sur le pli permanent.
