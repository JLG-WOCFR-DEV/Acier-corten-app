# PRO117 — raffinement local des bords, pas fin constant

Protocole fixé avant lancement. Référence : quart PRO116 à pas 0,0125, dont les critères temporels aux deux fins de phase sont satisfaits. Une seule nouvelle exécution ; aucun ajout automatique de candidat après résultat.

## Changement isolé et budget

Dans chaque axe X/Y du quart, subdiviser seulement la cellule adjacente au bord physique 10 mm, entre 9,96875 et 10, en ajoutant le sommet 9,984375. Taille extérieure 0,03125 → 0,015625 mm. Intérieur inchangé, huit couches Z inchangées, matériau/appuis/pression inchangés, **pas initial/maximal 0,0125 et 160 incréments** conservés.

Maillage du quart : 14 × 14 × 8 = **1 568 C3D20**, contre 1 352. Volume 100 mm³, charge résultante −400 N, moments (−2 000, +2 000, 0) N·mm à l’origine. Le générateur expérimental du quart a son plafond explicite de 1 568 éléments ; aucun plafond du maillage complet ou défaut de l’application n’est augmenté. La représentation complète par réflexion correspondrait à 6 272 éléments, mais aucun modèle complet de cette taille n’est exécuté ici.

Une tentative à **4 CPU, 3 Gio, quatre threads et 600 s**. Image locale identique, aucun téléchargement ni relance automatique. La réduction par symétrie est réutilisée pour cette même plaque, avec les mêmes appuis et charges ; aucune nouvelle comparaison à un calcul complet raffiné n’est revendiquée.

## Contrôles avant exécution

Vérifier références, empreintes et sources. Reconstituer le maillage de référence avec le générateur du quart et comparer par positions physiques les éléments, groupes et charges pour contrôler la génération malgré la renumérotation. Vérifier imbrication des nœuds, orientations/volume par quadrature, forces, moments et travail virtuel quadratique, puis cartes de symétrie sans encastrement parasite.

Les 25 029 positions du modèle complet de référence doivent toutes être conservées après réflexion. Le nouveau maillage réfléchi comporte 28 913 positions ; sa couverture commune sera explicitement rapportée. Aucun ancien identifiant d’élément complet n’est réattribué à un élément raffiné.

## Comparaison après calcul

Extraction complète/finie aux temps 1 et 2, contraintes cinématiques vérifiées, bilans du quart ≤1 %, historique de pas identique. Comparer le vecteur déplacement sur **toutes les positions communes**, y compris celles responsables du refus précédent. Normalisation par l’amplitude maximale commune avec plancher 10⁻⁶ mm. Critère **≤1 % pour chaque fin de phase** ; aucun retrait des nœuds d’appui ou de surface.

Conserver CSV, maxima, positions, régions et couverture. Extraire contraintes/PEEQ aux 27 points d’intégration de chaque élément ; leurs résumés sont descriptifs. Ne pas comparer directement les identifiants des points de Gauss entre les deux maillages ni prendre une petite variation de volume plastifié pour une preuve de convergence des déplacements.

Succès limité à `edge_displacement_criterion_met` pour cette paire ; sinon `insufficient`. Réextraction du résumé et du CSV sans solveur. Conserver l’échec historique PRO113 et les statuts `global_spatial_convergence_status = not_evaluated`, `qualification_status = not_evaluated`. La sensibilité Z du maillage final et sa sensibilité temporelle éventuelle restent distinctes. Aucun changement d’installation ou de verdict produit sur le pli permanent.
