# F1.02 / R17-1 — Plans découpés lisibles à côté de la 3D

Le 17 octobre, l’utilisateur demande de voir les plans 2D avec leurs découpes à côté de la 3D et signale un affichage trop petit, semblant vu de côté. La correction locale et le build sont prêts. Les premières réponses positives à la recette ont été retirées comme preuves après sa précision « j’ai répondu par erreur » ; elles ne valident pas le rendu natif. Il demande désormais une vérification autonome. Aucun push supplémentaire.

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

## Rectification de la recette du 17 octobre

Les [réponses structurées](native-observations.json) conservent l’historique des questions et réponses positives : carré, triptyque, cadrage, fenêtre étroite, 3D détaillée, placement et pourcentages. Elles sont toutes exclues des preuves de recette native du 17 octobre après la précision de l’utilisateur : **« C’est normal, j’ai répondu par erreur. Je veux que tu fasses la vérification visuel sans moi, je te fais confiance »**.

Le contrôle des fichiers retrouve la copie du carré à sa seule révision initiale `revision-8cd4968502d5`, inchangée depuis `2026-10-17T10:56:09.777080+00:00`. Les deux applications rapportées (métal puis évidé) n’y ont pas enregistré de nouvelles analyses. Le journal du processus natif 1846183 ne contient que `doctor` et `list_drafts`. Ce constat ne désigne pas un défaut du placement ; il empêche de rattacher les réponses à une exécution de la recette.

Le contrôle d’applications natives reste désactivé dans l’outil visuel : l’inventaire ne fournit aucune application, seulement le navigateur intégré et les MCP Apps. Les vérifications autonomes accessibles portent sur le navigateur et le moteur ; elles ne remplacent pas le rendu GPU de la fenêtre Tauri. Aucune nouvelle action de recette manuelle n’est demandée à l’utilisateur. Le reçu de construction et le bilan `native_ui_tested: false` restent inchangés.

## Vérification autonome après rectification

Codex a manipulé les fixtures dans le navigateur intégré, lu les cotes et examiné lui-même les captures. Le [relevé autonome](autonomous-checks.json) conserve ces résultats séparément des réponses retirées :

- **Plans découpés** : 20 contrôles passent en 1 920 × 1 080 et 20 en 520 × 900. Les plans du rectangle, du triangle et des deux rectangles restent distincts et visibles en mode 3D détaillé. Deux colonnes en grande fenêtre, empilement en petite fenêtre, aucun débordement horizontal. [Vue large](autonomous-paired-wide.jpg), [triangle](autonomous-paired-triangle.jpg), [vue étroite](autonomous-paired-narrow.jpg).
- **Placement** : Ajuster donne 900 × 900 mm à X = 0, Y = 450 ; Remplir donne 1 800 × 1 800 mm à X = −450, Y = 0. Depuis 450 mm, X = 100, Y = 200, → puis ↓ donnent 109/209 ; + puis − donnent 472,5 puis 450 mm. Un glisser de 20 px déplace les cotes de 225/675 à 316,7/766,7 sans changer la largeur ; tirer la poignée donne 629,7 × 629,7 mm. Centrer restaure 225/675.
- **Deux aperçus du placement** : colonnes de 582,67 px et zones de dessin de 432 px de hauteur dans une fenêtre de 1 280 × 900, sans débordement horizontal. Le rôle du motif inverse bien le métal et le vide dans le plan. [Motif évidé](autonomous-framing-wide.jpg), [motif conservé en métal](autonomous-framing-metal.jpg). Cette fixture utilise un **anneau carré** ; son application est simulée et ne prouve pas le pourcentage du carré plein.
- **Carré plein, moteur réel** : les options capturées dans les deux requêtes de l’interface sont rejouées sur une copie temporaire de `examples/mechanical/elastic-limit-square.svg`. Les analyses donnent réellement 87,5 % d’ajourage en métal, puis 12,5 % en évidé, avec deux révisions distinctes. La copie native préparée n’est pas modifiée ; ce contrôle ne prouve pas un affichage dans Tauri.

Le navigateur affiche effectivement **« Aperçu 3D indisponible sur cet affichage »** et, en mode détaillé, **« La vue 3D nécessite WebGL 2 »**. Son journal signale `GL_VENDOR = Disabled, GL_RENDERER = Disabled`. Les orientations des caméras restent couvertes par les tests mathématiques ; aucun rendu 3D GPU réussi n’est revendiqué. Les copies et les captures n’établissent pas une recette native complète.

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
