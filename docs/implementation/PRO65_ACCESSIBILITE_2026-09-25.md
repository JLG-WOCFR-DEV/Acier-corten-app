# Bibliothèque et clavier — audit ciblé et corrections

Audit réalisé avec Product Design · audit sur l’aperçu navigateur courant, puis corrections dans les composants existants. Aucun changement de données mécaniques ou lancement de solveur.

## 1. Découvrir les motifs — amélioré

À 1366 × 768, deux notices de démonstration et les explications de matière repoussaient les silhouettes sous le bas de la fenêtre. Elles sont maintenant regroupées dans des rubriques repliables. L’épaisseur, la densité, les filtres et les limites de l’aperçu navigateur restent directement visibles. Les quatre premières silhouettes sont entièrement visibles dès l’arrivée.

![Bibliothèque avant](../verification/local-evidence/pro65-accessibility-2026-09-25/01-library-before.png)

![Bibliothèque après](../verification/local-evidence/pro65-accessibility-2026-09-25/04-library-after.png)

## 2. Examiner un motif — focus corrigé

L’ouverture du détail place désormais le focus sur son titre. Tab atteint le bouton de fermeture ; Entrée ferme le détail et restitue le focus à la vignette d’origine. Cela rend aussi le détail visible lorsqu’il passe au-dessus de la grille en fenêtre étroite. L’épaisseur 1 mm affiche environ 4 kg pour Ramures ; cette saisie est conservée après une consultation 3D indépendante.

![Détail et focus](../verification/local-evidence/pro65-accessibility-2026-09-25/05-detail-after.png)

![Détail en fenêtre étroite](../verification/local-evidence/pro65-accessibility-2026-09-25/07-detail-narrow-after.png)

## 3. Consulter l’étude 3D puis revenir — blocage clavier corrigé

Avant correction, le focus retombait sur le document. `Ctrl+K` ouvrait en outre la palette de l’atelier masqué : un dialogue modal invisible rendait le reste de la page inerte. La capture restait visuellement normale ; l’arbre d’accessibilité vide et le dialogue ouvert sous un ancêtre masqué prouvaient le blocage.

L’atelier cesse désormais d’écouter ses raccourcis lorsqu’il est masqué. Contrôle réel après correction : `Ctrl+K` et `Alt+D` ne créent ni dialogue ni journal dans l’étude ; le bouton Retour garde le focus. Entrée revient au bouton d’ouverture de l’étude. `Ctrl+K` fonctionne de nouveau dans l’atelier et Échap ferme normalement sa palette. L’état du projet reste monté et conservé.

![Entrée dans l’étude conservée](../verification/local-evidence/pro65-accessibility-2026-09-25/08-study-after.png)

Cette capture montre le haut de la vue, pas le panneau 3D complet : l’étude indépendante demande encore du défilement pour voir simultanément sa géométrie et sa légende. La correction de focus ne résout pas cette limite de mise en page.

## 4. Réduire la fenêtre — réagencement vérifié, zoom non attesté

La bibliothèque ne présente aucun débordement horizontal observé à 683 × 384 et 320 × 568. À petite largeur, les cartes passent sur une colonne. Les captures en 683 × 384 montrent l’en-tête puis le détail accessible avec défilement vertical.

![Bibliothèque étroite après](../verification/local-evidence/pro65-accessibility-2026-09-25/06-library-narrow-after.png)

Le raccourci de zoom du navigateur intégré n’a pas changé sa taille CSS : **zoom texte 200 % non vérifié**. Une fenêtre réduite ne prouve pas ce critère. Aucun lecteur d’écran ni parcours natif Tauri n’a été testé ; aucune conformité complète d’accessibilité n’est revendiquée.

## Validation et suite

Installation locale terminée : **release-8573077de472408f**, précédente `release-27a06bf60827428a` conservée. Manifeste contrôlé et 72 fichiers worker identiques aux sources. [Preuve de livraison](../verification/local-evidence/pro65-accessibility-2026-09-25/verification.json).

67 tests frontend réussis ; TypeScript/Vite et binaire Linux reconstruits. Les changements de focus et le blocage des raccourcis sont vérifiés par interactions réelles, pas par instantanés de code. [Preuves du focus et du réagencement](../verification/local-evidence/pro65-accessibility-2026-09-25/interaction-proof.json), [preuve des raccourcis](../verification/local-evidence/pro65-accessibility-2026-09-25/shortcut-proof.json). Journaux et captures dans le même dossier.

Suite : recette native, vrai zoom texte 200 %, puis adaptation de la consultation 3D pour garder panneau et légende visibles ensemble. PRO-1.6 reste partiel.

Plan IA : Sol `medium`, aucune escalade Astra ni agent parallèle. Modèle/effort effectifs et tokens non mesurés pour cette tâche.
