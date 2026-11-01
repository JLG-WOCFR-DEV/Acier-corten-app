# Bilan Acier Corten et applications du même genre — 1er novembre 2026

**Aucun outil public trouvé ne réunit ce que fait Acier Corten : dessiner ou importer un motif de panneau décoratif, contrôler la continuité du métal selon l’épaisseur et l’atelier, estimer sa tenue au vent, le présenter en matière, puis produire un dossier atelier relu.** Chaque concurrent couvre une partie du parcours. En revanche, l’app n’a ni prix, ni imbrication, ni génération d’images intégrée. Sa recette native n’en est qu’au quart (8 lignes sur 34).

Revue sur `codex/professional-workbench`, commit `cae11e1`, arbre de travail sans modification du code. Sources : documents du dépôt (bilans du 9 au 28 octobre, [recette native du 30 octobre](../verification/recette-native-2026-10-30/README.md), [état du registre](ETAT_REGISTRE.md)) et pages publiques des éditeurs, consultées le 1er novembre 2026. **Les concurrents n’ont pas été essayés** : leurs fonctions sont celles qu’ils annoncent. Le [bilan du 9 octobre](BILAN_APP_2026-10-09.md) détaille déjà la FAO industrielle (Lantek, Almacam, SigmaNEST, TRUMPF…) ; on ne la reprend ici que pour la comparaison.

## 1. État de l’application

| Domaine | État au 1er novembre |
|---|---|
| Plateforme | Application locale Tauri 2 (Rust), interface React/TypeScript + three.js, services Effect, moteur Python `oxypanel`. Hors ligne, aucun compte. |
| Taille | ≈ 22 800 lignes Python (97 modules), ≈ 36 000 lignes TypeScript, ≈ 1 500 lignes Rust. |
| Parcours | **Motif → Découpe → Dossier atelier.** |
| Bibliothèque | 23 motifs décoratifs visibles (38 entrées au catalogue avec les cas techniques), dont formats 1 100/1 200 × 1 800 mm et trois piquets à planter de 500 × 1 600 mm. |
| Import | SVG, DXF, PNG/JPEG avec vectorisation ; normalisation SVG, placement et cadrage. |
| Contrôles | Ponts, ouvertures, pointes, zones minces, bords, ponts longs, densité d’ajour, épaisseur hors profil ; règles par profil atelier et procédé ; verdict en six critères, avec la source de chaque règle (confirmée / provisoire). |
| Tenue | Vent, pose (rails, piquets plantés), planéité, manutention ; mécanique FEM et pliage expérimentaux, solveurs en Docker. |
| Présentation | 3D avec épaisseur, matière corten, scène jardin avec soleil réglable, planche cotée avec coupes et cartouche. |
| Dossier | DXF avec arcs et couches, relu ; paquet ZIP ; demande de devis PDF/JSON (les champs prix restent « à préciser »). |
| Génération IA | Prompt à copier dans ChatGPT, puis SVG à coller et contrôler. Aucun fournisseur branché (tâches G6.01–G6.07 à faire). |
| Qualité | Au 28 octobre : 2 152 tests Python, 566 frontend et 27 Rust réussis. Les cinq bugs B1–B5 de ce bilan sont corrigés sur `main`. |
| Recette native | **8 lignes sur 34 observées**, trois écarts ouverts : F-01 (annulation affichée comme incertaine), F-02 (« Localiser » sans effet visible), F-03 (palette sans « Profil atelier »). |
| Registre | 34 tâches vérifiées, 10 livrées en attente de recette, 3 en cours, 30 à faire. Jalons « Estimation pour devis » et « Génération réelle » non entamés. |

**Limite majeure, hors logiciel :** les seuils de découpe sont **provisoires**, sans confirmation de l’atelier visé (Oxymax). Tant qu’ils ne sont pas confirmés, le verdict reste « selon les seuils provisoires ».

## 2. Les familles de concurrents

Personne ne fait exactement la même chose. Cinq familles se disputent la même personne : un particulier, un paysagiste, un architecte ou un métallier qui veut un panneau ajouré en acier.

