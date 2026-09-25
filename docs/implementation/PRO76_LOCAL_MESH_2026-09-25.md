# PRO-6.3-D3.3 — sensibilité à la distribution locale du maillage

À nombre d’éléments constant, la graduation près des bords influence beaucoup plus le résidu que la graduation dans l’épaisseur testée seule. Elle révèle aussi une petite évolution plastique au cours du déchargement. **Ce diagnostic ne constitue pas une convergence** ; le refus PRO74 reste inchangé et aucun pli permanent n’est déclaré fiable dans l’application.

![Comparaison des distributions](../verification/pro76-local-mesh-2026-09-25/local-mesh-comparison.png)

## Trois variantes isolées, une référence conservée

Le [protocole préalable](../mechanics/PRO76_LOCAL_MESH_PROTOCOL.md) conserve la plaque fictive 20 × 20 × 1 mm, pression 4 MPa puis décharge, faces latérales encastrées et plasticité parfaite. Chacun des quatre maillages possède 864 éléments. La référence uniforme est relue depuis PRO75, sans nouveau calcul. Les variantes redistribuent les cellules en X/Y, en Z, puis dans les deux directions.

| Distribution | Flèche centrale chargée | Résidu central | Volume plastifié estimé à charge maximale |
|---|---:|---:|---:|
| Uniforme, référence | −49,600 µm | −2,007 µm | 15,380 mm³ |
| Bords X/Y | −50,667 µm | −3,185 µm | 14,601 mm³ |
| Faces Z | −49,661 µm | −2,070 µm | 15,510 mm³ |
| Bords + faces | −50,694 µm | −3,213 µm | 13,968 mm³ |

Sur les 17 positions physiques communes, les écarts normalisés du champ résiduel par rapport à la référence valent **36,98 % pour X/Y** et **3,04 % pour Z**. Entre X/Y et X/Y+Z, l’écart résiduel est de **0,87 %**, mais ce seul rapprochement ne prouve ni la convergence dans le plan ni celle des contraintes : les variantes ne forment pas une série de raffinement imbriquée.

Le volume plastifié n’augmente pas nécessairement avec le déplacement résiduel : sa distribution et l’amplitude des déformations plastiques comptent aussi. Ici les volumes sont seulement des estimations par quadrature, sensibles à l’échantillonnage. Aucun classement de fiabilité n’est déduit du plus petit volume ou du plus petit résidu.

## Le déchargement n’est pas partout purement élastique

Contrairement à la référence uniforme et à la variante Z, les variantes X/Y et X/Y+Z présentent une augmentation de PEEQ entre les deux fins de pas :

| Distribution | Points dont PEEQ augmente de plus de 10⁻¹⁰ | Augmentation locale maximale |
|---|---:|---:|
| X/Y | 8 | 1,3466×10⁻⁵ |
| Z | 0 | 0 |
| X/Y+Z | 32 | 7,2295×10⁻⁵ |

Aucune diminution de PEEQ n’est observée. Les points concernés restent près des encastrements et des faces. Le maximum de von Mises à la fin du déchargement atteint environ 250 MPa pour les variantes X/Y et X/Y+Z, contre 185,85 MPa pour Z. Les composantes de contrainte et PEEQ aux points concernés sont conservées dans les [preuves du déchargement](../verification/pro76-local-mesh-2026-09-25/unloading-active-points.json).

Il serait donc incorrect d’appeler automatiquement « réponse purement élastique » la différence entre la flèche chargée et le résidu de ces variantes. Les deux états permettent de détecter l’évolution plastique ; ils ne donnent pas son instant de début. Une lecture des incréments dans ces petites zones sera nécessaire si le diagnostic du déchargement est poursuivi.

## Contrôles et coût

Les nœuds médians restent aux milieux d’arêtes. Les forces de pression utilisent les aires réelles des faces Q8. Résultante, moments, travail virtuel en X²/Y², volume total et positions communes sont testés indépendamment. Le profil uniforme conserve exactement le jeu d’entrée historique.

Les rapports d’aspect maximaux de cellules valent 15,0 pour X/Y, 41,7 pour Z et 62,5 pour X/Y+Z ; ils sont conservés comme indicateurs géométriques, sans valoir preuve de précision. La graduation rend le centre plus grossier à nombre d’éléments constant, compromis explicitement inclus dans l’interprétation.

Les trois exécutions terminent sans avertissement enregistré, en **228,79 s** cumulées conteneurs compris, sous les limites 2 CPU, 3 Gio et 360 s par calcul. Même image CalculiX que PRO75. Aux deux états extrêmes, défaut normalisé maximal de force 1,214×10⁻⁷ et de moment 7,431×10⁻¹⁷ ; bilans satisfaisants, sans conclusion de convergence.

**89 tests ciblés réussis, 1 intégration explicitement sautée**, sur l’hôte et Docker/Python 3.12. La première assertion de coordonnées a été corrigée pour comparer la position physique à 10⁻¹² mm plutôt que l’égalité binaire de flottants ; aucun seuil mécanique n’a changé. Les sources exécutées correspondent au protocole préparé.

[Résumé](../verification/pro76-local-mesh-2026-09-25/summary.json), [vérification et empreintes](../verification/pro76-local-mesh-2026-09-25/verification.json). Bruts et champs complets locaux : `artifacts/pro76-local-mesh-2026-09-25/`. Les états restent `diagnostic_only`, `not_evaluated` pour la convergence de ce lot et la qualification physique. Aucune nouvelle installation ni CI distante.

## Suite retenue / IA

**Sol high :** prioriser une série comparable affinant le voisinage des bords dans le plan, avec un budget fixé avant calcul, et conserver un contrôle séparé dans l’épaisseur. Préserver les mêmes sondes physiques. Avant de supposer le retour élastique, lire l’évolution des contraintes et de PEEQ sur les points ayant évolué pendant la décharge. Ne pas prendre l’écart X/Y–X/Y+Z inférieur à 1 % pour une validation générale.

**Sol medium après le contrat scientifique :** consultation 3D des états effectivement calculés, unités, amplification et statut explicites. Les contrôles physiques, ajourages et grandes rotations restent distincts. Pas d’escalade Astra ; modèle/effort réels et tokens non disponibles laissés non renseignés.
