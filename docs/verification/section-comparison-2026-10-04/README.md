# Comparaison de deux étapes du coupon — 4 octobre 2026

Dans le banc de section, **Mémoriser cette étape** fixe une étape de décharge. Le curseur consulte ensuite les autres étapes du même chargement. Quatre cartes affichent les valeurs mémorisées, les valeurs consultées et leurs écarts signés : moment appliqué, courbure, rotation et déplacement au bout.

La convention est toujours **consultée − mémorisée**. Parcourir le curseur à rebours consulte la branche existante ; aucun rechargement ni cycle mécanique n’est ajouté. L’amplification du dessin ne change aucune valeur de comparaison.

La référence peut être remplacée ou effacée. Une modification de matière, d’épaisseur du panneau ou de réglage du coupon invalide immédiatement la comparaison, avant les effets React. Fermer le dialogue efface cette référence ; seule la courbe matière du dossier est restaurée à la réouverture. L’initialisation du banc ne recrée plus inutilement le coupon déjà initialisé au montage.

## Rapport JSON v3

`SectionBendingLabReport` passe de la version 2 à la version 3. Les champs précédents, le parcours et la sélection restent présents. Le nouveau champ `unloadComparison` vaut `null` sans référence, sinon il contient :

- `kind: elastic_section_unload_comparison` et `qualification: not_evaluated` ;
- `scope` et `differenceConvention: selected_minus_reference` ;
- `reference` et `selected`, avec fractions de moment retiré, états mécaniques, profils et `tipDisplacementMm` ;
- `difference`, avec les quatre écarts signés.

Les unités du rapport s’appliquent à ces champs : moment en N·mm, courbure en mm⁻¹, rotation en rad et déplacement en mm. Un lecteur externe qui exige la version 2 devra prendre en charge la version 3. L’app ne recharge pas ces rapports comme projets. La comparaison est recalculée à partir de la même courbe et du même coupon ; elle ne réutilise pas des valeurs arrondies de l’interface. Une erreur de comparaison bloque l’export au lieu de conserver des écarts anciens.

## Vérifications

| Contrôle | Résultat |
| --- | --- |
| Suite frontend complète | 225 tests réussis, zéro échec ; [journal](frontend-tests.log) |
| Nouveaux tests numériques | Neuf tests : égalité exacte, rigidité analytique, histoire plastique conservée, permutation des étapes, signes de chargement, coupon plat, neuf références Python, seuil inverse et entrées invalides |
| Banc React | 40 contrôles réussis ; 16 de plus que la recette précédente, dont mémorisation, export v3, invalidations, réouverture et contraste |
| Import matière | Huit contrôles de régression réussis |
| Dimensions extrêmes mobiles | Trois cas réussis, sans graduations tronquées ni débordement |
| Contraste clair/sombre | 296 textes/champs par thème, zéro échec final |
| Mobile | 390 × 844 px ; dialogue 341 px, largeur défilante 341 px ; [capture claire](comparison-mobile-light.png) |
| Bureau | 1280 × 800 px ; dialogue 1103 px, largeur défilante 1103 px ; [capture sombre](comparison-desktop-dark.png) |
| Construction et démarrage natifs | TypeScript, Vite, Cargo, reçu et fenêtre ; [construction](native-build.log), [démarrage](native-start.log) |

[Résultats détaillés](checks.json). Les 51 contrôles navigateur utilisent le navigateur collaboratif T3 avec Chromium, sur une révision fictive. Les captures utilisent WebGL volontairement indisponible : cette comparaison numérique et la ligne médiane SVG restent accessibles. Les scripts restaurent leur stockage de recette et les interceptions de téléchargement. Après les captures, le brouillon synthétique est restauré, le dialogue fermé et le navigateur revient à l’app principale en 1280 × 800 px. Aucun projet utilisateur ni solveur du panneau n’est utilisé.

Le contrôle clair a détecté un contraste de 4,35 pour les textes secondaires posés sur les cartes `muted`. Ils utilisent maintenant le token `foreground`, compatible avec ce fond dans les deux thèmes ; aucun code couleur spécifique n’est introduit. Deux contrôles de contraste de cette comparaison sont intégrés à la recette du banc.

Pour le coupon synthétique de 60 mm, passer de 0 à 50 % du moment retiré donne un écart de déplacement d’environ **+0,84345 mm**, avec la convention mécanique et le repère de la [forme du coupon](../section-shape-2026-10-04/README.md). Ces données ne représentent aucun matériau réel. La vérification graphique complète WebKit/Tauri reste non réalisée (`native_ui_tested: false`).

## Reproduction et limites

```sh
npm --prefix desktop test
npm --prefix desktop run dev -- --port 5175
```

Dans `/tests/workshopBending.fixture.html`, avec un viewport mobile pour les dimensions extrêmes :

```js
const m = await import('/tests/sectionBending.browser.mjs');
await m.exerciseSectionBendingBench();
await m.exerciseSectionShapeExtremes();
```

Le modèle reste une section rectangulaire pleine en petites déformations, chargée une seule fois puis déchargée élastiquement. Il s’arrête au premier seuil inverse : cet état conserve un moment extérieur et n’est pas libre. La comparaison n’évalue ni presse, ni ajours, ni repliage, ni fissuration. Le déplacement au bout dépend du repère de comparaison et n’est pas une cote de fabrication. Aucun SVG/DXF ni résultat du panneau n’est modifié.
