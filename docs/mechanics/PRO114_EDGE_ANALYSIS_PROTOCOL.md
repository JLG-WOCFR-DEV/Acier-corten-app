# PRO114 — localisation des écarts et de la plasticité, sans solveur

Diagnostic fixé avant extraction détaillée, après observation du dépassement PRO113 de 1,242 % près d’un bord. Aucune nouvelle tolérance d’acceptation, aucun recalcul mécanique, aucune modification des historiques ou de l’installation.

Vérifier PRO113 contre sa preuve archivée puis relire sa comparaison CSV et les champs de PRO92/113. Distance aux faces latérales encastrées : `d = 10 − max(|x|, |y|)`, en mm. Bandes descriptives, borne supérieure incluse : 0–0,03125 ; >0,03125–0,0625 ; >0,0625–0,125 ; >0,125–0,25 ; >0,25–0,5 ; >0,5–2,5 ; >2,5–10. Ces bornes viennent des intervalles du maillage ; elles ne retirent aucun nœud du critère historique.

Pour chaque fin de phase : compter les nœuds communs dépassant 1 %, conserver les distances/Z et maxima, utiliser partout l’échelle globale de déplacement de PRO113 (plancher 10⁻⁶ mm). Extraire les profils Y=0, Z=0 et +0,5 mm, X≥0, aux seules positions communes calculées. Examiner la symétrie du vecteur différence sous réflexion X/Y et permutation X/Y, avec transformation des composantes ; ne pas supposer une symétrie Z du chargement.

Pour les points de Gauss de chaque maillage séparément : volume par quadrature, volume plastifié estimé (PEEQ > 10⁻¹⁰), intégrale et maximum de PEEQ par bande. Calculer l’augmentation de PEEQ entre charge et décharge aux mêmes points **du même maillage**. Refuser phases/points incompatibles et valeurs non finies ; signaler les baisses supérieures à 10⁻¹⁰. Ne pas comparer directement des identifiants de points entre maillages et ne pas transformer des comptes de nœuds en volumes.

Ce diagnostic localise une sensibilité ; il ne démontre ni sa cause, ni une singularité, ni la convergence de la plasticité ou du champ complet. Le refus PRO113 et les statuts globaux restent inchangés. La décision d’un éventuel nouvel essai devra expliquer ce qu’il permettrait de distinguer, dans un budget borné.

## Complément v2 — contrôle géométrique des bandes

La première lecture montre que la limite d=0,03125 mm coupe des éléments de PRO92. L’affectation de la totalité du poids d’un point de Gauss à une bande peut donc mal estimer son volume, même si le volume total est exact. Ajouter le volume géométrique indépendant de chaque bande : `[(20−2d_inf)²−(20−2d_sup)²] × 1 mm`. Rapporter l’écart relatif de quadrature, sans corriger ou lisser les champs, déplacer les bandes ou changer le critère nodal. Les deux premières bandes cumulées, à d≤0,0625 mm, correspondent aux limites d’éléments des deux maillages.

Le diagnostic v1 et ses sources sont conservés dans son dossier d’artefacts. Exécuter la v2 dans un autre dossier ; toujours zéro solveur. Le diagnostic détaillé n’est pas un nouveau protocole de convergence mécanique.
