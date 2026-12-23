# Étude du marché des brise-vue ajourés — motifs, formats, découpe

État au 26 octobre 2026. Veille sur des sites marchands (FR, DE, UK, US, NZ/AU). **Aucune donnée de ventes réelle n'est publique** : la popularité est estimée par le nombre d'avis, la présence chez plusieurs revendeurs et la largeur des gammes. Les règles de découpe proposées ici sont **provisoires** et restent à confirmer avec Oxymax (voir la [roadmap §8](ROADMAP_2026-10-21.md)).

## 1. Formats relevés

| Format (H × L, mm) | Épaisseur | Exemples | Prix constaté |
|---|---|---|---|
| 1800 × 900 (ou 850) | 1,5 – 3 mm | John Steel « Leaf », « Grid », claustra (1,5 mm, S355J0WP) ; Hornbach floraworld « Querstreifen » (1,5 mm) ; casa.pro (Amazon, ManoMano) ; madecoupesurmesure (Leroy Merlin, 3 mm, plis arrière) | 139 – 325 € |
| 1800 × 1100 / 1500 × 1100 / 1200 × 1100 | 2 – 3 mm | Adezz (2 mm, deux côtés pliés, profils en T) ; Design Junction NZ (3 mm, cadre alu possible) | 690 – 740 NZ$ ; Lump AU dès 725 AU$ |
| 1800 × 1200 et lots de 3 (≈ 1830–1930 × 1200) | 1,5 mm galva ou Corten | casa.pro « Kilsturd » ; marché US : VEVOR, Veradek, Dovelina, Elevens (72–76″ × 47″) | 140 – 300 € / 200 – 300 $ |
| 1600 × 500 dont **pique de 200 mm** | non indiquée | Kapaga (vendu par 2 ou 4, sans poteau) | 218 € les 2 |
| 1500 × 500 à 750, 1800 × 600 / 300 | 0,6 – 2 mm | IDMarket, Nortene (tôle 0,6 mm dans un cadre), Zen Man (2 mm), The Steel Gallery UK | 38 – 330 € |
| Piquets décoratifs 1100 – 1160 × 330 – 600 | — | « Allium », silhouettes | 60 – 90 € |

Constats :

- **1800 × 900 est le standard européen** ; la collection atelier (900 × 1 800, bordure 45 mm) est alignée.
- **1,5 mm** domine l'entrée de gamme, **2 mm** le milieu (Adezz, Zen Man, Home Deluxe), **3 mm** le haut de gamme (Design Junction, madecoupesurmesure).
- Le haut de gamme **plie les chants** (Adezz, madecoupesurmesure) : rigidité et fixation cachée, sans augmenter l'épaisseur.
- En surface de tôle, le prix public tourne autour de **100 – 220 €/m²** en Europe pour le standard, plus de 400 €/m² pour le sur-mesure NZ/AU.

## 2. Familles de motifs

| Famille | Exemples | Poids commercial |
|---|---|---|
| **Végétal figuratif** : feuilles, bambou, roseaux, graminées, monstera, fleurs, branches | Kapaga (bambou, roseaux, buissons, feuilles, fleurs, herbes…), John Steel « Leaf », Dovelina « Leaf » / « Flowleaf », Design Junction « Monstera », « Drop Flower » | **Le plus représenté**, surtout sur les petits formats et le grand public |
| **Lignes et fentes** : bandes horizontales ou verticales, persiennes | Hornbach « Querstreifen », Design Junction « Horizontal/Vertical Lines », Veradek « Linear » (5,0/5, 22 avis), Takywep, « Louvered » | Gamme « moderne », présente chez presque tous les vendeurs |
| **Géométrique en trame** : grille, carrés, chevrons, losanges, pavés | John Steel « Grid », casa.pro « Kekan » (chevrons), Dovelina « Square » / « Block », PexFix « Cobble », Design Junction « Squares N Squares » / « Tetris » | Solide en milieu de gamme |
| **Abstrait organique** : ondes, échos, cellules | Adezz « Abstrait », Design Junction « EchoLines », « Harmony » | Surtout haut de gamme |
| **Silhouettes animales** : cerfs, chevaux, oiseaux | Kapaga « Deer », « Horse », « Grass with Bird » | Niche, petits formats |

