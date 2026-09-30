# F09 — Vue 3D et thème

Date : 2026-09-30. Départ : `b9c1374`. Le fond, la grille et les barres suivent le thème. La palette de von Mises et celle du rapport à la limite restent les leurs. Un changement de thème ne reconstruit pas la scène.

## Ce qui est livré

L’orientation, le déplacement affiché et le champ forment trois groupes. L’amplification est nommée comme un multiplicateur du déplacement ; l’épaisseur reste réelle. La légende garde l’échelle scientifique, sans filtre qui inverserait la carte. Les chants, le vide, le métal nu et la face coupée disent qu’ils ne portent pas la carte de contraintes.

La clé de scène reste le chemin, l’instant de révision, le panneau et le calcul. Le thème n’y entre pas. La bascule met à jour la couleur de fond, la lumière d’ambiance et la grille ; la caméra, la coupe et la sonde restent en place. Sans WebGL, le message tient en une phrase et le retour ouvre le dessin 2D. Le papier du contour 2D n’est pas repris.

## Preuves

Page Vite de cette construction, Chromium 152, `127.0.0.1:4181`. 27 contrôles, 0 échec : `checks.json`. Aucune requête calculate, analyze ou view_3d.

Au chargement, le calcul affiché est `calculation-f622eb0a8ec3` (1 mm, 0,658747 mm). La légende va du bleu `rgb(36, 67, 162)` au rouge `rgb(169, 29, 57)`. Face +Z, face −Z et côté +X sélectionnent la vue. Le côté lit « Chant : aucune contrainte calculée ». Un clic dans le vide lit « Aucune face de métal visible ». La sonde au centre retient l’élément 674, face +Z. Après le passage en sombre, le même canevas, la même clé, le même déplacement 0,658747 mm et le même texte de sonde. Le filtre calculé du canevas est `none`. Le contraste du titre de légende dépasse 4,5:1 en clair et en sombre.

×1 affiche « Déplacement réel ×1 · épaisseur réelle ». L’examen passe à ×15, toujours avec l’épaisseur réelle. La coupe au plan Z = 1,676 mm rappelle que la face coupée n’est pas une contrainte calculée. Sans contexte WebGL, la phrase « La vue 3D nécessite WebGL 2 » s’affiche, puis « Revenir au dessin 2D » ouvre le contour.

Tests frontend : 123 réussis, 0 échec, dont les 4 contrôles de `view3dChrome.test.mjs`. TypeScript réussi. Construction Vite réussie. La feuille `main-poXL652A.css` (104 279 octets) compte une fois `81.25%`. Elle n’a ni Geist, ni preflight, ni `@layer base`. Elle contient `@layer properties` et 18 occurrences de `--primary`. La feuille sonde reste `probe-Dd5wU4aY.css`.

Captures : `vue-clair-1280x720.png`, `vue-sombre-1280x720.png`, `face-plus-z-1280x720.png`, `amplification-1280x720.png`, `coupe-1280x720.png`, `vue-courte-1280x560.png`, `vue-etroite-390x844.png`, `webgl-absent-1280x720.png`, `retour-2d-1280x720.png`.

## Limites

Effort, jetons et durées non mesurés. La fenêtre installée n’a pas été ouverte, le binaire debug n’a pas été reconstruit, et `release-58ba79ab89a0432c` n’a pas été remplacée. Aucun solveur. La comparaison numérique est celle de la page Vite, pas une capture de la fenêtre installée. Le papier du dessin 2D reste clair. F10 non commencé. Mac exclu. `ETAT_LIVRAISON.md` non mis à jour.
