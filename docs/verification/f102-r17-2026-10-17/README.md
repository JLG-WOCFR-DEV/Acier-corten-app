# F1.02 / R17-1 — Plans découpés lisibles à côté de la 3D

Le 17 octobre, l’utilisateur demande de voir les plans 2D avec leurs découpes à côté de la 3D et signale un affichage trop petit, semblant vu de côté. Après correction locale et relance du build natif, il confirme la lisibilité du carré, la concordance des trois plans avec l’assemblage 3D et le cadrage en fenêtre étroite. Le mode 3D détaillé et le dialogue de placement restent à observer. Aucun push supplémentaire.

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

## Copies d’exercice prêtes dans Projets

Deux copies distinctes ont été créées le 17 octobre par le dispatcher existant, dans le stockage de projets local. Aucune copie préexistante n’est remplacée. Le [manifeste des exercices](native-exercises.json) conserve leurs chemins, configurations, révisions, métriques et empreintes des plans SVG.

- **RECETTE Codex - Carre evide 450 mm** : source du dépôt `examples/mechanical/elastic-limit-square.svg`, plaque de 900 × 1 800 × 3 mm, carré de 450 mm centré et évidé. Ajourage 12,5 %, un évidement, métal 1 417 500 mm².
- **RECETTE Codex - Triptyque decoupe** : trois panneaux de 900 × 1 800 × 3 mm, espacés de 30 mm. Un évidement rectangulaire, un triangulaire, puis deux rectangles ; ajourages respectifs de 37,037 %, 18,519 % et 30,864 %.

L’analyse est enregistrée et le chargement `view_3d` passe pour les quatre panneaux. Les surfaces et nombres d’évidements de ses polygones concordent avec le rapport de chaque plan 2D. `list_drafts` présente les deux copies comme prêtes, sans analyse à refaire. Ces vérifications backend ne prouvent pas l’ouverture dans Tauri ni la lisibilité du rendu GPU. Les copies sont rangées dans le stockage géré de la bibliothèque pour faciliter leur reprise ; leur création ne valide pas R16-1 ni le choix natif du dossier Documents.

Dans la fenêtre native, ouvrir **Bibliothèque → Vos projets**, puis **Reprendre** pour la copie souhaitée. Ne pas déclarer de relecture, accord ou transmission à partir de ces données préparées.

## Observation native du 17 octobre

Sur le build `fa72d157…43b72e2`, après reprise de **RECETTE Codex - Carre evide 450 mm** en vue **Dessin 2D**, l’utilisateur répond : **« Oui, les deux vues sont lisibles et la découpe est visible »**. Ce retour valide la lisibilité du plan évidé et de l’aperçu 3D côte à côte pour ce carré. Il ne confirme pas encore la valeur affichée de 12,5 %, les trois panneaux, les commandes Face/Perspective/Recentrer, la fenêtre étroite, le mode 3D détaillé ou le dialogue de placement. Aucune capture native n’est jointe à ce retour. Voir les [observations structurées](native-observations.json).

Après reprise de **RECETTE Codex - Triptyque decoupe**, l’utilisateur répond : **« Oui, les trois plans et la 3D correspondent »**. Le protocole demandait de sélectionner les panneaux 1, 2 et 3 : rectangle évidé, triangle évidé, puis deux rectangles évidés, avec les mêmes découpes dans l’assemblage 3D. R16-4b est observé conforme selon ce retour.

Pour **Face**, **Perspective**, la rotation manuelle suivie de **Recentrer**, puis la réduction de largeur de la fenêtre, il répond : **« Oui, cadrage et redimensionnement sont lisibles »**. Les dimensions exactes de la fenêtre et son facteur système ne sont pas fournis ; ce retour ne couvre pas la recette 4K/200 %. Aucune capture native n’est jointe.

Le mode 3D détaillé, le dialogue de placement et la valeur affichée de 12,5 % sont les contrôles suivants demandés. Le reçu de construction et le bilan `native_ui_tested: false` conservent leur portée de recette complète encore inachevée.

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