Adezz classe sa gamme en trois familles : Basic, Abstrait et Naturel. Lump (AU) annonce plus de 100 dessins standard et retouche l'opacité selon la réglementation locale. Les fabricants vendent la **discrétion** (« 95 % privacy » chez Veradek, « 25 % » chez Lump) plus qu'un taux d'ajourage : l'indice d'occultation de l'app (`metrics.occlusion`) répond à cet argument.

## 3. Ce qui se vend, faute de mieux

Avis clients relevés le 26 octobre 2026 :

- **Amazon.fr, Corten** : panneaux étroits plantés **160 × 50** (Kapaga, 119 avis), piquet fleuri 116 × 33 (84 avis). Les grands panneaux 180 × 90 / 120 (casa.pro) ont 15 à 32 avis.
- **Amazon.com, métal** : paravents de 3 panneaux autoportants (VEVOR, 113 avis), panneaux 76 × 35″ « Perilla » (Elevens, 141 avis).
- Le grand public achète des **petits formats autoportants ou à planter, sans poteau, à 100 – 250 €**. Le grand panneau 1800 × 900 se vend surtout chez les spécialistes et les GSB. Le sur-mesure se vend sur projet (AU/NZ).

## 4. Risques de découpe

Règles publiées par les sous-traitants (pièces techniques, e = épaisseur) :

| Règle | Valeurs publiées |
|---|---|
| Trou minimal | 0,5 e (SendCutSend, PCBWay) · 0,8 e (fabricant français) · 1 e (Fabcon) · 1,5 e (Ponoko) |
| Pont minimal | 0,5 e (Fabcon, SendCutSend) |
| Écart entre contours, tôle mince | ≈ 1 e (Fabcon, pour dissiper la chaleur) |
| Distance au bord | 1 – 1,5 e |
| Matière enlevée | **au-delà de 50 %, risque de voilage nettement accru** (SendCutSend) |

Ces minima visent des petites pièces. Un panneau de 1,6 m² ajouré a d'autres problèmes : libération des contraintes de laminage (ondulation sur les grandes pièces), ponts longs qui vrillent, pointes qui brûlent, nombre d'amorçages qui fait monter le prix.

Risque par famille :

- **Lignes et fentes** : faible si les nervures sont larges. Danger : nervures longues et fines qui vibrent ou se tordent ; il faut les interrompre (le motif « Fentes décalées » le fait déjà).
- **Trame géométrique** : faible à moyen. Chaleur répartie, mais beaucoup d'amorçages.
- **Végétal figuratif** : **le plus risqué**. Pointes de feuilles, tiges fines, îlots dans les feuilles, angles aigus.
- **Perforations** : risque faible, mais coût élevé (un amorçage par trou) et trous < e déconseillés.

## 5. Zone de confort proposée (provisoire, pour 2 mm)

| Paramètre | Limite fournisseur | **Confort proposé** |
|---|---|---|
| Épaisseur | 1,5 – 3 mm | **2 mm** (≈ 25 kg en 900 × 1 800 plein, contre 19 kg à 1,5 mm et 38 kg à 3 mm) |
| Ajourage | jusqu'à ~70 % vu dans le commerce | **20 – 45 %**, jamais plus de 50 % |
| Pont / nervure | 0,5 e = 1 mm | **≥ 2 e = 4 mm** ; **≥ 3 e = 6 mm** si le pont dépasse ~100 mm ou porte un îlot |
| Plus petite ouverture | 0,5 – 1,5 e | **≥ 1,5 e = 3 mm** de petite dimension |
| Pointe (métal ou vide) | — | angle ≥ 30°, largeur ≥ 2 e à 2 e du bout |
| Rayon des angles intérieurs | ≈ kerf | ≥ e/2 |
| Bordure pleine | 1 – 1,5 e | **40 – 50 mm**, ou chant plié |
| Répartition | — | ajourage homogène, pas de grand vide d'un seul côté |

À noter pour la collection atelier : **Ramures (68 %), Bambou (66 %), Cellules (61 %) et Canopée (77 %)** dépassent le seuil de 50 % de matière enlevée. Ce sont les premiers à faire tester en découpe réelle ou à décliner en version moins ajourée.

## 6. Pistes pour la collection et l'app

