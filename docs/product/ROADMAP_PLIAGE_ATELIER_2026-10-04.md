# Pliage volontaire en atelier — couverture et validation

Objectif : explorer les cas de pliage/dépliage/repliage et mesurer la fiabilité de chaque capacité de l’application. Une animation géométrique, un calcul mécanique vérifié et une opération atelier validée restent trois résultats distincts.

## Lot livré : un pli droit prescrit

**Géométrie → 3D → Pliage atelier** : direction verticale/horizontale, position du centre, rotation depuis le plat de −150° à 150°, rayon intérieur cible, séquence à plat/plié/déplié/replié, fiche de faisabilité pour Oxymax. Réglages et fichiers du panneau à plat inchangés. Le bouton exige une géométrie analysée courante et des réglages enregistrés.

Le rayon affiché est une construction géométrique. La surface médiane est conservée ; sa position ne représente pas une fibre neutre de fabrication identifiée. Aucun développé, déduction de pli ou programme de presse n’est exporté. Le rayon initial n’est pas une recommandation matière. Cet aperçu ne calcule aucun effort, retour élastique, pli résiduel, collision ou critère de rupture.

| Cas | Comportement livré / vérification | Suite nécessaire |
| --- | --- | --- |
| Pli droit positif/négatif, vertical/horizontal | Forme prescrite ; symétrie, continuité et normals/tangentes contrôlées | Validation mécanique séparée |
| Tôle fine/épaisse, petit/grand rayon | Matrice 0,5 / 3 / 10 mm et rayons 0,1 / 2 / 5 fois l’épaisseur | Applicabilité matière à confirmer |
| Angle nul, faible ou jusqu’à ±150° | Affichage fini et stable ; 180° refusé explicitement | Pli fermé/contact hors aperçu |
| Pli près d’un bord | Zone courbe contenue dans le panneau ; enveloppe de caméra contrôlée | Longueur de bord minimale et outils non évalués |
| Ajour dans le pli / hors du pli / panneau plein | Ajours conservés ; alerte si la bande de pli traverse un ajour | Concentrations et fissuration à évaluer |
| Dépliage et repliage au même endroit | Retour à plat prescrit, réversibilité géométrique testée | Historique de plasticité cyclique non calculé |
| Rayon nul, négatif, champ vide, valeur non finie | Aperçu et export refusés avec raison ; pas d’ancienne forme affichée | — |
| Pli ou zone courbe hors panneau | Refus explicite | — |
| Contour invalide ou très complexe | Refus avant génération ; plafond de complexité | Optimisation éventuelle sur corpus réel |
| WebGL absent ou contexte perdu | Message local ; réglages et fiche accessibles ; fermeture/réouverture possible | Recette native WebKit complète |
| Plis multiples, contact poinçon/matrice, collisions | Annoncés non simulés | Développement dédié |
| Corten, inox, aluminium, acier et états de livraison | Finition visuelle distincte de la nuance et des propriétés physiques | Données sources requises par nuance/épaisseur |
| « Peut être replié sans casser » | Aucune réponse favorable fabriquée à partir de l’animation | Modèle calibré + essais représentatifs |

## Lot livré : préparation matière et outillage

Le dossier accessible dans **Pliage atelier** recueille la nuance exacte, l’état de livraison, le certificat, les bords découpés, le sens de laminage, les références élastoplastiques, le procédé, l’ouverture de matrice et le rayon du poinçon. Le mode pli-dépli-repli demande en plus des références d’essais cycliques et de fissuration. Les champs restent inconnus au départ ; aucun matériau réel n’est qualifié par ces déclarations.

Des minima de rayon et d’aile peuvent être déclarés avec leur source. Leur comparaison exige que l’utilisateur confirme la portée de la source au cas complet. Une modification du pli, de la séquence ou des données matière/outillage révoque cette confirmation ; elle n’est jamais restaurée depuis le stockage. La distance axe/bord du rectangle est seulement un contrôle d’implantation : elle ne calcule ni l’aile utile, ni le support réel des outils sur un panneau ajouré. Les limites d’un pli unique ne qualifient pas un repliage.

