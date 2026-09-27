# Bilan d'implémentation — 20 septembre 2026

**27 septembre — PRO97 :** [relecture de tous les nœuds communs](docs/implementation/PRO97_COMMON_NODAL_FIELDS.md), sans nouveau solveur. Le résidu reste à 1,649 % sur 7 565 positions communes ; six/huit couches à 0,6833 % sur 3 857 positions. 41 tests réussis, 34 574 lignes CSV relues et figure inspectée. Refus spatial conservé, aucune convergence globale ni qualification ajoutée ; installation PRO96 inchangée.

**27 septembre — PRO96 :** [profil atelier sourcé](docs/implementation/PRO96_WORKSHOP_PROFILE.md). Formulaire, dix rubriques, provenance et confirmation déclarée, récupération locale, historique et export versionné ; anciens dossiers lisibles. 48 tests Python et 85 frontend, construction Linux et sauvegarde/restauration installée vérifiées. `release-04b24efc20e04cb8`, 87 fichiers worker. Données fictives uniquement ; règles métier et recette native restantes.

**État courant au 27 septembre : [synthèse de livraison et travaux restants](ETAT_LIVRAISON.md).** Les sections datées ci-dessous conservent l’historique ; leurs anciennes limites ne remplacent pas les preuves plus récentes.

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