| Famille | Exemples | Ce qu’elle fait | Ce qu’elle laisse de côté |
|---|---|---|---|
| **A. Configurateurs de fabricants** | [Laserkit](https://laserkit.fr/), [Racken Metal](https://racken-metal.fr/content/35-tole-decoupe-laser-design), [Golfe Laser](https://www.golfe-laser.com/panneau-acier-corten-sur-mesure/) | Catalogue de 80 à plus de 100 motifs, matière (dont corten), dimensions, fixations ; devis en ligne ou sous 24 h ; fabrication et livraison. | Un motif personnel part en **étude de faisabilité manuelle**, sur devis. Pas de contrôle visible côté client, pas de tenue au vent. |
| **B. Générateurs de motifs en ligne** | [muraldxf](https://muraldxf.com/en), [Atomm Pattern Generator](https://www.atomm.com/creativetools/pattern-generator), [Cuttle](https://cuttle.xyz/) | Motifs paramétriques (moucharabieh, treillis, hexagones…), export DXF/SVG en quelques secondes ; Cuttle ajoute un vrai éditeur paramétrique. | Aucun contrôle de fabrication annoncé, en dehors de la « couverture » chez muraldxf. Pas de lien à l’épaisseur, à l’atelier ni à la tenue. |
| **C. Fabrication en ligne avec contrôle automatique** | [SendCutSend](https://sendcutsend.com/laser-cutting-services), [OSH Cut](https://oshcut.com/services/online-dfm-ordering), [LaserBoost](https://laserboost.com/), [Fractory](https://fractory.com/?p=80), [Xometry](https://www.xometry.com/blog/product-update-instant-quote-dxf-files) | Envoi du DXF (SVG chez LaserBoost), **prix instantané**, contrôle automatique de fabricabilité, fabrication. | Contrôle **générique de faisabilité de coupe**, pas de conception. Aucun motif, aucun vent, aucune présentation. Surtout États-Unis ; LaserBoost et Fractory en Europe. |
| **D. Outils de conception généralistes** | Rhino + Grasshopper (Lunchbox), Illustrator, Inkscape ; côté makers : LightBurn, [xTool Studio / AImake](https://www.thecraftycatsman.com/news/laser-digest-2026-01-29/), [Glowforge Magic Canvas](https://glowforge.com/latest-improvements/premium-for-everyone-and-smartfit-improvements) | Liberté totale de dessin ; génération par IA chez xTool et Glowforge ; pilotage de petites machines. | Aucune règle propre au panneau de tôle épaisse. Les forums Grasshopper signalent eux-mêmes les ajours qui produisent des îlots impossibles à découper d’une pièce. Les machines visées sont des lasers de loisir, pas une tôle corten de 3 mm. |
| **E. Perforation d’image architecturale** | [Zahner ImageLines/ZIRA](https://azahner.com/imagelines), [Hendrick Image-Clad](https://www.hendrickcorp.com/node/4266), [Arrow Metal PixelPerf](https://architectureanddesign.com.au/suppliers/arrow-metal/create-unique-spaces-with-arrow-metal-s-pixelperf), AMICO Picture PERFect | Une photo devient une trame de trous de taille et de densité variables, pour des façades. | Logiciel propriétaire, interne au fabricant. Service sur projet, pas un outil accessible. Perforation plutôt que découpe libre. |

L’atelier visé lui-même, Oxymax (Sizun, Finistère), utilise la FAO **Lantek Expert** d’après une [étude de cas de l’éditeur](https://www.casestudies.com/company/lantek/case-study/oxymax-processes-25-tonnes-per-day-with-lantek). Le DXF d’Acier Corten devra donc entrer proprement dans Lantek : c’est l’objet de la ligne R16 de la recette, qui reste à faire.

## 3. Comparatif des fonctions

● couvert · ◐ partiel · ○ absent · ? non documenté publiquement.

| Fonction | **Acier Corten** | A. Configurateurs | B. Générateurs | C. Fab. en ligne | D. Rhino / LightBurn / xTool | E. Perforation d’image |
|---|:-:|:-:|:-:|:-:|:-:|:-:|
| Catalogue de motifs prêts | ◐ 23 | ● 80–100+ | ● paramétriques | ○ | ◐ fichiers à acheter (Etsy) | ○ |
| Motifs paramétriques | ○ | ○ | ● | ○ | ● Grasshopper, Cuttle | ◐ |
| Import de son propre dessin | ● SVG/DXF/image | ◐ envoi par mail | ○ | ● DXF/DWG | ● | ● photo |
| Vectorisation d’image | ● | ○ | ○ | ○ | ● LightBurn, xTool | ● |
| Génération par IA intégrée | ◐ via ChatGPT, sans branchement | ○ | ○ | ○ | ● xTool AImake, Glowforge | ○ |
| Détection des îlots et pièces qui tombent | ● | ◐ manuelle | ○ | ● | ○ | ? |
| Ponts minimaux selon l’épaisseur | ● | ◐ manuelle | ○ | ● | ○ | ? |
| Règles propres à un atelier | ● profil, provisoire | ● leur atelier | ○ | ● leur atelier | ○ | ● leur atelier |
| Correction guidée (ajout de ponts) | ● | ○ | ○ | ○ refus du fichier | ○ manuelle | ○ |
| Tenue au vent, pose, planéité | ● estimation, provisoire | ○ | ○ | ○ | ○ sans plugin de calcul | ◐ en projet |
| Rendu 3D matière / mise en situation | ● corten, jardin, soleil | ◐ photos | ◐ aperçu 2D | ◐ rendu de pièce (OSH Cut) | ● Rhino | ● en projet |
| Plan coté imprimable | ● | ○ | ○ | ○ | ● | ● |
| DXF relu, couches atelier | ● | — interne | ● DXF brut | — interne | ● | — interne |
| Prix instantané | ○ fiche sans prix | ● | ○ | ● | ○ | ○ sur devis |
| Imbrication sur tôle | ○ grille provisoire | — interne | ○ | — interne | ◐ LightBurn | — interne |
| Commande et fabrication | ○ | ● | ○ | ● | ○ | ● |
| Fonctionne hors ligne, sans compte | ● | ○ | ○ | ○ | ● logiciels installés | ○ |
| Coût d’accès | gratuit, local | prix du panneau | gratuit ou abonnement (Cuttle Pro) | prix des pièces | licences : Rhino, LightBurn | projet |

**Lecture :** Acier Corten est la seule colonne à couvrir toute la partie « contrôle et correction » et toute la partie « tenue ». Il est aussi le seul à les relier au dessin. Il est faible exactement là où les concurrents commerciaux sont forts : **prix, commande et quantité de motifs**.

## 4. Trois comparatifs détaillés

### 4.1 Acier Corten face au configurateur d’un fabricant (Laserkit, Racken)

| | Configurateur | Acier Corten |
|---|---|---|
| Temps jusqu’au prix | Quelques clics, prix affiché ou devis sous 24 h | Pas de prix ; fiche de devis à transmettre |
| Motif personnel | Envoyé par mail, faisabilité étudiée à la main, devis séparé | Contrôlé immédiatement, défauts localisés, ponts proposés |
| Ce que le client voit avant l’achat | Photo du motif type | Son panneau à ses dimensions, en matière, au soleil, avec la masse |
| Garantie de fabricabilité | Celle de l’atelier, qui fabrique | Seuils provisoires, à confirmer par l’atelier |
| Fixations | Pliage, cadre, poteaux, pattes (Racken) | Pose déclarée pour le calcul (rails, piquets) ; pas de nomenclature de fixations |

**Enseignement.** Le configurateur gagne sur la rapidité et la certitude du prix. Acier Corten gagne dès que le motif sort du catalogue : c’est précisément le cas que ces sites renvoient à une étude manuelle. Un partenariat est plus naturel qu’une concurrence frontale : l’app peut préparer le dossier qu’un atelier recevrait à la place d’un SVG brut.

### 4.2 Acier Corten face à la fabrication en ligne (SendCutSend, OSH Cut, LaserBoost)

| | Fabrication en ligne | Acier Corten |
|---|---|---|
| Question posée | « Peut-on couper cette pièce ? » | « Ce panneau tiendra-t-il, et peut-on le couper ? » |
| Pont minimal | Règle indicative SendCutSend : ≈ 50 % de l’épaisseur, soit **≈ 1,5 mm** pour 3 mm ([guide](https://sendcutsend.com/faq/what-are-best-practices-for-minimum-geometry/)) ; valeurs exactes par matière | **8 mm**, et 12 mm au-delà de 100 mm de longueur, provisoires, facteur plasma par défaut |
| Résultat | Accepté ou refusé, avec un prix | Verdict en six critères, observations localisées, correction proposée |
| Hors périmètre | Vent, manutention, planéité, esthétique | Prix, fabrication |

**Enseignement.** L’écart de 1,5 mm à 8 mm n’est pas une contradiction : l’un mesure ce que la machine sait couper, l’autre ce qu’un panneau décoratif exposé au vent et manipulé doit garder. L’app doit **afficher cette différence** : « coupable à partir de X, recommandé à partir de Y pour la tenue ». Sinon, un utilisateur qui compare avec un service en ligne trouvera l’app trop sévère sans comprendre pourquoi.

### 4.3 Acier Corten face aux générateurs et outils de dessin (muraldxf, Cuttle, Grasshopper, xTool)

| | Générateurs et outils de dessin | Acier Corten |
|---|---|---|
| Création | Paramétrique, illimitée, rapide | 23 motifs fixes ; import ; IA par copier-coller |
| Contrôle | Aucun ou presque | Complet |
| IA | xTool AImake (agent, CES 2026), Glowforge Magic Canvas | Prompt ChatGPT, SVG à coller |
| Public | Architectes (muraldxf), makers (Cuttle, xTool), concepteurs experts (Grasshopper) | Indéfini entre particulier et atelier |

**Enseignement.** Les générateurs produisent vite des fichiers qui ne passent pas forcément en tôle épaisse. Acier Corten peut être **le contrôle qui manque après eux** : importer un DXF muraldxf ou un SVG Cuttle et le corriger. C’est déjà possible ; il faut le dire et le tester sur leurs exports. À l’inverse, l’absence de motifs paramétriques est le manque le plus visible face à eux.

## 5. Forces, faiblesses, opportunités, menaces

| Forces | Faiblesses |
|---|---|
| Seul outil trouvé qui relie dessin, contrôle de découpe et tenue au vent. | Pas de prix ni de délai : le client doit encore demander un devis. |
| Correction guidée des ponts, avec avant/après et historique. | 23 motifs, aucun paramétrique, face à 80–100+ chez les fabricants. |
| Provenance de chaque règle (confirmée / provisoire) : rare et honnête. | Seuils provisoires, non confirmés par l’atelier visé. |
| Présentation 3D en matière et en situation, planche cotée. | Recette native au quart ; trois écarts d’interface ouverts. |
| Local, hors ligne, sans compte ; fichiers relus et empreintes. | Installation lourde (Python, Node, Rust, Docker pour les calculs), Linux seulement recetté. |
| Base de tests très large. | Vocabulaire encore technique, public cible non tranché. |

| Opportunités | Menaces |
|---|---|
| Les fabricants renvoient les motifs personnels à une étude manuelle : l’app peut produire le dossier qui la remplace. | Un configurateur qui ajouterait un contrôle automatique des motifs importés couvrirait l’essentiel du besoin, prix compris. |
| Contrôle après les générateurs (muraldxf, Cuttle) et après l’IA. | L’IA intégrée des outils de makers (xTool AImake) habitue au « décrire → obtenir » immédiat. |
| Brise-vue et clôtures en corten : marché grand public visible en France (Laserkit, Racken, Golfe Laser). | Les règles de fabrication publiques (SendCutSend) paraissent plus permissives ; sans explication, l’app semble trop sévère. |
| Compatibilité Lantek, la FAO de l’atelier visé : un dossier qui y entre sans retouche a une valeur directe. | Environ 60 000 lignes, écrites surtout par une personne aidée d’agents : le périmètre (FEM, pliage, présentation) dépasse peut-être la capacité de recette. |

## 6. Recommandations

Par ordre de valeur, en s’appuyant sur les tâches déjà au registre quand elles existent.

1. **Confirmer les seuils avec l’atelier et faire passer un DXF dans Lantek** (R16). C’est la condition pour que le verdict cesse d’être « provisoire ». Aucun concurrent ne peut être rattrapé sur la confiance sans cette étape.
2. **Finir la recette native et corriger F-01 à F-03** (F1.02, Q7.04). Un outil de contrôle dont « Localiser » ne localise pas perd sa principale différence.
3. **Afficher deux seuils, coupable et recommandé**, pour expliquer l’écart avec les services en ligne (§ 4.2).
4. **Ajouter une estimation de prix** à partir de la longueur de coupe, de la masse et d’un tarif déclaré (jalon MV). Même indicative, c’est ce qui manque le plus face aux colonnes A et C.
5. **Ajouter quelques familles paramétriques** : treillis, hexagones, moucharabieh, avec densité et largeur de pont liées à l’épaisseur. Ces motifs seraient corrects dès leur création, ce que ne garantit aucun générateur.
6. **Brancher la génération d’images** (G6.01–G6.07) seulement après les points 1 à 4. L’IA attire, mais sans contrôle confirmé elle ne ferait que produire plus vite des dessins à reprendre.
7. **Choisir un public prioritaire.** L’app peut équiper un fabricant de brise-vue, pour remplacer son étude manuelle, ou un concepteur, pour préparer un dossier. Ce choix décide de l’ordre entre prix, catalogue et présentation.

L’imbrication, les trajectoires et les programmes machine restent l’affaire de la FAO de l’atelier (voir le [bilan du 9 octobre](BILAN_APP_2026-10-09.md), § 7). Les refaire n’apporterait rien tant que la découpe est sous-traitée.

## Sources

- Configurateurs : [Laserkit](https://laserkit.fr/), [brise-vue corten Laserkit](https://laserkit.fr/toles-pour-panneau-brise-vue-metallique/39-brise-vue-acier-corten.html), [Racken Metal](https://racken-metal.fr/content/35-tole-decoupe-laser-design), [Golfe Laser](https://www.golfe-laser.com/panneau-acier-corten-sur-mesure/)
- Générateurs : [muraldxf](https://muraldxf.com/en), [Atomm Pattern Generator](https://www.atomm.com/creativetools/pattern-generator), [Cuttle](https://cuttle.xyz/), [tarifs Cuttle](https://cuttle.xyz/pricing.md)
- Fabrication en ligne : [SendCutSend](https://sendcutsend.com/laser-cutting-services), [géométrie minimale SendCutSend](https://sendcutsend.com/faq/what-are-best-practices-for-minimum-geometry/), [OSH Cut](https://oshcut.com/services/online-dfm-ordering), [LaserBoost](https://laserboost.com/), [Fractory](https://fractory.com/?p=80), [Xometry DXF](https://www.xometry.com/blog/product-update-instant-quote-dxf-files)
- Outils de dessin et IA : [tutoriel façade perforée Grasshopper](https://howtorhino.com/rhino-grasshopper-tutorials/perforated-facade-design/), [xTool AImake (CES 2026)](https://www.thecraftycatsman.com/news/laser-digest-2026-01-29/), [Glowforge Premium et Magic Canvas](https://glowforge.com/latest-improvements/premium-for-everyone-and-smartfit-improvements)
- Perforation d’image : [Zahner ImageLines](https://azahner.com/imagelines), [Hendrick Image-Clad](https://www.hendrickcorp.com/node/4266), [Arrow Metal PixelPerf](https://architectureanddesign.com.au/suppliers/arrow-metal/create-unique-spaces-with-arrow-metal-s-pixelperf)
- Atelier : [Oxymax et Lantek](https://www.casestudies.com/company/lantek/case-study/oxymax-processes-25-tonnes-per-day-with-lantek), [capacités laser Oxymax](https://www.usinenouvelle.com/expo/decoupe-laser-de-pieces-industrielles-p199463815.html)