Les états « incomplet », « incohérent » et « renseigné, à vérifier » décrivent la préparation du dossier. La qualification reste `not_evaluated` dans tous les cas. Une référence saisie n’est pas vérifiée et ne fournit pas à elle seule les paramètres d’une loi constitutive. Les courbes numériques jointes restent dans le dossier préparatoire et ne sont pas appliquées au solveur. Le rayon de poinçon n’est pas assimilé au rayon intérieur visé.

Le dossier matière/outillage est conservé localement par révision, panneau et dimensions ; les réglages géométriques et la séquence ne sont pas restaurés. Un stockage corrompu n’est pas écrasé à l’ouverture ; une indisponibilité laisse la saisie et la fiche accessibles. L’export texte pour Oxymax inclut les références, les incohérences et les données à recueillir. [Tests et recette](../verification/bending-study-2026-10-04/README.md).

## Lot livré : import de courbes monotones

Le dossier peut joindre un JSON `MonotonicMaterialCurve` version 1 : source, nuance, état de livraison, origine synthétique/externe déclarée, E, ν, domaine d’épaisseur, orientation et température d’essai, puis points de contrainte vraie en MPa / déformation plastique équivalente logarithmique sans unité. Les unités ou conventions différentes ne sont pas converties. Les valeurs non finies, doublons JSON, points mal ordonnés, contraintes décroissantes et seuil initial absent sont refusés ; la courbe précédente est conservée.

Le graphique permet de parcourir une interpolation linéaire par morceaux dans le domaine importé, avec table numérique et export JSON. La fiche Oxymax reprend tous les points et les incompatibilités détectées. Le dossier vérifie l’identité déclarée et l’épaisseur, distingue les données synthétiques, signale orientation/température inconnues et rappelle qu’une courbe monotone est insuffisante pour le repliage et la fissuration.

Les nouveaux dossiers locaux sont versionnés v2 ; les anciens v1 sans courbe restent lisibles. Une lecture lente ne remplace ni une sélection plus récente, ni des champs édités entre-temps, et ne s’applique plus après fermeture. Les courbes n’altèrent aucun paramètre mécanique ou fichier de fabrication du panneau. [Format, tests et recette](../verification/material-curves-2026-10-04/README.md).

## Lot livré : banc de section indépendant

Une courbe jointe permet maintenant d’explorer un coupon rectangulaire plein, vierge, en flexion pure : première plastification, moment, fraction d’épaisseur plastifiée, contraintes et courbure résiduelles après décharge élastique admise. Les dimensions et la courbure se règlent indépendamment du panneau ; un rapport JSON conserve courbe, provenance, hypothèses, profil et résultats précis. Le seuil inverse supposé est contrôlé : s’il serait dépassé, les résultats résiduels sont refusés.

Le laboratoire suppose sections planes, petites déformations/rotations, loi uniaxiale symétrique et écrouissage isotrope. Il n’utilise aucun outil ni ajour et ne reprend aucun historique de cycle. Chaque réglage repart d’un état vierge. La qualification reste `not_evaluated`. La comparaison aux références analytiques et à une intégration indépendante vérifie ce modèle de section, sans valider le pliage de presse. [Domaine, 14 tests mécaniques et 11 scénarios d’interface](../verification/section-bending-2026-10-04/README.md).

## Lot livré du déchargement progressif

Le banc permet de suivre le même état plastique pendant une décharge élastique : moment restant, courbure, rotation, déformation et profil des contraintes à l’étape choisie. Un seuil inverse qui empêcherait la décharge complète limite le parcours ; le dernier état conserve alors un moment extérieur et ne vaut pas état résiduel libre. Le curseur consulte ce trajet sans calculer de rechargement. Le rapport v2 conserve ses 21 étapes, la sélection et les unités. [Vérifications et limites](../verification/section-unloading-2026-10-04/README.md).

