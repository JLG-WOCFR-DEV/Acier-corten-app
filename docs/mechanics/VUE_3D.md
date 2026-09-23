# Vue 3D — masse, poids et contraintes

Ajout du 20 septembre 2026, lié à P1.7. Aucune modification du solveur ni des anciens résultats.

## Utilisation

Dans **Résultats & historique**, ouvrir **3D · masse & contraintes** puis sélectionner le calcul. Cliquer sur une ligne d’historique sélectionne sa vue ; le bouton du rapport reste disponible. La vue **Géométrie analysée** fonctionne sans calcul mécanique. Les propositions de correction et les appuis restent examinables en 2D.

- Glisser pour tourner ; molette ou boutons +/− pour zoomer ; clic droit pour déplacer.
- **Iso**, **Face +Z**, **Face −Z**, **Dessus +Y** et **Côté +X** recadrent la tôle, déformée comprise. **Ortho** bascule vers une projection orthographique. Le dernier choix d’orientation et l’unité millimètre sont conservés dans le navigateur.
- Le survol puis le clic gardent une sonde : élément du maillage affiché, face +Z ou −Z, Ux, Uy, Uz et leur norme en mm, von Mises en MPa et la méthode. Un clic hors métal n’affiche aucune valeur. Un chant n’a pas de contrainte calculée.
- **Métal** masque la carte. **Voir le maillage** ajoute les arêtes des triangles. **Référence non déformée** superpose le contour d’origine ; ce n’est pas un pli permanent.
- La coupe X, Y ou Z est un plan d’affichage borné à la pièce. Elle ne modifie ni l’export ni les résultats, et la face coupée n’est pas colorée comme une contrainte.
- **Capture annotée** enregistre un PNG du calcul affiché : solveur, état numérique, unités, échelle, facteur et légende complète sous la vue.
- L’amplification des déplacements vaut initialement 0 : géométrie non déformée. Une valeur de 1 montre les translations calculées ; 100 les amplifie cent fois. L’épaisseur reste réelle, la masse et les contraintes ne changent pas.

Une version antérieure ou des paramètres non enregistrés produisent un avertissement. Les champs historiques restent liés à leur propre maillage, épaisseur et masse. Un calcul échoué ou une étude inachevée est refusé ; aucune reprise silencieuse d’un niveau précédent. Les études terminées montrent leur dernier niveau, même non convergé, avec le statut explicite.

## Grandeurs et conventions

| Grandeur | Définition |
|---|---|
| Masse | Métal restant uniquement ; aire × épaisseur × densité ; mm³ → m³ par 10⁻⁹ ; kilogrammes |
| Poids de référence | Masse × 9,80665 m/s² ; newtons ; valeur informative sans ajout de charge |
| Poids propre appliqué | Vecteur masse × gravité saisie dans le cas, affiché séparément ; zéro si gravité inactive |
| Épaisseur | Extrusion réelle autour du plan moyen Z=0, deux faces à ±t/2 |
| Code_Aster DKT | Von Mises en contraintes planes calculé séparément aux faces à partir de N/t ± 6M/t² ; efforts généralisés moyennés aux nœuds |
| CalculiX S6 | Maximum de von Mises parmi les 9 points de Gauss de chaque élément, constant dans le triangle affiché et identique sur les deux faces ; enveloppe dans l’épaisseur, sans extrapolation |
| Chants | Couleur métal ; aucune contrainte volumique inventée sur les chants |

Le repère est X horizontal, Y montant, Z normal. La géométrie SVG est convertie une seule fois ; les nœuds mécaniques ne sont pas retournés à nouveau. Les trous restent ouverts et leurs chants sont extrudés. Les parois de triangles adjacents ne sont pas doublées.

La légende va de zéro au maximum du calcul sélectionné et reste identique sur les deux faces. Ce maximum est contrôlé contre celui du rapport. Les couleurs des contraintes sont sans éclairage directionnel pour conserver la légende pendant la rotation ; elles ne constituent pas un seuil de résistance. Pour DKT, couleurs et valeur au survol sont interpolées entre sommets ; pour S6, la valeur d’enveloppe reste constante par élément.

La déformée est une visualisation linéaire des translations aux sommets, avec chants extrudés suivant Z. Elle ne reconstruit ni les fonctions quadratiques S6 ni la rotation des normales de coque. Elle ne remplace pas le post-traitement volumique natif du solveur. Le maillage affiché est limité à 200 000 triangles avant extrusion ; aucun échantillonnage ou lissage silencieux.

La sonde reprend les poids barycentriques de `sample_fields` dans le plan du maillage. Ce module n’échantillonne que les déplacements ; un point hors de tout triangle, y compris dans un trou, est refusé. La contrainte affichée est le champ déjà réduit, faces DKT ou enveloppe S6, et non un nouvel échantillonnage des points de Gauss. Le numéro d’élément est l’indice du triangle dans le maillage affiché. Il n’est pas réutilisé si le maillage change. La coupe montre cette approximation de rendu, pas une solution dans l’épaisseur.

## Vérification et preuves

- 106 tests Python, dont nouveau calcul réel CalculiX, cohérence maillage/champs, pression et poids existants, refus d’artefacts altérés/incomplets, études inachevées et historique.
- 4 tests Three.js sans GPU : aire et volume avec trou, épaisseur, faces distinctes DKT, discontinuité par élément S6, absence de parois internes, invariance contraintes/épaisseur pendant amplification, couleur du champ nul.
- Inspection navigateur : rendu, faces, survol, maillage, amplification et légende sur résultats réels.
- Application Linux compilée et lancée : `Worker view_3d: completed` puis diagnostic `status: rendered` avec 32 628 triangles. Ce diagnostic local ne remplace pas la recette native interactive complète.
- Exemple réellement recalculé : `artifacts/poids-contraintes-3d-project`, panneau ajouré 300 × 600 × 3 mm, acier générique 7 850 kg/m³, pression expérimentale 10⁻⁵ MPa en +Z et gravité −9,80665 m/s² en Y. Masse 3,7570138 kg, poids 36,843719 N. Deux calculs isolés avec bilans satisfaisants ; aucune convergence nouvelle annoncée. Les maxima de contraintes des formulations différentes ne sont pas directement comparés comme un critère de recette.

```sh
.venv/bin/python -m pytest -q --run-docker --run-campaign
npm --prefix desktop test
npm --prefix desktop run build
bash scripts/build-desktop.sh
bash scripts/start-desktop.sh --project "$PWD/artifacts/poids-contraintes-3d-project"
```

Les manifestes sont lus, jamais réécrits par le visualiseur. Les données volumineuses ne sont chargées qu’à la sélection 3D via `view_3d`. Aucun nouveau serveur réseau n’est utilisé par Tauri. La démonstration navigateur est un instantané explicite, sans accès au worker.

Rendu : [Three.js](https://threejs.org/docs/), dépendance verrouillée 0.186.0 ; WebGL 2 requis. En cas d’indisponibilité graphique, les valeurs et rapports restent accessibles, avec message explicite. Mac ARM et autres GPU restent à vérifier sur matériel réel.
