# Dossier de confrontation — logiciel de panneaux décoratifs Corten

Date : 19 septembre 2026. Document autonome réunissant le cadrage et la roadmap proposés par Codex, destiné à une revue critique par Claude.

## Demande à Claude

Je souhaite ton analyse indépendante de ce projet. Ne considère pas les choix, estimations, sources ou conclusions ci-dessous comme acquis. Vérifie les points déterminants et distingue faits vérifiés, hypothèses, recommandations et inconnues. Nous sommes au stade du cadrage : aucun logiciel, calcul mécanique ou prototype physique n'a encore été validé.

### Mon besoin

Je veux créer des plaques décoratives ajourées en acier Corten, découpées au laser chez Oxymax à Sizun, en France. Une composition comporte un à trois panneaux maximum. Le motif doit être fabricable et le panneau doit conserver une rigidité acceptable pendant la fabrication, la manutention et une fois installé à l'extérieur.

Références de produits :

- https://www.yarraoutdoors.com.au/collections/decorative-screens
- https://www.metaldecor.com.au/collections/australian-themed-corten-steel-garden-screens-decor

Le parcours souhaité est : génération d'image avec un fournisseur tel que Google (« Imagen 2.5 », nom exact à confirmer) ou Grok Imagine, éventuelles retouches dans Illustrator, conversion en SVG puis DXF, contrôles de fabrication et validation mécanique. Inkscape peut remplacer Illustrator. La génération doit permettre des compositions originales adaptées aux jardins français.

Je souhaite réutiliser le maximum de briques open source pertinentes et, si utile, des technologies NVIDIA accessibles. Mon poste de création est supposé être un Mac dans le cadrage ; son modèle et sa mémoire ne sont pas renseignés. Je suis prêt à utiliser une machine Linux avec GeForce si un besoin mesuré le justifie. Le modèle de GPU n'est pas choisi.

Au-delà de mes propres panneaux, j'envisage un logiciel professionnel pour les paysagistes, designers et ateliers de découpe laser. Je veux une roadmap réaliste et un découpage clair entre ce que l'IA peut développer ou proposer, les algorithmes déterministes, le calcul mécanique et l'expertise humaine.

### Ce que je te demande de challenger

1. **Physique et responsabilité** : quelles promesses sont justifiables ? Comment séparer déformation en service, plastification, instabilité, tenue des fixations et voilement dû à la découpe ? Quel domaine restreint permettrait une validation automatisée crédible ?
2. **Pipeline graphique** : où la chaîne image → SVG → DXF risque-t-elle de perdre la topologie, les dimensions ou les détails ? Comment corriger les îlots et ponts sans dénaturer le motif ? Comment traiter les séparations entre trois panneaux ?
3. **Architecture open source** : VTracer/Potrace, Shapely/GEOS, Clipper2, ezdxf, Gmsh et Code_Aster sont-ils les bons choix ? Quelles alternatives seraient plus simples ou mieux adaptées ? Examiner les versions et licences réellement utilisables.
4. **NVIDIA et matériel** : Warp apporte-t-il un avantage concret ? Faut-il un GPU pour ce périmètre, et à quel moment ? Distinguer génération d'images et résolution mécanique. Ne pas prescrire un achat sans charge de travail définie.
5. **Effort et calendrier** : les estimations de jours-personnes et de mois sont-elles plausibles avec assistance IA ? Qu'est-ce qui peut être beaucoup plus rapide, et qu'est-ce qui est sous-estimé ? Les gains de réutilisation open source sont-ils suffisamment pris en compte ?
6. **Produit et marché** : quelle première version apporte une valeur professionnelle mesurable ? Quels outils existants pourraient couvrir le besoin sans développer un logiciel complet ? Quel pilote valide réellement la demande ?
7. **Données manquantes** : quelles informations faut-il obtenir en priorité d'Oxymax et d'un ingénieur mécanique ?

### Format de réponse souhaité

- Ton verdict général, avec les trois décisions à prendre en premier.
- Un tableau « proposition actuelle / accord ou désaccord / justification / alternative / impact sur l'effort ».
- Les erreurs factuelles ou techniques éventuelles, classées par importance, avec sources primaires pour les points déterminants.
- Une architecture et une roadmap révisées si nécessaires, séparant démonstrateur, outil de fabrication utile et validation mécanique qualifiée.
- Des estimations en jours-personnes humains assistés par IA, avec hypothèses et incertitudes ; distinguer ces charges du délai calendaire, des essais physiques et des coûts de services externes.
- Les questions encore ouvertes, sans transformer automatiquement toute inconnue en blocage.

Tu peux contester fortement le dossier, mais évite de remplacer une hypothèse non vérifiée par une autre. Ne produis pas de certification ni de dimensionnement favorable d'un panneau sans sa géométrie, son montage et ses charges.

---

# Partie A — Roadmap proposée

# Panneaux Corten — roadmap produit, calcul et effort

Version 2 du 19 septembre 2026, intégrant les références Yarra Outdoors / Metal Decor et la génération d'images demandée. Basée sur le document fourni et les sources citées ci-dessous. Les charges et performances annoncées sont des estimations de planification, pas des mesures ni des devis. Aucun panneau n'a été dimensionné ou déclaré fabricable à ce stade.

La partie B de ce dossier détaille le pipeline image → SVG → DXF, les choix open source, les échanges Illustrator/Inkscape et la répartition Mac/Linux/NVIDIA.

## Décision proposée

Construire un outil spécialisé de conception et de contrôle des tôles décoratives ajourées, avec un premier périmètre de **1 à 3 panneaux Corten**. Le premier produit vendable aide à préparer un dossier accepté par l'atelier ; la qualification mécanique arrive ensuite sur des familles de montages précises.

Le principe central : **l'IA propose des motifs et des corrections ; des algorithmes géométriques et un solveur mécanique produisent les résultats ; des essais et un ingénieur qualifient leur domaine de validité.**

