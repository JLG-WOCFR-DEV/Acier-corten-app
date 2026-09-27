# PRO93 — sondes sur les faces réellement visibles

27 septembre 2026. Correction du parcours d’inspection 3D, lot PRO-3.3.

Le raycaster Three.js renvoyait la première intersection sans tenir compte de la coupe appliquée par le rendu GPU. Une face +Z masquée pouvait donc fournir la valeur de contrainte à la place de la face −Z visible. Un test avec les géométries du produit et un vrai Raycaster reproduit ce défaut avant correction : z = +1 au lieu de −1 ([échec conservé](../verification/pro93-probes/before.log)).

La sélection filtre désormais les intersections avec le même plan que le rendu. Le clic recalcule la sonde à sa propre position au lieu de mémoriser un ancien survol. Les glissements, annulations et interactions de plusieurs pointeurs ne créent pas de lecture persistante. Quitter la vue annule le survol programmé. Changer le résultat, la coupe ou l’amplification efface la sonde précédente ; un bouton permet aussi de l’effacer. La lecture persistante est explicitement nommée « Sonde mémorisée ».

## Validation

- **83 tests frontend réussis** : trois nouveaux tests couvrent la coupe réelle du raycaster avec interpolation de la face arrière (1,8 MPa), les gestes de clic et les plans X/Y/Z aux bornes amplifiées. Ils ne constituent pas un test de rendu GPU.
- TypeScript, Vite et construction Linux Tauri réussis. Avertissement de taille du paquet JavaScript conservé ; aucune dépendance ajoutée.
- Installation `release-eee992e487434fc7`, version précédente `release-94db0bdbc4cf475c` conservée. Reçu de compilation vérifié, inventaire des **86 fichiers worker** identique aux sources, diagnostic du worker installé réussi. Aucun solveur lancé.
- Le navigateur de recette affiche le repli « La vue 3D nécessite WebGL 2 ». Masse et poids restent visibles, bouton d’effacement désactivé sans sonde. [Capture](../verification/pro93-probes/webgl-unavailable.png) et [arbre accessible](../verification/pro93-probes/browser.txt) conservés. Le clic sur une surface rendue n’a donc pas pu être recetté dans ce navigateur.

Les preuves sont dans [pro93-probes](../verification/pro93-probes/manifest.json). Le worker installé inclut également le module expérimental PRO92 déjà commité ; ses limites et son absence d’intégration de plasticité dans l’interface sont inchangées. Aucun changement d’unités, de formulation ou de seuil scientifique.

## Recette GPU restante

Lancer le serveur de développement et ouvrir `/tests/probe3d.fixture.html` sur un navigateur avec WebGL 2. La fixture utilise le vrai composant Plate3D et un champ explicitement synthétique ; aucun calcul mécanique n’y est exécuté.

1. Vue Face +Z : cliquer dans le métal sans survol préalable et lire 80 MPa sur +Z.
2. Ouvrir les commandes de coupe, choisir Z à mi-épaisseur : la sonde précédente disparaît ; cliquer dans le métal et lire 20 MPa sur −Z.
3. Glisser pour tourner, y compris aller-retour : aucune nouvelle sonde persistante. Vérifier aussi une annulation tactile.
4. Effacer la sonde, puis modifier coupe/amplification et résultat synthétique : aucune ancienne lecture conservée. Le second résultat comporte 40 MPa sur +Z et 10 MPa sur −Z.
5. Sur un vrai résultat ajouré installé, vérifier le vide et les chants : aucune contrainte de face inventée. Recetter aussi la comparaison de deux vues.

La recette graphique native complète, l’accessibilité réelle et la convergence du pli permanent restent ouvertes. Ce lot ne clôt pas la livraison professionnelle. Aucune exécution Grok ni escalade Astra revendiquée ; modèle effectif et tokens non mesurés.