**Bilan consolidé du 23 septembre 2026 :** [état de l'application, bugs corrigés et limites](docs/implementation/BILAN_2026-09-23.md). Validation actuelle : 173 tests Python en trois sélections disjointes, 24 tests frontend et 1 test Rust réussis. L'historique ci-dessous reste daté ; les états IF du journal précédent ne valent pas validation de tous les critères de livraison.

**Note du 22 septembre 2026, après exécution partielle :** le comparateur d'épaisseurs est dans le worker et l'interface. Les chiffres de cette journée sont dans [artifacts/iforge-roadmap/IF1-r1/summary.json](artifacts/iforge-roadmap/IF1-r1/summary.json) et le [journal](docs/implementation/grok-worklog.jsonl). Sur une plaque 100×80 mm, maille initiale 50 mm, les masses Aster suivent l'épaisseur ; l'étude de convergence 2 et 3 mm se termine avec l'état numérique `not_converged`. CalculiX 2 et 3 mm utilise une autre extraction de contraintes. Qualification physique : non évaluée. L'inspection 3D ajoute les vues nommées, la projection orthographique, la coupe X/Y/Z, la référence non déformée, la sonde en mm et MPa et une capture annotée. Le motif paramétrique ajoute une grille de trous ronds ou de fentes à la recette, avec gradient de rayon, bordure provisoire et rejet des ponts trop fins. Un calcul CalculiX isolé a été exécuté sur un panneau ajouré. Trois écrans d’intimité à feuillage original complètent le corpus : feuilles alternées à 33,8 % d’ouverture, frondes à 26,3 %, et un triptyque dont les feuilles grandissent vers le bas. Ce ne sont pas des fichiers de fournisseurs. La palette de commandes, les largeurs de panneaux mémorisées et le cache d’extrusion du feuillage sont dans l’interface. Dans l’application native, un lot Code_Aster de 1 et 1,5 mm a été lancé, annulé, repris jusqu’au bout et comparé. Sur une plaque fendue, le pont par défaut a été appliqué, le dossier de revue a été écrit, puis le projet corrigé a été rouvert. Le Mac n’a pas été testé. Ces ajouts ne calculent ni pli permanent ni fatigue, et un ajourage plus grand n’y est pas traité comme une charge de vent plus faible. Les résultats antérieurs ci-dessous conservent leurs dates.

**Note documentaire initiale du 22 septembre 2026 :** la [roadmap Grok 4.7](ROADMAP_GROK_4_7.md) et son [prompt de reprise](GROK_START.md) ont d'abord été préparés sans nouvelle campagne. Cette phrase décrit la rédaction du plan, pas l'exécution qui a suivi.

La base géométrique est devenue un **moteur mécanique expérimental avec deux solveurs**, accompagné d'une première application Linux Tauri/React, de projets locaux, de corrections réversibles et d'un transport de calcul préparé pour SSH. Aucune qualification de montage réel n'est annoncée.

Référence d'exécution : [PLAN_EXECUTION.md](PLAN_EXECUTION.md). [Bilan historique conservé](docs/mechanics/BILAN_2026-09-19.md). La nouvelle recette Mac ARM, les connexions SSH réelles, les motifs clients, l'accès aux fournisseurs d'images et les données atelier restent à obtenir.

## Ajout : domaine élastique et chargement répété

Limite élastique facultative avec source et plage d’épaisseurs, rapport σVM/limite, alerte flèche/épaisseur et information sur les cycles. Les limites physiques restent séparées des contrôles numériques. Aucun pli permanent ni durée de vie n’est inventé. Alertes dans le rapport, l’interface et la carte 3D ; boutons de déformée ×1 et d’amplification explicite.

**130 tests Python et 5 tests Three.js réussis.** Quatre nouveaux calculs réels comparent 3 mm et 1 mm sous une pression d’essai, avec une limite matière fictive. À 1 mm, Code_Aster dépasse cette limite ; le maximum aux points de Gauss CalculiX reste dessous. Les deux signalent une flèche élevée et un besoin d’analyse de fatigue. Cette divergence de méthodes est explicitement conservée, sans conclusion de résistance ni de déformation permanente.

[Mesures et interprétation détaillées](docs/mechanics/LIMITES_ELASTIQUES.md). Les propriétés du véritable acier de l’utilisateur restent à renseigner.

## Ajout précédent : poids et contraintes en 3D

Vue interactive Three.js dans Tauri : extrusion avec évidements, épaisseur réelle, masse en kg, poids de référence en N, carte de von Mises en MPa, sélection du calcul historique, rotation/zoom, survol, maillage et déformée amplifiée explicitement. Les résultats proviennent des fichiers conservés et contrôlés par manifeste.

Recette de cet ajout : **106 tests Python réussis**, **4 tests du rendu géométrique réussis**, compilation TypeScript/Vite et Rust. Deux nouveaux calculs réels avec poids propre vertical : masse **3,7570138 kg**, poids **36,843719 N**, contrôles élémentaires satisfaisants dans Code_Aster et CalculiX. Ce sont des calculs isolés, pas une nouvelle étude de convergence. Le démarrage natif confirme le chargement worker et le rendu WebGL de 32 628 triangles.

[Conventions, limites et commandes](docs/mechanics/VUE_3D.md). Preuves locales : `artifacts/view3d-delivery/`. Projet de démonstration : `artifacts/poids-contraintes-3d-project/`.

## Validation exécutée avant cet ajout

- **100 tests réussis** sur Linux x86 : 43 tests historiques préservés, contrats, unités, groupes, parseurs, bilans, projets, corrections, paquets, solveurs réels, modèles singuliers, annulation et protocole distant détaché testé localement.
- **93 tests rapides réussis dans l’image Docker reconstruite** sous Python 3.12 ; sept intégrations explicites sont laissées aux tests hôte.
- La campagne de références finale retourne `reference_passed: true` ; elle vérifie bande, plaque analytique, comparaison, inversion, doublement, symétrie et gravité.
- Quatre cas physiques ont une étude convergée dans les deux solveurs, avec leurs champs comparés à des positions communes.
- **14 contrôles supplémentaires passent** sur plaque et panneau à trous : charges signées, gravité et symétrie du champ/réactions. Trois variantes d'épaisseur supplémentaires sont calculées.
- Frontend TypeScript/React construit ; exécutable Linux Tauri compilé avec interface embarquée. Le démarrage réel produit `Worker doctor: completed` et `Worker open_project: completed` via le canal IPC ; la version finale est ouverte sur le projet de démonstration calculé.
- Parcours projet testé avec vrai CalculiX : création → source copiée → analyse → calcul → export → réouverture → modification → résultat ancien signalé. Le rendu React a été inspecté dans le navigateur ; la recette native interactive complète n'est pas encore automatisée.

Les journaux de recette, compilation et démarrage sont conservés dans `artifacts/delivery-20260920/`.

Commandes et preuves :

```sh
.venv/bin/python -m pytest -q --run-docker --run-campaign
.venv/bin/python scripts/run_mechanical_campaign.py --out artifacts/nouvelle-campagne
.venv/bin/python scripts/verify_mechanical_properties.py --reference-root artifacts/mechanical-final-001 --out artifacts/nouvelles-proprietes
bash scripts/build-desktop.sh
bash scripts/start-desktop.sh --project /chemin/du/projet
```

Environnement : Linux x86_64, Python 3.14.7 local, Python 3.12 dans l'image applicative ; Gmsh 4.15.2, CalculiX 2.20, Code_Aster 18.01.00. Les versions frontend/Rust sont verrouillées dans leurs fichiers lock. Les versions, images, ressources et empreintes du moteur/cas sont enregistrées par calcul.

## Résultats mécaniques

Pression expérimentale uniforme de 10⁻⁵ MPa vers +Z, matériau générique E=210 000 MPa, ν=0,3, épaisseur 3 mm. Bande 30×300 mm encastrée en bas ; plaque carrée 300×300 mm simplement appuyée ; panneaux à trous et fentes réduits à 300×600 mm, pourtour idéal encastré.

| Cas | Flèche/pic Aster (mm) | Flèche/pic CalculiX (mm) | Écart relatif final | Niveaux Aster / CalculiX |
|---|---:|---:|---:|---:|
| beam | 0.0211344 | 0.02112752 | 0.0326 % | 3 / 3 |
| square | 0.000633427 | 0.0006385591 | 0.8037 % | 4 / 4 |
| perforated | 0.000415502 | 0.0004123036 | 0.7698 % | 3 / 3 |
| slots | 0.00588259 | 0.005932073 | 0.8342 % | 3 / 4 |

Les pics ci-dessus sont les normes maximales des déplacements nodaux, dominées ici par Z. Les comparaisons conservent aussi les signes des champs. Les bilans de forces et moments passent les seuils de 1 %. La plaque nécessite un quatrième maillage pour satisfaire les critères sur le pic et le champ échantillonné.

Écart final au centre à la référence de Navier : **0,0795 % pour Code_Aster**, **0,7248 % pour CalculiX**. La double série analytique est elle-même testée pour sa convergence. Cette référence concerne uniquement la plaque mince pleine simplement appuyée, pas les panneaux ajourés ou encastrés.

[Résumés numériques versionnés](docs/mechanics/VERIFICATION.json) · [Contrôles et variantes](docs/mechanics/PROPERTIES.json) · [Protocole physique et numérique](docs/mechanics/PROTOCOL.md).

## Défauts trouvés et traités

1. **Docker x86** : dépendances graphiques manquantes pour Gmsh (`libGL`, `libXft`, fontconfig). Dockerfile et workflows corrigés ; la reconstruction initiale passait les 43 tests, puis 79 lors du développement. La recette finale de l'image est enregistrée séparément.
2. **Signes de pression** : les conventions natives Aster/CalculiX différaient. Les nouveaux decks utilisent des forces nodales équivalentes intégrées, avec un même repère et des charges signées.
3. **Contraintes DKT** : l'extraction directe de `SIEF_ELNO` échouait sur les sous-points. Les efforts généralisés sont extraits via `EFGE_ELNO` et la reconstruction aux faces est décrite.
4. **Appuis quadratiques** : un milieu d'arête intérieure joignant deux nœuds de bord ne doit pas être encastré. Seules les vraies arêtes de bord sont retenues.
5. **Modèle singulier CalculiX** : peut finir sans message d'erreur, avec déplacements de plusieurs millions de mm. Contrôler uniquement le diagnostic et une somme globale de forces aurait accepté ce défaut. Le moteur contrôle désormais les déplacements imposés, les forces libres et les réactions des seuls appuis, avec couples dans l'épaisseur.
6. **Anciennes sorties** : les dossiers de calcul sont neufs, les tables complètes sont exigées et les manifests vérifiés avant comparaison. Un échec ne récupère aucun succès antérieur.
7. **Recette de linéarité** : le maillage grossier peut être linéaire tout en restant imprécis analytiquement. Les critères ont été séparés ; la symétrie finale utilise le maillage convergé. Les seuils numériques n'ont pas été abaissés.
8. **Fin de calcul distant** : le résumé pouvait être visible avant le manifeste. Le statut attend maintenant les preuves finales ; les JSON sont écrits atomiquement.
9. **Affichage Linux** : Wayland renvoyait une erreur de protocole et le transfert GBM échouait. Le lanceur vérifié utilise XWayland et désactive DMA-BUF pour ce seul processus. Aucune configuration du bureau n'a été modifiée.

## Maillage dense, refus et limites

- Deux régressions explicites : botanique et troisième panneau du triptyque restent refusés pour angle minimal inférieur à 1°. Aucune réparation du dessin ni baisse du seuil.
- Le pont étroit du corpus est refusé comme cas à pourtour idéal : le métal ne couvre pas tout le bord demandé.
- Le motif dense a été calculé dans Code_Aster sur trois niveaux exploratoires, avec environ **301–317 s de solveur par niveau**, près de la limite de 360 s.
- CalculiX a été **tué avec le code 137** sur le premier niveau dense, sous une limite de 3 Go. La mémoire est une cause possible ; le signal seul ne prouve pas l'origine du kill. Le cas n'a pas été déclaré réussi ni relancé avec davantage de ressources.
- Le benchmark du contrôle géométrique du même maillage dense, sur trois répétitions, passe d'environ **38 s à 1,16–1,39 s**. Les anciennes métriques sont reproduites ; le gain porte sur ce poste, pas sur le calcul mécanique complet.

[Refus et coût du dense](docs/mechanics/DENSE_AND_REFUSALS.json). Les artefacts complets restent dans `artifacts/mechanical-campaign-002/` (exploration), `artifacts/mechanical-final-001/`, `artifacts/mechanical-reference-final/`, `artifacts/mechanical-properties-001/` et `artifacts/mesh-checks-benchmark.json`. Les résumés légers sont suivis dans le dépôt ; les champs et journaux volumineux sont conservés localement.

## Application et corrections livrées

Projet versionné, sources copiées, révisions et calculs immuables ; import SVG/DXF/PNG/JPEG, 1–3 panneaux, aperçu et défauts localisés. Appuis et charges visibles, sélection explicite du solveur, étude de convergence ou calcul isolé, annulation, résultats, historique et rapports.

Corrections : pont explicite, épaississement local dans le plan, suppression ciblée d'évidement. Aperçu avant/après, surface modifiée, application distincte, annuler/rétablir, réanalyse et relecture DXF. Les résultats mécaniques d'une autre révision restent consultables et marqués anciens. Les images originales restent consultables à côté de la vectorisation.

L'export produit des DXF séparés, un aperçu d'ensemble, les hypothèses de matière, épaisseur, quantités unitaires, rapports courants et manifeste. Le profil atelier reste un gabarit provisoire sans règle confirmée.

## Ce qui reste ouvert

- Recette native interactive complète, ergonomie opérateur sur vrais dessins, distribution/installateur et worker embarqué par architecture. L'application actuelle utilise le Python local distinct configuré par `ACIER_CORTEN_PYTHON`.
- Mac ARM réel et connexion SSH sur les hôtes de l'utilisateur. Le client SSH et la reprise par identifiant sont implémentés ; seul leur protocole de travail a été exercé localement, pas une coupure réseau réelle.
- Benchmark et choix d'un fournisseur d'images lorsque son accès existe ; aucun connecteur arbitraire n'a été annoncé comme livré.
- Corpus réel, règle atelier, nuance matière, cadre/fixations/charges réelles, ingénieur et essais physiques. [Données à obtenir](docs/qualification/DONNEES_A_OBTENIR.md).

Le modèle et l'effort réellement utilisés dans cette session ne sont pas exposés par une mesure fiable ici : [journal de travail](docs/mechanics/worklog.jsonl), tokens et réglages inconnus laissés à null. La roadmap IA est une affectation de tâches, pas un routage automatique installé.
