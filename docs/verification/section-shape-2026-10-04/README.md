# Forme du coupon pendant la décharge

La vue du banc montre désormais la ligne médiane sous charge et celle de l’étape sélectionnée sur le parcours de décharge. Elle permet de voir la récupération de forme et le déplacement résiduel dans le modèle du coupon plein. Le déplacement au bout est affiché en millimètres ; une amplification verticale optionnelle rend les petites différences visibles sans changer les valeurs mécaniques.

Dans **Pliage atelier → Dossier matière et outillage**, joindre une courbe, ouvrir le banc, puis parcourir la décharge. La section **Forme du coupon pendant la décharge** compare le trait plein sous charge aux pointillés et au point de l’étape choisie. Les traits fins indiquent la référence plate. Les facteurs ×1, ×5 et ×20 concernent uniquement l’affichage vertical. Par défaut, ×1 utilise la même échelle sur les deux axes.

## Géométrie et convention de signe

Le banc définit sa courbure κ par εx = κz : une courbure positive met la face +z en traction. Pour la ligne médiane, εx = −zw″, donc w″ = −κ. Avec une origine et une tangente communes, w(x) = −κx²/2 et w′(x) = −κx. Le déplacement au bout vaut −κL²/2. La pente est l’opposé de la rotation autour de Y affichée par le banc. Les unités physiques suivent le modèle ; le signe n’est pas inversé pour rendre le diagramme plus intuitif.

La relation entre déplacement, pente et courbure en petites déformations est présentée dans la [référence de poutre Euler Bernoulli de COMSOL](https://www.comsol.com/blogs/computing-stiffness-linear-elastic-structures-part-1). Notre convention de signe et l’alignement des formes sont ceux du banc et de sa référence Python. L’origine et la tangente fixent un repère de comparaison, sans simuler un appui réel ou un outil de presse.

Le tracé utilise 60 segments. Le cadre dépend du chargement initial et du facteur d’affichage, jamais de l’étape consultée : une diminution du déplacement reste visible sans changement de zoom. Une mise à l’échelle uniforme permet de contenir le tracé ; l’amplification verticale déclarée est le seul rapport d’échelles différent. Les graduations donnent les déplacements du modèle avant amplification.

La vue respecte la rotation maximale de 0,1 rad du laboratoire. Elle refuse une forme sélectionnée de signe opposé ou de courbure supérieure à celle du chargement affiché. Le banc fournit uniquement des étapes de décharge admises : si un seuil inverse impose l’arrêt avant décharge complète, la forme garde son moment appliqué et ne vaut pas pli résiduel libre.

## Vérifications réalisées

| Contrôle | Résultat et preuve |
| --- | --- |
| Suite frontend complète | 216 tests réussis, zéro échec ; [journal](frontend-tests.log) |
| Géométrie du coupon | Neuf nouveaux [tests](../../../desktop/tests/sectionShape.test.mjs) |
| Référence indépendante existante | Neuf chargements signés de la référence Python, sous charge et après décharge ; déplacement et pente comparés |
| Cohérence des signes | Différences finies de la ligne médiane comparées à la déformation axiale des fibres élastiques du banc |
| Échantillonnage | Différences finies retrouvant courbure constante et pente linéaire |
| Domaine et projection | 120 combinaisons de longueur, signe, rotation et amplification ; coordonnées finies dans le cadre et dimensions physiques conservées |
| Parcours de décharge | 21 formes suivant les courbures calculées et l’état final résiduel ; cas élastique revenant exactement au plat |
| Interface du banc | 24 scénarios réussis, dont six pour la forme, son signe, ses valeurs et son amplification ; [recette](../../../desktop/tests/sectionBending.browser.mjs) |
| Régression import matière | Huit scénarios réussis, avec imports concurrent et tardif toujours protégés |
| Dimensions mobiles extrêmes | Trois couples épaisseur/longueur : 0,001/0,01, 3/60, 100/10 000 mm ; graduations sans texte tronqué ni débordement horizontal |
| Contraste | 245 textes/champs par thème, zéro échec ; couleurs des tracés contrôlées séparément |
| Mobile | 390 × 844 px, libellés SVG à 12,34 px rendus ; [capture claire](coupon-mobile-light.png) |
| Bureau | Comparaison des déplacements chargés et résiduels ; [capture sombre](coupon-desktop-dark.png) |
| Construction native | TypeScript, Vite, Cargo et reçu vérifiés ; app redémarrée ; [construction](native-build.log), [démarrage](native-start.log) |

[Résultats détaillés](checks.json). Toutes les données sont fictives. Le coupon affiché de 60 mm donne environ −1,7857 mm sous charge et −0,098824 mm après décharge complète avec la courbe synthétique de recette. Le facteur ×20 conserve ces deux valeurs.

Les interactions et mesures initiales utilisent T3 avec Chromium. Après sa déconnexion, les 35 contrôles sont reproduits dans un Chromium isolé, avec WebGL volontairement indisponible pour vérifier l’indépendance de la vue SVG. Les captures livrées et les contrastes des tracés viennent de ce second navigateur : [résultats](headless-checks.json), [journal](headless-browser.log). Aucun échec ni erreur JavaScript n’est enregistré. Le texte du graphique dépasse 14,49 de contraste ; les traits chargés/sélectionnés dépassent 12,01 et la référence plate dépasse 4,34.

La fenêtre native est reconstruite et démarrée, sans recette graphique complète WebKit/Tauri (`native_ui_tested: false`). Les scripts de recette restaurent le stockage de leur révision et les interceptions de téléchargement. Le stockage final du navigateur isolé est nettoyé. La restauration du dernier brouillon synthétique T3, son retour à l’app principale et le viewport final n’ont pas pu être confirmés après déconnexion ; cette clé de recette est indépendante des révisions des projets. Les délais de montage du composant sont attendus avant d’actionner les boutons de recette.

## Reproduction et limites

```sh
npm --prefix desktop test
npm --prefix desktop run dev -- --port 5175
```

Ouvrir `/tests/workshopBending.fixture.html`, puis exécuter dans son contexte navigateur :

```js
const {exerciseSectionBendingBench, exerciseSectionShapeExtremes} = await import('/tests/sectionBending.browser.mjs');
await exerciseSectionBendingBench();
// Utiliser un viewport mobile pour ce second contrôle.
await exerciseSectionShapeExtremes();
```

La ligne médiane ne représente ni la largeur, ni l’épaisseur, ni les chants, ni les ajours. Elle utilise les petites déformations du banc ; ce n’est pas une reconstruction en grandes rotations, une prédiction de pli de presse ou une cote de fabrication. Les graduations sont arrondies pour rester lisibles ; les coordonnées du modèle gardent leur précision.

Le rapport JSON v2 du banc conserve les mêmes courbures et longueurs, permettant de reproduire la ligne médiane. Le facteur d’affichage reste local et n’est pas exporté. Aucun fichier SVG/DXF, réglage du panneau, matériau ou résultat mécanique n’est changé par l’amplification. Repliage, rupture et validation atelier restent hors de ce modèle.

[Roadmap du pliage atelier](../../product/ROADMAP_PLIAGE_ATELIER_2026-10-04.md).
