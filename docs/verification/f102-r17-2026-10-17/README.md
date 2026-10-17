# F1.02 / R17-1 — Plans découpés lisibles à côté de la 3D

Le 17 octobre, l’utilisateur demande de voir les plans 2D avec leurs découpes à côté de la 3D et signale un affichage trop petit, semblant vu de côté. Correction locale préparée ; observation du nouveau build natif encore attendue. Aucun push supplémentaire.

## Comportement corrigé

- L’établi réserve deux colonnes égales au **plan 2D · découpe** et à la 3D. La hauteur du plan suit l’espace disponible, en conservant les proportions et les outils de zoom/mesure. Les vues s’empilent lorsque la colonne de travail est étroite.
- Le mode 3D détaillé conserve le plan à gauche. Chaque sélection de panneau conserve son propre SVG analysé, avec les évidements ; pour un résultat mécanique, le plan vient du même maillage enregistré que la 3D.
- L’aperçu ouvre de face, avec **Face**, **Perspective** et **Recentrer**. Son cadrage utilise les huit coins de l’assemblage et le rapport de la zone réellement disponible ; un redimensionnement recadre la vue initiale, sans annuler une orientation manuelle.
- Le dialogue de placement agrandit les deux vues à largeur égale. Les cotes et commandes passent sous les aperçus et restent applicables.

## Vérifications locales

Le [relevé des contrôles](checks.json) conserve les résultats. La régression caméra échouait avec la formule antérieure : `preview too small: 1 plates, aspect 0.3, front`. Elle passe avec le nouveau cadrage, en Face et Perspective, pour 1/3 panneaux et quatre rapports largeur/hauteur. Les 430 tests Node passent ; après l’ajustement final du conteneur 2D, les 21 tests ciblés du dessin, des coordonnées et des caméras passent. Les deux tests du plan de résultat passent aussi : anneaux extérieurs/intérieurs du maillage conservés, géométrie non liée refusée si le maillage manque.

`npm run build`, `npm run check:bundle`, `npm run format:check`, `npm run lint` (13 avertissements préexistants, aucune erreur), `bash scripts/lint-python.sh` et la vérification TypeScript de la fixture passent. Le bundle est de 1 765,3 Kio pour un budget de 1 850 Kio. Aucun workflow, job ou matrice n’est modifié.

La fixture [pairedViews](../../../desktop/tests/pairedViews.fixture.py) crée trois panneaux avec des évidements différents via le vrai moteur, dans un répertoire temporaire automatiquement supprimé. Le [contrôle navigateur](../../../desktop/tests/pairedViews.browser.mjs) conserve 20 vérifications à chacune des largeurs 1 920, 800 et 520 px : même découpe après changement de panneau, plan présent en mode 3D détaillé, colonnes égales ou empilement, orientation de face et absence de débordement. Voir les [résultats structurés](browser-checks.json).

La [capture navigateur](paired-views-browser.jpg) montre le plan du panneau 3 avec deux évidements. **WebGL est désactivé dans ce navigateur** : elle prouve la disposition et le plan découpé, pas un rendu GPU réussi. L’analyse native complète, les couleurs réelles de la 3D et le crash WebKit/NVIDIA du 16 octobre ne sont pas validés par ce contrôle.

## Build natif prêt pour la nouvelle observation

`bash scripts/build-desktop.sh` passe. Empreinte du binaire : `fa72d15723d146bdbab294d93c0f48dbafecad6ad893e208dad6166fa43b72e2`. Son [reçu](native-receipt.json) contient 252 entrées ; la vérification binaire/sources passe, `native_ui_tested` reste `false`.

Relancer avec `bash scripts/start-desktop.sh`, reprendre une copie d’exercice analysée, puis vérifier les trois plans, la vue de face/Perspective, le bouton Recentrer et une fenêtre étroite. Vérifier aussi le dialogue de placement. Les lignes F1.01 et les dix tâches A4/D5 gardent leur porte native ; aucune tâche n’est promue à `verified` par cette correction locale.

## Rejouer les contrôles sans CI supplémentaire

```bash
.venv/bin/python desktop/tests/pairedViews.fixture.py
cd desktop
node --test tests/platesPreview.test.mjs tests/drawingTools.test.mjs tests/panelCoordinates.test.mjs tests/inspection.test.mjs
npm run dev
```

Ouvrir `/tests/pairedViews.fixture.html` sur le serveur local puis « Vérifier les vues côte à côte ». Pour contrôler la fixture TypeScript :

```bash
npx tsc --ignoreConfig --noEmit --allowJs --jsx react-jsx --module esnext --moduleResolution bundler --target es2022 --skipLibCheck --esModuleInterop --resolveJsonModule --allowImportingTsExtensions --types vite/client tests/pairedViews.fixture.tsx
```
