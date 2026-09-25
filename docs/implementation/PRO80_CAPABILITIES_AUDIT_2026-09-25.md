# PRO80 — audit du parcours et correction du diagnostic d’environnement

Le panneau de capacités annonçait **« Gmsh indisponible · Docker indisponible » sans aucun résultat de diagnostic**, notamment dans le navigateur. Ce faux constat pouvait conduire à chercher une panne ou une installation manquante alors que les outils n’avaient pas été interrogés.

La correction distingue maintenant disponible, indisponible et non vérifié. Dans le navigateur, elle explique directement que les outils locaux ne peuvent pas être diagnostiqués. Dans le parcours natif, une actualisation retire l’ancien résultat pendant la vérification ; si elle échoue, aucun ancien état disponible n’est présenté comme nouveau. Les erreurs Docker, image et architecture gardent leurs causes et actions distinctes. Un résultat partiel laisse les outils manquants « Non vérifié ».

## Audit actuel, étapes et preuves

Audit borné avec le skill Product Design audit, sur le navigateur intégré et l’application servie à `127.0.0.1:5177`. Impeccable n’a pas été trouvé dans les emplacements locaux de skills consultés. Aucun nouveau design n’a été généré, aucun moteur de calcul relancé.

1. **Bibliothèque — découverte fonctionnelle.** Les douze motifs sont présents comme images, avec famille, dimensions, masse et distinction de l’import. Le détail reste consultable sans sélecteur de fichier. La création effective est réservée à l’application installée et n’est pas recettée dans ce parcours navigateur. La vue d’ambiance est explicitement schématique. L’image 01 conserve le détail initial de Frondes jumelles ; la capture suivante montre l’entrée de la collection.

![Bibliothèque, collection et réglages](../verification/pro80-workflow-2026-09-25/02-library-desktop.png)

2. **Projet de démonstration et résultats — lecture cohérente dans le périmètre observé.** Masse, poids et contraintes sont associés au calcul affiché. Le panneau expose le caractère isolé du calcul, la qualification non évaluée et l’absence de prédiction de pli permanent. La copie de récupération déjà présente a été conservée sans restauration ni suppression. Les résultats ont été chargés depuis la démonstration, sans nouveau calcul.

![Projet et résultats conservés](../verification/pro80-workflow-2026-09-25/03-results-before.png)

3. **Capacités — défaut confirmé, puis corrigé.** Avant correction, « à diagnostiquer » côtoyait deux indisponibilités affirmées. Après correction, le message expose la limite du navigateur et la marche à suivre. Le bouton fournit `aria-expanded`, conserve le focus et se replie avec Entrée. La présentation native regroupe désormais les quatre outils et leurs statuts dans des blocs lisibles, avec détails de diagnostic repliables ; cette présentation native n’a pas reçu de recette graphique durant ce lot.

![Diagnostic trompeur avant correction](../verification/pro80-workflow-2026-09-25/04-capabilities-before.png)

![Diagnostic explicite après correction](../verification/pro80-workflow-2026-09-25/05-capabilities-after.png)

## Accessibilité et limites de la preuve

Les captures et l’arbre d’accessibilité ont été inspectés pendant ce parcours. Ils ne prouvent pas une conformité générale ni un parcours au lecteur d’écran. Le test Entrée du panneau corrigé confirme sa fermeture, l’état replié et le maintien du focus sur son bouton.

La taille DOM mesurée était **986 × 1 250**, ratio de pixels 1,5. La demande d’un viewport 1366 × 768 n’a pas modifié cette mesure ; le nom de fichier « desktop » n’est donc pas une preuve de recette à 1366 × 768. Les raccourcis de zoom n’ont pas non plus changé la mesure : **le zoom 200 % n’est pas déclaré vérifié**. L’override temporaire a été réinitialisé. Les actions natives d’import, de création et d’actualisation du diagnostic restent à essayer dans la fenêtre Tauri réelle.

## Validation et livraison locale

**75 tests frontend réussis**, dont trois nouveaux tests sur les diagnostics absents/partiels, les causes d’indisponibilité et l’absence de motifs d’échec hérités. TypeScript, Vite et Tauri compilés. L’avertissement existant de taille du module 3D (>500 kB) demeure ; il ne concerne pas le diagnostic.

Version locale activée : **`release-7af5fcf0aa154df6`**. Les **80 fichiers worker** ont été vérifiés et les sources frontend correspondent au reçu du binaire construit. La précédente version est conservée par le mécanisme de releases. Ce contrôle d’intégrité ne vaut pas recette graphique native. Les modules mécaniques expérimentaux présents dans le worker ne sont pas activés implicitement dans l’interface.

[Preuves, empreintes et limites](../verification/pro80-workflow-2026-09-25/verification.json). Les journaux de tests et de compilation sont conservés dans le même dossier. Aucun changement des seuils, des données matière ou des résultats mécaniques.

## Suite prioritaire / effort IA

- **Sol medium :** recetter la fenêtre native installée (choix de motif sans dialogue, réouverture, diagnostic réel et panne contrôlée), puis les états natifs du panneau de capacités. Le navigateur ne remplace pas cette preuve.
- **Sol medium :** terminer la recette du zoom 200 % et du clavier sur une surface permettant effectivement ces réglages ; traiter les défauts observés ensemble.
- **Sol high :** poursuivre séparément la convergence du résidu permanent et les états 3D expérimentaux, sans annoncer une validation physique.

Aucune escalade Astra ni agent parallèle. Modèle/effort prévus consignés ; valeurs effectives et tokens non exposés, donc non renseignés. Ce lot avance PRO-4.3 et PRO-1.6 sans clore les portes de livraison du produit professionnel.
