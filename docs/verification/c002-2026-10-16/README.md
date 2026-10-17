# C0.02 — Couleurs du placement et de l’aperçu

Préparation du 16 octobre 2026, après l’accord explicite de l’utilisateur pour commiter B séparément et poursuivre C0.02. B est conservé dans `e96296b` ; aucune de ses modifications n’a été incluse dans les trois commits A.

Commit local des couleurs : `ec99ec1`. Lot publié dans `b6881b8` après l’accord utilisateur.

## Changement

Les deux CSS utilisent exclusivement les jetons de `desktop/src/theme/tokens.css` pour leurs couleurs. Le relevé réel comportait cinq couleurs hexadécimales dans `importFraming.css` et sept dans `platesPreview.css` : les douze occurrences ont été retirées, ainsi que le `rgb()` du fond du dialogue. Les jetons conservent les valeurs affichées auparavant, y compris les valeurs claires/sombres du dégradé et de la légende.

Le matériau three.js lit `--corten` depuis le style calculé de la racine ; sa valeur est toujours `#8b4a26`. Les couleurs binaires des masques SVG restent des valeurs de masque. Le lint accepte le masque dynamique `--delta-mask` existant : aucune exception supplémentaire n’a été ajoutée à `.oxlintrc.json`.

## Contrôles

- Typage TypeScript, `format:check`, `lint`, build et budget de bundle passent. Le lint garde les treize avertissements déjà présents, sans erreur.
- Les onze tests ciblés du placement et de l’aperçu passent ; la suite Node complète passe avec **429 tests**.
- Le bundle après modification fait **1 763,0 Kio**, sous le budget existant.
- Une recherche de couleurs brutes ne trouve plus de valeur hexadécimale, RGB, HSL ou OKLCH dans les deux CSS.
- Les couleurs calculées de sept sélecteurs visibles sont identiques avant/après dans chacun des deux thèmes : remplissage, contour, texte, dégradé et bordure. Les relevés JSON voisins portent ces valeurs, sans données utilisateur.

## Comparaison visuelle

SVG carré sur trois panneaux de 900 × 1 800 mm, avec intervalle de 30 mm. Captures de la même page de recette avec le même choix de panneaux.

| Thème | Avant | Après |
|---|---|---|
| Clair | ![Avant, clair](before-light.jpg) | ![Après, clair](after-light.jpg) |
| Sombre | ![Avant, sombre](before-dark.jpg) | ![Après, sombre](after-dark.jpg) |

Le navigateur intégré désactive WebGL. Les captures et relevés vérifient le placement et le cadre de l’aperçu avec son message de repli ; ils ne prouvent pas le rendu du matériau 3D en natif. Cette observation reste à faire dans F1.01, sur le nouveau build.

## Build natif

`bash scripts/build-desktop.sh` passe après le commit de B, avec installation npm propre et compilation Rust. Le reçu a ensuite été vérifié contre les sources et le binaire courants.

- Binaire : `5fce989174248768605be5cd71f8116f5d518181fcacc56b7e0e449247497387`.
- [Reçu du build](native-receipt.json) : **252 entrées**, empreinte SHA-256 `2ed10015008759c7ddf19601f2935861f95810ae7047ce7845e50255280fadf0`.
- `native_ui_tested: false` : une construction cohérente ne remplace pas l’observation native.

La recette F1.01 pointe sur ce build. L’accord de push est obtenu ; le [suivi C0.03](../c003-2026-10-16/README.md) consignera la publication et la CI. Aucun succès de CI du travail courant n’est présumé.

## Suivi du push

La [CI de `b6881b8`](https://github.com/JLG-WOCFR-DEV/Acier-corten-app/actions/runs/38915079603) passe sur les sept jobs existants. Le [relevé C0.03](../c003-2026-10-16/ci-run.json) conserve leurs résultats. La recette native reste distincte.
