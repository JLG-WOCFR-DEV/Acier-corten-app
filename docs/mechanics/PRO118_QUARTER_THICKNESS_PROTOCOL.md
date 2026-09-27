# PRO118 — sensibilité en épaisseur du quart final

Protocole fixé avant exécution. Référence PRO117 relue : maillage X/Y final, huit couches Z et pas 0,0125. Son critère local de déplacement aux bords est satisfait ; aucune convergence globale n'en est déduite.

## Variation isolée

Doubler **toutes les couches Z de 8 à 16**, uniformément sur l'épaisseur de 1 mm : 0,125 → 0,0625 mm. X/Y, matériau fictif, supports, pression et histoire de chargement inchangés. Ce calcul ne simule pas une nouvelle épaisseur de tôle ; il mesure la sensibilité numérique à sa discrétisation.

Quart : 14 × 14 × 16 = **3 136 C3D20**. Anciennes positions imbriquées, coordonnées de surface et charges nodales conservées. Les 28 913 positions du modèle réfléchi de référence doivent toutes participer à la comparaison. Le nombre réel de nouvelles positions est rapporté séparément. Le plafond du générateur complet reste inchangé.

Une seule tentative à **4 CPU, 6 Gio, quatre threads et 1 800 secondes**, image locale identique, aucun téléchargement, aucun nouvel essai automatique. Ce budget distinct tient compte du doublement des éléments par rapport aux 417,559 s de PRO117 ; il ne garantit pas l'achèvement. Timeout, erreur ou extraction incomplète restent des résultats défavorables conservés.

## Contrôles préalables

Référence, sources et entrées figées par empreintes. Le nouveau générateur doit reproduire physiquement l'ancien quart lorsqu'on lui fournit ses huit couches. Tester l'imbrication, les groupes d'appui/symétrie, l'orientation et le volume positif de chaque cellule, ainsi que l'intégrale de z² (100/12 mm⁵) par quadrature. Charge de surface identique par position ; résultante −400 N, moments (−2 000, +2 000, 0) N·mm et travail virtuel quadratique conservés.

## Extraction et décision

Aux temps 1 et 2, résultats finis/complets, contraintes cinématiques et bilans du quart ≤1 %. Historique identique : 160 incréments et pas maximal 0,0125. Comparer le vecteur déplacement aux **28 913 positions communes** après réflexion X/Y, sans supprimer les nœuds de surface ou d'appui. Normalisation par l'amplitude maximale commune, plancher 10⁻⁶ mm ; seuil **1 % aux deux fins de phase**. Une phase manquante ou un écart non fini n'obtient jamais un statut favorable.

Succès limité à `thickness_displacement_criterion_met`, sinon `insufficient`. Résumés des contraintes/PEEQ descriptifs : les points d'intégration changent avec les couches et ne sont pas comparés par leurs identifiants. Conserver les maxima et leurs positions, le CSV commun, les volumes et intégrales. Réextraire sans solveur le résumé et le CSV ; les mêmes parseurs ne constituent pas une validation mécanique indépendante.

Les statuts de convergence globale et qualification restent `not_evaluated` ; le refus historique PRO113 reste conservé. Une seule paire ne prouve pas une convergence asymptotique. La sensibilité temporelle du maillage final et les grandes rotations combinées à la plasticité restent des questions distinctes. Aucun changement de l'installation ou de verdict produit sur le pli permanent.