Par ordre de ventes probables et de faible risque :

1. **Lignes et fentes** en 1800 × 900 et 1800 × 1100, ajourage 20 – 35 %. Peu de risque, demande « moderne » constante.
2. **Panneau à planter 1600 × 500 avec pique de 200 mm**, graminées ou bambou simplifiés. Meilleur volume constaté sur Amazon.fr, sans poteau. La petite pièce limite le voilage et trois panneaux tiennent sur une tôle de 1500 de large.
3. **Végétal stylisé à grandes formes** (type « Feuilles larges », 18 %) plutôt que des frondes fines. On garde l'attrait du végétal sans les pointes.
4. **Trames chevrons / grille / losanges** (déjà Chevrons, Treillis) en variante 1800 × 1200.
5. **Triptyques continus** (Canopée, Horizon) comme offre haut de gamme, à valider en découpe d'abord.

Pour l'app :

- Profil « **Confort 2 mm** » reprenant le §5 comme préréglage, à côté du profil Oxymax.
- Alerte d'ajourage au-delà de 50 %.
- Formats 1600 × 500 (+ pique), 1800 × 1100 et 1800 × 1200, avec l'option chant plié.

### Suite donnée le 26 octobre 2026

- **Alerte `OPEN_AREA`** (`flatness.py`, critère Planéité) : au-delà de 50 % d'ajour global, repère provisoire. L'établi affiche une ligne « Ajour global » et le repère se place sur la zone la plus ouverte. Ramures, Bambou, Cellules, Canopée et l'arbre d'exemple du brief (57,6 %) la portent.
- **Préréglage « Confort 2 mm »** dans le profil atelier : ponts 4 mm, ouvertures 3 mm, bordure 40 mm, rayon intérieur 1 mm, facteurs k 2 / 1,5 / 2 (à 3 mm : ponts 6 mm, ouvertures 4,5 mm). Les règles restent provisoires et une règle confirmée n'est jamais remplacée. L'épaisseur reste un texte, sans plage chiffrée, pour ne pas bloquer un projet en 3 mm.

- **Variantes sous 45 %** (27 octobre 2026), à côté des originaux conservés : Ramures denses (40,7 %), Bambou serré (40,2 %), Cellules épaisses (41,1 %) et Canopée sur lattes (41,0 %). Aucune ne porte de constat. Canopée garde sa branche, plus pleine, posée sur des lattes horizontales : épaissir seulement la branche la rendait illisible.
- **Formats 1 800 × 1 100 et 1 800 × 1 200** (27 octobre 2026) : Fentes décalées et Lignes interrompues dans les deux largeurs, de 19 à 26 % d'ajour. Entre deux poteaux, la portée plus longue a imposé des fentes de 300 mm au lieu de 410 mm (0,90 de la limite élastique en 1 200 à 3 mm). Les lignes sont coupées en trois par des ponts décalés : aucune nervure ne dépasse le tiers de la largeur.
- **Règle « pont long »** (`LONG_BRIDGE`, critère Découpe) : un pont entre deux découpes de plus de 100 mm doit faire 1,5 fois le pont minimal (12 mm aux réglages de démonstration, 6 mm avec le profil Confort 2 mm). Valeurs provisoires ; aucun motif du catalogue n'est touché.
- **Pose « planté au sol »** dans « Site et pose » : le panneau devient une console encastrée à la profondeur déclarée (200 mm par défaut), sol supposé indéformable. Seul le métal hors sol porte le vent.
- **Piquets 1 600 × 500 mm** (pique de 200 mm) : Piquet fentes, Piquet bambou, Piquet graminées. Planté, un piquet plie au plus près du sol. À 3 mm, il dépasse deux fois la limite élastique sous le vent provisoire ; à 4 mm encore 1,2 fois ; à 5 mm, il tient (0,81 à 0,92). Leur référence est donc à 5 mm (20 à 25 kg). Les piquets vendus en 1,5 à 2 mm ne tiendraient pas ce vent : ce sont des décors pour coins abrités. Un site abrité peut déclarer un vent plus faible dans « Site et pose ».