## Lot livré de la forme du coupon

La ligne médiane du coupon est maintenant affichée sous charge et à l’étape sélectionnée. Le déplacement au bout suit la courbure mécanique et sa convention de signe. Les facteurs verticaux ×1/×5/×20 concernent seulement le dessin ; les valeurs physiques et le cadre du parcours sont conservés. La vue ne dessine ni épaisseur, ni ajours, ni outils de presse et ne génère aucune cote de fabrication. [Vérifications et captures](../verification/section-shape-2026-10-04/README.md).

## Prochains lots, dans l’ordre

Le **transfert du dossier matière et outillage** par JSON est implémenté et vérifié le 6 octobre : aperçu et comparaison avant remplacement explicite, dimensions contrôlées, références et courbe conservées, portée des limites révoquée, lectures tardives invalidées. **Pause demandée après validation frontend ; reconstruction native à reprendre.** [Résultats et point de reprise](../verification/study-transfer-2026-10-06/README.md).

Le banc dispose aussi d’une **comparaison de deux étapes de décharge** : référence mémorisée, consultation du curseur et écarts signés de moment, courbure, rotation et déplacement au bout. Une modification du coupon ou de la matière invalide la référence. Le rapport v3 conserve cette comparaison ; parcourir les étapes à rebours ne calcule aucun cycle. [Tests, contraste et captures](../verification/section-comparison-2026-10-04/README.md).

1. **Corpus et données matière (dossier et import numérique livrés, données réelles à recueillir).** Séparer exemples synthétiques et données réelles ; conserver nuance, état de livraison, certificat, épaisseur et sens de laminage. Recueillir auprès d’Oxymax l’outillage, les rayons et bords minimaux admissibles, les conditions de coupe et de pliage. Constituer des cas pleins/ajourés et des contre-exemples. L’absence de données doit produire « non évalué ».
2. **Pliage mécanique unique.** Modèle élastoplastique avec grandes rotations et contact de presse, paramètres identifiés, chargement/déchargement. Vérifier bilans de forces/moments, convergence en maillage/pas de charge, résultats indépendants et mesures de retour élastique. Une petite déformation sur une plaque fictive ne valide pas cette étape.
3. **Dépliage/repliage.** Loi cyclique adaptée avec écrouissage, reprise des variables internes, trajet d’outillage et déchargements successifs. Vérifier l’hystérésis, la déformation résiduelle et la sensibilité numérique contre essais cycliques, sans repartir d’une tôle vierge à chaque étape.
4. **Fissuration et rupture.** Critère d’endommagement/rupture ductile calibré, régularisation et validation pour état de contrainte, bords découpés et ajours. Pour des répétitions, évaluation de fatigue adaptée. L’allongement à rupture d’une éprouvette et un seuil de von Mises ne suffisent pas à garantir une pièce repliable.
5. **Opérations complexes et validation atelier.** Plusieurs plis, contact entre parties, accessibilité des outils, orientation des pièces, collisions et tolérances. Recette sur éprouvettes puis pièces représentatives avec Oxymax avant d’émettre un avis de fabrication.

Les lois cycliques et d’endommagement existent dans [Code_Aster — COMPORTEMENT](https://codeaster.gitlab.io/doc/docaster/manuals/man_u/u4/u4.51.11/Mot_cl__COMPORTEMENT.html) et [choix du modèle d’endommagement](https://codeaster.gitlab.io/doc/docaster/manuals/man_u/u2/u2.05.06/Choix_du_mod_le_d_endommagement.html). Leur disponibilité ne remplace ni l’identification des paramètres ni la validation de leur utilisation dans l’app. Le [guide de pliage SSAB](https://www.ssab.com/en-us/ssab/blog/improve-workshop-operations-in-bending-and-forming) décrit les effets de l’outillage, du sens de laminage et du retour élastique ; ses recommandations ne doivent pas être transposées à une autre nuance sans vérification.

[Preuves du lot géométrique et limites de la recette](../verification/bending-2026-10-04/README.md).
