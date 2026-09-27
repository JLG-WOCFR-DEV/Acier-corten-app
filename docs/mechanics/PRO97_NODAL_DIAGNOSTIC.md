# PRO97 — protocole de relecture des champs nodaux communs

27 septembre 2026, avant analyse. Aucun solveur supplémentaire autorisé par ce script.

Réutiliser uniquement les sorties complètes et les empreintes vérifiées de PRO79 (bord 1, 1 176 éléments), PRO88 (bords 2/3, 1 536/1 944 éléments) et PRO92 (bord 3, huit couches, 2 592 éléments). Même plaque fictive 20 × 20 × 1 mm, même matière, pression de 4 MPa puis zéro, encastrement latéral et pas maximal 0,025.

1. Contrôler les empreintes des topologies, jeux d’entrée, sorties nodales, incréments et métadonnées contre les preuves conservées. Refuser une référence absente, incomplète, modifiée ou incompatible.
2. Lire les déplacements XYZ réellement imprimés aux fins de charge et décharge, t = 1 et 2. Ne pas interpoler des nœuds absents.
3. Comparer séparément bord 1 → 2, bord 2 → 3 et six → huit couches. Chaque paire utilise l’intersection complète de ses positions physiques, arrondies à 10⁻⁹ mm ; refuser les collisions. Annoncer la couverture des deux maillages, y compris les nœuds non communs. Les numéros de nœuds ne servent pas à apparier les champs.
4. Rapporter le maximum de la norme de la différence XYZ, le maximum de la différence UZ et leurs positions. Normaliser respectivement par le plus grand déplacement vectoriel ou UZ des deux champs sur leurs positions communes, avec plancher 10⁻⁶ mm. Garder aussi les écarts absolus. Le seuil descriptif de 1 % est conservé ; aucun statut de convergence globale favorable ne peut en découler.
5. Séparer trois régions géométriques préalables : bande de bord max(|X|,|Y|) ≥ 9,5 mm ; transition 7,5 à 9,5 mm ; intérieur < 7,5 mm. Toutes les régions utilisent la même échelle de déplacement globale pour permettre leur comparaison. Conserver la position Z du maximum.
6. Relire également les 17 sondes initiales sans changer leur définition, pour distinguer leur résultat de celui du champ commun complet.
7. Conserver les valeurs communes dans un CSV et les résumés, empreintes et limites dans un JSON. Si une figure est produite, elle doit distinguer les déplacements calculés des différences entre calculs ; aucune carte de contraintes ou de résistance n’est déduite.

Il s’agit d’un diagnostic a posteriori de couverture des sondes, pas d’une nouvelle référence analytique ni d’une preuve indépendante de convergence. Les maxima de contrainte aux singularités et la fatigue ne sont pas traités. L’étude spatiale PRO88 refusée et la qualification non évaluée restent conservées, quel que soit le résultat. La décision d’un éventuel dernier raffinement exige un protocole séparé après cette relecture.
