# PRO-3.5 — Comparateur d’épaisseurs

État : intégrité renforcée, tableau complété et comparaison navigateur vérifiée. Recette native encore à réaliser. Cette tranche contribue aussi aux échelles explicites de PRO-3.3.

## Changements

Le cache de comparaison utilisait l’identifiant du lot et les indices A/B. Il pouvait donc conserver une ancienne réponse après remplacement ou refus d’une tentative du même lot. Le résumé public possède désormais une empreinte des résultats vérifiés, incluant leurs empreintes de fichiers, états et valeurs. Le frontend exige cette même signature pour afficher la comparaison. Une signature absente ou différente invalide les vues ; les commandes de lancement et de reprise vident également la comparaison.

Les valeurs physiques du tableau et des courbes sont masquées pour les variantes échouées ou dont les preuves sont refusées. La cause reste visible. Les valeurs non finies sont exclues. Aucun point manquant n’est interpolé ou présenté comme un calcul réussi.

Le tableau expose le temps solveur réellement enregistré, en secondes : somme des niveaux retenus de la dernière tentative, hors préparation, maillage et anciennes tentatives. Une durée absente reste absente. Les méthodes d’extraction et limites matière sont regroupées dans un détail repliable ; les petites valeurs utilisent la notation scientifique.

Les deux vues indiquent leur épaisseur et leur révision. L’échelle commune est utilisée par défaut. Le choix local change explicitement le texte et les légendes ; le rapport σ/fy conserve sa plage fixe 0–2, et le mode métal n’annonce aucune échelle de contraintes. Ces conventions sont aussi enregistrées dans les métadonnées de capture.

## Démonstration et vérification

La bibliothèque propose « Comparer des épaisseurs · démo ». Les données proviennent du lot réel préexistant `variant-study-4529ffc5702b`, révision `revision-fbba2e46a339`, Code_Aster : panneau ajouré, épaisseurs 1 / 1,5 / 2 / 3 mm, pression 0,00001 MPa. Il s’agit de calculs isolés exploratoires ; la convergence n’est pas établie par ce lot. Aucun nouveau solveur n’a été lancé.

Commande de reconstruction de la démonstration, avec vérification des résultats sources :

```sh
.venv/bin/python scripts/build_variant_preview.py --project artifacts/iforge-roadmap/IF1-r1/projects/holed-real/project --out desktop/public/preview-variants.json
npm run build --prefix desktop
```

La recette navigateur a comparé 1 et 3 mm :

- masses affichées : 0,05809 kg et 0,1743 kg ; poids de référence : 0,5697 N et 1,709 N ;
- échelle commune : maximum affiché de 0,02148 MPa dans les deux vues ;
- échelles locales : maxima affichés de 0,02148 et 0,002387 MPa ;
- commande commune ×1 : amplification 1 et légende « Déformée élastique ×1 » dans les deux vues ;
- appuis et pression visibles sur la géométrie ajourée.

Captures : [échelle commune](../product/comparison-2026-09-25/01-common-scale.png), [échelles locales et déformation ×1](../product/comparison-2026-09-25/02-local-scale-real-deformation.png).

Validation : **22 tests Python réussis, 1 désélectionné ; 51 tests frontend réussis ; build et `git diff --check` réussis**. Le test de régression altère le résultat d’une tentative du même lot : la signature change, les métriques sont masquées et la superposition est refusée. Les tests frontend couvrent les signatures absentes/différentes, valeurs refusées/non finies, courbes et conventions des captures. L’avertissement existant de taille du chunk Three.js demeure.

## Limites et affectation IA

La démo consulte des résultats enregistrés. Elle ne lance ni calcul ni export natif. Le parcours Tauri complet, les reprises en cours de calcul et les exports depuis cette interface restent à recetter en application installée. La qualification physique et le pli permanent ne sont pas calculés par cette tranche.

IA prévue : Sol high pour l’invalidation et la provenance ; Sol medium pour le tableau, la démo et la recette. Aucune escalade Astra déclenchée. Le modèle, l’effort et le coût réels n’étant pas observables, ils restent nuls dans le journal.
