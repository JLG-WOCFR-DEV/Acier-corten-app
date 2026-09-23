# Protocole mécanique expérimental — version 1

Ce protocole porte sur la vérification du logiciel, pas sur une qualification de panneaux de jardin. Les références et les seuils sont fixés avant la campagne finale. Le même cas physique est envoyé à Code_Aster DKT et CalculiX S6, formulations distinctes.

## Contrat et unités

`MechanicalCase` contient la source, ses dimensions, l'épaisseur, le matériau isotrope, les charges signées, l'appui, le maillage et les limites de ressources. Les objets et sorties JSON portent `schema_version: 1`. Les clés inconnues, versions non prises en charge, charges nulles, nombres non finis, matériaux invalides et sources dont l'empreinte a changé sont refusés.

- Longueurs mm ; forces N ; contraintes et module MPa ; moments N·mm ; masses kg ; gravité saisie en m/s².
- Source normalisée dans le repère SVG (Y descendant). Gmsh applique une seule transformation `(x, y) → (x, hauteur−y)` ; repère mécanique X horizontal, Y vertical, Z normal.
- Pression positive vers +Z, sur la surface de métal restante, sans coefficient automatique lié au taux d'ajourage. Le poids propre est une traction vectorielle `ρ × épaisseur × 10⁻⁹ × accélération` en N/mm². Pression et gravité peuvent être combinées explicitement dans le contrat, mais les exemples de vérification les séparent.
- Les forces et moments théoriques sont intégrés indépendamment à partir de l'aire et du centroïde de la géométrie. Les équivalents nodaux sont intégrés sur les triangles : A/3 aux sommets DKT ; A/3 aux trois milieux S6, zéro aux sommets quadratiques. Aucun signe de pression natif n'est supposé commun aux solveurs.
- Pourtour encastré : six déplacements/rotations bloqués sur le contour extérieur complet. Console historique : seul le bord bas est encastré. Appui simple : DZ bloqué au pourtour, DX/DY au coin bas gauche et DY au coin bas droit pour éliminer les translations et la rotation planes rigides.
- Les découpes intérieures ne deviennent jamais des appuis. Un bord extérieur interrompu est refusé dans le modèle de maintien périphérique idéal. Les milieux d'arêtes intérieures joignant deux nœuds de bord restent libres.

## Maillage et ressources

