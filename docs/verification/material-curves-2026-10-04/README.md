# Courbes matière de préparation au pliage — 4 octobre 2026

Dans **Géométrie → 3D → Pliage atelier → Dossier matière et outillage**, importer une courbe JSON, explorer ses valeurs et l’exporter avec ses références. Le modèle téléchargeable est explicitement fictif. La courbe est jointe au dossier préparatoire ; les propriétés du panneau et les calculs mécaniques existants ne sont pas modifiés.

## Vérifications

| Contrôle | Résultat | Preuve |
| --- | --- | --- |
| Suites frontend complètes | 186 réussis, zéro échec, dont 13 nouveaux tests de courbes | [journal](frontend-tests.log), [tests](../../../desktop/tests/materialCurve.test.mjs) |
| Interpolation | 1 296 échantillons d’un corpus linéaire indépendant, valeurs aux nœuds et plateaux ; aucune extrapolation | [tests](../../../desktop/tests/materialCurve.test.mjs) |
| Matrice géométrique existante | 2 646 combinaisons toujours vérifiées | [tests](../../../desktop/tests/workshopBending.test.mjs) |
| Conventions et provenance | Versions, unités, mesures, champs inconnus et origines non prises en charge refusés | [tests](../../../desktop/tests/materialCurve.test.mjs) |
| Données invalides | Non-finis, booléens, champs manquants, clés JSON dupliquées, points désordonnés, seuil absent et contraintes décroissantes refusés | [tests](../../../desktop/tests/materialCurve.test.mjs) |
| Domaine déclaré | Nuance et état comparés exactement après suppression des espaces de début/fin ; épaisseur dans l’intervalle inclusif déclaré | [tests](../../../desktop/tests/materialCurve.test.mjs) |
| Imports dans React | Huit scénarios automatisés réussis, avec vraies entrées fichier et événements de formulaire | [recette navigateur](../../../desktop/tests/materialCurve.browser.mjs), [résumé](checks.json) |
| Lectures concurrentes | Saisie faite pendant la lecture conservée ; dernier fichier choisi prioritaire ; fermeture empêchant une écriture tardive | [recette navigateur](../../../desktop/tests/materialCurve.browser.mjs) |
| Refus d’import | Courbe précédente conservée après fichier invalide ou trop volumineux | [recette navigateur](../../../desktop/tests/materialCurve.browser.mjs) |
| Restauration | Dossiers v1 sans courbe migrés à la lecture ; nouveaux dossiers v2 avec points conservés ; portée des limites à reconfirmer | [tests](../../../desktop/tests/materialCurve.test.mjs) |
| Exports | JSON avec quatre points, unités et provenance conservés ; fiche texte comprenant tous les points et la non-application au solveur | [résumé](checks.json) |
| Graphique | À εp = 0,07 : interpolation de 340 MPa pour la courbe fictive ; marqueur et coordonnées finis | [capture](curve-desktop.png), [résumé](checks.json) |
| Contraste | Aucun échec parmi 137 textes/champs dans chaque thème ; contraste des textes d’axes > 14 et du tracé > 12 | [résumé](checks.json) |
| Petit écran | 390 × 844 px, aucune largeur débordante ; libellés agrandis | [capture](curve-mobile.png), [résumé](checks.json) |
| Construction et démarrage natifs | TypeScript, Vite, Cargo et reçu vérifiés ; fenêtre visible, worker `doctor` et `list_drafts` terminés | [construction](native-build.log), [démarrage](native-start.log), [résumé](checks.json) |

Toutes les courbes utilisées dans la recette sont fictives. L’étiquette `declared_external` sert à tester l’affichage des sources externes non vérifiées ; elle ne signifie pas qu’une mesure réelle a été obtenue. Les clés de stockage synthétiques et les modifications de `File.text` ont été restaurées à la fin. Le navigateur est revenu à l’app principale à 1280 × 800 px.

## Format d’import

[Modèle complet fictif](../../../examples/material-curve-synthetic.json). Le format `MonotonicMaterialCurve` version 1 exige tous ses champs ; aucun champ supplémentaire n’est ignoré.

| Champ | Convention |
| --- | --- |
| `units` | `stress: "MPa"`, `strain: "1"` ; déformation sans unité, pas en pourcentage |
| `stress_measure` | `cauchy` : contrainte vraie |
| `strain_measure` | `equivalent_plastic_logarithmic` : déformation plastique équivalente logarithmique |
| `points` | Paires `[déformation plastique, contrainte vraie]` ; premier point à déformation plastique zéro, déformations strictement croissantes et contraintes positives non décroissantes |
| `E_MPa`, `poisson` | Paramètres élastiques isotropes finis, E > 0 et −1 < ν < 0,5 ; valeurs calculées non exploitables refusées |
| `grade`, `delivery_state`, `source` | Références non vides, sur une ligne ; 2 000 caractères maximum chacune |
| `provenance` | `synthetic` ou `declared_external` ; aucune provenance qualifiée n’est fabriquée |
| `thickness_range_mm` | Intervalle déclaré `[minimum, maximum]`, strictement positif et ordonné |
| `test_orientation` | `longitudinal`, `transverse` ou `unknown`, par rapport au laminage |
| `temperature_C` | Température d’essai en °C, ou `null` si inconnue |

L’import accepte 2 à 512 points et 100 000 octets maximum. Ce sont des plafonds logiciels, pas des normes atelier. Une courbe conventionnelle ou de déformation totale n’est pas convertie automatiquement. Un adoucissement n’est pas lissé ou réordonné pour le faire entrer dans le format.

Le choix des mesures de contrainte et de déformation suit la définition de la courbe d’écrouissage du [manuel CalculiX 2.22, sections 6.8.8 et 7.105](https://www.dhondt.de/ccx_2.22.pdf#page=261). Le paquet JSON est un format de préparation propre à l’app ; aucun deck CalculiX ou matériau Code_Aster n’est généré par cet import.

## Reproduction

```sh
npm --prefix desktop test
npm --prefix desktop run dev -- --port 5175
```

Ouvrir `/tests/workshopBending.fixture.html`. Pour rejouer les huit scénarios depuis le contexte navigateur :

```js
const {exerciseMaterialCurveImports} = await import('/tests/materialCurve.browser.mjs');
await exerciseMaterialCurveImports();
```

Cette recette refuse de s’exécuter sur une autre page et restaure le dossier de sa révision. Elle ne touche aucun fichier utilisateur ni solveur. Pour le natif, reconstruire avec `bash scripts/build-desktop.sh`, puis lancer avec `bash scripts/start-desktop.sh`.

## Limites

Une interpolation et des données bien formées ne prouvent pas leur représentativité. Une courbe monotone ne fournit pas une loi cyclique calibrée, une anisotropie complète, un critère de fissuration ou un retour élastique de presse. La comparaison d’identité et d’épaisseur ne contrôle pas toutes les conditions d’essai ou de fabrication. La qualification reste `not_evaluated`.

L’import ne change pas E, ν, la limite élastique, la masse ou la réponse mécanique du projet. Le bouton « Reporter nuance, état et source » ne renseigne que le dossier préparatoire. Les réglages de pli et la séquence restent géométriques. Aucun nouveau calcul solveur ni essai matière réel n’a été effectué.

Les captures et interactions proviennent du navigateur collaboratif T3 dans Chromium. Le natif est compilé et démarré, sans recette graphique complète WebKit/Tauri ni sélection d’un fichier dans le dialogue système ; le reçu garde `native_ui_tested: false`.

[Roadmap du pliage et prochaine étape mécanique](../../product/ROADMAP_PLIAGE_ATELIER_2026-10-04.md).
