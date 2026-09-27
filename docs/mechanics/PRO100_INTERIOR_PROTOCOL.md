# PRO100 — sensibilité de l’intérieur à bords et épaisseur fixes

Protocole établi avant préparation et lancement, 27 septembre 2026. Un seul calcul ; aucune reprise automatique après échec ou dépassement du budget.

## Question et référence

PRO97 a confirmé l’écart résiduel de 1,649 % du raffinement des bords. PRO92 a séparé l’effet des couches dans l’épaisseur. Aucun de ces essais ne divise les cellules intérieures de 2,5 mm. Le présent diagnostic mesure cette influence séparément ; il n’efface pas le refus des bords et ne valide pas le maillage final.

La référence est PRO79 : plaque fictive 20 × 20 × 1 mm, 14 × 14 × 6 éléments C3D20, cellule extérieure 0,25 mm, matière élastique parfaitement plastique E = 210 000 MPa, ν = 0, limite 250 MPa, pression 4 MPa puis zéro, encastrement des quatre faces latérales. Les entrées et résultats historiques sont contrôlés par leurs empreintes avant réutilisation. Le choix du niveau PRO79 permet de raffiner tout l’intérieur en restant sous le plafond expérimental existant ; il ne représente pas les bords plus fins de PRO88.

## Candidat unique

Diviser en deux **chacun** des six intervalles X compris dans [-7,5 ; 7,5] mm, et les mêmes intervalles Y. Les cellules intérieures passent de 2,5 à 1,25 mm. Les axes hors de cette zone, les six couches uniformes Z et tous les autres paramètres restent identiques. Le candidat comporte 20 × 20 × 6 = 2 400 éléments, sous le plafond 2 592. Pas maximal/initial de charge et décharge 0,025, comme PRO79.

Avant solveur : contrôler l’imbrication des coordonnées nodales, la symétrie, les positions des 17 sondes, l’encastrement, le volume de 400 mm³, la résultante -1 600 N et le travail virtuel de la pression pour les champs quadratiques X²/Y². Aucun seuil mécanique n’est modifié.

## Exécution et extraction

Une seule exécution CalculiX, même image que la référence, 2 CPU, 3 Gio, délai externe 900 s. Aucun téléchargement ni augmentation automatique. Le dernier essai de 2 592 éléments a pris environ 854 s ; cette observation motive le budget sans garantir son respect. Un dossier déjà tenté ne peut être relancé.

Conserver les déplacements XYZ de tous les nœuds aux fins réelles des phases t=1 et t=2, champs d’intégration et incréments. Refuser sorties incomplètes/non finies, appuis mobiles, bilan des forces ou moments > 1 %, incrément accepté > 0,025, image ou entrée différente. Conserver la cause d’un refus.

Comparer toutes les positions nodales communes, sans interpolation, par le calcul PRO97 : max de la norme de ΔU et max de |ΔUZ|, normalisés par la plus grande amplitude commune correspondante, plancher 10⁻⁶ mm. Publier couverture, valeurs absolues, positions des maxima, régions bord/transition/intérieur et 17 sondes historiques. Seuil descriptif inchangé de 1 % ; il qualifie cette sensibilité uniquement. Les valeurs PEEQ résumées sont descriptives, sans comparaison point par point entre points de Gauss différents.

## Conclusion autorisée

Statuts globaux et qualification : `not_evaluated`, refus des bords : `not_converged`, même si cette paire satisfait 1 %. Aucune extrapolation à une nuance Corten, aux panneaux ajourés, à un cadre réel, à de grandes rotations ou à la fatigue. Aucun déploiement produit du pli permanent.

Après ce seul essai, examiner le résultat pour choisir un protocole combiné ou conserver un échec documenté. Aucun enchaînement de raffinements jusqu’à obtenir un seuil favorable.
