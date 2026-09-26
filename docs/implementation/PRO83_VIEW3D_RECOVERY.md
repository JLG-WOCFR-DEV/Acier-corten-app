# PRO83 — panne de rendu contenue et commandes 3D accessibles

26 septembre 2026. Correction locale Codex, sans appel Grok ni calcul mécanique.
PRO82 reste réservé à la délégation, en attente de l'autorisation d'envoi à xAI.

## Défauts reproduits

Dans le serveur de développement conservé sur le port 5191, ouvrir le projet
de démonstration aboutissait à une page vide : le chargement différé de
`Plate3D.tsx` échouait. La console donne `Failed to fetch dynamically imported
module`. `Suspense` traite l'attente, mais pas cette erreur ; aucune frontière
d'erreur ne protégeait le reste de l'application. La cause du refus de module
de ce serveur n'est pas établie. La compilation fraîche sert correctement le
rendu 3D, ce qui distingue cette panne de chargement d'un défaut du solveur.

À 320 pixels CSS, les commandes de zoom sortaient du conteneur 3D et étaient
coupées par son débordement masqué. Les autres commandes et la bibliothèque
se repliaient ; aucun nouveau dessin ou calcul n'était nécessaire.

## Correction

`View3DBoundary` contient les erreurs de chargement et de rendu React dans
chaque vue : atelier, étude Ramures, comparaison A/B. Les tableaux et la
navigation restent montés. Un message annonce l'indisponibilité ; le bouton
revient au dessin 2D, à l'atelier ou au tableau des variantes selon le contexte.
La cause est conservée dans le journal graphique. Aucun rechargement global
ou recalcul automatique. Les erreurs WebGL déjà gérées dans Plate3D conservent
leur traitement.

Le groupe de commandes d'orientation et de zoom autorise maintenant le retour
à la ligne. À 320 pixels, les boutons +/− restent dans la zone visible.

## Validation et preuves

- 78 tests frontend existants réussis ; TypeScript, Vite et Tauri compilés.
- Même panne réelle du module après correction : message local, résultats
  toujours présents, retour 2D activé au clavier avec la même révision.
- Fixture `/tests/view3dFailure.fixture.html` : nom modifié, rejet du module,
  retour 2D, exception de rendu, puis vue valide. Nom et résultats conservés ;
  les deux erreurs sont dans le journal. Aucun worker invoqué. Cette recette
  navigateur est distincte de `npm test`, qui ne lance pas les fixtures.
- Version compilée sur localhost:5193 : canvas 3D présent, aucune alerte,
  contraintes et déformée réelle ×1 affichées à 640 pixels.
- À 320 pixels après correction : largeur utile et largeur défilante 305 px,
  aucun bouton/input/select hors largeur ; bouton Zoom avant activé par Entrée.
- Capture avant/après, arbres accessibles, console et reçus dans
  `docs/verification/pro83-view3d-failure/`.

Pour reproduire la fixture, lancer Vite depuis `desktop`, ouvrir son URL,
saisir un nom différent, activer successivement les deux simulations, puis
une vue valide et « Lire le journal ». Les contrôles, le nom et la masse témoin
doivent rester visibles ; les erreurs doivent être annoncées localement.

Limites : erreurs simulées testées dans la fixture et erreur d'import réelle
dans l'atelier ; pas de panne injectée dans chaque vue A/B ou Ramures. La
recette graphique Tauri reste ouverte. Les raccourcis de zoom navigateur ne
modifient pas les métriques de cet outil : les contrôles de largeur ne sont
donc pas présentés comme une recette du zoom 200 %. Aucun travail Mac.

## Installation Linux

Version installée : `release-1add86a3f0e84853` ; précédente conservée : `release-489a1093975745d7`.
Reçu de construction et 80 fichiers worker vérifiés.
Ces vérifications ne remplacent pas la recette graphique native.
