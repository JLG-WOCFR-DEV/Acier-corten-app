# PRO92 — sensibilité au découpage de l’épaisseur

Protocole fixé avant lancement, 27 septembre 2026. Un seul calcul de diagnostic, aucun prolongement automatique de campagne.

Référence : niveau `edge-3` de PRO88, 1 944 éléments C3D20 (18 × 18 × 6). Les empreintes du jeu d’entrée, de la topologie, des bruts DAT/STA, du run, du protocole et de l’étude sont contrôlées contre la preuve conservée. Même plaque fictive 20 × 20 × 1 mm, E = 210 000 MPa, ν = 0, plasticité parfaite 250 MPa, pression 4 MPa puis zéro, appuis latéraux encastrés. Aucun matériau Corten qualifié ni panneau de jardin extrapolé.

Candidat unique : 18 × 18 × 8, soit 2 592 éléments. Axes X/Y identiques au niveau `edge-3` (cellule extérieure de 0,0625 mm), huit couches uniformes Z au lieu de six. Les deux répartitions Z ne sont pas imbriquées. Le milieu et les 17 positions de comparaison restent des nœuds exacts. La géométrie, le volume, la résultante et le travail virtuel polynomial de la pression sont contrôlés avant lancement.

Pourquoi cet essai : les deux derniers niveaux PRO88 modifiaient uniquement les cellules extérieures X/Y. Leur variation résiduelle reste de 1,649 % ; la sensibilité dans l’épaisseur n’est donc pas établie par cette série. Cet essai sépare cette influence avant de décider d’un autre raffinement de bord. Il ne vise pas à faire passer le critère de convergence avec une autre normalisation.

Budget : un conteneur CalculiX, même image locale que PRO88, 2 CPU, 3 Gio, délai externe 900 s. PRO88 a pris 488,45 s à 1 944 éléments ; le budget couvre un diagnostic plus volumineux sans garantie de durée. Aucun téléchargement, aucune nouvelle tentative, aucun second calcul après résultat. Plafond explicite expérimental 2 592 ; défaut du constructeur conservé à 1 024.

Pas initial/maximal 0,025 pour les deux phases. Impression de S, PEEQ, coordonnées aux 27 points par élément et déplacements XYZ de tous les nœuds, uniquement aux fins réelles de charge/décharge. Lecture du STA pour contrôler les incréments acceptés. Les champs tronqués ou non finis, sondes incompatibles, appuis mobiles, déséquilibres > 1 % et provenance différente sont refusés.

Diagnostic préalable : variation maximale du déplacement chargé et résiduel aux 17 positions communes, normalisée par le maximum d’amplitude des deux champs (plancher 10⁻⁶ mm). Indiquer si elle dépasse 1 %. Ce seuil qualifie seulement la sensibilité observée de cette paire, jamais la convergence : deux niveaux non imbriqués ne forment pas une campagne à trois niveaux. Comparer aussi, à titre descriptif, les intégrales volumiques de PEEQ et volumes plastifiés estimés par quadrature. Les maxima à des points de Gauss différents ne sont pas des comparaisons point par point.

Statuts conservés : convergence globale et qualification `not_evaluated`. Le refus spatial PRO88 n’est pas effacé. La surface calculée reste un diagnostic ; aucune intégration produit du pli permanent avant la vérification prévue. Prochaine décision fondée sur le résultat, pas sur une extension automatique du budget.

Modèle/effort prévus : Sol high pour le protocole numérique. Aucun réglage effectif, token ou appel Grok/Astra non observé n’est revendiqué.