Gmsh fonctionne dans un processus séparé. Deux stratégies au maximum (algorithmes 6 puis 5, ou l'inverse si configuré). Les seuils ne sont pas abaissés après un échec : angle minimal >1°, aucun triangle dégénéré/inversé, erreur relative de surface <10⁻⁷, pas de centroïde hors métal, surface hors métal sous la tolérance enregistrée.

Le raffinement local optionnel utilise un champ Distance/Threshold autour des contours et appuis ; il ne répare pas les dessins. Les groupes EXTERIOR, CUTOUTS et FIXED_BOTTOM sont reconstruits géométriquement à chaque maillage. Qualités minimale/p05/médiane et temps de préparation, génération et contrôle sont conservés. La taille cible n'est pas une mesure de la taille de tous les éléments, particulièrement sur les contours finement discrétisés.

Limites initiales : 200 000 triangles, 120 s par processus Gmsh, 2 CPU, 3 072 Mio et 360 s par solveur. Aucun relèvement automatique. Le plafond de triangles est vérifié après la génération ; le délai borne cette génération. Ce plafond n'est donc pas une garantie de consommation mémoire du processus Gmsh.

## Extraction et contrôles

Une fin de solveur favorable est une condition nécessaire. Les tables doivent ensuite être complètes, uniques, finies et correspondre aux nœuds/éléments attendus. Les déplacements imposés sont vérifiés séparément (tolérance absolue 10⁻⁸ sur les composantes disponibles).

Code_Aster : `DEPL` et `REAC_NODA` en repère global, forces et couples de réaction aux appuis. Bilan des moments : somme des `r×F` et des couples DRX/DRY/DRZ. Les efforts généralisés `EFGE_ELNO` sont extraits avec moyenne nodale. Contraintes planes aux deux faces reconstruites par `N/t ± 6M/t²`, dans le repère de coque. Le cisaillement transverse n'est pas inclus dans ce von Mises de face.

CalculiX : déplacements moyens du feuillet et forces `.dat` sur tous les nœuds. Les forces aux degrés libres doivent correspondre aux charges appliquées (norme du résidu ≤1 % de la résultante de charge). Les réactions globales sont extraites des nœuds de coque développés **aux appuis** dans le FRD `OUTPUT=3D`, avec les couples `r×F`. Les charges appliquées aux appuis sont soustraites. Le rattachement géométrique au feuillet est contrôlé et toute ambiguïté due à la précision ASCII est refusée. Sommer toutes les forces internes d'un modèle singulier pourrait masquer son défaut : cela ne sert pas à construire les réactions du contrôle.

Les contraintes S6 sont les six composantes globales aux neuf points de Gauss de l'élément développé C3D15 ; aucune extrapolation aux faces n'est annoncée. Leurs maxima ne sont pas directement comparables aux maxima nodaux moyennés de Code_Aster. Aucun verdict de résistance n'est calculé à partir de ces couleurs ou maxima.

Sources techniques : [notice de post-traitement DKT, EDF](https://codeaster.gitlab.io/doc/docaster/manuals/man_u/u2/u2.03.11/Post-traitements_avec_ParaVis.html), [manuel CalculiX 2.20, NODE PRINT/NODE FILE](https://www.dhondt.de/ccx_2.20.pdf), [champs de taille Gmsh](https://gmsh.info/doc/texinfo/#t10).

## Références, convergence et comparaison

| Grandeur | Seuil initial |
|---|---:|
| Norme du résidu global de forces / (norme traction × aire) | ≤1 % |
| Norme du résidu global de moments / (échelle force × diagonale panneau) | ≤1 % |
| Variation du déplacement maximal entre les deux derniers niveaux | ≤1 % |
| Différence maximale du champ échantillonné / déplacement maximal | ≤1 % |
| Différence entre solveurs, pic et champ échantillonné | ≤5 % |
| Écart à la référence analytique compatible | ≤5 % |

L'échelle des moments reste non nulle lorsque leur résultante théorique est nulle. Les signes restent présents dans les champs, les charges et les réactions. Les trois maillages initiaux sont h, h/2 et h/4 ; un quatrième h/8 est autorisé si nécessaire, puis conclusion « non convergé ». L'échec d'un niveau arrête l'étude sans récupérer un ancien résultat réussi.

La comparaison utilise 13×13 positions physiques fixes, en excluant les évidements. Les déplacements sont interpolés linéairement sur les sommets des triangles. Cette interpolation, explicitement commune aux deux parcours, ne compare pas les numéros de nœuds et ne remplace pas un calcul continu du maximum du champ. Une étude favorable exige la convergence du pic et de ces échantillons.

La référence de Navier s'applique exclusivement à une plaque rectangulaire pleine, mince (petit côté/épaisseur ≥20), élastique isotrope, simplement appuyée, avec traction normale uniforme. Avec `D=Et³/[12(1−ν²)]`, le déplacement au centre est :

`w = 16 p/(π⁶ D) Σₘ,ₙ impairs [ (−1)^((m−1)/2+(n−1)/2) / {mn[(m/a)²+(n/b)²]²} ]`.

Deux troncatures (indices impairs jusqu'à 49 et 99) sont comparées, avec variation ≤10⁻⁵. Le coefficient de la plaque carrée est testé indépendamment contre 0,00406235. Il ne s'agit pas d'une référence pour une plaque encastrée, trouée, épaisse ou chargée dans son plan.

Linéarité : charge ×2 et charge inversée, erreur relative du champ ≤10⁻⁴ à maillage identique. Symétrie du déplacement normal sur la plaque de référence : écart ≤1 % du maximum. Les contraintes singulières ne sont pas soumises au critère de convergence des déplacements.

## États, preuves et limites

Exécution (`prepared`, `running`, `completed`, `failed`, `cancelled`, `timed_out`), vérification numérique (`not_evaluated`, `satisfactory`, `insufficient`, `not_converged`) et qualification (`not_evaluated`) sont séparées. Sur un calcul isolé, `satisfactory` ne couvre que les contrôles élémentaires décrits dans `numerical_scope` ; la convergence nécessite `MechanicalStudy`.

Chaque calcul possède un nouveau dossier, ses entrées et leurs empreintes, versions, image Docker, ressources, géométrie normalisée, DXF relu, jeux solveur, journaux, champs séparés, échantillons, JSON et HTML. Une comparaison vérifie le manifeste des études et l'identité physique du cas. L'empreinte physique inclut géométrie, dimensions, épaisseur, matériau, repère, appui et charges ; les paramètres de maillage et ressources ont une empreinte d'exécution distincte. Le cache de résultats est volontairement absent.

Au-delà de 0,2 épaisseur de déplacement normal, un indicateur invite à examiner l'hypothèse des petits déplacements ; ce seuil est indicatif et non normatif. La flèche ne suffit pas à évaluer la limite élastique, le flambement, la fatigue, la corrosion, les soudures, les fixations ou le cadre. Trois panneaux restent trois calculs distincts. Une pression d'exemple n'est pas une charge de vent réglementaire.

Référence pédagogique de l'équation de plaque et de la solution en série : [MIT OCW, Plate Bending, cours 2.082](https://ocw.mit.edu/courses/2-082-ship-structural-analysis-design-13-122-spring-2003/fb7861b5166b983233284631dcfdafb2_notes_24_plate_bendin.pdf). Les contrôles de linéarité à maillage fixé restent indépendants de l'écart analytique de ce maillage : un maillage grossier peut être linéaire et encore imprécis. La porte de convergence utilise les derniers niveaux, pas le résultat du test de linéarité seul.
