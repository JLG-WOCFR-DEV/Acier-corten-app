# GPT Site : catalogue 3D et poids propre

Demande du 16 novembre 2026 : ouvrir tous les motifs en 3D, modifier l’épaisseur et les appuis, recalculer la déformation, puis mettre à jour le Site existant.

## Comportement livré

Le bouton **Ouvrir en 3D** de chaque fiche du catalogue mène à une vue dédiée. Elle propose l’épaisseur (0,5–12 mm), trois appuis, l’inclinaison (0° verticale, 90° couchée), la masse volumique, le recalcul explicite et l’amplification d’affichage. Un réglage modifié signale que le résultat précédent reste affiché jusqu’au recalcul. Les triptyques ont un sélecteur de panneau.

Le rendu utilise la géométrie originale du motif. Une projection 3D sur Canvas prend automatiquement le relais si WebGL ne peut pas démarrer. Elle conserve les trous, l’épaisseur, la déformation, les appuis, la direction du poids, la rotation et le zoom.

Les deux motifs de test comportant du métal détaché, `trial-island` et `preset-island`, restent visibles en 3D. Leur calcul statique est explicitement indisponible : une pièce libre sans appui n’a pas d’équilibre sous une force de pesanteur non nulle.

## Modèle physique et génération

`scripts/build_browser_mechanics.py` importe chaque source par la chaîne native du dépôt. Il conserve les contours originaux pour le rendu et construit un maillage de calcul dont la discrétisation des contours est bornée à 0,05 mm. Le nombre de trous, la validité et la topologie sont conservés ; l’écart relatif d’aire est limité à 0,05 %.

Chaque panneau connexe a six résolutions Code_Aster DKT : trois conditions d’appui, avec gravité selon Y puis Z. L’image du solveur est fixée par son SHA-256. Le poids est une traction surfacique `rho * t * g` appliquée uniquement sur le métal. Les efforts et moments résultants sont comparés aux intégrales géométriques indépendantes du chargement natif.

Les trois appuis sont : bord inférieur encastré ; pourtour encastré ; pourtour simplement appuyé hors du plan, avec reprise continue du poids dans le plan sur le bord inférieur et un ancrage horizontal. Ce dernier évite de concentrer tout le poids vertical sur deux nœuds, ce qui donnait une réponse dépendante du maillage. Les conditions de l’application native préexistante sont inchangées.

Sur les motifs denses, `CALC_CHAMP/EFGE_NOEU` puis `CREA_TABLE` évitent le coût quadratique de la moyenne dans `POST_RELEVE_T/EFGE_ELNO`. Tous les éléments ont un repère X/Y commun explicitement fixé. La comparaison des huit composantes sur les 8 932 nœuds de Feuilles, pour les six cas, donne des tableaux identiques ; voir `nodal-extraction.json`. Le lecteur ajoute une colonne de libellé à une copie de la table sans modifier ses nombres ; les tables originales sont conservées.

Pour une coque plane homogène élastique linéaire, les blocs membrane et flexion sont indépendants. Les degrés de liberté du bloc non chargé et la rotation fictive DRZ sont éliminés. Le solveur GCPC, préconditionné par MUMPS en double précision (`LDLT_DP`), impose un résidu relatif de 1e-10. Aucun résultat des essais refusés par MUMPS direct n’est réutilisé comme résultat accepté. Les contrôles supplémentaires exigent des tableaux complets et finis, le respect des déplacements imposés, l’équilibre global et le résidu physique sur les degrés de liberté libres, avec une tolérance relative de 1e-5.

Le navigateur recalcule le modèle discret par recombinaison des champs. La rigidité de membrane est proportionnelle à `E*t`, celle de flexion à `E*t³`, et le poids à `rho*t`. Les déplacements dans le plan sont donc indépendants de l’épaisseur ; la flexion varie comme `1/t²`. Les champs Y et Z sont superposés suivant l’inclinaison. Les tenseurs sont recombinés avant le calcul de von Mises. La masse et la force sont recalculées pour chaque épaisseur et densité. Aucun Docker, Python ou secret de solveur n’est nécessaire au visiteur.

## Limites visibles dans l’interface

Le calcul représente une réponse élastique linéaire avec appuis idéaux. Il ne couvre pas le flambement, les grands déplacements, la plasticité, les fixations réelles ou le contact. Une flèche dépassant 0,2 épaisseur déclenche un avertissement indicatif. Une plaque parfaitement plane verticale n’a pas de flèche normale sous une charge strictement dans son plan dans ce modèle ; cela ne démontre pas sa stabilité au flambement.

Les dimensions et les contours correspondent aux motifs du catalogue. Les imports de fichiers personnels et les exports des projets natifs restent dans l’application installée.

## Vérification reproductible

Les rapports JSON joints consignent les résultats effectifs des vérifications. Les entrées, maillages, journaux et tables complètes sont conservés localement dans `output/browser-mechanics-v2` et `output/browser-mechanics-verification` ; les bases publiées sont dans `desktop/public/browser-mechanics`.

