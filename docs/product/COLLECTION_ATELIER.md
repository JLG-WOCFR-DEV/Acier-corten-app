# Collection atelier — vingt-trois motifs originaux

État au 25 septembre 2026 : sources, géométrie et DXF vérifiés ; résistance mécanique non évaluée pour ce corpus.

Le brief comporte quatre motifs végétaux, trois géométriques, trois jeux de lignes/perforations et deux compositions continues sur trois panneaux. Le 27 octobre 2026, quatre variantes sous 45 % d’ajour s’y ajoutent à côté de leurs originaux, conservés : Ramures denses, Bambou serré, Cellules épaisses et Canopée sur lattes (voir l’[étude brise-vue](ETUDE_BRISE_VUE_2026-10-26.md)). La [collection commerciale Veradek](https://veradek.com/collections/outdoor-privacy-screens), consultée le 25 septembre 2026, sert de référence aux familles de produits. Aucun dessin commercial, DXF ou photo vectorisée n’est repris. Aucune revendication de meilleure vente.

## Paramètres communs

- Chaque panneau mesure 900 × 1 800 mm, avec une bordure métallique continue de 45 mm. Quatre motifs à lignes ou fentes reprennent les formats du commerce 1 100 × 1 800 et 1 200 × 1 800 mm, avec la même bordure. Trois piquets de 500 × 1 600 mm se plantent sur deux piques de 200 mm : le catalogue les déclare « planté au sol », le projet s’ouvre avec cette pose, et leur référence est à 5 mm (à 3 mm, ils plient sous le vent provisoire).
- Les triptyques occupent 2 760 × 1 800 mm : trois tôles séparées par deux espaces de 30 mm.
- Le noir du SVG représente le métal conservé. Les sources sont générées par `src/oxypanel/decorative_motifs.py`.
- Les masses ci-dessous utilisent une épaisseur de 3 mm et une masse volumique expérimentale de 7 850 kg/m³. Elles excluent cadre et fixations.
- L’ajourage exclut les espaces entre panneaux. Les valeurs sont des références liées à une empreinte, à recalculer après modification.

| Motif | Composition | Panneaux | Ajourage | Masse totale à 3 mm |
|---|---|---:|---:|---:|
| Ramures | Trois branches élancées dessinent une ramure reliée au pourtour. | 1 | 60.8 % | 15.0 kg |
| Ramures denses | Variante de Ramures sous 45 % d’ajour : tiges, branches et feuilles plus larges et plus serrées. | 1 | 40.7 % | 22.6 kg |
| Feuilles larges | Grandes feuilles alternées, espacées pour laisser lire leurs silhouettes. | 1 | 18.1 % | 31.2 kg |
| Frondes jumelles | Deux frondes verticales composées de folioles fines et régulières. | 1 | 12.6 % | 33.4 kg |
| Bambou | Cannes décalées, nœuds et feuilles composent un rideau végétal. | 1 | 56.6 % | 16.6 kg |
| Bambou serré | Variante de Bambou sous 45 % d’ajour : cannes deux fois plus larges et feuilles élargies, dégagées des liens. | 1 | 40.2 % | 22.8 kg |
| Chevrons | Des rubans en chevron arrondis rythment toute la hauteur. | 1 | 17.9 % | 31.3 kg |
| Treillis | Des ouvertures en losange composent un réseau régulier. | 1 | 24.6 % | 28.8 kg |
| Cellules | Une mosaïque de cellules irrégulières, avec une trame de métal continue. | 1 | 60.6 % | 15.0 kg |
| Cellules épaisses | Variante de Cellules sous 45 % d’ajour : la même mosaïque avec une trame de métal plus large. | 1 | 41.1 % | 22.5 kg |
| Fentes décalées | Des fentes longues et arrondies, interrompues selon un rythme décalé. | 1 | 24.8 % | 28.7 kg |
| Fentes décalées 1100 | Les fentes décalées, raccourcies à 300 mm pour tenir au vent sur 1 100 mm de large. | 1 | 19.0 % | 37.8 kg |
| Fentes décalées 1200 | Les fentes décalées, raccourcies à 300 mm pour tenir au vent sur 1 200 mm de large. | 1 | 19.1 % | 41.1 kg |
| Lignes interrompues 1100 | Des bandes horizontales arrondies, coupées par des ponts décalés d’une rangée à l’autre ; 1 100 mm de large. | 1 | 25.3 % | 34.9 kg |
| Lignes interrompues 1200 | Des bandes horizontales arrondies, coupées par des ponts décalés d’une rangée à l’autre ; 1 200 mm de large. | 1 | 26.3 % | 37.5 kg |
| Ondulations | Des courbes verticales parallèles dessinent un mouvement souple. | 1 | 24.5 % | 28.8 kg |
| Pluie de lumière | Des perforations circulaires changent progressivement de diamètre. | 1 | 17.1 % | 31.6 kg |
| Canopée | Une grande branche traverse trois panneaux dans une composition continue. | 3 | 73.9 % | 29.8 kg |
| Canopée sur lattes | Variante de Canopée sous 45 % d’ajour : une branche plus pleine se détache sur des lattes horizontales. | 3 | 41.0 % | 67.6 kg |
| Horizon | Des lignes ondulantes parcourent les trois panneaux sans répétition de tuile. | 3 | 20.6 % | 90.9 kg |
| Piquet fentes | Panneau à planter de 1 600 × 500 mm, pique de 200 mm : fentes verticales en deux rangées décalées. Tient le vent provisoire à 5 mm. | 1 | 28.2 % | 22.5 kg à 5 mm |
| Piquet bambou | Panneau à planter de 1 600 × 500 mm, pique de 200 mm : trois cannes sur un socle plein. Tient le vent provisoire à 5 mm. | 1 | 35.7 % | 20.2 kg à 5 mm |
| Piquet graminées | Panneau à planter de 1 600 × 500 mm, pique de 200 mm : brins d’herbe découpés en éventail. Tient le vent provisoire à 5 mm. | 1 | 20.3 % | 25.0 kg à 5 mm |

## Vérification et maintenance

Les vingt-neuf panneaux ont une seule composante métallique, passent les contrôles géométriques du périmètre supporté et sont exportés puis relus en DXF. Depuis le 26 octobre 2026, Ramures, Bambou, Cellules et les trois panneaux de Canopée dépassent 50 % d’ajour : ils portent la seule alerte `OPEN_AREA` (risque de voilage à la découpe, repère provisoire de l’[étude brise-vue](ETUDE_BRISE_VUE_2026-10-26.md)) et le catalogue les attend « à examiner ». Leurs variantes, entre 40 et 41 % d’ajour, n’ont aucun constat. La première version de Ramures présentait une proximité de 4,617 mm ; les extrémités de ses branches ont été déplacées vers l’intérieur. Le seuil de 8 mm est conservé. Aucune optimisation mécanique ni qualification atelier n’est déduite de ces contrôles.

Les miniatures utilisent exactement les SVG source. Le mode « En situation » applique une teinte Corten au même masque SVG sur un décor schématique ; il ne simule ni une patine réelle, ni un montage calculé.

```sh
.venv/bin/python scripts/build_decorative_corpus.py --out /tmp/corpus-verification-unique
# Après examen des résultats : ajouter --install à une génération dans un nouveau dossier.
```

Le script refuse l’installation si un contrôle échoue, préserve les alias historiques et incrémente la version du motif si son empreinte change. Un dessin identique garde son fichier livré, même si une autre machine ordonne ses trous ou arrondit ses décimales autrement. La génération conserve les résultats détaillés et les DXF dans le dossier de sortie.

### Segments microscopiques retirés (29 décembre 2026)

Les unions et arrondis du générateur laissaient dans neuf motifs des segments de découpe inférieurs à 0,05 mm, jusqu’à 10⁻⁹ mm, qui passaient dans le DXF d’atelier. `build()` les retire désormais et un test refuse leur retour. Trous et dimensions sont inchangés ; les quatorze autres motifs gardent leur fichier à l’octet près.

| Motif | Segments < 0,05 mm avant | Sommets avant → après | Écart maximal du contour |
|---|---:|---:|---:|
| Ramures | 565 | 4 562 → 3 997 | 0,002 mm |
| Ramures denses | 504 | 5 573 → 5 069 | 0,006 mm |
| Bambou serré | 196 | 9 624 → 9 426 | 0,010 mm |
| Canopée | 828 | 5 463 → 4 635 | < 0,001 mm |
| Canopée sur lattes | 522 | 9 571 → 9 122 | 0,011 mm |
| Horizon | 27 | 3 351 → 3 324 | < 0,001 mm |
| Ondulations | 32 | 2 164 → 2 132 | < 0,001 mm |
| Piquet bambou | 27 | 3 212 → 3 187 | 0,004 mm |
| Piquet graminées | 120 | 964 → 844 | 0,005 mm |

La surface de métal change de moins de 0,1 mm² par motif. Aucun constat ni verdict d’analyse ne change. Le compteur interne de porte-à-faux baisse (de 11 à 1 pour Ramures denses, de 20 à 5 pour Canopée) : les cas disparus sont de fins éclats le long des bords, dont la liste changeait déjà pour 0,01 mm d’écart du rayon de mesure. Les bases de poids propre du navigateur, liées à l’empreinte des sources et hors Git, ont été reconstruites le jour même pour ces neuf motifs ([bilan](../verification/gpt-site-poids-propre-2026-11-16/README.md#motifs-nettoyés-29-décembre-2026)) ; un autre poste doit les reconstruire aussi ; l’application de bureau n’en dépend pas.

Voir le [bilan de validation](../implementation/PRO2_CORPUS_2026-09-25.md).
