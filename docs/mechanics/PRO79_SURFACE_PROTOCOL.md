# PRO79 — préparer les déplacements complets pour la consultation 3D

Protocole fixé avant calcul, 25 septembre 2026. Travail prévu Sol high pour le contrat ; modèle/effort effectifs non exposés. Aucun appel Astra.

Reprendre exactement le cas PRO78, son maillage de 1 176 C3D20 et ses 80 incréments de pas maximal 0,025. Ajouter uniquement un groupe ALLNODES et une sortie `*NODE PRINT, NSET=ALLNODES, GLOBAL=YES, FREQUENCY=1 / U` à chaque étape. Aucun changement de matériau, appuis, charges, convergence ou ressources. Référence : [manuel CalculiX 2.20](https://www.dhondt.de/ccx_2.20.pdf), NODE PRINT. La fréquence est commune aux sorties ; elle reste à 1.

Budget : **un seul calcul**, 2 CPU, 3 Gio, 360 s, même image que PRO78. Aucun redémarrage automatique. Entrées et sorties de référence contrôlées par SHA-256 avant utilisation.

Acceptation de l'extraction :

- Trois composantes finies pour chaque nœud et chaque instant effectivement produit ; aucun doublon, manque, nœud ou instant inattendu.
- Instants identiques aux sondes et champs WATCH ; charge et décharge complètes.
- Déplacement Z de chaque sonde identique à sa nouvelle sortie ALLNODES, à 1e-12 mm près ; appuis fixes à 1e-12 mm près.
- Historique des sondes et réactions, ainsi que champs WATCH, identiques à PRO78 à la précision imprimée. Cette vérification prouve seulement que l'instrumentation n'a pas changé le résultat.
- Bilans des forces et moments ≤ 1 % à tous les incréments.
- Surface fermée issue des faces extérieures des C3D20 : tous les nœuds de milieu d'arête conservés, aucun nœud inventé ; triangulation facettisée explicitement différente d'une interpolation quadratique exacte. Tests de volume orienté, surface totale, arêtes partagées et absence de faces intérieures.
- Contrat JSON séparé `ExperimentalSolidSurface`, unités mm, états aux instants réellement calculés 1 et 2, déplacements XYZ non amplifiés, provenance des bruts. Les contraintes WATCH ne sont ni lissées ni extrapolées vers les nœuds de surface.

La réussite de ce lot signifie **extraction complète et compatible**, pas convergence mécanique. Statut spatial `not_converged`, qualification `not_evaluated`. Pas d'installation dans la galerie des études vérifiées ni de rattachement à un projet utilisateur. La vue de pli permanent destinée au produit reste conditionnée à la vérification mécanique de PRO-6.4.

## Résultat de la campagne

Un calcul terminé en 232,71 s ; 80 champs complets de 5 865 nœuds. Sorties historiques identiques à PRO78 à la précision imprimée ; bilans satisfaits. Export de deux états, 2 186 nœuds de surface et 4 368 triangles. Statut `complete_compatible`, convergence spatiale toujours `not_converged`. [Bilan détaillé](../implementation/PRO79_SOLID_SURFACE_2026-09-25.md).
