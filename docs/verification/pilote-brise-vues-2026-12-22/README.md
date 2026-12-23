# Pilote : 60 brise-vues du commerce dans l’application (22 décembre 2026)

**Avant correction, l’import refusait presque tout ce qu’un client enverrait** : 5 images de vendeurs sur 60 passaient telles quelles, 7 une fois recadrées. **Depuis la [correction du même jour](#correction), 57 et 60 passent.** 49 donnent un dessin fidèle ; les 11 autres sont des photos en situation, à reprendre.

Le pilote compte 20 panneaux par région (USA, Europe, Asie), de 12 vendeurs, tous en métal découpé. Il teste l’import, les alertes et la couverture du catalogue. **Il ne valide ni la tenue réelle ni les règles d’Oxymax.** « Meilleures ventes » n’est pas démontré : aucun vendeur ne publie ses ventes, et l’ordre retenu est celui de leurs pages. Douze des vingt panneaux asiatiques viennent d’un seul fabricant.

Aucune image n’est dans le dépôt : elles appartiennent aux vendeurs et ne doivent pas être copiées comme motifs. [pilote.json](pilote.json) garde les liens, les empreintes, les coins relevés, les réglages et les résultats.

<a id="correction"></a>

## Après correction de l’import

| Passage dans l’application | Avant | Après |
|---|---:|---:|
| Image du vendeur telle quelle, seuil 128 | 5 | 57 |
| Panneau redressé et recadré, seuil 128 | 7 | 60 |
| Même image, seuil réglé | 15 | 60, dont 49 fidèles |

- **P1.** Une image lue exactement garde le même tracé, au pixel près. Si la lecture stricte refuse, l’application retire les fragments de moins de 6 pixels, joint le métal aux contacts par un coin, puis retrace, sur une grille 2 ou 3 fois plus fine si besoin. Le lissage ne vient qu’en dernier : essayé plus tôt, il effaçait des nervures réelles de `6682f`. Il ne sert à aucune des 60 images recadrées au seuil réglé.
- **Perte annoncée.** L’onglet Motif et la comparaison indiquent la taille des détails qui ont pu disparaître : 3 pixels, soit 8 mm en médiane sur ces images et 35 mm au pire. Le masque affiché est celui qui a été tracé.
- **P2.** Une coupe au ras d’une découpe ne garde que le métal. Même correction pour l’intervalle entre deux panneaux.
- **P3.** WebP fixe accepté, au bouton et au dépôt. Le JPEG se dépose aussi.
- **Durée.** De 2 à 4 s en médiane selon le passage, 17 s au pire avec huit calculs en parallèle. La comparaison des contours, qui prenait jusqu’à une minute, reprend la méthode rapide du contrôle DXF.

**Ce que la correction ne règle pas.** Accepter une image ne la rend pas juste. Sur les 11 photos en situation fausses, 9 sont bloquées pour métal séparé, mais `f5886` et `ab02c` ne reçoivent que des avertissements. Une image brute contient aussi le décor autour du panneau : il faut la cadrer. Trois restent refusées telles quelles (`68220`, `4c534`, `efc4a`). Suite le 23 décembre : [lecture par la couleur et avertissement](../photos-en-situation-2026-12-23/README.md). [Redressement des photos de biais](../photos-de-biais-2026-12-23/README.md) (P5) le même jour. [P4 est corrigé](#p4-corrigé-le-23-décembre).

**Niveau de vérification.** Parcours Python réel de l’application sur les 60 images, écart au masque exact et fidélité contrôlée à l’œil. Message affiché dans une page de recette sans fenêtre, avec les réponses du vrai moteur. Pas encore revu dans l’application installée. Résultats par panneau : [apres-correction.json](apres-correction.json).

Les sections suivantes décrivent l’état **avant** correction.

## Import

| Passage | Acceptées par l’application | Cause des refus |
|---|---:|---|
| Image du vendeur telle quelle, réglages par défaut | 5 sur 60 | 49 contours refusés, 6 fichiers WebP non lus |
| Panneau redressé et recadré, seuil 128 | 7 sur 60 | contours refusés |
| Même image, seuil adapté | 15 sur 60 | contours refusés |
| Même image, préparée hors de l’application | 58 sur 60 | 2 contours auto-intersectés |

**Cause.** Le convertisseur renvoie un contour sans surface quand des pixels se touchent seulement par un coin ou qu’un détail fait un pixel. La lecture stricte ([raster.py](../../../src/oxypanel/raster.py)) refuse alors toute l’image. Le nettoyage des poussières vient après, donc il ne peut pas aider. Le cadrage aussi : le fond de la photo est tracé en entier avant d’être coupé.

**Préparation essayée** ([rejouer.py](rejouer.py)) : agrandir les petites images, lisser légèrement, retirer les fragments de moins de 7 mm², supprimer les contacts par un coin. L’application n’était pas encore modifiée.

**Fidélité, jugée à l’œil sur vignettes.** Les 38 images de studio sont toutes fidèles, ainsi que les 3 vues de biais sur fond uni. Sur 19 photos en situation, 8 sont fidèles, 9 fausses et 2 refusées. Feuillage, ombre ou reflet y ont la même luminosité que le métal : aucun seuil ne les sépare. Huit des neuf dessins faux portent l’alerte « métal séparé ». Le neuvième, `f5886`, ne reçoit que des avertissements : l’ombre portée y est devenue du métal.

## Défauts trouvés

| N° | Défaut | État |
|---|---|---|
| P1 | Une image réelle est presque toujours refusée, avec un message sans action possible (« Contour d’un pixel non isolé ») | Corrigé |
| P2 | Un cadrage qui coupe exactement au ras d’une découpe arrête l’analyse sur une erreur Python (`'NoneType' object has no attribute 'hausdorff_distance'`, [raster_cleanup.py](../../../src/oxypanel/raster_cleanup.py)). Reproduit avec une image de 100 × 240 pixels | Corrigé |
| P3 | Les fichiers WebP, 6 sur 60 ici, sont refusés | Corrigé |
| P4 | Une colonne claire au bord de l’image suffit à bloquer « Rigidité », sans ratio. Le message parle de flexion alors que le métal ne touche pas le poteau. En remettant trois pixels de métal, le blocage de `5118f` disparaît | [Corrigé](#p4-corrigé-le-23-décembre) le 23 décembre |
| P5 | Rien ne redresse une photo de biais (9 images sur 60) et rien ne propose de seuil : 128 par défaut, à régler à la main | Seuil proposé le [23 décembre](../photos-en-situation-2026-12-23/README.md) ; [redressement](../photos-de-biais-2026-12-23/README.md) le même jour |

## P4, corrigé le 23 décembre

**Un liseré vide au bord ne décide plus de la rigidité.** La contrainte est calculée sur le métal présent, avec la portée et la charge entières. Refermer le bord donne le même chiffre, à 0,04 près au plus.

| Panneau | Vide au bord | Part de la limite élastique | Bord refermé | « Rigidité » |
|---|---:|---:|---:|---|
| `ef76d` | 3,6 mm | 28 % | 28 % | À faire valider |
| `68614` | 8,8 mm | 39 % | 39 % | À faire valider (dessin faux, bloqué en découpe) |
| `5118f` | 3,6 mm | 79 % | 79 % | À faire valider |
| `fff97` | 2,5 mm | 108 % | 108 % | Bloqué |
| `32181` | 3,5 mm | 120 % | 120 % | Bloqué |
| `68220` | 8,0 mm | 121 % | 121 % | Bloqué |
| `0e6e6` | 4,8 mm | 133 % | 133 % | Bloqué |
| `4c534` | 2,0 mm | 134 % | 135 % | Bloqué |
| `24a1f` | 11,5 mm | 180 % | 184 % | Bloqué |
| `64f5e` | 2,3 mm | 249 % | 250 % | Bloqué |
| `16a0f` | aucun | aucune | aucune | Bloqué : 16 mm sans métal continu, dessin faux |

- **Deux messages remplacent celui sur la flexion.** « Métal absent au bord d’appui » : le bord est à refermer, ou l’image à recadrer ; à faire valider. « Panneau non porté » : une bande sans métal continu coupe le chemin vers les appuis ; bloqué, comme avant.
- **Tolérance provisoire** : 2 % de la portée, 15 mm au plus. Au-delà, le panneau reste non porté. Un vide au droit d’une traverse n’est jamais toléré.
- **La plupart des blocages étaient réels.** Trois panneaux sur onze passent « à faire valider ». Pour sept autres, un chiffre au-dessus de 100 % remplace l’absence de ratio.

Tableau rejoué avec la première lecture proposée par l’application : [rejouer-p4.py](rejouer-p4.py), [apres-p4.json](apres-p4.json). [Revu dans l’application installée](../recette-photos-2026-12-23/README.md) le 23 décembre, avec `5118f` et un panneau dessiné.

## Alertes, sur les 49 dessins fidèles, avant ces corrections

Calcul à 3 mm, deux poteaux et vent provisoires. Les petites cotes sont incertaines : un pixel vaut de 0,7 à 11,5 mm.

- **Verdict.** 27 bloqués, 17 à faire valider, 5 sans alerte. Avec le nettoyage des poussières à 100 mm², déjà présent dans l’application : 21, 23 et 5.
- **Métal séparé.** 13 panneaux, puis 3 avec ce nettoyage. Les dix autres portaient des fragments d’image de quelques mm².
- **Découpes proches.** 37 panneaux sous le seuil de démonstration de 8 mm. À 4 mm, il en reste 33. Ce seuil trie donc peu : il demande la valeur d’Oxymax.
- **Vent.** 19 panneaux reçoivent l’alerte, dont 13 avec un ratio chiffré au-dessus de 1. Les six autres ont une colonne sans métal au bord (P4) ; avec un bord rebouché, quatre restent au-dessus de 1, un passe et un n’a pas pu être rejoué. Beaucoup sont vendus en paravent, encadrés ou fixés à un mur : l’hypothèse des deux poteaux ne les décrit pas.
- **Ajourage.** Médiane 29 %, un seul panneau au-dessus de 50 % (53,5 %). Le repère provisoire de 50 % correspond à ce marché.

## Couverture du catalogue

Classement par famille visuelle, fait à l’œil.

| Famille | Panneaux | Dans la collection atelier |
|---|---:|---|
| Feuillage | 10 | Oui |
| Arbres et branches | 10 | **Non.** « Ramures » montre des tiges, pas un arbre |
| Lignes, fentes, chevrons | 7 | Oui |
| Rosaces et claustras orientaux | 7 | **Non** |
| Fleurs et prairie | 5 | **Non**, sauf un piquet graminées |
| Palmes | 4 | Partiel : « Frondes jumelles », petites feuilles |
| Cercles et spirales | 4 | Partiel : « Pluie de lumière », en trame |
| Cellules organiques | 4 | Oui |
| Bambou | 3 | Oui, dans un autre style |
| Abstrait | 3 | Non |
| Animaux | 2 | Non |
| Hexagones | 1 | Non |

Deux constructions manquent aussi : le motif limité au haut d’un panneau plein, et le paravent de trois cadres empilés.

## Suite proposée

1. ~~Corriger P1, P2 et P3.~~ Fait le 22 décembre.
2. ~~Proposer un seuil automatique, signaler une photo en situation, redresser une photo de biais, corriger P4.~~ Fait le 23 décembre.
3. Dessiner des motifs originaux pour les arbres, les rosaces et les fleurs, 22 panneaux sur 60.
4. Relancer ce pilote, puis décider d’une base plus large.

## Collecte et rejeu

Lecture lente et déclarée, `robots.txt` respecté, aucun refus contourné. Veradek a limité les lectures et n’a fourni qu’une image. Home Depot, Bunnings et Kapaga n’ont pas été lus (interdits ou injoignables). La région USA repose donc surtout sur trois vendeurs.

`PYTHONPATH=src .venv/bin/python docs/verification/pilote-brise-vues-2026-12-22/rejouer.py <dossier des images>` rejoue les passages avec le code présent. Le tableau « avant » demande le commit `c7ceecb`. Les résultats au bord de l’acceptation bougent avec l’arrondi : `f5886` plantait dans le premier banc et passe dans celui-ci, `91823` fait l’inverse au seuil 128. **Niveau de vérification** : parcours Python réel de l’application. La fenêtre de l’application n’a pas été utilisée.

## Les 60 panneaux

| Région | Page du vendeur | Famille | Prise de vue | Format en mm | Dessin obtenu |
|---|---|---|---|---|---|
| USA | [outdeco-noir · 494d0](https://outdecousa.com/steel-panels/black-steel-panels/) | cercles et spirales | plat | 914 × 1829 | fidèle |
| USA | [outdeco-noir · cac92](https://outdecousa.com/steel-panels/black-steel-panels/) | lignes, fentes, chevrons | plat | 914 × 1829 | fidèle |
| USA | [outdeco-noir · d577b](https://outdecousa.com/steel-panels/black-steel-panels/) | feuillage | plat | 914 × 1829 | fidèle |
| USA | [outdeco-noir · c4b36](https://outdecousa.com/steel-panels/black-steel-panels/) | lignes, fentes, chevrons | plat | 914 × 1829 | fidèle |
| USA | [outdeco-noir · 6eb72](https://outdecousa.com/steel-panels/black-steel-panels/) | palmes | plat | 914 × 1829 | fidèle |
| USA | [outdeco-noir · 7e19d](https://outdecousa.com/steel-panels/black-steel-panels/) | rosaces et claustras orientaux | plat | 914 × 1829 | fidèle |
| USA | [outdeco-rouille · 0e1c8](https://outdecousa.com/steel-panels/oxy-shield-panels/) | bambou | plat | 914 × 1829 | fidèle |
| USA | [outdeco-rouille · 18809](https://outdecousa.com/steel-panels/oxy-shield-panels/) | cercles et spirales | plat | 914 × 1829 | fidèle |
| USA | [lasercutarts · d7eb4](https://lasercutarts.com/product/abstract-rectangles-privacy-panels/) | lignes, fentes, chevrons | plat | 1524 × 610 | fidèle |
| USA | [lasercutarts · ef76d](https://lasercutarts.com/product/half-sun-privacy-screen/) | abstrait | plat | 914 × 1829 | fidèle |
| USA | [lasercutarts · da246](https://lasercutarts.com/product/octopus-panel/) | animaux | plat | 1524 × 610 | fidèle |
| USA | [lasercutarts · 72912](https://lasercutarts.com/product/3d-privacy-panel/) | lignes, fentes, chevrons | plat | 1219 × 762 | fidèle |
| USA | [lasercutarts · 64f5e](https://lasercutarts.com/product/3d-circle-privacy-panel/) | abstrait | plat | 1219 × 762 | fidèle |
| USA | [lasercutarts · 0e6e6](https://lasercutarts.com/product/abstract-trees-privacy-panel/) | arbres et branches | plat | 762 × 1524 | fidèle |
| USA | [coastal · a8746](https://www.coastalmetalart.com/products/accera-metal-trellis-privacy-screen) | arbres et branches | scène face | 900 × 1800 (supposé) | faux |
| USA | [coastal · 7374a](https://www.coastalmetalart.com/products/cozumel-metal-trellis-privacy-screen) | palmes | scène face | 900 × 1800 (supposé) | refusé |
| USA | [coastal · 68220](https://www.coastalmetalart.com/products/paros-metal-trellis-privacy-screen) | lignes, fentes, chevrons | scène face | 900 × 1800 (supposé) | faux |
| USA | [coastal · 4c534](https://www.coastalmetalart.com/products/asmara-metal-trellis-privacy-screen) | abstrait | scène face | 900 × 1800 (supposé) | refusé |
| USA | [veradek · 6899f](https://veradek.com/products/flowleaf-privacy-screen-set) | feuillage | plat | 1194 × 1905 (supposé) | fidèle |
| USA | [wayfair · c1118](https://www.wayfair.com/outdoor/pdp/stratco-metal-privacy-screen-srtj1015.html) | feuillage | plat | 900 × 1800 (supposé) | fidèle |
| Europe | [john-steel · efc4a](https://www.john-steel.com/en/blog/post/outdoor-design-trending-uses-of-privacy-panels-in-2024.html) | fleurs et prairie | scène face | 900 × 1500 (supposé) | faux |
| Europe | [john-steel · 68614](https://www.john-steel.com/en/garden-panels/268-leaf-panel-in-corten-steel-180-x-90-cm.html) | feuillage | scène biais | 900 × 1800 | faux |
| Europe | [john-steel · 4061f](https://www.john-steel.com/en/garden-panels/269-corten-steel-scales-panel-180-x-90-cm.html) | cellules organiques | scène biais | 900 × 1800 | faux |
| Europe | [john-steel · f5886](https://www.john-steel.com/en/garden-panels/512-woodland-pattern-corten-steel-panel-180-x-90-cm.html) | arbres et branches | scène biais | 900 × 1800 | faux |
| Europe | [john-steel · ab02c](https://www.john-steel.com/en/garden-panels/513-tropical-foliage-corten-steel-decorative-panel-180-x-90-cm.html) | palmes | scène face | 900 × 1800 | faux |
| Europe | [jabo · 03059](https://jabo-design.de/shop/sichtschutzelement-aus-cortenstahl-mit-motiv/) | bambou | plat | 900 × 1800 (supposé) | fidèle |
| Europe | [jabo · 85a4e](https://jabo-design.de/shop/sichtschutzelement-inkl-pfosten-baum-unter-sonne/) | arbres et branches | plat | 900 × 1800 (supposé) | fidèle |
| Europe | [jabo · 8949b](https://jabo-design.de/shop/sichtschutzelement-inkl-pfosten-loewenzahn-unter-spiralsonne/) | fleurs et prairie | plat | 900 × 1800 (supposé) | fidèle |
| Europe | [luxury · 4bfd1](https://www.luxuryscreens.co.uk/product/corten-steel-no195-metal-garden-screen/) | rosaces et claustras orientaux | scène face | 900 × 1800 | fidèle |
| Europe | [luxury · 3e0e1](https://www.luxuryscreens.co.uk/product/corten-steel-no54-metal-garden-screen/) | palmes | scène face | 900 × 1800 | fidèle |
| Europe | [luxury · 0d061](https://www.luxuryscreens.co.uk/product/corten-steel-no258-metal-garden-screen/) | feuillage | scène face | 900 × 1800 | fidèle |
| Europe | [luxury · b8bdd](https://www.luxuryscreens.co.uk/product/corten-steel-no30-metal-garden-screen/) | cercles et spirales | scène face | 900 × 1800 | fidèle |
| Europe | [luxury · 26be2](https://www.luxuryscreens.co.uk/product/corten-steel-no226-metal-garden-screen/) | cellules organiques | scène face | 900 × 1800 | fidèle |
| Europe | [luxury · 96f40](https://www.luxuryscreens.co.uk/product/corten-steel-no145-metal-garden-screen/) | lignes, fentes, chevrons | scène face | 900 × 1800 | fidèle |
| Europe | [luxury · fff97](https://www.luxuryscreens.co.uk/product/corten-steel-no222-metal-garden-screen/) | arbres et branches | scène biais | 900 × 1800 | fidèle |
| Europe | [luxury · e74ba](https://www.luxuryscreens.co.uk/product/corten-steel-no231-metal-garden-screen/) | arbres et branches | scène biais | 900 × 1800 | fidèle |
| Europe | [gartenmetall · 32181](https://www.gartenmetall.de/motivwand-vista-triologie/parent-vista-triologie) | fleurs et prairie | plat | 1000 × 1800 (supposé) | fidèle |
| Europe | [starkgreensmith · a718f](https://www.starkandgreensmith.com/product/asanoha-powder-coated-garden-screen/) | rosaces et claustras orientaux | plat | 895 × 1780 | fidèle |
| Europe | [starkgreensmith · dfb2f](https://www.starkandgreensmith.com/product/branches-corten-garden-screening-kit/) | feuillage | plat | 895 × 1780 | fidèle |
| Europe | [starkgreensmith · 19c41](https://www.starkandgreensmith.com/product/burst-corten-garden-screening-kit/) | feuillage | plat | 895 × 1780 | fidèle |
| Asie | [gardensteelarts · b05ee](https://www.gardensteelarts.com/garden-screen-panels/62590555.html) | cellules organiques | plat | 900 × 1800 | fidèle |
| Asie | [gardensteelarts · 14efd](https://www.gardensteelarts.com/garden-screen-panels/62594170.html) | cellules organiques | plat | 600 × 1800 (supposé) | fidèle |
| Asie | [gardensteelarts · d1ff1](https://www.gardensteelarts.com/garden-screen-panels/62594170.html) | rosaces et claustras orientaux | plat | 1200 × 1800 (supposé) | fidèle |
| Asie | [gardensteelarts · 6d8e5](https://www.gardensteelarts.com/garden-screen-panels/62540770.html) | bambou | plat | 900 × 1800 | fidèle |
| Asie | [gardensteelarts · 5118f](https://www.gardensteelarts.com/garden-screen-panels/62540770.html) | feuillage | plat | 900 × 1800 | fidèle |
| Asie | [gardensteelarts · 2fb9c](https://www.gardensteelarts.com/garden-screen-panels/62540612.html) | arbres et branches | biais | 900 × 1800 | fidèle |
| Asie | [gardensteelarts · 57cbf](https://www.gardensteelarts.com/fence-screen-panels/62594309.html) | lignes, fentes, chevrons | plat | 1200 × 1800 (supposé) | fidèle |
| Asie | [gardensteelarts · 6a80e](https://www.gardensteelarts.com/fence-screen-panels/62594322.html) | arbres et branches | biais | 800 × 1800 (supposé) | fidèle |
| Asie | [gardensteelarts · 6ab42](https://www.gardensteelarts.com/fence-screen-panels/62594322.html) | arbres et branches | plat | 1200 × 1800 (supposé) | fidèle |
| Asie | [gardensteelarts · 81a86](https://www.gardensteelarts.com/fence-screen-panels/62594560.html) | arbres et branches | plat | 900 × 1800 | fidèle |
| Asie | [made-in-china · 464bd](https://fsbojun.en.made-in-china.com/product/ZfVUHAkuhvpM/China-Precision-Laser-Cut-Metal-Privacy-Screen-Panel-for-Outdoor-Garden-Decor.html) | cercles et spirales | plat | 900 × 1800 (supposé) | fidèle |
| Asie | [made-in-china · 6427d](https://haoyangmetal.en.made-in-china.com/product/LvXxJzKPXNrB/China-Outdoor-Corten-Steel-Decorative-Laser-Cut-Garden-Privacy-Fence-Screen.html) | feuillage | plat | 1200 × 1900 (supposé) | fidèle |
| Asie | [made-in-china · 6682f](https://haoyangmetal.en.made-in-china.com/product/cdUTCLKjySkW/China-Modern-Design-Decorative-Indoor-Room-Home-Metal-Laser-Cut-Corten-Steel-Screen.html) | fleurs et prairie | biais | 1200 × 1800 (supposé) | fidèle |
| Asie | [made-in-china · 8a2e2](https://haoyangmetal.en.made-in-china.com/product/BXvnaWkdlCph/China-Corten-Steel-Rectangular-Screen-with-Customized-Pattern-Laser-Cut-Fence-Panel.html) | fleurs et prairie | plat | 1000 × 1800 (supposé) | fidèle |
| Asie | [made-in-china · 14e53](https://frank-mesh.en.made-in-china.com/product/cAFrBWlKrSUk/China-Abstract-Art-Laser-Cut-Aluminum-Wall-Screen.html) | hexagones | plat | 900 × 770 (supposé) | fidèle |
| Asie | [made-in-china · a39a6](https://zhuokai-wiremesh.en.made-in-china.com/product/iaOpNxRUCCVv/China-Custom-Dubai-New-Classical-Laser-Cut-Gate-Window-Metal-Room-Divider-Screen.html) | rosaces et claustras orientaux | scène face | 1100 × 1800 (supposé) | faux |
| Asie | [made-in-china · 16a0f](https://hklsmetal.en.made-in-china.com/product/OdhaWgNEnytf/China-Laser-Cut-Stainless-Steel-Partition-Screen-for-Modern-Interior-Spaces.html) | rosaces et claustras orientaux | scène biais | 850 × 1800 (supposé) | faux |
| Asie | [gardensteelarts · 3bc94](https://www.gardensteelarts.com/fence-screen-panels/62673115.html) | animaux | plat | 940 × 1800 (supposé) | fidèle |
| Asie | [made-in-china · 24a1f](https://orientalu.en.made-in-china.com/product/oZXGtQgOCkrV/China-PVC-Metal-Aluminium-Laser-Cut-Screen-Decorative-Aluminum-Laser-Cut-Panels.html) | rosaces et claustras orientaux | plat | 1200 × 1800 (supposé) | fidèle |
| Asie | [gardensteelarts · 91823](https://www.gardensteelarts.com/fence-screen-panels/62594560.html) | feuillage | plat | 580 × 1800 (supposé) | fidèle |
