# PRO-6.3-D3 — plaque encastrée, chargement et déchargement comparés

Les deux solveurs traitent désormais une même plaque solide avec plasticité parfaite. Les huit calculs du pilote final terminent, sans avertissement enregistré et avec des bilans satisfaisants. **Le pilote global reste insuffisant** : le maillage grossier ne reproduit pas le résidu attendu, et les déplacements varient encore fortement entre les deux maillages. Aucun résultat n’est ajouté à la 3D de production ni présenté comme une qualification de panneau Corten.

## Résultats

[Protocole fixé avant calcul](../mechanics/PRO73_PLATE_PILOT_PROTOCOL.md) : plaque pleine fictive 20 × 20 × 1 mm, faces latérales encastrées, E=210 000 MPa, ν=0, limite de plasticité 250 MPa, petites déformations. Pression sur la face supérieure puis déchargement complet. Les pressions de laboratoire ne sont pas du vent réglementaire. Les modèles de coques de production restent inchangés.

| Pression | Éléments | Flèche centrale CalculiX sous charge | Résidu CalculiX après décharge | Constat commun aux deux solveurs |
|---|---:|---:|---:|---|
| 0,2 MPa | 32 | −0,001840156 mm | ≈0 | Retour élastique |
| 0,2 MPa | 256 | −0,002340906 mm | ≈0 | Retour élastique |
| 4 MPa | 32 | −0,036803120 mm | ≈0 | Résidu attendu absent : critère refusé |
| 4 MPa | 256 | −0,047787420 mm | −0,000969302 mm | Petit résidu permanent calculé |

Au dernier cas, Aster donne −0,0477874235 mm sous charge et −0,000969301878 mm après décharge. L’écart maximal entre solveurs sur les champs médians de tous les cas est inférieur à **0,000023 %**, selon la normalisation du protocole. Cet accord valide la cohérence des échanges sur ces essais ; les formulations utilisent la même famille d’éléments solides quadratiques à intégration complète et peuvent partager une erreur de discrétisation.

La flèche centrale varie de **21,39 %** à faible charge et **22,99 %** à forte charge entre 32 et 256 éléments, normalisée par la valeur fine. Le résidu passe de pratiquement zéro à environ **0,97 µm**. Ce pilote ne démontre donc pas la convergence. Il ne faut ni augmenter discrètement la pression du cas grossier ni relâcher les seuils pour le faire passer.

Sur tous les incréments, l’erreur normalisée maximale de force est 1,05×10⁻⁷ ; celle de moment est 5,64×10⁻¹¹. Les coordonnées des sondes sont vérifiées à la lecture Aster. Les charges appliquées aux nœuds d’appui sont soustraites des sorties RF CalculiX avant le bilan des réactions.

## Corrections vérifiées

- Format ASTER : respect de la limite de 80 colonnes par ligne de connectivité.
- Permutation explicite des milieux d’arêtes HEXA20/C3D20, vérifiée sur leurs positions physiques.
- Export des tables depuis le répertoire temporaire Aster par unités 80/81 déclarées.
- Lecture des identifiants numériques réellement émis par Aster, avec contrôle des coordonnées et refus des tableaux incomplets, doublons et valeurs non finies.
- Reprise contrôlée : empreintes de toutes les entrées vérifiées, résultats déjà exécutés relus, résumés précédents archivés sans écrasement ; arrêt au premier échec conservé. Un calcul précédemment échoué n’est pas automatiquement relancé.

Les trois premiers essais de préparation échoués sont conservés. Le troisième Aster a terminé son calcul mais les tables n’étaient pas récupérées : il reste classé inutilisable. Au total, **14 exécutions tentées**, dont 11 utilisables, **89,85 s** cumulées conteneurs compris. La campagne finale comporte 8 calculs en **73,68 s**. Les corrections du lecteur réutilisent les deux sorties disponibles, sans recalcul. Ces durées ne comprennent pas le temps de développement.

**53 tests ciblés réussis, 1 intégration explicitement sautée**, sur l’hôte et dans le conteneur Python 3.12 existant avec sources en lecture seule. Ils couvrent notamment la topologie, la quadrature indépendante des charges, les bilans avec charges sur appuis, le format réel Aster et les erreurs de reprise. Pas de nouvelle campagne historique ni de modification de l’installation utilisateur.

[Preuves et empreintes](../verification/pro73-plate-pilot-2026-09-25/verification.json), [résumé final](../verification/pro73-plate-pilot-2026-09-25/summary.json). Les phases, topologies et échecs de préparation sont versionnés ; les sorties brutes volumineuses restent dans `artifacts/pro73-plate-pilot-*`. Les sources initiales sont conservées avec les empreintes de préparation ; le lecteur final possède sa propre empreinte.

## Suite bornée et modèles prévus

1. **Sol high** : fixer avant calcul un troisième niveau et un budget, mesurer la sensibilité au maillage et extraire les contraintes/plasticité avant toute conclusion sur le résidu. Examiner le verrouillage possible de l’intégration complète ; ne pas extrapoler depuis les deux maillages actuels.
2. **Sol high** : vérifier les grandes rotations pour les panneaux concernés, puis les ajourages et les appuis compatibles. Matière réelle et montage restent des données métier à obtenir.
3. **Sol medium**, après le contrat vérifié : relier les états sous charge/après décharge à la 3D, avec unités, amplification et statut visibles. Aucun résidu synthétisé à partir d’un calcul linéaire.

Aucune escalade Astra nécessaire pour ces corrections localisées. Aucun routage automatique de modèle ni coût en tokens n’est déclaré. La convergence, la qualification physique, la recette native et les vérifications ARM restent ouvertes.
