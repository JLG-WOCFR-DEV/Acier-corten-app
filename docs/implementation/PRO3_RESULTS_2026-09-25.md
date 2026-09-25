# PRO-3 — Résultats liés au calcul sélectionné

État au 25 septembre 2026 : PRO-3.1 implémenté et vérifié dans le navigateur ; recette native restante. Le reste du lot PRO-3 n’est pas déclaré terminé.

## Corrections

Le résumé de résultats lit désormais exclusivement le calcul sélectionné : masse, poids de référence, épaisseur, déplacement maximal et von Mises. Le poids ne dépend plus du chargement ou du succès du rendu WebGL. Un calcul échoué, expiré, annulé, incomplet ou refusé pour intégrité ne récupère aucune valeur précédente. Les valeurs non finies sont absentes, pas remplacées par zéro.

L’identifiant du calcul, sa révision et son caractère courant/ancien sont visibles. La masse et le poids de référence sont distingués du vecteur de poids propre effectivement appliqué. Quand les métadonnées de gravité sont absentes d’une ancienne démonstration, l’écran indique « Non disponible » ; il ne reprend pas les réglages actuels.

La vue 2D de résultats utilisait auparavant la géométrie analysée courante, même pour un ancien calcul. Elle extrait maintenant les contours du maillage enregistré du calcul sélectionné, avec ses trous et son repère Y. Cette projection reste non déformée et sans carte de contraintes. Si les données sont absentes ou les bords non reconstructibles, elle le signale sans substituer le dessin courant. La 2D n’exige pas WebGL.

Le worker transmet l’identifiant de révision aux vues 3D. Les captures annotées incluent révision, statut courant/ancien, masse et poids de référence ; les réglages non enregistrés empêchent une capture de se déclarer courante. Les anciens fichiers de visualisation sans révision restent lisibles avec « non renseignée ».

Le bandeau de contexte évite un second avertissement identique dans la vue principale ; les vues autonomes et comparées gardent leur avertissement. Les boutons 2D/3D exposent leur sélection et conservent un texte lisible au survol.

## Recette observée

Sur le build navigateur, le passage de la référence 1 mm au calcul Code_Aster historique 3 mm donne 0,2355 kg, 2,309 N, 0,024398 mm et 30,05 MPa. La vue 2D affiche désormais 3 mm et le contour de ce calcul ; elle n’affiche plus 0,0785 kg provenant du panneau courant. Le mode 3D ×1 conserve les mêmes valeurs, le statut ancien et la légende.

Captures : [calcul historique en 2D](../product/results-2026-09-25/01-historical-2d.png), [calcul historique en 3D ×1](../product/results-2026-09-25/02-historical-3d.png).

## Validation et limites

- 48 tests frontend réussis, dont historique, poids propre nul/absent/signé, échecs avec anciennes valeurs, captures et contours ajourés.
- Build TypeScript/Vite réussi ; avertissement de taille du chunk Three.js déjà connu.
- Tests Python ciblés de vue 3D et d’intégrité : voir le relevé JSON associé. Aucune nouvelle exécution de solveur.
- La recette navigateur utilise les quatre calculs de démonstration préexistants ; elle ne constitue ni une campagne de convergence ni une recette native.

Restent PRO-3.2 (appuis/charges en 3D), la recette complète de PRO-3.3/3.4/3.5 et la campagne du nouveau corpus. La déformation permanente n’est toujours pas calculée pour les panneaux. Aucune formulation physique, unité ou tolérance de solveur n’a été modifiée.

IA prévue : PRO-3.1 Sol medium ; revue ciblée de provenance et reconstruction de contours au niveau Sol high selon le plan. Modèle/effort réels et coût non disponibles : consignés nuls. Aucune escalade Astra déclenchée par ce travail.
