# PRO119 — profils diagnostiques de PRO117/118, sans solveur

## Entrées et portée

Réutiliser uniquement les champs complets PRO117 (8 couches) et PRO118 (16 couches), au même maillage X/Y et pas fin. Vérifier PRO118 contre sa preuve conservée, ses entrées et sorties, puis contrôler séparément son CSV. Aucun calcul de solveur ni modification de l'installation.

Le statut en épaisseur reste `insufficient`, les statuts globaux et physiques restent `not_evaluated`. L'analyse localise des différences ; elle ne constitue pas une preuve de causalité, de convergence ou de validité du montage réel.

## Partition géométrique conservatrice

Huit tranches Z de −0,5 à +0,5 mm, larges de 0,125 mm. Cinq régions X/Y du quart définies par les intervalles de max(X,Y) : [0 ; 7,5], [7,5 ; 9,875], [9,875 ; 9,96875], [9,96875 ; 9,984375], [9,984375 ; 10] mm. Les points sur une frontière intérieure appartiennent au groupe supérieur ; les points de Gauss des maillages concernés n'y sont pas situés.

Vérifier que toutes ces frontières sont des sommets d'axes dans les deux maillages. Chaque volume de tranche doit égaler `(z_sup − z_inf) × (r_sup² − r_inf²)` ; aucune cellule n'est partiellement affectée à une tranche par comptage approximatif de points. Le volume total du quart vaut 100 mm³. Les nombres de points ne sont jamais assimilés à des fractions de matière.

## Grandeurs

Par tranche et aux deux fins de phase : volume, volume plastifié estimé par quadrature, intégrale de PEEQ, maximum et position du maximum, moyenne pondérée des six composantes de contrainte (MPa). Seuil descriptif de plasticité active : 10⁻¹⁰. Pour la décharge, différence de PEEQ aux mêmes points d'un même maillage, et volume où elle augmente au-delà du seuil. Une diminution au-delà de cette tolérance est refusée.

Entre maillages, comparer seulement les agrégats sur ces régions géométriques fixes. Ne pas faire correspondre des points d'intégration par numéro. Recontrôler la somme des volumes et intégrales contre les résumés déjà vérifiés PRO118.

Extraire aussi les 17 positions centrales communes, X=Y=0 et Z de −0,5 à +0,5 par 0,0625 mm : vecteurs et différences complets. Ce profil est une coupe, pas un substitut à la comparaison sur les 28 913 positions.

## Vérification et restitution

Tester les agrégations contre des intégrales analytiques de champs polynomiaux synthétiques sur 8 et 16 couches ; tester les données manquantes, dupliquées, non finies, volumes incohérents, tranches non alignées et PEEQ décroissante. Réextraire le diagnostic sans solveur et conserver ses empreintes.

Conserver JSON et figures lisibles, sans lissage du champ de plasticité ni verdict de résistance. Toute proposition de calcul suivant sera distincte et bornée ; aucun raffinement automatique n'est déclenché par ce diagnostic.
