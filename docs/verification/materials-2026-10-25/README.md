# Corten selon l'exposition et chants selon la coupe — 25 octobre 2026

Lots M1 et M3 de la [proposition PBR](../../product/PROPOSITIONS_PBR_2026-10-25.md). Le Corten n'a plus trois finitions figées : un curseur **3D → Apparence du matériau → Exposition du Corten** va de la livraison (calamine gris-bleu, métallique) à « 3 ans et plus » (patine brun violacé, mate). Les taches de rouille naissent, s'étendent puis se rejoignent ; une carte ORM (rugosité, métal) garde la calamine métallique et la rouille mate sur la même tôle. Les chants suivent le procédé : oxyde noir à l'oxygène (acier, Corten), puis rouille un peu plus sombre que la face ; clairs à l'azote (inox, aluminium) ; revêtus pour la peinture. Les préférences passent en `schema_version: 2` ; `corten-raw`, `-young` et `-aged` deviennent Livraison, 1 mois et 1 an.

Aperçu indicatif : ni simulation de corrosion, ni teintes mesurées sur des tôles Oxymax. Les SVG, DXF, masses et calculs ne changent pas.

## Teintes

Les teintes de rouille de la proposition sont des **estimations**. L'albédo a été corrigé en trois passes pour que le rendu sous l'éclairage studio (ACES, environnement PMREM, lumière directionnelle) retombe sur elles ; mesure : couleur moyenne des pixels de tôle, trous et fond exclus, Chromium sans interface avec SwiftShader.

| Stade | Rendu | Teinte visée (estimée) |
|---|---|---|
| 3 mois | `#9C5835` | `#A25B31` |
| 6 mois | `#884E36` | `#8A4F32` |
| 1 an | `#6C4032` | `#6E402C` |
| 3 ans et plus | `#53352E` | `#543227` |

Le reste de bleu vient du reflet du studio sur l'oxyde mat ; l'albédo ne peut pas le retirer davantage. À recaler sur des photographies d'échantillons d'âge connu, sous ciel couvert, avec une charte couleur.

## Captures

- [Les sept stades](corten-exposure.jpg), tôle 600 × 900 mm, 3 mm, éclairage studio.
- [Chant coupé à l'oxygène, 1 mois](corten-edge-1m.jpg), chute 80 × 80 mm.
- [Ambiance jardin, 1 an](corten-garden-1y.jpg).

## Limite connue

La tuile de 240 mm se répète : aux stades 2 semaines et 1 mois, les taches dessinent une trame visible sur une grande tôle. Doubler la tuile coûte 360 ms de calcul par changement sur le fil principal ; la carte macro calculée dans un Web Worker (M5) le résoudra.

## Après la fusion de P1 (faces en tuiles, construites dans un Web Worker)

Mêmes captures sur le solide construit dans le Worker : 3 mois rendu `#9C5835`, identique. Scène du motif `atelier-gradient` (900 × 1800 mm, 220 trous, 75 tuiles de 150 mm) publiée par le moteur : aucune jointure visible en Corten ni en inox brossé ([capture](tiled-scene.jpg)). La fixture `tests/materialAging.fixture.html` accepte `?source=/scene.json` pour afficher une scène du moteur.
