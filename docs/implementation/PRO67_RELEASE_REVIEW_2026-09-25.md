# Bilan du lot avant publication Git

Ce lot rassemble les améliorations développées depuis `0547aac`. Il conserve les limites du prototype ; les essais logiciels ne constituent pas une qualification métier.

## Comportements présents

- Catalogue commun de **27 entrées**, dont **12 motifs originaux atelier**, ressources embarquées et sélection sans sélecteur de source. Création/réouverture vérifiées par le worker installé ; interaction native complète encore à recetter.
- Bibliothèque visuelle, filtres, masse selon épaisseur/densité, paramètres contextuels et navigation clavier corrigée.
- Vue 3D des contraintes et déplacements réels, déformation ×1/amplifiée explicite, appuis et charges ; consultation indépendante Ramures avec panneau et légende simultanément visibles aux deux formats de bureau testés.
- Copies de saisie récupérables, noms/historique des lots d’épaisseurs, dossier de revue autonome, sauvegarde/restauration ZIP et installations versionnées avec retour explicite.
- Diagnostics de maillage et solveurs, localisation des triangles refusés, simplification réversible ; politique de champ de taille et raffinement Code_Aster renforcé explicitement sélectionnés.

## Bug corrigé pendant la revue

Le résumé d’un lot comparait matériau, charges, appuis, maillage et ressources, mais omettait `aster_postprocessing`. Un changement `auto → force` ou `force → auto` pouvait conserver le badge « configuration courante » d’un ancien lot.

Deux tests échouent avant correction et réussissent après. Le contrôle inclut désormais ce réglage, avec `auto` comme valeur historique lorsqu’il est absent. Le lot et ses résultats restent intacts ; revenir au réglage initial rétablit la correspondance. Aucun seuil ni jeu de commandes solveur n’est modifié.

## Validation

| Vérification | Résultat |
|---|---|
| Python hors Docker et campagnes longues | **383 réussis, 1 ignoré, 11 désélectionnés** |
| Raffinement et variantes ciblés | **42 réussis, 1 désélectionné** |
| Dernière suite frontend | **67 réussis** |
| Tests Rust de l’enveloppe native | **5 réussis** |
| Catalogue embarqué vs sources | Aucune différence |
| TypeScript/Vite et Tauri | Construction réussie |
| Recherche ciblée de clés privées/tokens à publier | Aucun motif détecté ; pas un audit complet de sécurité |

La commande Python est `python -m pytest`. Aucune campagne solveur relancée pour la revue. L’installation locale `release-f9f078b97ad34bb5` inclut la correction, avec version précédente conservée. Son intégrité est vérifiée et ses 72 fichiers worker concordent avec les sources. Les [résultats et empreintes des journaux](../verification/release-review-2026-09-25/verification.json) complètent les [preuves légères](../verification/README.md).

## Limites et reprise économique

1. **Sol medium — recette native :** bibliothèque → copie → analyse → sauvegarde → réouverture, dès qu’une fenêtre native peut être pilotée ou testée par l’utilisateur. Dialogues et vrai zoom texte 200 % restent non recettés ; compilation et worker ne les prouvent pas.
2. **Sol high — Ramures :** préparer un cas réduit de conditionnement ou une comparaison indépendante. Le projet modifiable reste refusé au troisième niveau ; la consultation historique utilise une autre discrétisation vérifiée. Aucun rattachement artificiel ni relâchement de tolérance.
3. **Sol medium — produit :** poursuivre selon les dépendances de la [roadmap](../product/ROADMAP_PRO_2026-09-25.md). Parcours Mac ARM et SSH réel non livrés par ce lot.
4. **Sol high + ingénieur/atelier — physique :** montage réel, données matière, plasticité du panneau décoratif, fatigue et essais restent ouverts.
5. **Luna low — bilan :** tenir les fiches à partir des preuves. Astra seulement après un blocage réduit et documenté ; aucune escalade ici.

Les preuves volumineuses restent locales ; la [sélection publiée](../verification/README.md) précise ce qui est inclus. Modèle/effort effectifs et coût par tâche non mesurés : ces affectations sont un plan, pas un routage automatique.
