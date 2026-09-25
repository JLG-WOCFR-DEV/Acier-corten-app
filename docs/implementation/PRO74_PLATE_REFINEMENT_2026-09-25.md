# PRO-6.3-D3.1 — trois maillages, résidu non convergé

Les quatre calculs supplémentaires terminent et les deux solveurs s’accordent. La déformation permanente reste toutefois très sensible au maillage : sa variation entre les deux niveaux les plus fins atteint **51,70 %**. L’étude est explicitement **`not_converged`**, sans qualification physique ni ajout de résultat plastique à l’interface.

![Chargement, déchargement et raffinement](../verification/pro74-plate-refinement-2026-09-25/plate-refinement.png)

## Résultats comparables

Le [protocole préalable](../mechanics/PRO74_PLATE_REFINEMENT_PROTOCOL.md) ajoute uniquement le niveau **12 × 12 × 6, soit 864 éléments**, aux 32 et 256 éléments de PRO73. Même plaque fictive 20 × 20 × 1 mm, faces latérales encastrées, matière élastique parfaitement plastique, petites déformations. Les pressions sont des charges de laboratoire, sans rapport revendiqué avec le vent réglementaire.

| Cas | CalculiX, sous charge | Aster, sous charge | CalculiX, après décharge | Aster, après décharge |
|---|---:|---:|---:|---:|
| 0,2 MPa, 864 éléments | −0,002379664 mm | −0,00237966417 mm | ≈0 | ≈0 |
| 4 MPa, 864 éléments | −0,049600180 mm | −0,0496001832 mm | −0,002006900 mm | −0,00200689991 mm |

La comparaison entre maillages utilise **17 positions physiques identiques**, sur les deux lignes médianes à Z=0. Les numéros de nœuds ne sont jamais utilisés comme correspondance entre maillages et aucun champ n’est interpolé. La normalisation du protocole est le maximum d’amplitude des deux champs, avec un plancher de 10⁻⁶ mm pour le voisinage de zéro.

| Variation L2 → L3 | Sous charge | Après décharge | Seuil fixé avant calcul |
|---|---:|---:|---:|
| 0,2 MPa | 1,629 % | Négligeable | ≤1 % sur les deux champs |
| 4 MPa | 3,655 % | 51,702 % | ≤1 % sur les deux champs |

Le résidu à forte charge passe de **0,969 µm à 2,007 µm**. Les deux solveurs concordent à moins de 0,000024 % sur les champs comparés du troisième niveau. Cet accord ne supprime pas leur sensibilité commune au maillage. La cause locale — répartition de la plasticité, représentation des appuis, effet de l’intégration complète — reste à caractériser par les champs ; elle n’est pas déduite des seules flèches.

Tous les bilans passent : défaut normalisé maximal de force 1,434×10⁻⁷ ; de moment 1,856×10⁻¹⁴. Aucun avertissement solveur enregistré. La convergence des contraintes et de la plasticité locale n’est pas évaluée dans cette étape.

## Implémentation et preuve

- Comparaison par coordonnées et contrôle des sondes manquantes, doublons, valeurs non finies et tailles de tableaux incohérentes.
- Réutilisation des huit résultats historiques seulement après contrôle de leurs entrées, des empreintes de sorties brutes enregistrées et de l’identité des jeux d’entrée régénérés.
- Quatre nouvelles exécutions bornées à 2 CPU, 3 Gio et 360 s chacune ; arrêt au premier échec, pas de quatrième niveau automatique. Les images réelles sont identiques à PRO73.
- Conservation séparée de l’accord entre solveurs, du critère de raffinement et de la qualification physique. Un calcul manquant laisse le raffinement non évalué.
- Régression issue des véritables résultats : ce résidu variant de 51,70 % ne peut pas être présenté comme convergé.

**67 tests ciblés réussis, 1 intégration explicitement sautée**, sur l’hôte et sous Python 3.12 dans le conteneur de test existant. Les quatre exécutions nouvelles prennent **259,44 s** cumulées, conteneurs compris ; huit calculs historiques réutilisés et aucun relancé. Les sources exécutées correspondent aux empreintes du protocole préparé.

[Étude et courbes numériques](../verification/pro74-plate-refinement-2026-09-25/study.json), [vérification et empreintes](../verification/pro74-plate-refinement-2026-09-25/verification.json). Les preuves versionnées sont compactes ; sorties brutes dans `artifacts/pro74-plate-refinement-2026-09-25/`. Le script de campagne exige les bruts PRO73 conservés localement ; les seuls JSON résumés du dépôt ne les remplacent pas. Aucune installation utilisateur ni CI distante relancée.

## Suite utile

**Sol high :** extraire les contraintes et la déformation plastique dans les régions encastrées et au centre, en précisant les points d’intégration et positions dans l’épaisseur. Comparer leur évolution avant de choisir un raffinement local ou un quatrième niveau ; ne pas augmenter mécaniquement la taille du calcul. Aucun changement de formulation destiné seulement à obtenir un accord favorable.

**Sol medium ensuite :** relier les champs réellement calculés et leurs phases à la consultation 3D, après définition du domaine et des critères acceptés. Les résultats refusés doivent rester consultables avec leur statut, sans devenir un verdict de résistance. Grandes rotations, ajourages, matière réelle et fixations restent à vérifier.

Aucune escalade Astra. Modèle et effort prévus consignés ; paramètres réellement utilisés et consommation de tokens non disponibles, donc non inventés.