Pour les premiers essais, comparer du **2 mm avec retours pliés ou cadre**, et du **3 mm avec supports définis**. Les variantes 4 et 5 mm sont des options à calculer, jamais une garantie d'autoportance. Hypothèse de travail en attendant les dimensions réelles : 900 × 1 800 mm par panneau.

## 1. Épaisseurs et atelier : faits établis et inconnues

Les catalogues consultés montrent plusieurs constructions :

| Source | Produit observé | Conséquence pour le projet |
|---|---|---|
| [MetalCorten Garden, OXYPANO 5](https://www.metalcortengarden.fr/producto/claustra-decoratif-corten-motif-bambou-oxypano-5/) | Tôle 2 mm ; encombrement 900 × 50 × 1 800 mm | Ne pas confondre épaisseur de tôle et profondeur du panneau |
| [Catalogue MetalCorten Garden, page PDF 8](https://www.metalcortengarden.fr/wp-content/uploads/2025/11/CATALOG-METALCORTEN-GARDEN-ENG.pdf) | Panneaux 2 mm avec retours de 40 mm sur les quatre côtés | La forme participe à la rigidité |
| [Catalogue Echo-Vert, pages imprimées 36–37](https://corse-atout-vert.com/wp-content/uploads/2023/08/Echo-Vert-Catalogue.pdf) | Claustras 1 800 × 900 mm, tôle 3 mm | Le 3 mm constitue aussi une référence commerciale réelle |

Conclusion : **2 et 3 mm sont des références commerciales observées**, pas une norme universelle de dimensionnement. Le document initial allait trop vite en associant une épaisseur à une capacité structurelle.

Oxymax se trouve à **Sizun**, dans le Finistère. [Lantek publie un cas client Oxymax](https://www.lantek.com/fr/oxymax), mentionnant ses procédés de découpe et son utilisation de solutions Lantek. Cette référence n'établit pas leur configuration actuelle. Leur site direct n'a pas pu être consulté pendant cette recherche (erreur 403). **Ni le stock Corten actuel, ni les épaisseurs disponibles, ni leur convention DXF n'ont été confirmés.**

Premier livrable fournisseur : un profil Oxymax daté, avec source et statut « confirmé » ou « provisoire » pour chaque règle. Ne pas transférer automatiquement les règles d'un autre atelier.

### Poids indicatif

Calcul illustratif : masse = surface de métal restante × épaisseur × masse volumique ; hypothèse 7 850 kg/m³, panneau plat de 0,9 × 1,8 m. Hors retours, cadre, poteaux et fixations.

| Épaisseur | Plaque pleine | Avec 40 % de surface retirée |
|---|---:|---:|
| 2 mm | 25,4 kg | 15,3 kg |
| 3 mm | 38,2 kg | 22,9 kg |
| 4 mm | 50,9 kg | 30,5 kg |
| 5 mm | 63,6 kg | 38,2 kg |

Un triptyque de ces panneaux en 3 mm représente environ 68,7 kg de tôles ajourées, avant supports. Les masses réelles seront calculées sur la géométrie finale, plis compris.

À géométrie et conditions identiques, la rigidité de flexion d'une plaque mince varie comme le cube de l'épaisseur : passer de 2 à 3 mm la multiplie théoriquement par 3,375, pour une masse multipliée par 1,5. Cette comparaison ne suffit pas à comparer des panneaux ayant des plis, motifs ou appuis différents.

## 2. Définir ce que signifie « ne pas plier »

Toute tôle se déforme sous charge. La spécification doit fixer une déformation acceptable et distinguer les situations.

| Situation | Vérification nécessaire | Responsable de la qualification |
|---|---|---|
| Fichier avant découpe | Topologie, dimensions, entités, îlots, détails trop fins | Logiciel + profil atelier |
| Pendant/après découpe | Échauffement, libération des contraintes résiduelles, basculement des chutes, planéité | Atelier + coupons et prototypes |
| Transport et pose | Poids propre dans différentes orientations, zones de préhension, flexion des languettes | Méthode de manutention + ingénieur |
| Installation extérieure | Vent, flèche, plastification, instabilité, assemblages et supports | Modèle qualifié + hypothèses de pose |

Une analyse statique du panneau fini **ne prédit pas à elle seule le voilement de découpe**. Au début, le risque procédé est traité par règles empiriques, validation atelier et mesure de la planéité. Une simulation thermo-mécanique complète dépendrait notamment du parcours, des paramètres laser, du bridage et de l'état initial de la tôle : chantier séparé.

Les ponts permanents du motif assurent la continuité de la pièce finale. Les micro-attaches de fabrication servent temporairement à retenir des pièces ou chutes ; elles ne constituent pas un renfort permanent. [Bystronic décrit ces choix de parcours, d'amorçage et de micro-attaches dans ses fonctions de prévention du basculement](https://www.bystronic.com/usa/en-us/news/more-safety-laser-cutting-process).

### Trois statuts indépendants

1. **Géométrie contrôlée** : contrôles déterministes exécutés, avec tolérance géométrique déclarée.
2. **Fabricabilité acceptée pour un profil atelier** : règles et procédé identifiés ; validation de l'atelier quand nécessaire.
3. **Tenue mécanique vérifiée pour une configuration** : charges, supports, limites, méthode et éventuel visa identifiés.

Ajouter explicitement « non évalué », « données manquantes » et « hors domaine ». Un calcul qui ne converge pas ne peut jamais donner un résultat favorable. Un fichier exportable peut rester non vérifié mécaniquement.

Une promesse de certification exige de définir son objet, son référentiel et l'intervenant habilité selon l'usage. La V1 produit une **note de calcul traçable**, avec revue d'un bureau d'études pour les premiers dossiers. Le choix d'un solveur reconnu ne certifie pas automatiquement le produit ou la pose.

## 3. Périmètre du premier produit

### Inclus

- Un panneau, diptyque ou triptyque ; composition visuelle commune, exports séparés et repérés.
- Génération de motifs par fournisseur interchangeable, import PNG/JPEG, vectorisation et échanges avec Illustrator ou Inkscape ; DXF/SVG vectoriels et motifs paramétriques également acceptés.
- Matière identifiée, épaisseur, dimensions, quantité, ajourage global et local, masse, centre de gravité, longueur de coupe et nombre de contours à percer estimé.
- Détection de contours ouverts, doublons, croisements, îlots involontaires, ponts étroits, longues languettes, proximité des fixations et zones de pliage.
- Bordure réservée, trous de fixation et éventuellement retours issus de quelques modèles de pliage approuvés par l'atelier.
- Deux familles initiales de montage, choisies avec l'ingénieur : par exemple cadre périphérique et fixation latérale sur poteaux avec connecteurs explicitement décrits.
- Comparaison de variantes : épaissir, ajouter un pont, raccourcir une languette, modifier les appuis ou ajouter un retour.
- Historique des modifications, rapport, plan de pose et manifeste de fabrication.

Trois panneaux visuellement continus ne forment pas nécessairement une structure solidaire. Les poteaux partagés doivent reprendre les réactions cumulées ; les extrémités, intervalles et orientations comptent dans l'étude du vent.

### Différé

CAO 3D généraliste, pliage arbitraire et dépliage universel, logiciel machine complet, nesting, ERP, solveur maison, calcul aérodynamique général, rendu photoréaliste prioritaire, façades et garde-corps, fixation seulement en pied sans modèle dédié. Une variante avec cadre ou plis n'obtient son accord qu'après recalcul avec leur géométrie réelle.

### Parcours

Définir l'installation → générer ou importer une image de motif → vectoriser → retoucher dans Illustrator/Inkscape si nécessaire → normaliser en millimètres → répartir sur 1 à 3 panneaux → corriger et contrôler chaque panneau → calculer la configuration → exporter et relire le DXF → générer le dossier atelier. Afficher les données encore nécessaires au bon moment ; ne pas demander au paysagiste de sélectionner une formulation d'éléments finis.

## 4. Chaîne géométrique et DXF

**Oui, DXF est un bon format d'échange pour la découpe 2D.** Les règles doivent préciser unités, échelle, version DXF et entités autorisées. [SendCutSend documente notamment l'échelle 1:1, les contours fermés et l'élimination des doublons](https://sendcutsend.com/faq/do-you-have-a-file-setup-checklist/). Cette source confirme les pratiques générales, pas l'acceptation par Oxymax.

Le modèle interne contient davantage qu'un DXF : contours conservés/enlevés, arcs, unités, tolérances, matière, épaisseur, plis, assemblages, cas de charge et versions des validations.

- Séparer géométrie nominale et parcours machine. Par défaut, exporter les dimensions finies sans compensation manuelle de largeur de coupe ; confirmer avec Oxymax qui applique cette compensation.
- Séparer coupe, gravure et lignes de pliage selon les conventions de l'atelier. Conserver les cotations sur un plan distinct.
- Déclarer la précision de conversion des courbes. Ne pas simplifier un contour en détruisant un petit pont.
- Bloquer ou expliquer les réparations qui changent le dessin ; garder un avant/après réversible.
- Réimporter le DXF final et comparer dimensions, topologie, surfaces et écarts de contour au modèle analysé.
- Pour les retours pliés, utiliser une table de pliage validée pour l'outil et la matière, ou faire préparer le développé par l'atelier pendant le pilote.
- Contrôler la connectivité de chaque panneau final. Une continuité géométrique ne prouve ni rigidité ni résistance.

Le paquet livré contient un DXF par référence, un plan d'ensemble, les informations matière/épaisseur/quantité, les instructions de montage et le rapport. L'empreinte du DXF doit être reliée au calcul ; toute modification pertinente invalide les résultats associés.

## 5. Mécanique : une méthode avant une carte colorée

Le calcul doit prendre en entrée les vrais appuis, les charges et une nuance documentée. SSAB annonce par exemple une limite élastique minimale de 310 MPa pour son [COR-TEN A laminé à froid](https://www.ssab.com/en/brands-and-products/ssab-cor-ten/product-offer/ssab-cor-ten-a-cold-rolled), contre 345 MPa pour son [COR-TEN A laminé à chaud](https://www.ssab.com/en/brands-and-products/ssab-cor-ten/product-offer/ssab-cor-ten-a-hot-rolled). Ne pas rendre interchangeables COR-TEN A, S355J0WP et S355J2W sans fiche matière correspondante.

Enregistrer nuance et produit, E, coefficient de Poisson, densité, limite élastique de calcul, épaisseur nominale et tolérances ; certificat matière et lot lorsqu'ils deviennent disponibles. Définir avec le spécialiste l'épaisseur retenue à long terme et les limites environnementales.

### Premier niveau mécanique

- Éléments de plaques/coques pour la flexion hors plan, avec maillage raffiné aux ponts et aux fixations.
- Poids propre ; pression/succion de vent selon la configuration ; charges de manutention prescrites.
- Flèche en service, contraintes et résistance aux états limites adaptés ; réactions transmises aux assemblages.
- Vérification des fixations, poteaux et ancrages, ou exclusion explicite de ceux-ci du résultat. Un appui rigide supposé ne vérifie pas le support réel.
- Détection des cas exigeant grands déplacements, plasticité, contact ou étude d'instabilité. Les sortir du traitement automatique tant que la méthode n'est pas qualifiée.
- Flambement linéaire utilisé comme indicateur, pas comme preuve suffisante pour une tôle imparfaite et très ajourée.
- Vérification modale ciblée sur les familles souples ; fatigue et effets dynamiques approfondis si le domaine d'emploi l'exige.

Le calcul du vent demande localisation, hauteur, terrain, topographie, orientation et disposition des panneaux. Les simples choix « abrité / normal / exposé » servent à guider l'utilisateur, mais ne suffisent pas pour une vérification finale. La [référence AFNOR NF EN 1991-1-4](https://www.boutique.afnor.org/fr-fr/norme/nf-en-199114-compil-1/eurocode-1-actions-sur-les-structures-partie-14-actions-generales-actions-d/fa176270/327936) prévoit une annexe nationale. Le bureau d'études doit choisir les éditions applicables et les règles de combinaison ; les enregistrer par version.

**Ne pas diminuer la pression du vent proportionnellement au pourcentage de trous.** La porosité, la forme et la distribution des ouvertures interviennent dans un modèle aérodynamique à justifier. En attendant, employer une enveloppe de charges et une distribution approuvées par le bureau d'études, sans prétendre à une réduction automatique.

Un graphe des étranglements sert à localiser les zones à examiner et proposer des corrections. Un produit « largeur × épaisseur × longueur × charge » n'est pas une formule de résistance exploitable.

### Qualification

Préparer des cas analytiques de plaque et de console, des motifs avec îlots, trous très proches, longues languettes, rayons faibles et attaches souples. Vérifier l'équilibre des réactions, les unités, la convergence de maillage et la sensibilité aux appuis. Les pics aux angles idéalisés doivent être interprétés, pas transformés aveuglément en verdict.

Prévoir des coupons et environ 6 à 10 configurations physiques ciblées, avec mesures de planéité après découpe et de déplacements sous chargement contrôlé, répétitions sur les cas critiques. Ce nombre est un budget initial, pas une preuve de couverture exhaustive. Le protocole, les critères d'écart et le domaine extrapolable doivent être fixés avant les essais par l'ingénieur. Écarter automatiquement les motifs ou montages hors de ce domaine.

La durabilité se traite aussi par questionnaire et prescriptions de pose : drainage, humidité persistante, contact au sol, atmosphère saline et ruissellement. Un DXF seul ne permet pas de les connaître. [SSAB explique les conditions de formation de la patine et l'importance de l'écoulement de l'eau](https://www.ssab.com/fr-fr/marques-et-produits/ssab-cor-ten/guide-de-conception).

## 6. Architecture et NVIDIA

```mermaid
flowchart LR
    A[Motif SVG ou DXF] --> B[Modèle géométrique versionné]
    I[Propositions IA] --> B
    B --> C[Contrôles de fabrication]
    B --> D[Maillage plaques et coques]
    P[Matière, supports et charges] --> D
    D --> E[Calcul mécanique de référence]
    C --> F[Dossier et statuts séparés]
    E --> F
    B --> G[DXF nominal]
    G --> H[Réimportation et comparaison]
    H --> F
```

Stack de départ proposée : interface web TypeScript, service Python pour l'orchestration et les échanges géométriques, bibliothèques géométriques éprouvées, tâches de calcul isolées sur Linux. Choisir le noyau géométrique après un essai sur les vrais motifs. Passer uniquement les opérations mesurées comme lentes en code natif ou WebAssembly.

**Code_Aster** est un candidat prioritaire pour le calcul de référence : ses [éléments de plaques DKT/DST et leur théorie sont documentés](https://code-aster.org/doc/v17/manuals/man_r/r3/r3.07.03/index.html). Le choix précis des éléments et options reste à qualifier pour nos cas. **Gmsh** est un candidat pour le maillage ; prévoir dès le cadrage la revue du mode de distribution et de sa [licence GPL / licence commerciale](https://gmsh.info/#Licensing).

Chez NVIDIA :

- [MDL](https://raytracing-docs.nvidia.com/mdl/handbook/index.html) décrit l'apparence des matériaux pour le rendu. Il ne fournit pas une justification de résistance du Corten.
- [Warp](https://github.com/NVIDIA/warp), sous Apache 2.0, fournit des outils de calcul CPU/CUDA. Son [module FEM](https://nvidia.github.io/warp/v1.17/domain_modules/fem.html) permet de développer des formulations numériques, notamment en élasticité. Ce n'est pas un module prêt à certifier nos tôles perforées.
- Une simulation d'élasticité en deux dimensions dans le plan ne remplace pas la flexion d'une plaque hors plan. Un moteur Warp pertinent demanderait développement, vérification et comparaison au moteur de référence.
- La documentation Warp précise que macOS exécute sur CPU, sans accélération Metal. L'accélération CUDA demanderait un serveur ou poste NVIDIA compatible.

**Décision : pas de second solveur dans le MVP.** D'abord mesurer le temps de préparation géométrique, de maillage et de résolution. Puis améliorer cache, réutilisation de maillages et ordonnancement. Tester Warp si le gain potentiel justifie le coût. [MFEM](https://mfem.org/) est une autre bibliothèque HPC possible, mais son adoption ne dispense pas du développement et de la qualification métier ; aucun remplacement de Code_Aster n'est programmé par principe.

### Objectifs de performance à mesurer

Sur un corpus défini de 1 à 3 panneaux, avec nombre de contours et degrés de liberté enregistrés, et machine de référence documentée :

| Action | Cible produit initiale, non garantie |
|---|---|
| Manipulation visuelle | Environ 60 images/s sur poste de référence |
| Contrôles géométriques courants après modification | p95 inférieur à 1 seconde |
| Pré-évaluation mécanique grossière, si utile | Quelques secondes, clairement présentée comme estimation |
| Calcul linéaire détaillé avec préparation | 30 à 120 secondes sur cas usuels à qualifier |
| Cas complexes / non linéaires | File asynchrone, durée annoncée, aucun verdict provisoire favorable |

Le temps de maillage est inclus dans la mesure. Une modification de topologie déclenche la reconstruction nécessaire. Aucun résultat d'une ancienne version ne doit rester affiché comme valide.

## 7. Découpage IA / calcul / humains

Deux usages distincts : l'IA pour accélérer le développement, et l'IA présente dans le produit.

| Travail | IA utile | Autorité sur le résultat |
|---|---|---|
| Motifs et variantes | Générer un brouillon, proposer des compositions | Utilisateur puis validateur géométrique |
| Modification des ponts | Proposer des opérations vectorielles contraintes | Contrôles et recalcul après chaque proposition |
| Explication des problèmes | Reformuler les diagnostics structurés | Résultats numériques sourcés, jamais inventés |
| Conversion d'image | Aider à vectoriser et simplifier | Revue du motif et contrôle complet ; image non fabricable en l'état |
| Topologie, masse, longueurs | Aide au développement du code | Algorithmes déterministes |
| Vent, résistance, flèche | Aide au codage et à la documentation | Méthode d'ingénierie et solveur vérifiés |
| Paramètres laser et planéité | Exploiter ultérieurement les retours d'essais | Atelier et protocole qualifié |
| Interface, API, imports, rapports | Contribution de développement forte | Développeur et tests indépendants |
| Maillage et intégration du solveur | Contribution moyenne, supervision intensive | Développeur scientifique + ingénieur |
| Essais, critères et visa | Assistance documentaire | Ingénieur et atelier |

Ne pas demander à un modèle de langage « ce panneau est-il solide ? ». Lui fournir des diagnostics structurés, le laisser proposer une correction, puis repasser par les contrôles. Le validateur doit rester indépendant du générateur. Un modèle appris de prédiction mécanique éventuel devra détecter les cas hors domaine et ne jamais remplacer seul la validation finale.

La génération de motifs par IA fait désormais partie du parcours central demandé. Le premier incrément accepte les images générées à l'extérieur ; le suivant intègre un fournisseur par API. Les imports SVG/DXF et motifs paramétriques restent disponibles. La validation ne dépend jamais de la disponibilité de l'API de génération.

## 8. Roadmap chiffrée avec critères de sortie

Un jour-personne représente une journée de travail humain, avec assistance IA déjà comprise. Les jours ne sont pas des jours de calcul. Les estimations supposent un périmètre de montages restreint, des composants existants, et un développeur compétent en géométrie/logiciel scientifique.

| Lot | Livrable | Logiciel, j-p | Ingénieur / atelier, j-p | Critère de sortie |
|---|---|---:|---:|---|
| 0 — Cadrage physique et fournisseur | Profil Oxymax provisoire puis confirmé, deux montages, protocole, 20 motifs de référence | 5–8 | 4–6 | Hypothèses et données manquantes explicites ; montage réellement calculable |
| 1 — Noyau géométrique | Import, normalisation, topologie, ponts, métriques, export relu | 15–25 | 2–4 | Défauts de référence détectés ; fichiers tests ouverts correctement dans le logiciel atelier |
| 2 — Produit de conception et images | Génération via un fournisseur, PNG/JPEG → SVG, échanges Illustrator/Inkscape, éditeur ciblé, 1–3 panneaux, suggestions et rapport | 35–55 | 4–6 | Parcours image → DXF relu complet ; retouches réimportées sans perte silencieuse ; chaque panneau contrôlé |
| 3 — Mécanique restreinte | Maillage, calcul coques, appuis, charges, réactions, refus hors domaine | 30–45 | 15–25 | Cas analytiques, convergence et comparaison indépendante satisfaisants selon protocole |
| 4 — Qualification physique | Coupons et prototypes ; comparaison calcul/mesure ; révision des règles | 15–25 | 10–18 | Critères préétablis atteints ; domaine de validité signé par le responsable méthode |
| 5 — Pilote professionnel | Profils fournisseurs, traitement par lots, droits, audit, sauvegarde et suivi des versions | 20–35 | 5–8 | Dossiers réels traités avec gains mesurés et aucun statut favorable injustifié dans le corpus |
| **Total** | **V1 professionnelle sur domaine limité** | **120–193** | **40–67** | **160–260 jours-personnes avant réserve** |

Prévoir 25 % de réserve : **environ 200 à 325 jours-personnes au total**. Le parcours image ajoute 15–25 jours de logiciel à la version précédente, sans remplacer le travail mécanique. La partie mécanique a la plus grande incertitude. Les 40–67 jours spécialisés sont répartis entre ingénierie et atelier ; ils ne supposent pas la gratuité de leur participation.

Calendrier indicatif :

- Outil de préparation et de conception avec images, lots 0–2 : **8–12 semaines** avec deux développeurs disponibles et collaboration atelier, sans promesse de certification mécanique.
- V1 mécanique qualifiée et pilote : **6–9 mois** avec deux développeurs, dont un à l'aise en calcul/géométrie, et un ingénieur mécanique impliqué régulièrement. Les délais d'essais peuvent allonger le calendrier.
- Un développeur seul assisté par IA, avec expert externe : plutôt **10–16 mois** pour le même objectif, selon expertise et disponibilité de l'atelier.

Ces durées ne s'obtiennent pas en divisant simplement la charge par le nombre de personnes : lots 0 → 1 → 3 → 4 constituent une dépendance forte ; l'interface et l'intégration professionnelle peuvent partiellement avancer en parallèle.

Non compris : achat de normes, fabrication et transport des éprouvettes/panneaux, banc et instrumentation, infrastructure, coût des modèles IA, licences commerciales éventuelles, formalité de certification externe ou extension à d'autres familles structurelles. Chiffrage financier à faire avec les tarifs réels des intervenants.

### Extensions soumises à décision

| Extension | Budget exploratoire supplémentaire | Condition de lancement |
|---|---|---|
| Accélération Warp ou modèle réduit | 20–40 j-p logiciel + 5–10 j-p ingénierie | Profilage montrant un goulot de calcul ; essai comparatif concluant |
| Génération locale ComfyUI industrialisée / second fournisseur | 5–15 j-p logiciel + benchmark qualité | Premier fournisseur et import externe déjà opérationnels ; modèle et matériel retenus |
| Autres ateliers et matériaux | 15–30 j-p logiciel + 5–15 j-p métier | Règles et données disponibles ; demande commerciale observée |
| Déformation thermo-mécanique pendant découpe | Étude de faisabilité séparée, non chiffrée ici | Accès aux parcours machine, paramètres procédé et essais instrumentés |

## 9. Valider le créneau commercial

Le créneau est une hypothèse à tester. Les outils de FAO et de contrôle des fichiers existent déjà ; la valeur spécifique à mesurer est la **correction des motifs ajourés et leur justification dans une installation donnée**.

Lancer un pilote avec Oxymax si l'atelier accepte, un autre découpeur et deux paysagistes. Aucune prise de contact n'a été effectuée dans cette étude.

Sur 20 à 30 dossiers représentatifs, relever temps de préparation, nombre d'allers-retours, taux de rejet, corrections manuelles, surcoût de découpe et qualité des propositions. Objectifs commerciaux proposés : diminuer d'au moins 30 % le temps médian de préparation, faire accepter sans réparation géométrique au moins 90 % des DXF du périmètre, obtenir deux pilotes payants. Ces objectifs ne constituent pas des résultats observés ni une preuve de sécurité.

Commencer par un service de validation par dossier avec bureau d'études, puis proposer abonnement atelier et traitement par lots si la fréquence d'usage le justifie. L'offre peut rester rentable avant l'automatisation complète du calcul.

## 10. Première étape concrète

Pour fabriquer les premiers panneaux, ne pas attendre toute la V1. Créer un dossier de référence avec un motif simple, un motif dense et un motif comportant de longues languettes ; comparer 2 mm avec retours et 3 mm avec montage défini. L'ingénieur et l'atelier peuvent traiter ce dossier avec leurs outils actuels. Réutiliser ensuite les fichiers et mesures comme premiers cas de qualification du logiciel.

Questions à transmettre à Oxymax :

1. Quelles nuances et épaisseurs Corten sont réellement disponibles, dans quels formats et avec quelles tolérances de planéité ? Certificat matière disponible ?
2. Quel DXF attendu : version, unités, arcs/polylignes/splines, couches, fichiers par pièce, informations à fournir ? Quel logiciel de FAO actuellement ?
3. Par épaisseur et procédé : trous, fentes et ligaments minimaux, proximité des coupes, détails déconseillés ?
4. Qui applique la compensation de coupe, choisit les amorçages, micro-attaches, séquences et positionnement sur les supports de table ?
5. Quelles limites de planéité peuvent être convenues après découpe ? Quelles possibilités et coûts de redressage ?
6. Quels retours pliés sont réalisables, avec quels rayons, dégagements et tables de développé ?
7. Quels montages et fixations recommandent-ils, et quelles données peuvent-ils fournir pour le calcul ?
8. Peuvent-ils participer à des coupons et prototypes comparatifs, avec relevés des paramètres et des écarts ?

Décision à l'issue : fixer un premier domaine matière × épaisseur × dimensions × motif × montage × exposition, puis commencer le noyau géométrique et la chaîne de calcul de référence.


---

# Partie B — Pipeline images et choix open source

# Du motif généré au panneau Corten fabriqué en France

Cadrage du 19 septembre 2026. Complément à la roadmap présentée en partie A. Choix proposés, pas composants déjà intégrés ou performances mesurées.

## Références et direction du produit

Les collections [Yarra Outdoors](https://www.yarraoutdoors.com.au/collections/decorative-screens) et [Metal Decor](https://www.metaldecor.com.au/collections/australian-themed-corten-steel-garden-screens-decor) précisent le besoin : panneaux décoratifs figuratifs, végétaux et géométriques, compositions continues sur plusieurs panneaux. Retenir un maximum de trois panneaux pour notre produit.

Le [modèle Ivy de Yarra](https://www.yarraoutdoors.com.au/products/ivy-corten-steel-powder-coated-decorative-wall-panel) annonce du Corten 1,6 mm, avec notamment des formats 1 200 × 600 et 1 800 × 900 mm. Le [triptyque Kookaburra Windmill de Metal Decor](https://www.metaldecor.com.au/products/kookaburra-windmill-3-panels) annonce également du 1,6 mm, avec trois panneaux de 1,2 m de large. Ces épaisseurs complètent les références 2–3 mm déjà relevées ; elles ne justifient pas leur utilisation dans un montage français sans étude.

Proposition de collections originales adaptées au marché français : chêne et oiseaux de haie ; fougères et sous-bois ; pins et littoral ; olivier et végétation méditerranéenne ; graminées ; paysages de bocage. Les sites fournis servent de références de catégorie et de composition. Les motifs produits seront originaux.

La création d'image devient une entrée de premier rang. La valeur du logiciel est de transformer le motif sélectionné en géométrie manufacturable, puis de vérifier sa tenue dans une installation définie.

## 1. Parcours précis

### A. Définir le support avant la génération

Nombre de panneaux, dimensions, intervalles visibles, bordures réservées, zones de fixation et de pliage. Conserver des dimensions réglables : aucune photo de produit ne fixe automatiquement notre format ou notre montage.

Pour une composition continue, concevoir une image maîtresse avec les futures séparations visibles dans l'aperçu. La géométrie est ensuite répartie dans des fenêtres correspondant aux panneaux. Ne pas générer trois images indépendantes en espérant des raccords cohérents.

### B. Générer une silhouette exploitable

Demander une vue de face, fond uniforme, aplats noirs et blancs, contours francs, sans texture de rouille, éclairage, perspective ou décor de jardin. Convention explicite : **noir = métal conservé ; blanc = matière enlevée**. L'utilisateur confirme cette polarité avant conversion.

Un rendu commercial du panneau dans un jardin sera dérivé plus tard de la géométrie validée. Ne pas vectoriser les ombres et la patine d'un rendu photoréaliste.

Le prompt peut demander des formes raccordées, des branches épaisses et l'absence d'îlots. Ce sont des orientations visuelles : la présence de ponts et leur largeur en millimètres seront calculées après vectorisation.

Conserver image source, fournisseur, identifiant du modèle, prompt, paramètres disponibles, date et image sélectionnée. Les versions des fournisseurs restent configurables.

### C. Nettoyer puis vectoriser

Corriger cadrage et contraste ; choisir un seuil noir/blanc ; supprimer les poussières selon une taille physique réglable ; produire les contours ; superposer le résultat à l'image pour révision. VTracer est le candidat initial, Potrace un comparateur pour les silhouettes binaires.

Attention aux vectorisations par couches superposées : une forme blanche affichée au-dessus d'une forme noire doit devenir un vrai trou géométrique, pas un second contour ambigu. Reconstituer explicitement la région de métal et la région de vide.

La résolution de l'image ne constitue pas une précision de fabrication. Exemple : 1 800 mm représentés par 2 048 pixels donnent environ 0,88 mm par pixel dans cet axe. Un détail de deux pixels est donc trop peu défini pour imposer sa forme finale au laser. Redessiner les détails critiques en vecteur ; l'agrandissement IA ne crée pas de vérité dimensionnelle.

### D. Retoucher avec Illustrator ou Inkscape

Accepter les deux chemins : image → vectorisation Illustrator → SVG, ou image → VTracer → SVG → retouche. Inkscape fournit une alternative libre ; Illustrator reste facultatif et utile si l'utilisateur le maîtrise.

Définir un profil d'échange SVG : dimensions en mm, viewBox cohérent, transformations appliquées, textes et contours graphiques convertis en surfaces si nécessaires. Résoudre les masques et découpes visuelles ; rejeter avec explication les filtres ou images raster qui n'ont pas de contour de coupe. Des courbes SVG peuvent être conservées dans le document éditable ; leur approximation pour le moteur géométrique a une tolérance explicite.

Après chaque réimport, refaire les contrôles et invalider les calculs précédents. Conserver le fichier éditable séparément du SVG normalisé pour la fabrication.

### E. Transformer le dessin en pièce continue

Appliquer les dimensions réelles puis traiter chaque panneau :

- Région métallique connexe, sans îlot décoratif qui se détache.
- Largeurs minimales des ligaments et passages de coupe selon le profil atelier.
- Languettes longues, feuilles raccordées par un col étroit, angles fins et voisinage des fixations.
- Bordures continues et réservations nécessaires au cadre ou aux plis.
- Nombre d'amorçages et longueur de découpe, pour ne pas optimiser seulement l'apparence et la masse.

Le logiciel propose plusieurs corrections locales : raccord supplémentaire, épaississement, déplacement de la séparation entre panneaux, simplification d'un détail ou suppression d'un trou. Il affiche le changement visuel et ses effets sur masse, coupe et mécanique. L'utilisateur choisit ; les algorithmes recontrôlent.

Une composition maîtresse connexe peut devenir trois pièces fragiles une fois divisée. Toute séparation, modification d'écartement ou mise à l'échelle déclenche un nouveau contrôle par panneau. Les ponts relient le métal d'une pièce à son propre cadre ; ils ne traversent pas fictivement l'espace entre deux tôles.

### F. Calculer puis exporter et relire

Exécuter la chaîne mécanique décrite en partie A sur la géométrie normalisée. Exporter un DXF nominal par panneau, puis réimporter ces fichiers pour vérifier dimensions, topologie et écarts au modèle calculé. Une conversion qui déplace excessivement un contour interdit la réutilisation du calcul précédent.

Paquet cible : images de conception, source SVG éditable, SVG normalisé, panneau-01.dxf à panneau-03.dxf, plan d'ensemble, manifeste matière/épaisseur/quantité/versions et rapport. Le rapport distingue géométrie contrôlée, fabricabilité selon profil et mécanique vérifiée.

## 2. Briques existantes à réutiliser

| Besoin | Choix proposé | Licence / statut annoncé | Travail restant |
|---|---|---|---|
| Images via API | Fournisseur Google configurable ou Grok Imagine | Service propriétaire externe | Connecteur, suivi des versions, gestion des erreurs et coût |
| Génération locale | [ComfyUI](https://github.com/Comfy-Org/ComfyUI) | Logiciel GPL ; licence des modèles séparée | Choisir et mesurer le workflow adapté aux silhouettes |
| Modèle local de référence | [FLUX.1-schnell](https://huggingface.co/black-forest-labs/FLUX.1-schnell) | Poids publiés sous Apache 2.0 | Candidat de comparaison, pas choix définitif de qualité |
| Vectorisation principale | [VTracer](https://github.com/visioncortex/vtracer) | MIT dans le dépôt consulté | Réglages, normalisation des trous et tolérances |
| Vectorisation comparative | [Potrace](https://potrace.sourceforge.net/) | GPL-2.0 ou ultérieure | Benchmark sur les mêmes silhouettes |
| Retouche libre | [Inkscape](https://inkscape.org/en/about/license/) | GPL, version à fixer avec le paquet retenu | Profil d'échange SVG et réimport contrôlé |
| Régions géométriques | [Shapely / GEOS](https://github.com/shapely/shapely) | BSD-3 pour Shapely ; LGPL-2.1 pour GEOS | Sémantique métal/vide, tolérances, extraction des fragilités |
| Booléens et offsets natifs, si nécessaires | [Clipper2](https://github.com/AngusJohnson/Clipper2) | Boost Software License 1.0 | Benchmark face à GEOS ; ne pas dupliquer les noyaux inutilement |
| Lecture / écriture DXF | [ezdxf](https://github.com/mozman/ezdxf) | MIT | Conversion du modèle vers les entités DXF autorisées ; ezdxf n'est pas un convertisseur SVG universel |
| Maillage | [Gmsh](https://gmsh.info/#Licensing) | GPL ; option commerciale | Raffinement autour des détails ; revue du mode de distribution |
| Mécanique de référence | [Code_Aster](https://code-aster.org/en/product/main) | GPL | Modèles, automatisation et qualification mécanique |
| Accélération expérimentale | [NVIDIA Warp](https://github.com/NVIDIA/warp) | Apache 2.0 | Seulement après profilage ; formulation de coques à qualifier |

La licence du code de génération, celle des poids et les conditions d'une API sont trois sujets distincts. Les identifiants des dépendances et leurs licences transitives seront consignés pour la version réellement distribuée. Réutiliser le maximum de composants pertinents ne signifie pas installer toutes les bibliothèques candidates.

Clipper2 est ici proposé pour ses opérations booléennes et offsets. Son dépôt consulté signale un problème dans sa triangulation ; ne pas en faire notre mailleur FEM. Les versions retenues seront figées sur le corpus de référence.

## 3. Fournisseurs d'images interchangeables

Le nom « Imagen 2.5 » n'est pas confirmé dans la documentation officielle consultée. Ne pas en faire une dépendance figée : enregistrer le fournisseur et son identifiant de modèle exact au branchement. La [documentation Google de génération d'images](https://ai.google.dev/gemini-api/docs/image-generation) présente les modèles disponibles et leurs capacités ; les offres Imagen et Gemini doivent être distinguées.

[Grok Imagine](https://docs.x.ai/developers/model-capabilities/imagine) expose génération et retouche par API. Le connecteur doit conserver le résultat durablement et gérer les limites du service. Aucune clé n'est nécessaire pour importer une image déjà générée à l'extérieur.

Interface fonctionnelle proposée : générer une image depuis un brief ; retoucher une image si le fournisseur le permet ; retourner image, dimensions et provenance. L'absence d'une fonction de retouche chez un fournisseur ne doit pas bloquer la vectorisation ou Illustrator/Inkscape.

Le premier fournisseur intégré sera choisi par un petit benchmark : mêmes briefs, nombre de variantes fixé, comparaison de la qualité visuelle, du temps de nettoyage vectoriel et du nombre de défauts géométriques. Un très beau rendu qui demande une heure de reconstruction n'est pas forcément le meilleur choix industriel.

## 4. Mac et machine Linux avec GeForce

Lire « max » comme « Mac » dans ce cadrage ; aucun inventaire matériel n'a été effectué.

**Conserver le Mac comme poste de création.** Interface web, Illustrator/Inkscape, appels aux API, vectorisation et traitement géométrique n'imposent pas une GeForce. Les générations par API s'exécutent chez le fournisseur : changer de carte locale ne les accélère pas.

Prévoir un worker Linux accessible à travers la même API de tâches. Il peut d'abord tourner sur CPU pour le solveur et recevoir plus tard un GPU NVIDIA pour la génération locale ou une expérimentation Warp. L'interface et les projets ne doivent pas dépendre du matériel de calcul.

ComfyUI documente des installations NVIDIA et Apple Silicon. Warp documente CPU/CUDA sur les plateformes compatibles et CPU sans Metal sur macOS. La limitation Warp ne signifie donc pas que toute génération locale est impossible sur Mac.

Ordre de décision matériel :

1. Mesurer sur le matériel disponible 20 motifs représentatifs : temps de génération séparé du temps de conversion, géométrie, maillage et résolution.
2. Pour les modèles locaux, relever le pic de VRAM, la résolution, le nombre d'images simultanées et les éventuels transferts vers la RAM.
3. Pour Code_Aster, mesurer d'abord RAM, CPU, degrés de liberté et temps de résolution. La présence d'une GeForce ne rend pas automatiquement ce calcul GPU.
4. Tester le même workflow sur un GPU NVIDIA disponible ou loué avant d'acheter.
5. Choisir la VRAM à partir du modèle et du débit retenus. Aucun modèle précis de GeForce n'est prescrit à ce stade.

Si un solveur GPU devient utile, vérifier précision numérique et mémoire en plus du débit. La performance d'une GeForce pour la génération d'images ne prédit pas sa performance sur un calcul mécanique en double précision.

## 5. Effort additionnel et premier jalon

Le lot images ajoute **15–25 jours-personnes de développement assisté par IA** au cadrage précédent :

| Sous-lot | Charge proposée |
|---|---:|
| Import raster, provenance et un connecteur de génération | 3–5 j-p |
| Nettoyage, vectorisation, échelle et aperçu de comparaison | 4–6 j-p |
| Profil SVG Illustrator/Inkscape et réimport | 3–5 j-p |
| Composition 1–3 panneaux depuis l'image et corpus de vérification | 5–9 j-p |

Ces charges s'ajoutent aux contrôles géométriques et à l'éditeur déjà chiffrés ; elles ne chiffrent pas une nouvelle CAO complète. L'industrialisation d'un second fournisseur ou d'un workflow local ComfyUI est une extension de 5–15 j-p à confirmer après benchmark.

Premier jalon : prendre une silhouette végétale simple, une composition figurative en triptyque et un motif dense ; parcourir toute la chaîne jusqu'au DXF réimporté et au rapport géométrique. L'acceptation physique reste distincte. Critères : pas d'îlot involontaire non signalé dans le corpus, dimensions préservées à la tolérance définie, aucun changement silencieux des trous et ponts, round-trip Illustrator/Inkscape documenté et contrôle indépendant des trois panneaux.


---

# État du dossier et limites de la recherche

- Les liens cités ont été recherchés ou consultés lors du cadrage ; ce document ne constitue pas un audit exhaustif de leurs contenus, versions ou conditions commerciales.
- Le stock Corten, les règles de découpe, le logiciel actuel et les conventions d'échange d'Oxymax restent à confirmer directement auprès de l'atelier.
- Les dimensions, motifs définitifs, montages, localisation d'installation, exposition et critères de déformation restent à préciser.
- Aucun contact fournisseur, achat, installation de logiciel, génération d'image, export de pièce de production, essai mécanique ou test de performance n'a été effectué dans le cadre de ce dossier.
- Les bibliothèques sont des candidates de réutilisation. Leur présence dans ce dossier ne signifie pas qu'une intégration a déjà été réalisée ou qualifiée.
- Les estimations ont été établies pour cadrer la discussion. Elles doivent être réévaluées après une preuve de faisabilité et les premiers échanges atelier/ingénieur.
