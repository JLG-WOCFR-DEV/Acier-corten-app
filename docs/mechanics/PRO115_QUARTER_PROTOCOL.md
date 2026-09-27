# PRO115 — équivalence quart / plaque complète

Protocole fixé avant préparation et lancement. Une seule exécution, aucune relance. Le résultat PRO113 reste supérieur au seuil de sensibilité résiduelle ; ce lot ne change aucun critère de convergence ou de qualification.

## Question et périmètre

Un quart de la plaque fictive peut-il reproduire le modèle complet au même maillage local, afin de réduire le coût des futurs diagnostics ? La symétrie mesurée dans PRO114 rend cette piste pertinente mais ne prouve pas l'équivalence de la nouvelle définition des appuis.

Référence complète PRO113 vérifiée contre son étude et sa preuve. Conserver les éléments dont tous les nœuds sont à X≥0 et Y≥0, avec toute l'épaisseur Z : **13 × 13 × 8 = 1 352 C3D20**. Les nœuds, la connectivité et les points d'intégration du quart proviennent du maillage complet ; aucun raffinement ou changement de formulation.

Même pression 4 MPa puis zéro, E 210 000 MPa, ν=0, plasticité parfaite à 250 MPa, petites déformations. Le quart fait 10 × 10 × 1 mm. Volume 100 mm³. Recalculer les charges cohérentes Q8 des faces supérieures des seuls éléments conservés : résultante −400 N, moment à l'origine (−2 000, +2 000, 0) N·mm. Ne pas copier les forces nodales complètes aux plans de coupe.

## Appuis et extraction

Faces X=10 ou Y=10 : Ux=Uy=Uz=0. Plan X=0 : Ux=0 seulement ; plan Y=0 : Uy=0 seulement. Aux intersections avec les faces encastrées, les conditions d'encastrement s'appliquent sans duplication. Pas de symétrie Z. Le groupe de sortie ROOT réunit les nœuds avec au moins un degré contraint ; il n'est pas un groupe intégralement encastré.

Le [manuel CalculiX 2.20, §7.4](https://www.dhondt.de/ccx_2.20.pdf#page=377) décrit les translations 1/2/3, globales sans transformation locale, et les prescriptions par groupe. L'équivalence physique de cette réduction reste à vérifier par l'essai.

Extraire aux temps 1 et 2 tous les nœuds, réactions et 27 points d'intégration par élément. Soustraire les charges nodales appliquées des sorties RF comme dans le modèle complet. Bilans de forces et moments du quart ≤1 %, avec échelles 400 N et 400×20 N·mm, y compris après décharge. Vérifier chaque degré contraint ; ne pas exiger Uz=0 sur les plans de symétrie.

## Comparaison fixée avant calcul

Réfléchir les déplacements calculés du quart aux positions nodales du modèle complet : Ux change de signe sous réflexion X, Uy sous réflexion Y, Uz est conservé. Exiger la couverture des **25 029 nœuds** complets, avec les nœuds près des appuis, aux deux fins de phase. Normalisation par l'amplitude maximale commune avec plancher 10⁻⁶ mm.

Réfléchir également les points de Gauss par leurs positions physiques, à 10⁻⁹ mm près : chaque point du quart doit correspondre à quatre points du modèle complet. Le tenseur suit R·S·Rᵀ : σxy change selon les signes X/Y, σxz selon X et σyz selon Y. Composantes diagonales et PEEQ conservées. Refuser couverture ou phases incomplètes. Comparer 146 016 points par phase après réflexion.

Tolérance d'équivalence **10⁻⁴ relatif (0,01 %)** pour le vecteur déplacement, chaque composante de contrainte divisée par 250 MPa et PEEQ divisée par son maximum commun (plancher 10⁻¹⁰). Ce critère de reproductibilité ne remplace pas le seuil spatial de 1 %. Conserver un CSV des déplacements complets comparés. Les incréments doivent rester identiques : 80, pas maximal 0,025.

## Budget et conclusion

4 CPU, 3 Gio, quatre threads explicites comme PRO112/113, délai externe **600 s**, image identique et locale. Un seul candidat, aucun téléchargement, aucune augmentation automatique. Le nombre d'éléments est divisé par quatre ; aucun facteur de réduction de durée n'est promis.

Succès limité à `within_protocol_tolerance` pour cette équivalence. Sinon `insufficient`, ou extraction refusée/état d'échec explicite. Réextraction sans solveur obligatoire. Convergence spatiale globale et qualification restent `not_evaluated`, et le refus PRO113 `above_1_percent` reste conservé. Aucun changement de l'application installée, aucun passage aux grandes rotations, ajourages ou matière réelle dans ce lot.
