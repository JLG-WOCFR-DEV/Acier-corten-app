# Panneaux Corten — roadmap produit, calcul et effort

**21 décembre 2026** · [Claustras Corten · De l’esquisse au dossier atelier](docs/product/ROADMAP_CLAUSTRAS_2026-12-20.md) · [B3 · Comparer les bambous](docs/product/ROADMAP_CLAUSTRAS_2026-12-20.md#b3) · [F5 · Placement sur tôle et essai camlib](docs/product/ROADMAP_CLAUSTRAS_2026-12-20.md#camlib) · [Banc et cas de référence](docs/verification/roadmap-2026-12-20/README.md) · [Rattle](docs/product/ROADMAP_CLAUSTRAS_2026-12-20.md#rattle)

**Travaux de décembre** — [Du motif au panneau Corten prêt à chiffrer](docs/product/ROADMAP_MOTIFS_OXYMAX_2026-12-14.md#suite-proposée) · [Plan de migration NHS](docs/architecture/NHS_MIGRATION_PLAN.md)

**Point de reprise historique — 7 octobre 2026 :** [plan IA/effort](docs/product/PLAN_IA_EFFORT_CODEX_2026-10-06.md), [registre des tâches](docs/product/PLAN_IA_EFFORT_CODEX_2026-10-06.tasks.json) et [preuves du lot 0](docs/verification/baseline-2026-10-06/README.md). Le texte ci-dessous conserve les jalons historiques.

**30 décembre — export STEP du panneau :** [lot livré](#export-step-du-panneau) dans l'atelier et en ligne de commande. Solide construit depuis le DXF contrôlé, puis relu et comparé. Trois panneaux ouverts dans FreeCAD 26.3. Ouverture chez un destinataire réel à faire.

**29 décembre — surrogate prédictif / mini-JEPA :** piste ajoutée en [R&D conditionnelle](#surrogate-prédictif--mini-jepa--rd-conditionnelle), No-Go à ce jour. Calcul exact toujours obligatoire ; aucune fonction ajoutée.

**5 octobre — icônes et actions :** vocabulaire Lucide partagé, fermeture/recentrage compacts avec infobulles, libellés métier conservés, 16 px pour les icônes et cibles tactiles de 44 px. 225 tests frontend, 51 contrôles du banc/import et 29 contrôles UX réussis. [Audit et captures](docs/verification/icons-2026-10-05/README.md).

**4 octobre — comparaison de décharge :** étape mémorisée et étape consultée, quatre écarts signés, référence invalidée avec le coupon ou la matière, rapport JSON v3. 225 tests frontend et 51 contrôles navigateur réussis ; contraste clair/sombre vérifié. [Recette](docs/verification/section-comparison-2026-10-04/README.md).

**4 octobre — forme du coupon :** ligne médiane chargée et déchargée, déplacements signés en millimètres, amplification d’affichage explicite et cadre fixe. 216 tests frontend et 35 contrôles navigateur (banc, import, dimensions mobiles) réussis. [Recette](docs/verification/section-shape-2026-10-04/README.md).

**4 octobre — décharge progressive :** parcours du coupon plein avec contraintes et courbure intermédiaires, état plastique conservé, arrêt au premier seuil inverse et rapport v2 avec unités. 207 tests frontend et 26 scénarios React (banc + import) réussis. [Recette](docs/verification/section-unloading-2026-10-04/README.md).

**4 octobre — banc de section :** plastification monotone et décharge élastique d’un coupon plein indépendant ; courbure résiduelle et contraintes, export complet, refus si plastification inverse. 200 tests frontend et 19 scénarios React (banc + import), contraste clair/sombre corrigé. Pliage réel et repliage restent à modéliser. [Recette](docs/verification/section-bending-2026-10-04/README.md).

**4 octobre — courbes matière :** import JSON strict, provenance synthétique/externe déclarée, contrôle d’identité/épaisseur, exploration sans extrapolation, stockage v2 et exports. 186 tests frontend et 8 scénarios d’import dans le navigateur. Aucun nouveau solveur de presse. [Recette](docs/verification/material-curves-2026-10-04/README.md).

**4 octobre — dossier de pliage :** préparation matière/outillage, stockage par révision, limites sourcées et portée à reconfirmer, manques spécifiques au repliage, fiche Oxymax enrichie. Qualification mécanique toujours non évaluée. [Recette](docs/verification/bending-study-2026-10-04/README.md).

**4 octobre — pliage atelier :** [matrice et validation](docs/product/ROADMAP_PLIAGE_ATELIER_2026-10-04.md). Un pli droit prescrit, angles/rayons/position, ajours conservés, séquence de dépliage/repliage et fiche Oxymax. 2 646 combinaisons géométriques ; effort, retour élastique et rupture annoncés non calculés. [Preuves](docs/verification/bending-2026-10-04/README.md).

**2 octobre — matériaux et ambiances :** [rendu et preuves](docs/verification/materials-2026-10-02/README.md) : neuf finitions indicatives, éclairage PBR stable, textures à échelle physique, brossage orienté, chants distincts, ombres, ambiance Jardin et PNG annoté. Propriétés physiques et découpe préservées ; 152 tests frontend et 927 Python réussis. Interface clair/sombre et cadre de 390 px contrôlés ; finition réelle à confirmer avec l’atelier.

**2 octobre — parcours atelier :** [roadmap exécutée](docs/product/ROADMAP_ATELIER_2026-10-02.md) : brouillons ChatGPT locaux, reprise du SVG courant, calques de métal ajouté/retiré et dossier ZIP vérifié avec quantités.

**27 septembre — PRO97 :** [relecture de tous les nœuds communs](docs/implementation/PRO97_COMMON_NODAL_FIELDS.md), sans nouveau solveur. Le résidu reste à 1,649 % sur 7 565 positions communes ; six/huit couches à 0,6833 % sur 3 857 positions. 41 tests réussis, 34 574 lignes CSV relues et figure inspectée. Refus spatial conservé, aucune convergence globale ni qualification ajoutée ; installation PRO96 inchangée.

**27 septembre — PRO96 :** [profil atelier sourcé](docs/implementation/PRO96_WORKSHOP_PROFILE.md). Formulaire, dix rubriques, provenance et confirmation déclarée, récupération locale, historique et export versionné ; anciens dossiers lisibles. 48 tests Python et 85 frontend, construction Linux et sauvegarde/restauration installée vérifiées. `release-04b24efc20e04cb8`, 87 fichiers worker. Données fictives uniquement ; règles métier et recette native restantes.

**État courant au 27 septembre : [synthèse de livraison et travaux restants](docs/archive/ETAT_LIVRAISON.md).** Les sections datées ci-dessous conservent l’historique ; leurs anciennes limites ne remplacent pas les preuves plus récentes.

**27 septembre — PRO94 :** [complétude des dossiers de revue](docs/implementation/PRO94_REVIEW_COMPLETENESS.md). Documents liés et dépendances exigés dans l’inventaire ; mentions de qualification non prises en charge refusées. Huit défauts reproduits, 28 tests réussis (2 Docker désélectionnés). Linux `release-ad442a4f09f94a6b`, export réel déplacé et relu ; profil manquant refusé, 81 fichiers source inchangés. Aucun solveur lancé ; recette Tauri restante.

**27 septembre — PRO93 :** [sondes 3D et coupes](docs/implementation/PRO93_VISIBLE_PROBES.md). Face masquée exclue de la sélection, clic sans ancien survol, gestes annulés et effacement explicite. 83 tests frontend et construction Linux réussis ; `release-eee992e487434fc7`, 86 fichiers worker et diagnostic installé vérifiés. Recette GPU ouverte : WebGL indisponible dans le navigateur de contrôle. Aucun nouveau calcul mécanique.

**27 septembre — PRO92 :** [sensibilité au découpage de l’épaisseur](docs/implementation/PRO92_THICKNESS_DIAGNOSTIC.md). Un calcul de 2 592 éléments, huit couches contre six : écart résiduel 0,683 %, sous charge 0,0495 %. 89 tests réussis, bruts et bilans relus, 853,90 s sous le plafond de 900 s. Diagnostic favorable sur cette paire seulement ; convergence globale et qualification non établies, refus PRO88 conservé. Interface Linux inchangée.

**27 septembre — PRO91 :** [reprise des mises à jour interrompues](docs/implementation/PRO91_RELEASE_INTERRUPTION.md). Défaut de perte du retour précédent reproduit et corrigé ; journal de bascule, reprise explicite et refus des états incohérents. 42 tests Python réussis (1 ignoré), dont arrêts réels de processus sur préfixes synthétiques. Linux `release-94db0bdbc4cf475c`, 85 fichiers worker vérifiés ; CLI installé contrôlé et 81 fichiers de projet inchangés.

**27 septembre — PRO90 :** [versions réellement utilisées](docs/implementation/PRO90_RUNTIME_IDENTITY.md). Identité indépendante de l’interface et du worker, alerte en cas de mélange d’installations, vérification des fichiers installés. 27 tests Python réussis (1 ignoré), 80 frontend et 5 Rust ; Linux `release-d9cb19e584754f02`, 85 fichiers worker vérifiés. Diagnostic installé réussi ; recette graphique Tauri restante.

**27 septembre — PRO89 :** [navigation clavier et sélections accessibles](docs/implementation/PRO89_KEYBOARD_ACCESSIBILITY.md). Palette avec option active annoncée dans l’arbre d’accessibilité, commandes refusées préservées, retour du focus et défilement maintenu après redimensionnement. 78 tests frontend ; Linux `release-de4da467424f4946`, 84 fichiers worker vérifiés. Recette navigateur 1280/320 px ; lecteur d’écran réel, zoom 200 % et parcours Tauri restent ouverts.

**27 septembre — PRO88 :** [raffinement du résidu au pas 0,025](docs/implementation/PRO88_SPATIAL_FOLLOWUP.md). Deux calculs complets, 1 536 puis 1 944 éléments, 93 tests ciblés réussis. Variation chargée 0,124 %, résiduelle 1,649 % : critère de 1 % non satisfait, statut `not_converged`. Surfaces chargée/déchargée conservées, aucune validation globale ou intégration UI anticipée ; installation PRO87 inchangée.

**27 septembre — PRO87 :** [export autonome des comparaisons historiques](docs/implementation/PRO87_COMPARISON_EXPORT.md). Rapport HTML, CSV/JSON, géométries et preuves des calculs ; relecture vérifiée après déplacement. 31 tests Python réussis, 1 ignoré, 78 frontend ; Linux `release-9a4fce46a9f64851`, 83 fichiers worker vérifiés. 163 fichiers sources inchangés ; rapport vérifié à 1280 et 320 px. Clic d’export dans Tauri restant à recetter.

**27 septembre — PRO86 :** [comparaison des résultats entre projets](docs/implementation/PRO86_PROJECT_RESULTS.md). Sélection explicite des calculs historiques, tableaux et vues 3D communes pour contextes compatibles ; preuves modifiées ou cas incompatibles refusés. 20 tests Python ciblés, 78 frontend ; worker installé vérifié sur deux champs réels, 163 fichiers inchangés. Linux `release-6a61b4a15f1146de`, 82 fichiers worker vérifiés ; recette graphique native et export de cette comparaison restent ouverts.

**26 septembre — PRO85 :** [comparaison des réglages de projets](docs/implementation/PRO85_PROJECT_COMPARISON.md). Identification des variantes, sélection de deux projets, différences avec unités et actualisation ; aucune assimilation à une comparaison des résultats mécaniques. 19 tests Python ciblés, 78 frontend et protocole installé réussis. Linux `release-063e660bd0e04fc8`, 81 fichiers worker vérifiés ; recette graphique native restante.

**26 septembre — PRO84 :** [variantes indépendantes de projet](docs/implementation/PRO84_PROJECT_VARIANTS.md). Copie complète nommée dans la bibliothèque, historique conservé et résultats anciens après changement de configuration. 30 tests Python ciblés, 78 frontend ; protocole installé sur deux calculs existants réussi, 80 fichiers originaux inchangés. Linux installé en `release-396e4bef7b8443a1`, 81 fichiers worker vérifiés. Recette graphique native restante.

**26 septembre — PRO83 :** [panne 3D contenue et commandes accessibles](docs/implementation/PRO83_VIEW3D_RECOVERY.md). Un module 3D indisponible ne rend plus l’application entière blanche ; retour 2D et résultats conservés vérifiés. Boutons de zoom visibles à 320 px, rendu compilé normal vérifié ; 78 tests frontend et construction Tauri réussis.

**26 septembre — PRO81 :** [recette navigateur vérifiée](docs/implementation/PRO81_GROK_TESTS.md) après livraison partielle Grok : 78 tests frontend et build réussis, clavier/palette, états du diagnostic et réglages conservés contrôlés à 1280 × 720. Linux installé en `release-489a1093975745d7`, reçu et 80 fichiers worker vérifiés ; diagnostic installé réussi. Recette graphique native et zoom 200 % restent ouverts ; partie Mac exclue de la suite demandée.

PRO-4.3 / PRO-1.6 — [diagnostic des capacités corrigé après audit](docs/implementation/PRO80_CAPABILITIES_AUDIT_2026-09-25.md) : un outil non interrogé ne devient plus « indisponible » ; limite navigateur, chargement, résultats partiels et causes distincts. 75 tests frontend et construction Tauri réussis ; version locale `release-7af5fcf0aa154df6`, 80 fichiers worker vérifiés. Recette native et zoom 200 % toujours ouverts.

PRO-6.4-A — [surface solide préparée pour la 3D](docs/implementation/PRO79_SOLID_SURFACE_2026-09-25.md) : 5 865 nœuds complets sur 80 incréments, export chargé/déchargé de 2 186 nœuds de surface ; anciennes sorties identiques à PRO78. 117 tests ciblés hôte/Docker réussis. Extraction compatible, maillage toujours non convergé ; aucune installation UI anticipée.

**25 septembre — contrôle du pas :** [bilan PRO78](docs/implementation/PRO78_TIME_STEP_2026-09-25.md). Critères temporels satisfaits pour les grandeurs suivies (résidu 0,49 %, PEEQ 0,73 %). La convergence spatiale et la qualification restent non acquises.

**25 septembre — raffinement des bords :** [bilan PRO77](docs/implementation/PRO77_EDGE_REFINEMENT_2026-09-25.md). Deux niveaux ajoutés ; écart résiduel ramené à 2,65 %, encore supérieur au critère. Étude non convergée, contrôle du déchargement à poursuivre sans hausse automatique du budget.

**25 septembre — maillage local :** [bilan PRO76](docs/implementation/PRO76_LOCAL_MESH_2026-09-25.md). Trois variantes à coût constant orientent le raffinement vers les bords ; une évolution plastique pendant la décharge est détectée. Diagnostic seulement, refus de convergence antérieur conservé.

**25 septembre — contraintes et plasticité locales :** [bilan PRO75](docs/implementation/PRO75_PLATE_FIELDS_2026-09-25.md). Trois diagnostics localisent les zones actives près des bords et des faces ; les états nodaux historiques sont préservés. Raffinement local à cadrer, convergence toujours refusée.

**25 septembre — troisième maillage :** [bilan PRO74](docs/implementation/PRO74_PLATE_REFINEMENT_2026-09-25.md). Quatre nouveaux calculs, accord entre solveurs, mais résidu variant encore de 51,70 %. Étude non convergée ; analyser les champs plastiques avant le prochain raffinement.

**25 septembre — pilote plaque non linéaire :** [bilan PRO73](docs/implementation/PRO73_PLATE_PILOT_2026-09-25.md). Huit calculs Aster/CalculiX terminés et comparés ; résidu fin commun, mais forte sensibilité au maillage. Pilote global insuffisant, aucune qualification ni intégration 3D anticipée.

**Prochaine tranche : [roadmap Grok G0–G8 du 23 septembre](docs/archive/ROADMAP_GROK_4_7_SUITE.md).** Elle remplace le séquencement IF pour la suite, après correction et bilan de l'application existante. [Prompt de reprise](docs/archive/GROK_START.md).

**Suite planifiée le 22 septembre 2026 :** [roadmap d'exécution pour Grok 4.7](docs/archive/ROADMAP_GROK_4_7.md), inspirée d'ImplicitForge et adaptée au moteur existant. Première livraison : comparaison de 1/1,5/2/3 mm avec calculs réels et vues 3D synchronisées ; puis édition visuelle, historique paramétrique, coupes/sondes, motifs gradués et confort d'utilisation. [Prompt de démarrage](docs/archive/GROK_START.md). Les tâches nouvelles restent à réaliser ; plasticité et fatigue conservent leurs dépendances M6.

**Mise à jour du 20 septembre 2026 :** mécanique d’abord, Linux x86 puis Mac ARM. Le [plan détaillé d’exécution](PLAN_EXECUTION.md) fait autorité pour les lots M0–M5, P1–P4 et Q1 et leurs états. Le [bilan actuel](docs/archive/BILAN_EXECUTION.md) décrit le moteur, l’application Linux et les validations réellement exécutées. Les estimations historiques ci-dessous concernent une V1 métier plus large et ne remplacent pas l’enveloppe du prototype.

Version 3 du 19 septembre 2026, intégrant les références Yarra Outdoors / Metal Decor et la génération d'images demandée. Basée sur le document fourni et les sources citées ci-dessous. Les charges annoncées sont des estimations de planification, pas des devis. Le premier prototype a été exécuté : voir le [plan IA / effort](PLAN_EXECUTION.md) et le [bilan mesuré](docs/archive/BILAN_EXECUTION.md). Aucun panneau de jardin n'a été dimensionné ou déclaré fabricable.

Le [pipeline image → SVG → DXF et les choix open source](docs/archive/PIPELINE_IMAGES.md) détaillent le parcours de création, les échanges Illustrator/Inkscape et la répartition Mac/Linux/NVIDIA.

## Cadrage produit historique (priorités remplacées par le plan du 20 septembre)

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

Architecture retenue pour la suite : application Tauri avec interface TypeScript et worker Python pour l'orchestration et les échanges géométriques. Le premier worker utilise Shapely/GEOS, ezdxf et VTracer ; les tâches de calcul sont isolées dans des processus ou conteneurs Linux. L'interface Tauri reste à construire. Confirmer les choix sur les vrais motifs et ne migrer en Rust, C++ ou WebAssembly que les opérations mesurées comme lentes. Voir [ADR-001](docs/ADR-001.md).

**Code_Aster** est un candidat prioritaire pour le calcul de référence : ses [éléments de plaques DKT/DST et leur théorie sont documentés](https://code-aster.org/doc/v17/manuals/man_r/r3/r3.07.03/index.html). Le choix précis des éléments et options reste à qualifier pour nos cas. **Gmsh** est un candidat pour le maillage ; prévoir dès le cadrage la revue du mode de distribution et de sa [licence GPL / licence commerciale](https://gmsh.info/#Licensing).

Chez NVIDIA :

- [MDL](https://raytracing-docs.nvidia.com/mdl/handbook/index.html) décrit l'apparence des matériaux pour le rendu. Il ne fournit pas une justification de résistance du Corten.
- [Warp](https://github.com/NVIDIA/warp), sous Apache 2.0, fournit des outils de calcul CPU/CUDA. Son [module FEM](https://nvidia.github.io/warp/v1.17/domain_modules/fem.html) permet de développer des formulations numériques, notamment en élasticité. Ce n'est pas un module prêt à certifier nos tôles perforées.
- Une simulation d'élasticité en deux dimensions dans le plan ne remplace pas la flexion d'une plaque hors plan. Un moteur Warp pertinent demanderait développement, vérification et comparaison au moteur de référence.
- La documentation Warp précise que macOS exécute sur CPU, sans accélération Metal. L'accélération CUDA demanderait un serveur ou poste NVIDIA compatible.

**Décision : comparer CalculiX et Code_Aster pendant le jalon de faisabilité, puis retenir un seul solveur pour le MVP.** La comparaison reste incomplète : CalculiX a été exécuté, mais le conteneur Code_Aster plante sous émulation x86 sur le Mac ARM ; poursuivre sur Linux x86 natif. D'abord mesurer le temps de préparation géométrique, de maillage et de résolution. Puis améliorer cache, réutilisation de maillages et ordonnancement. Tester Warp si le gain potentiel justifie le coût. [MFEM](https://mfem.org/) est une autre bibliothèque HPC possible, mais son adoption ne dispense pas du développement et de la qualification métier ; aucun remplacement de Code_Aster n'est programmé par principe.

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
| 3 — Mécanique restreinte | Maillage, calcul coques, appuis, charges, réactions, refus hors domaine | 45–70 | 18–30 | Cas analytiques, convergence et comparaison indépendante satisfaisants selon protocole |
| 4 — Qualification physique | Coupons et prototypes ; comparaison calcul/mesure ; révision des règles | 15–25 | 10–18 | Critères préétablis atteints ; domaine de validité signé par le responsable méthode |
| 5 — Pilote professionnel | Profils fournisseurs, traitement par lots, droits, audit, sauvegarde et suivi des versions | 20–35 | 5–8 | Dossiers réels traités avec gains mesurés et aucun statut favorable injustifié dans le corpus |
| **Total** | **V1 professionnelle sur domaine limité** | **135–218** | **43–72** | **178–290 jours-personnes avant réserve** |

Prévoir 25 % de réserve : **environ 225 à 365 jours-personnes au total**. Le parcours image ajoute 15–25 jours de logiciel à la version précédente, sans remplacer le travail mécanique. La partie mécanique a la plus grande incertitude. Les 43–72 jours spécialisés sont répartis entre ingénierie et atelier ; ils ne supposent pas la gratuité de leur participation.

Calendrier indicatif :

- Outil de préparation et de conception avec images, lots 0–2 : **8–12 semaines** avec deux développeurs disponibles et collaboration atelier, sans promesse de certification mécanique.
- V1 mécanique qualifiée et pilote : **7–10 mois** avec deux développeurs, dont un à l'aise en calcul/géométrie, et un ingénieur mécanique impliqué régulièrement. Les délais d'essais peuvent allonger le calendrier.
- Un développeur seul assisté par IA, avec expert externe : plutôt **12–18 mois** pour le même objectif, selon expertise et disponibilité de l'atelier.

Ces durées ne s'obtiennent pas en divisant simplement la charge par le nombre de personnes : lots 0 → 1 → 3 → 4 constituent une dépendance forte ; l'interface et l'intégration professionnelle peuvent partiellement avancer en parallèle.

Non compris : achat de normes, fabrication et transport des éprouvettes/panneaux, banc et instrumentation, infrastructure, coût des modèles IA, licences commerciales éventuelles, formalité de certification externe ou extension à d'autres familles structurelles. Chiffrage financier à faire avec les tarifs réels des intervenants.

### Extensions soumises à décision

| Extension | Budget exploratoire supplémentaire | Condition de lancement |
|---|---|---|
| [Export STEP du panneau](#export-step-du-panneau) : solide 3D pour l'assemblage d'un bureau d'études ou d'un métallier | **Livré le 30 décembre 2026** | Ouvert dans FreeCAD 26.3. Recette restante : ouverture chez un destinataire réel |
| [Surrogate prédictif / mini-JEPA](#surrogate-prédictif--mini-jepa--rd-conditionnelle) : alerte pendant l'édition, jamais une validation | SP-0 : 1–2 j-p ; SP-1 : 3–5 j-p ; SP-2 et SP-3 : 15–30 j-p, à rechiffrer après SP-1 | Portes SP-0 puis SP-1 franchies. **No-Go au 29 décembre 2026** |
| Prototype exploratoire Warp ou modèle réduit, sans qualification d'un solveur coque | 20–40 j-p logiciel + 5–10 j-p ingénierie ; industrialisation à chiffrer séparément | Profilage montrant un goulot de calcul ; essai comparatif concluant |
| Génération locale ComfyUI industrialisée / second fournisseur | 5–15 j-p logiciel + benchmark qualité | Premier fournisseur et import externe déjà opérationnels ; modèle et matériel retenus |
| Autres ateliers et matériaux | 15–30 j-p logiciel + 5–15 j-p métier | Règles et données disponibles ; demande commerciale observée |
| Déformation thermo-mécanique pendant découpe | Étude de faisabilité séparée, non chiffrée ici | Accès aux parcours machine, paramètres procédé et essais instrumentés |

### Export STEP du panneau

**Statut au 30 décembre 2026 : livré et ouvert dans FreeCAD ; recette chez un destinataire réel ouverte.** Donner à un bureau d'études ou à un métallier un solide 3D du panneau, à insérer dans son assemblage (Fusion, SolidWorks, FreeCAD). Le DXF reste le fichier de découpe et la référence de fabrication.

#### Essai de faisabilité

Script jetable avec Gmsh 4.15.2 (noyau OpenCASCADE), sur le Mac mini, un seul passage. Panneaux de 900 × 1 800 mm du corpus `decorative-corpus-2026-09-25-v2`, extrudés à 3 mm. Chaque fichier a été relu par Gmsh et contient un seul solide. Ces fichiers d'essai n'ont pas été ouverts dans un logiciel de CAO ; les fichiers livrés l'ont été ensuite (voir plus bas).

| Motif | Contours | Faces | Taille | Écriture | Relecture |
|---|---|---|---|---|---|
| `gradient` | Segments bruts | 10 566 | 43,8 Mo | 10,1 s | 36,8 s |
| `gradient` | Arcs et cercles, tolérance 0,05 mm | 226 | 0,9 Mo | 4,0 s | 9,3 s |
| `horizon` | Segments bruts | 1 122 | 4,5 Mo | 1,3 s | 2,0 s |
| `horizon` | Arcs et cercles, tolérance 0,05 mm | 177 | 0,8 Mo | 2,5 s | 3,6 s |

La reconstruction des arcs est donc indispensable sur un motif dense. Elle existe déjà pour le DXF (`_full_circle` et `_bulged` dans `src/oxypanel/dxf.py`). Un motif sans arc reconnu, comme `triptyque` (709 segments), garde toutes ses faces.

#### Livré

- Le solide est extrudé **depuis le DXF contrôlé de la révision appliquée** (`src/oxypanel/step_worker.py`, processus Gmsh séparé). Le plan initial reconstruisait les arcs une seconde fois ; partir du DXF garantit les mêmes contours et la même orientation dans les deux fichiers.
- `export_step` reprend les garde-fous des exports DXF et SVG. Le fichier est relu avant publication : contours, nombre de solides, épaisseur, volume et absence de forme isolée.
- Dans l'atelier : **Exporter → STEP · solide 3D pour assemblage**. En ligne de commande : `acier-corten step-export`. Sans Gmsh, la cause est affichée et les autres exports restent disponibles.
- Pire cas mesuré : `gradient` en segments bruts, 10 566 faces, 46 s sur le Mac mini chargé. Délai maximal : 300 s.
- Contrôle indépendant par l'analyseur de validité d'OpenCASCADE : quatre fichiers valides sur quatre, dont 220 trous de `gradient` en vrais cylindres.
- Ouverture dans FreeCAD 26.3, sans interface graphique, de trois panneaux exportés par la commande livrée :

| Panneau | Résultat dans FreeCAD | Faces | Dimensions relues |
|---|---|---|---|
| Motif asymétrique d'essai | 1 solide valide et fermé, ajours du bon côté | 44 planes | 200 × 300 × 4 mm |
| `02-round-holes`, après correction des cercles | 1 solide valide et fermé | 6 planes, 12 cylindres | 900 × 1 800 × 3 mm |
| `gradient` | 1 solide valide et fermé | 6 planes, 220 cylindres | 900 × 1 800 × 3 mm |

**Cercles à facettes, corrigé le 30 décembre 2026.** L'import SVG découpe un cercle en segments jusqu'à la tolérance du projet (0,15 mm), mais l'export DXF n'en acceptait que la moitié : les cercles de plus de quelques millimètres de rayon pouvaient rester en segments dans le DXF, puis dans le STEP. Le DXF contient maintenant le cercle qui passe par les points d'origine, au diamètre dessiné, tant que tout le contour reste dans la tolérance. `02-round-holes` passe de 576 segments à 12 cercles, et de 582 à 18 faces dans FreeCAD ; `04-island` gagne un cercle. Les autres motifs du catalogue sont inchangés. La relecture des cercles DXF est aussi devenue exacte : elle les agrandissait de 0,027 % du rayon (0,08 mm à 300 mm).

- Le métal restant entre deux trous ronds est mesuré sur les contours en segments : il peut être plus étroit dans le DXF, de 0,15 mm au plus par trou. La tolérance du contrôle DXF n'a pas changé.
- Un projet déjà analysé garde son DXF ; il faut le réanalyser pour obtenir les cercles.
- Restent en segments : les polygones dont les côtés s'écartent du cercle de plus que la tolérance (`07-dense`, 24 côtés, 0,154 mm ; `08-triptych`, 40 côtés, 0,262 mm).

**Bouts de fente et arrondis partiels, corrigés le 30 décembre 2026.** Un arrondi dessiné est reconnu à sa signature : au moins quatre segments de même longueur, tournant chaque fois du même angle, inférieur à 40°, sur un même cercle. Il devient un arc de demi-tour au plus, dans la même tolérance. Les autres contours gardent la règle précédente, et la version la plus simple des deux est écrite.

| Motif | Avant | Après |
|---|---|---|
| `atelier-fentes` | 820 segments | 52 segments, 48 arcs |
| `atelier-lignes-1200` | 2 486 segments | 150 segments, 146 arcs |
| `atelier-frondes` | 1 012 segments, 310 arcs | 4 segments, 520 arcs |
| `11-privacy-fronds` | 5 764 segments | 3 844 segments, 480 arcs |

- Les 47 panneaux du catalogue passent le contrôle DXF dès le premier essai. Le plus grand angle arrondi y est de 11° ; octogones, facettes et chanfreins gardent leurs angles (tests dédiés).
- La relecture des arcs est exacte, comme celle des cercles. Un bord droit formé de points alignés est écrit en ligne, et non plus en arc de rayon démesuré.

**Export STEP du catalogue.** La première version livrée (commits `170113e` à `9e41b11`) refusait 13 des 47 panneaux du catalogue, dont Ramures, Bambou, Canopée et Frondes, avec un message d'erreur et sans fichier. Causes : bords droits stockés en arcs qu'OpenCASCADE ne peut pas construire, contour relu refermé à 10⁻¹³ mm près, trou rattaché à l'îlot qu'il entoure. Les 47 panneaux donnent maintenant un solide conforme, y compris depuis un DXF écrit avant la correction. Les motifs `atelier-fentes`, `atelier-bambou` et `atelier-ramures` s'ouvrent dans FreeCAD 26.3 : un solide valide et fermé chacun.

**Hors de ce lot :** pliage, traverses, poteaux, fixations et assemblage de plusieurs panneaux.

#### Critères d'acceptation

| Critère | État |
|---|---|
| Un solide valide par région de métal, avec dimensions, épaisseur et ajours attendus | Vérifié |
| Contours relus conformes à `compare()` avec la tolérance du projet | Vérifié |
| Motif asymétrique dans le même sens que son DXF | Vérifié |
| `gradient` sous 500 faces et 2 Mo | Vérifié : 226 faces, 0,9 Mo |
| Fichier signalé comme impropre à la découpe | Vérifié : message, réponse du worker et en-tête du fichier |
| Ouverture dans FreeCAD | Vérifié : trois panneaux, version 26.3, sans interface graphique |
| Ouverture dans le logiciel d'un destinataire réel | **À faire** |

### Surrogate prédictif / mini-JEPA — R&D conditionnelle

**Décision du 29 décembre 2026 : No-Go pour l'entraînement et l'interface. Priorité basse.** Seule la porte SP-0 (mesure) peut être ouverte. Idée : un petit modèle signale, pendant l'édition, les zones à examiner avant le calcul. Il ne prononce aucun verdict.

**Référence externe.** [keepsakes](https://github.com/gokayfem/keepsakes) (MIT) utilise un petit JEPA pour estimer des signaux de capteurs manquants et initialiser un ajustement physique. Sur ses six cas sans bruit, la physique seule est légèrement meilleure (erreur d'image moyenne de 0,3639 % contre 0,3879 %). C'est un problème inverse sur des ondes, pas une prédiction de flèche ou de contrainte : la méthode de comparaison est transposable, pas le modèle ni ses résultats.

#### État mesuré

| Mesure | Résultat | Portée |
|---|---|---|
| Analyse géométrique à froid, `analyze()` | p95 de 0,16 s sur les deux feuilles, 0,62 s sur `atelier-gradient` | Linux, [pilote claustras](benchmarks/claustras-oxymax/README.md), 20 répétitions |
| Calcul CalculiX complet, 400 × 400 mm, maille de 8 mm | p50 de 3,1 s, p95 de 3,6 à 3,7 s, dont environ 1,9 s de solveur avec le conteneur | Linux, même pilote, 20 répétitions sur chacun de deux dessins |
| Demande identique, résultat réutilisé | p50 de 0,3 s | Même pilote |
| Archives CalculiX, 300 × 600 mm | p50 de 19 s, p95 de 29 s | 37 calculs hétérogènes de `artifacts/`, non versionnés |
| Archives Code_Aster, 900 × 1 800 mm | p50 de 11 s, p95 de 165 s | 34 calculs hétérogènes, campagnes de convergence comprises |
| CalculiX, motifs du catalogue, 900 × 1 800 mm | 7 calculs aboutis sur 9 terminés, de 4,6 à 42 s | Mac M4 **fortement chargé**, un passage, mailles de 40/10 mm : ordre de grandeur seulement |
| Données d'entraînement disponibles | 250 calculs aboutis, mais 43 cas physiques et **17 géométries distinctes** ; rapport à la limite élastique connu pour 2 cas | Inventaire local de `artifacts/` |

Le solveur dépasse donc la seconde et la latence justifie une mesure sérieuse. Les données, elles, ne permettent ni d'entraîner ni d'évaluer un modèle.

#### Règles non négociables

1. Le surrogate ne valide **jamais** un panneau. Il ne modifie aucun statut géométrique, mécanique ou de fabrication, et n'entre ni dans `verdict.py`, ni dans le DXF, ni dans les preuves du dossier atelier.
2. La chaîne exacte reste obligatoire pour toute conclusion : `geometry.py` pour la géométrie, puis maillage, `solver_runner.py`, extraction et étude de convergence pour la mécanique. Un résultat obsolète ou absent reste « non évalué ».
3. L'absence d'alerte s'affiche « aucune alerte du modèle, calcul requis », jamais en vert ni « conforme ». Hors du domaine d'entraînement, le modèle s'abstient.
4. Le surrogate ne supprime ni ne masque aucun constat de `geometry.py` ou `flatness.py`.
5. Le solveur actuel est élastique linéaire et sa qualification physique reste `not_evaluated`. Le modèle en hérite les limites : il ne prédit **ni rupture, ni plastification, ni fatigue**. Le solveur est la référence du modèle, pas une preuve de tenue du panneau réel.

#### Portes Go/No-Go

Les seuils sont des propositions à figer avant chaque essai ; ils ne se relâchent pas après lecture des résultats.

| Porte | Travail | Go si tout est satisfait | No-Go |
|---|---|---|---|
| **SP-0 — Latence réelle** | Au moins 20 motifs représentatifs, 900 × 1 800 mm, 10 répétitions, machine au repos. Séparer analyse, maillage, préparation, conteneur, solveur et extraction ; compter les échecs | p50 du calcul complet > 5 s **ou** p95 > 15 s, **et** attente constatée comme gênante dans de vrais parcours d'édition | p95 ≤ 5 s, ou retard dû surtout au maillage, au conteneur ou à l'extraction : corriger cette étape |
| **SP-1 — Alternatives sans apprentissage** | Comparer les constats existants (`THIN_METAL`, `CLOSE_CUTS`, ponts longs, poutre de `flatness.py`), un calcul à maille grossière en arrière-plan, la réutilisation du maillage et un conteneur persistant | Aucune alternative n'atteint à la fois p95 ≤ 2 s et le rappel exigé en SP-2 | Une alternative suffit : la livrer et clore la piste |
| **SP-2 — Prototype hors application** | Au moins 1 000 géométries distinctes issues de 30 familles ou plus, calculs convergés, montages et charges figés. Séparation **par famille de motif**. Comparer d'abord une régression simple et un petit réseau supervisé ; JEPA seulement s'il les bat | Sur le jeu de test gardé fermé : **0 faux négatif sur au moins 300 panneaux critiques** (borne haute à 95 % ≈ 1 %), rappel des zones critiques ≥ 95 %, fausses alertes ≤ 20 % des panneaux sains, abstention ≤ 20 %, inférence p95 ≤ 50 ms avec préparation des entrées | Un seul panneau critique manqué, moins de 300 cas critiques, ou gain nul face à SP-1 |
| **SP-3 — Interface en mode discret** | Alerte désactivée par défaut, comparée au calcul exact à chaque lancement | Sur au moins 100 éditions réelles : 0 panneau critique manqué, et 30 % de calculs exacts en moins avant une variante acceptable | Critère manqué ou alerte prise pour une validation : retrait |

**Faux négatif :** panneau critique selon le calcul exact convergé, sans alerte du modèle. Une abstention n'est pas un faux négatif, mais elle est comptée à part. « Critique » signifie : contrainte supérieure à une fraction de la limite élastique ou flèche supérieure à une limite de service, toutes deux fixées par le responsable méthode avant SP-2. Les pics de contrainte aux angles dépendent du maillage ; utiliser une grandeur moyennée et convergée, pas le maximum brut.

**Maintien.** Tout changement de solveur, de maillage, de matière, d'appuis ou de critère désactive le modèle jusqu'à une nouvelle évaluation SP-2. Tout faux négatif constaté en usage le désactive immédiatement.

**Ordre de passage.** Cette piste vient après la qualification physique (Q1), la robustesse du maillage et du calcul sur les motifs denses, et le pilote Oxymax. Elle ne retarde aucun de ces travaux.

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
