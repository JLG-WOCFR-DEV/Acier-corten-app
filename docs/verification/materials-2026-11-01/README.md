# Finitions photographiques — 1er novembre 2026

Suite du lot M1/M3 du [25 octobre](../materials-2026-10-25/README.md), à la demande : des textures « quasiment photoréalistes ». Les finitions ne sont plus dessinées par du bruit : elles sont composées à partir de **scans CC0** de vraies surfaces (ambientCG, Poly Haven) et éclairées par deux **HDRI** photographiés. Sources, licences et empreintes : [`desktop/public/materials/SOURCES.md`](../../../desktop/public/materials/SOURCES.md).

[Avant (procédural, 25 octobre)](before-procedural.jpg) · [après, les sept stades en gros plan](corten-stages.jpg).

## Ce qui change

- **Corten** : quatre couches photographiées (calamine, rouille fraîche, rouille brune, patine stabilisée). Le stade d'exposition garde ses masques du 25 octobre (part de rouille, âge, coulures) ; ils décident où chaque photo apparaît. Le seuil des taches s'applique au pixel, sur le grain photographié : bords nets et irréguliers. La rouille jeune est un voile translucide en bordure, opaque à partir de 6 mois ; des piqûres apparaissent sur la calamine entre les taches. Les chants rouillent dans la teinte moyenne de la rouille scannée.
- **Acier brut** : la calamine scannée. **Inox et aluminium brossés** : le scan brossé, ramené à la teinte de la finition et tourné avec le sens du grain. **Galvanisé, peinture, inox poli** : procéduraux, faute de scan CC0 adapté ; ce sont aussi les surfaces les plus uniformes.
- **Répétition** : chaque lecture de texture mélange deux copies décalées de la tuile selon un bruit lent (technique 3 de Quilez). Une tôle de 1,2 × 1,8 m ne montre plus de motif périodique ([vue large, 2 semaines et 1 an](corten-wide.jpg)).
- **Éclairage** : reflets du studio photographié `monochrome_studio_03` et, au jardin, du ciel couvert `farmland_overcast`, ramenés à une luminance moyenne fixée. Le rendu calculé reste affiché le temps du chargement et en repli si un fichier manque.
- **Couleurs à l'écran** : la vue 3D passe en rendu neutre (`NeutralToneMapping`) ; ACES poussait la rouille vers le rose, AgX la délavait ([comparaison, 1 an : ACES, neutre, AgX](tone-mapping.jpg)). Le jardin garde ACES : sa pelouse, réglée sous ACES le 30 octobre, devenait vert acide.
- **Accès réseau** : les fichiers passent par un service Effect déclaré, `services/materialAssets.ts` (noms en liste fermée, 4 Mio au plus, statut HTTP vérifié). La règle de frontière autorise la lecture d'une réponse à tout adaptateur déclaré pour `fetch`, et plus seulement aux exemples.

## Vérifications

| Vérification | Résultat |
|---|---|
| Tests frontend | 578 réussis, aucun échec (dont 8 nouveaux : composition, rotation du grain, normalisation HDR, service, frontière) |
| Typage, lint, formatage | sans erreur sur les fichiers modifiés |
| Construction et budgets | réussie ; `metalRendering` 19,6 Kio (budget 18 → 20), `three` 609,3 Kio (605 → 610, classes du chargeur HDR), total 1 845 Kio sous 1 850. `scans` et `environments` sont des blocs chargés à la demande. |
| Chargement réel | la fixture `tests/materialSwatch.fixture.html` affiche « textures photographiques · environnement photographié » ([ligne d'état](status-line.png)) |
| Vue 3D complète | studio 1 mois et 3 ans, jardin 6 mois, chute 80 mm à 1 mois ([captures](app.jpg)) |
| Autres finitions | inox brossé, aluminium satiné, acier brut, galvanisé ([captures](finishes.jpg)) |
| Coût | composition Corten 1024 px : 300 à 330 ms ; inox : 53 ms ; préparation des cinq couches, une fois par session : 460 ms (Node, même code que le navigateur) |
| Poids ajouté | 6,1 Mo dans `public/materials` (cartes 1024 px et deux HDR 1K) |

Captures : Chromium sans interface, WebGL 2 par SwiftShader, sur le serveur de développement. Pas de vérification sur WebKitGTK/Tauri ni sur vrai GPU.

## Limites

- **0,3 s de calcul sur le fil principal** à chaque changement de stade ou de finition scannée : un léger figement au déplacement du curseur. À déplacer dans un Web Worker.
- Les teintes viennent des photos, pas de tôles Oxymax : à recaler sur des échantillons d'âge connu photographiés avec une charte couleur.
- Le galvanisé, la peinture et l'inox poli restent procéduraux.
- La rouille brune intermédiaire (`rust_coarse_01`) est un scan de 2,2 m ramené à la tuile de 600 mm : son grain est plus fin que l'original.
