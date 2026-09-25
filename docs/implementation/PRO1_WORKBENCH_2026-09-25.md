# PRO-1 — atelier visible et commandes contextuelles

L’atelier donne désormais la priorité au panneau. Auparavant, à 1366 × 768, le haut de la scène 3D se trouvait à **820,76 px**, sur une page de **1721 px**. Dans la vue vérifiée après correction, il commence à **334,19 px** ; la scène mesure **270,15 px** de haut et sa légende se termine à **680 px**, sur une page de **768 px**.

À **1024 × 768**, la scène commence à **392,26 px**, mesure **212,07 px**, et la légende reste à **680 px**. Les inspecteurs défilent séparément. En géométrie, le dessin et ses métriques restent visibles ; les métriques se terminent à **722 px**.

Les réglages de vectorisation ont disparu des sources SVG et de l’étape Résultats. Les poignées de correction apparaissent uniquement lorsque l’outil est ouvert. La sélection de calcul, la masse, le poids de référence et l’épaisseur sont regroupés dans l’inspecteur de gauche. Les alertes mécaniques essentielles restent visibles et leurs explications sont repliables.

L’en-tête ne répète plus Nouveau/Bibliothèque. Outils & commandes regroupe le journal et les actions secondaires. La palette utilise un dialogue modal ; Shift+Tab depuis la recherche va à Fermer, Tab revient à la recherche, Escape ferme puis restitue le focus à Outils & commandes. Les séparateurs sont utilisables avec les flèches ; le contrôle testé est passé de 270 à 286 px puis revenu à 270 px. Les deux largeurs sont maintenant bornées ensemble, y compris à la relecture des préférences.

## Preuves et limites

- **42 tests frontend réussis** ; TypeScript et Vite réussis. Le test supplémentaire vérifie que deux inspecteurs élargis ne suppriment pas la largeur minimale du panneau après réduction de fenêtre.
- Captures navigateur : [avant](../product/workbench-2026-09-25/01-before-results.png), [résultats après](../product/workbench-2026-09-25/02-after-results.png), [géométrie après](../product/workbench-2026-09-25/03-after-geometry.png), [1024 px](../product/workbench-2026-09-25/04-results-1024.png).
- Les quatre contrastes insuffisants détectés dans la vue de résultats (résumés et indicateur d’état) ont été ramenés à la couleur de texte secondaire. Les couples sémantiques sont mesurés dans le manifeste. Cela ne couvre pas tous les écrans ni tous les états.
- Le dialogue modal, Tab/Shift+Tab/Escape, le retour du focus et le redimensionnement clavier ont été actionnés dans le navigateur.
- Aucun solveur ni code Python modifié dans cette tranche : pas de campagne numérique relancée.
- Avertissement Vite conservé : module 3D de 612,04 kB avant gzip. Ce n’est pas une mesure de performance utilisateur.
- La recette native, le zoom texte réel 200 %, le parcours raster et les états de panne restent à vérifier. PRO-1 n’est pas déclaré intégralement terminé.

## État

| Tâche | État |
|---|---|
| PRO-1.1 Direction | Documentée dans [DIRECTION_ATELIER.md](../product/DIRECTION_ATELIER.md) |
| PRO-1.2 Tokens / contraste | Fondations présentes ; migration et audit de tous les écrans restants |
| PRO-1.3 Navigation | Implémentée et vérifiée dans le navigateur |
| PRO-1.4 Panneau prioritaire | Vérifié aux deux dimensions demandées dans le navigateur ; recette native restante |
| PRO-1.5 Paramètres pertinents | Implémentés ; SVG et résultats vérifiés ; raster restant |
| PRO-1.6 Accessibilité | Dialogue et clavier améliorés et vérifiés ; zoom et recette élargie restants |

L’affectation prévue demeure LM pour les styles et branchements, SM pour disposition/recette/accessibilité. Aucun changement automatique de modèle n’est revendiqué ; les mesures de modèle/effort réels restent indisponibles dans le journal.