Les références pleine et ajourée passent : erreur de 0,087 % face à Navier pour la plaque pleine ; variation du champ de déplacement inférieure à 0,55 % entre les deux maillages ; écart relatif inférieur à 2,13e-6 entre les déplacements recombinés et les nouvelles résolutions à 6 mm. Ces deux études ne constituent pas une qualification de convergence de chaque motif du catalogue.

- `desktop/tests/selfWeight.test.mjs` contrôle tous les motifs, les champs, les extrusions, les appuis, la superposition, la masse et la variation d’épaisseur.
- `desktop/tests/browserMechanics.test.mjs` ouvre Ramures dans Chromium sans WebGL, recalcule après changement d’épaisseur et d’appuis, vérifie les pixels et l’affichage mobile.
- `scripts/verify_browser_mechanics.py` compare la plaque pleine à la série de Navier, compare deux maillages et confronte la recombinaison à de nouveaux calculs natifs à 6 mm.

Documentation primaire : [éléments de coque et charges surfaciques](https://codeaster.gitlab.io/doc/docaster/manuals/man_u/u2/u2.02.01/M_canique.html), [solveurs linéaires et critères de convergence](https://codeaster.gitlab.io/doc/docaster/manuals/man_u/u4/u4.50.01/Op_randes.html), [formulation DKT](https://code-aster.org/doc/v14/fr/man_r/r3/r3.07.03.pdf).

## Transmission à Claude

Les points à préserver sont l’identité du motif chargé, le contrôle des données avant affichage, l’annulation d’un chargement obsolète, la distinction entre réglages saisis et résultat appliqué, les limites du modèle linéaire, et le refus de donner un équilibre statique aux morceaux libres. Le Site utilise les sources du dépôt exportées par `scripts/prepare-gpt-site.mjs` ; les modifications de l’export ne doivent pas devenir une branche de code indépendante.

## Publication

Version 2 publiée le 16 novembre 2026 sur [GPT Site](https://acier-corten-apercu.jewoc.chatgpt.site), avec accès public conservé. Les identifiants et le commit exact du dépôt source hébergé figurent dans `publication.json`.

`checks.json` récapitule les contrôles : 621 tests Node (614 de la suite générale et 7 du modèle de poids propre), 2 218 tests Python réussis et 13 ignorés ; construction TypeScript/Vite, frontières de services, formatage et budget JavaScript validés. Les parcours navigateur sont vérifiés avec WebGL et avec son rendu de secours.

![Vue WebGL](browser-self-weight-webgl.png)

![Vue mobile sans WebGL](browser-self-weight-mobile.png)

Le parcours complet est également passé depuis l’adresse publique : ouverture de Ramures, changement d’épaisseur et d’appuis, recalcul et vue mobile. Les fichiers du grand triptyque Canopée à lattes et du témoin à morceau détaché ont été téléchargés par le navigateur ; leurs SHA-256 correspondent exactement aux fichiers publiés (`live-assets.json`).

## Actifs hors Git

Les bases publiées dans `desktop/public/browser-mechanics/` (environ 195 Mo) ne sont pas versionnées. Sur un clone neuf, les reconstruire avec Code_Aster disponible : `.venv/bin/python scripts/build_browser_mechanics.py` (sortie par défaut `desktop/public/browser-mechanics`, travaux dans `output/browser-mechanics`), puis `.venv/bin/python scripts/verify_browser_mechanics.py`. Sans elles, l’aperçu navigateur du poids propre est indisponible ; l’application de bureau et ses calculs natifs n’en dépendent pas.

## Motifs nettoyés (29 décembre 2026)

Le retrait des [segments microscopiques](../../product/COLLECTION_ATELIER.md) change l’empreinte de neuf motifs. Leurs 9 bases linéaires et 45 bases non linéaires ont été recalculées sur une machine Linux x86, avec la même image Code_Aster et les mêmes tolérances. Écarts maximaux avec les bases du 16 novembre, sur les trois appuis :

| Motif | Triangles avant → après | Flèche hors du plan (gravité Z) | Déplacement dans le plan (gravité Y) |
|---|---:|---:|---:|
| Ramures | 18 525 → 25 192 | 0,16 % | 3,5 % |
| Ramures denses | 67 522 → 26 035 | 0,62 % | 3,6 % |
| Bambou serré | 62 968 → 62 969 | 0,01 % | 0,05 % |
| Canopée | 9 462 → 9 284 | 0,21 % | 1,2 % |
| Canopée sur lattes | 23 587 → 23 621 | 0,13 % | 0,05 % |
| Horizon, Ondulations, piquets | presque inchangés | < 0,01 % | 0,2 % |

L’équilibre des degrés de liberté libres reste sous 3,7 × 10⁻⁶ et l’équilibre global sous 4,6 × 10⁻⁶ (tolérance 10⁻⁵) ; l’erreur de travail des bases non linéaires, sous 4,9 × 10⁻⁶. Les écarts dans le plan accompagnent un changement de maillage ; aucune étude de convergence par motif n’a été ajoutée.

`atelier-ramures-dense` rejoint les motifs maillés avec un champ de taille explicite de 8 mm (`BACKGROUND_FIELD_MOTIFS`). Sans lui, le maillage montait à 156 869 triangles et les résultats dépassaient la limite de 256 Mio, qui n’a pas été relevée.