- **Essai de 60 panneaux du commerce** (22 décembre 2026), Asie comprise : [pilote](../verification/pilote-brise-vues-2026-12-22/README.md). L'import refusait presque toutes les images ; corrigé le même jour, il les accepte recadrées, et une [lecture par la couleur](../verification/photos-en-situation-2026-12-23/README.md) récupère environ la moitié des photos en situation ; une photo de biais se [redresse](../verification/photos-de-biais-2026-12-23/README.md) par ses quatre coins ; l'ajourage médian est de 29 % ; arbres, rosaces et fleurs manquent à la collection.

## Limites de l'étude

- Pas de chiffres de ventes : les avis sont un indicateur imparfait, et faussé par la largeur des gammes.
- Etsy, Wayfair et plusieurs fiches (Leroy Merlin, ArchiPro) ont refusé la lecture automatique ; les données Leroy Merlin et Design Junction viennent des extraits de recherche.
- Les règles publiées concernent des pièces techniques en acier doux. Le comportement d'un grand panneau Corten S355J0WP / J2W ajouré doit être validé par une découpe d'essai.

## Sources

- John Steel — [Leaf 180 × 90](https://www.john-steel.com/en/accueil/268-leaf-panel-in-corten-steel-180-x-90-cm.html), [Grid](https://www.john-steel.com/en/garden-panels/247-grid-panel-in-corten-steel-180-x-90-cm.html), [claustra](https://www.john-steel.com/en/shop/258-corten-steel-claustra-panel-180-x-90-cm.html)
- [Hornbach floraworld Querstreifen](https://www.hornbach.de/p/sichtschutzwand-floraworld-querstreifen-corten-90-x-180-cm-rost/12609362/)
- [Leroy Merlin / madecoupesurmesure 1800 × 850, 3 mm](https://www.leroymerlin.fr/produits/panneau-brise-vue-metal-acier-corten-premium-h-180-cm-madecoupesurmesure-97543820.html)
- [Adezz, fiche panneaux décoratifs (PDF)](https://cdn.adezz.com/production/ERP_downloads/ADEZZ%20Panneaux%20d%C3%A9coratifs%20FRVLryNKr5s2L6GcU8.pdf)
- Design Junction — [Geometrical Flower](https://archipro.com.au/product/privacy-screen-and-fence-panel-geometrical-flower-design-junction), [Horizontal Lines](https://archipro.com.au/product/corten-steel-and-aluminium-fence-panel-horizontal-lines-design-junction), [Monstera](https://archipro.com.au/product/privacy-screen-and-fence-panel-monstera-ll-design-junction)
- [Lump Sculpture Studio](https://lump.com.au/?p=9702)
- [Veradek Corten Linear](https://veradek.com/products/linear-privacy-screen-sets-with-stand)
- [Kapaga 160 × 50 (Amazon.fr)](https://www.amazon.fr/dp/B0DKP8WYB3), [recherche Amazon.fr « brise vue acier corten »](https://www.amazon.fr/s?k=brise+vue+acier+corten), [recherche Amazon.com](https://www.amazon.com/s?k=metal+privacy+screen+laser+cut)
- [casa.pro Kilsturd (Castorama)](https://www.castorama.fr/mkp/paravent-kilsturd-acier-corten-180-x-120-x-40-cm-rouille-casa-pro/4059438891939_CAFR.prd)
- [The Steel Gallery 1800 × 600](https://pvccladding.com/steel-privacy-screen-paisley-free-standing-1800mm-x-600mm-steel-corten-p-PSSPAI600SCFS)
- [Dovelina (Home Depot)](https://www.homedepot.com/p/Dovelina-76-in-x-47-in-Laser-Cut-Metal-Privacy-Screen-Leaf-Pattern-in-Black-A-GE04015/319941242)
- Règles de découpe : [Fabcon](https://blog.fabcon.com/?p=544), [SendCutSend densité](https://sendcutsend.com/?p=50350), [SendCutSend voilage](https://sendcutsend.com/blog/warping-in-laser-cutting/), [Ponoko](https://help.ponoko.com/en/articles/3204835-how-do-i-design-for-laser-cut-metal), [PCBWay](https://www.pcbway.com/rapid-prototyping/Sheet-metal/sheet-cutting.html), [Greenstone (ondes de coupe)](https://www.greenstone-tech.com/fr/analysis-of-factors-affecting-cutting-waves-in-sheet-metal-laser-cutting-and-optimization-strategies/)
