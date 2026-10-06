# Acier-corten-app — référence d'exécution IA / effort

**Point de reprise actuel — 7 octobre 2026 :** [plan IA/effort](docs/product/PLAN_IA_EFFORT_CODEX_2026-10-06.md), [registre des tâches](docs/product/PLAN_IA_EFFORT_CODEX_2026-10-06.tasks.json) et [preuves du lot 0](docs/verification/baseline-2026-10-06/README.md). Le texte ci-dessous conserve les jalons historiques.


**6 octobre — prochaine tranche Studio :** [plan produit ajusté](docs/product/PLAN_CODEX_2026-10-06.md) et [plan détaillé IA/effort](docs/product/PLAN_IA_EFFORT_CODEX_2026-10-06.md), avec 67 tâches, dépendances, recettes et charges recalculées. Cette affectation prévaut pour les tâches C0–C6 uniquement. Les validations utilisateur, la génération connectée et les nouveaux paquets restent planifiés. Prochaine exécution : C0.01 ; reconstruction native du transfert de pliage encore à terminer dans C0.03. Les entrées ci-dessous conservent l’historique des autres tranches.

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

**Prochaine tranche du 25 septembre :** [roadmap professionnelle PRO-0–PRO-6](docs/product/ROADMAP_PRO_2026-09-25.md), issue de l’audit galerie/interface, avec [affectation détaillée IA / effort](docs/product/PLAN_IA_EFFORT_2026-09-25.md). Priorité : galerie visuelle intégrée, exemples ouvrables sans sélecteur de fichier/dossier, puis atelier centré sur la tôle. Pour cette tranche : GPT-6 Luna `low`/`medium`, GPT-6 Sol `medium` par défaut et `high` sur les risques ciblés ; Astra uniquement en escalade motivée. Cette affectation prévaut pour les tâches PRO sur les réglages historiques ci-dessous. Elle ne modifie pas les modèles réellement utilisés par les sessions et n’implémente aucune fonction par elle-même. PRO-0 est engagé : [bilan, preuves et limites](docs/implementation/PRO0_LIBRARY_2026-09-25.md). Prochaine porte : recette native L1, puis refonte de l’atelier PRO-1 ; conserver les acquis et preuves G0–G8.

**Suite active du 23 septembre :** [G0–G8 pour Grok 4.7](docs/archive/ROADMAP_GROK_4_7_SUITE.md), fondée sur le [bilan consolidé](docs/implementation/BILAN_2026-09-23.md). G0, la recette native G1, la campagne numérique G2 et le dossier autonome G3 sont consignés dans le journal du 23 septembre. Les huit études Code_Aster 300 × 600 mm, 1 / 1,5 / 2 / 3 mm, sont `satisfactory`. CalculiX ajouré 1 et 3 mm l'est aussi. CalculiX plein 1 et 3 mm est exécuté jusqu'au quatrième niveau et reste `not_converged` sur le champ échantillonné. La qualification physique reste `not_evaluated`. G6, le préfixe pilote G7 et l’essai non linéaire G8 sont consignés. Le Mac ARM, le SSH vers un hôte distinct, le cas combiné grande déformation/plasticité et la fatigue restent non faits. Il n’y a pas de tâche G suivante. Les critères IF incomplets sont repris sans réimplémentation générale ; M6 conserve ses portes scientifiques et métier.

Version du 20 septembre 2026. Ce document remplace le séquencement initial : **mécanique d'abord, Linux x86 puis Mac ARM**. Le [bilan](docs/archive/BILAN_EXECUTION.md) contient les mesures ; le [protocole](docs/mechanics/PROTOCOL.md) fixe les conventions et seuils. Le cadrage métier historique reste dans [ROADMAP.md](ROADMAP.md).

**Extension du 22 septembre 2026 :** [roadmap pour Grok 4.7](docs/archive/ROADMAP_GROK_4_7.md). IF0–IF6 ont des preuves dans [docs/implementation/grok-worklog.jsonl](docs/implementation/grok-worklog.jsonl). IF7 a la navigation, le profil de rendu, et la recette native Linux jusqu’à l’export de revue. Le Mac reste non testé. M6.3–M6.5 et P4 restent distincts : pas de plasticité, de fatigue ni de Mac testé.

## Objectif et périmètre

Transformer le prototype en moteur mécanique expérimental vérifiable, puis construire l'application autour de ce moteur. Première configuration : panneau plat, acier générique élastique isotrope, maintien périphérique idéal. Le cadre, les soudures, fixations, charges réglementaires et données de résistance demandent une qualification distincte. Aucune sortie numérique favorable ne vaut bon pour fabrication.

| Jalon | Livraison | Porte de passage |
|---|---|---|
| J0 | Base reproductible et diagnostic machine | Tests historiques préservés, environnement identifiable |
| J1 | Deux solveurs comparables | Cas communs, résultats normalisés, forces et moments contrôlés |
| J2 | Moteur vérifiable sur panneaux compatibles | Références, convergence, ajourages, rapports et échecs traçables |
| J3 | Application Linux | Import → configuration → calcul → examen → export → réouverture |
| J4 | Création et corrections | Modifications réversibles, variantes et dossier atelier |
| J5 | Parcours Mac | Création locale, capacités explicites, transport vers Linux |
| J6 | Qualification métier | Ingénieur, données réelles, atelier et essais |

## Affectation IA et maîtrise de l'effort

Les affectations ci-dessous sont celles du plan accepté. Elles indiquent le réglage souhaité pour une prochaine tâche ; elles ne sont pas un routeur automatique. Aucun changement de modèle, aucune économie en pourcentage et aucun comptage de tokens ne sont déclarés sans mesure disponible.

| Code | Modèle prévu | Effort | Usage |
|---|---|---|---|
| L | GPT-5.6 Luna | low | Documentation ciblée, extraction, changements répétables |
| T | GPT-5.6 Terra | medium | Développement courant, interfaces, parseurs, intégration |
| S | GPT-5.6 Sol | high | Conventions physiques, maillage, comparaison, erreurs numériques |
| A | GPT-6 Astra | high | Revue transversale, architecture, blocage complexe |
| AX | GPT-6 Astra | xhigh | Divergence persistante après réduction et diagnostic |

Réglage par défaut prévu : T. Pas de `max`/`ultra` habituels, ni d'agents parallèles systématiques. L'affectation réelle dépend des réglages disponibles dans la session ; le journal doit laisser une donnée inconnue à `null`, pas inventer un modèle ou des tokens.

1. Une tâche correspond à un comportement vérifiable ; transmettre son ID et les fichiers utiles plutôt que toute la roadmap.
2. Rechercher les symboles avant de charger les fichiers. Conserver les journaux complets dans les artefacts, communiquer une synthèse.
3. Calculer et agréger les métriques avec des scripts. Séparer tests rapides, intégrations et campagnes.
4. Ne réutiliser un résultat que si toutes ses entrées, paramètres et versions sont identiques ; le moteur actuel n'active aucun cache.
5. Corriger une erreur localisée au même niveau. Après deux tentatives sans progrès, réduire le cas puis escalader.
6. Passer directement en S si les unités, signes, appuis ou extractions physiques sont incertains ; A puis AX uniquement pour une divergence reproduite.
7. Une donnée physique absente doit être obtenue ; augmenter l'effort IA ne la remplace pas.
8. Ne pas relancer une campagne complète après une correction purement documentaire.

### Fiche de tâche et coût utile

```text
Identifiant :
Objectif :
Dépendances terminées :
Entrées et fichiers utiles :
Comportement attendu :
Cas à refuser ou signaler :
Critères d'acceptation :
Tests à exécuter :
Modèle / effort initial :
Condition d'escalade :
Preuves à conserver :
```

Le journal [worklog.jsonl](docs/mechanics/worklog.jsonl) conserve ID, modèle/effort réellement connus, tentatives, escalades, durées de développement et calcul séparées, tokens accessibles, tests et reprises. L'indicateur à calibrer est le coût d'une tâche acceptée, reprises comprises. Aucune enveloppe fiable de tokens avant cette calibration.

## Architecture et contrats

Python conserve la géométrie et la mécanique. Gmsh reste un processus séparé ; les solveurs restent dans des conteneurs sans réseau. Code_Aster Linux x86 est le parcours principal ; CalculiX est un comparateur et une option explicitement sélectionnée. Aucun remplacement silencieux de solveur.

`MechanicalCase`, `MeshSettings`, `MechanicalRun` et `MechanicalStudy` sont des objets JSON versionnés. Les gros tableaux restent dans `mesh.json`, `fields.json` et `samples.json`. Les sources, exports et jeux solveur sont conservés localement et liés par empreintes. Les anciens rapports restent lisibles, sans migration destructive.

Conventions : mm, N, MPa, N·mm ; masses kg ; X horizontal, Y vertical, Z normal. Conversion SVG Y descendant une seule fois. Charges signées. Groupes de bords géométriques, sans dépendre de numéros de nœuds stables. Matériau générique explicitement expérimental. États d'exécution, de vérification numérique et de qualification physique indépendants.

Commandes publiques :

```sh
acier-corten doctor
acier-corten mechanical-run --case CAS.json --solver aster --out DOSSIER_NEUF
acier-corten mechanical-study --case CAS.json --solver calculix --out DOSSIER_NEUF
acier-corten mechanical-compare --study-a ETUDE_A --study-b ETUDE_B --out DOSSIER_NEUF
```

Les commandes historiques `analyze`, `solver-decks` et l'alias `oxypanel` restent disponibles. Code retour 2 : entrée refusée ; 3 : exécution échouée/annulée/expirée ; 4 : contrôles insuffisants ou non-convergence. Lire les états détaillés, pas uniquement le code de sortie.

## Extension demandée : limites du modèle et répétitions

Le suivi de [LIMITES_ELASTIQUES.md](docs/mechanics/LIMITES_ELASTIQUES.md) complète M5.5 et P1.7. La flexion ne devient pas automatiquement permanente par répétition.

| ID | Travail | État |
|---|---|---|
| M6.1 / S | Limite élastique sourcée et bornée en épaisseur, rapport σVM/fy, flèche/épaisseur, répétitions et statuts indépendants | Fait, 130 tests Python ; aucune résistance matière déduite du nom |
| M6.2 / T | Alertes 2D/3D/HTML, carte du rapport, déformée réelle ×1 et amplification explicite | Fait, 5 tests du rendu ; résultats historiques conservés |
| M6.3 / S | Chargement-déchargement élastoplastique avec matériau traçable et déformation résiduelle vérifiée | À réaliser ; loi matière et protocole requis |
| M6.4 / S | Non-linéarité géométrique, imperfections et instabilité | À réaliser avec références et domaine défini |
| M6.5 / S + ingénieur | Historique des charges et fatigue adaptée au matériau/aux détails | Données requises ; aucune durée de vie prédite actuellement |

## Backlog mécanique

Légende : **fait** = comportement présent avec tests/preuves ; **partiel** = limite explicitement conservée ; **prévu** = non livré. Une campagne scientifique peut conclure à un refus ou à une non-convergence attendue, sans modifier ses seuils pour obtenir un résultat favorable.

### M0 — Base reproductible — 1–2 j-p — aucune dépendance

| ID / IA | Travail et critère d'acceptation | État / preuves |
|---|---|---|
| M0.1 / T | Intégrer les bibliothèques Docker manquantes ; reconstruire l'image et conserver les 43 tests | Fait : libGL, libXft, fontconfig ; Docker et workflows corrigés |
| M0.2 / L | Conserver commit de départ, versions, commandes et mesures des bandes historiques | Fait : bilan et résumé léger ; artefacts initiaux préservés |
| M0.3 / T | `doctor` distingue Python, architecture, Gmsh, Docker, images et impossibilité Aster ARM | Fait : diagnostics structurés et tests de capacités distinctes |
| M0.4 / T | Séparer tests rapides, Gmsh, Docker et campagnes longues | Marqueurs pytest et options explicites ; PRO108 déplace aussi Docker et la bande CalculiX hors de la CI automatique vers un workflow manuel Linux x86/ARM. Validation YAML/shell locale ; disponibilité distante suivie dans le bilan PRO108 |
| M0.5 / L | Actualiser plan, bilan et compatibilité ARM | Fait : Aster exécuté sur Linux x86, émulation ARM toujours exclue |

Sortie J0 : diagnostiquer la machine avant un calcul ; aucun téléchargement automatique d'image ni changement automatique de solveur.

### M1 — Contrat mécanique — 2–4 j-p — après M0

| ID / IA | Travail et critère d'acceptation | État / preuves |
|---|---|---|
| M1.1 / S | Cas versionnés ; clés inconnues, versions et données incohérentes refusées avant maillage | Fait : `mechanical_case.py`, tests de contrat |
| M1.2 / S | Unités, masse, gravité et conversion Y centralisées et testées | Fait : `units.py`, tests analytiques et orientation |
| M1.3 / T | E, ν, épaisseur, pression pilotent decks et empreintes | Fait : cas paramétriques et tests de changement d'empreinte |
| M1.4 / S | Appuis par groupes ; vide, bord interrompu et appui sur découpe refusés | Fait : contrôles géométriques et groupes séparés |
| M1.5 / S | Pourtour idéal distinct de la console historique | Fait : deux encastrements et appui simple de référence |
| M1.6 / S | Pression signée et gravité vectorielle ; résultante indépendante | Fait : traction intégrée sur le métal, moments au centroïde |
| M1.7 / T | Exécution, vérification et qualification indépendantes | Fait : aucun résultat qualifié automatiquement |

Pas de génération automatique de vent réglementaire. Les pressions sont des entrées expérimentales explicites.

### M2 — Solveurs et résultats — 4–6 j-p — après M1

| ID / IA | Travail et critère d'acceptation | État / preuves |
|---|---|---|
| M2.1 / T | Interface préparation/exécution/lecture/contrôle ; scripts historiques maintenus | Fait : `mechanical_decks`, `solver_runner`, `mechanical_results` |
| M2.2 / S | Code_Aster DKT reprend les données du cas | Fait : charges nodales et appuis explicites |
| M2.3 / S | CalculiX S6 représente le même problème physique | Fait : intégration quadratique des charges, signes communs |
| M2.4 / T | Déplacements/réactions complets, finis, repérés et dimensionnés | Fait : parseurs stricts, doublons et troncatures refusés |
| M2.5 / S | Bilans vectoriels de forces et moments indépendants | Fait : couples Aster, nœuds développés aux appuis CalculiX, contrôle des degrés libres |
| M2.6 / T | Erreurs, avertissements, timeout et annulation ; nettoyer les conteneurs | Fait : limites configurables, états et tests de timeout/nettoyage |
| M2.7 / T | Aucun ancien résultat réutilisé après échec | Fait : sorties neuves, tests de refus d'écrasement et manifests |
| M2.8 / L | Versions, images, paramètres, empreintes et durées | Fait : métadonnées d'exécution et empreinte des sources moteur |

Limites initiales : 2 CPU, 3 Go, 360 s solveur. Le processus Gmsh possède son délai propre. Le rapport signale les dépassements ; aucune hausse de ressources automatique.

### M3 — Maillage — 4–7 j-p — après M1, intégration M2

| ID / IA | Travail et critère d'acceptation | État / preuves |
|---|---|---|
| M3.1 / S | Contours, découpes et appuis conservés à chaque raffinement | Fait : groupes géométriques et milieux quadratiques limités aux vraies arêtes de bord |
| M3.2 / S | Raffinement local enregistré autour des détails et appuis | Fait : champs Distance/Threshold, paramètres dans le cas |
| M3.3 / S | Angles, orientations, dégénérescences, couverture, distribution de qualité | Fait : contrôles vectorisés, seuils inchangés |
| M3.4 / T | Deux maillages refusés historiques deviennent des régressions | Fait : botanique et troisième panneau du triptyque, tests explicites |
| M3.5 / S | Nombre borné de stratégies, tentatives conservées | Fait : deux algorithmes maximum ; arrêt sur erreur de ressources/processus |
| M3.6 / T | Profiler avant de conclure à un besoin d'optimisation | Fait : phases géométrie, génération, contrôle et sérialisation séparées ; benchmark dense conservé |
| M3.7 / T | Optimiser un poste mesuré, préserver géométrie et contrôles | Fait sur les contrôles : benchmark trois répétitions, même maillage dense et mêmes métriques |

Un angle minimal acceptable n'est pas une preuve de précision mécanique. Les contours aigus restent refusés sans réparation implicite.

### M4 — Vérification numérique — 5–8 j-p — après M2 et M3

| ID / IA | Travail et critère d'acceptation | État / preuves |
|---|---|---|
| M4.1 / T | Reproduire la bande historique avec les deux solveurs | Fait : références exécutées et comparaisons conservées |
| M4.2 / S | Plaque simplement appuyée, référence Navier convergée et domaine explicite | Fait : double série, coefficient carré indépendant et test d'inversion |
| M4.3 / S | Cas symétrique, tolérance fixée sur champ et réactions | Fait : champ normal et réactions intégrées par bords au dernier niveau ; conventions des coins enregistrées |
| M4.4 / T | Doubler et inverser la charge au même maillage | Fait dans le script de campagne ; bilan consigne la recette réelle |
| M4.5 / S | Forces et moments à partir des charges réellement appliquées | Fait : bilans et contrôles des degrés libres/appuis |
| M4.6 / T | Trois raffinements, quatrième optionnel, courbe et conclusion | Fait : pic et champ commun, arrêt borné, HTML/JSON |
| M4.7 / S | Comparer aux mêmes positions physiques | Fait : 13×13 positions filtrées par métal, interpolation documentée |
| M4.8 / T | Appui absent, modèle singulier, sorties tronquées | Fait : tests unitaires et modèles singuliers réellement exécutés |
| M4.9 / A | Revoir hypothèses, protocole et portée des conclusions | Fait : revue des signes, appuis, réactions, singularité et conclusions documentée ; qualification indépendante non réalisée |

Objectifs fixés : forces/moments ≤1 %, convergence du déplacement et champ ≤1 %, comparaison intersolveurs ≤5 %, analytique ≤5 %. Échelles non nulles pour les moments théoriquement nuls. Pas de critère aveugle sur les contraintes singulières.

### M5 — Panneaux et rapports — 4–7 j-p — après M4

| ID / IA | Travail et critère d'acceptation | État / preuves |
|---|---|---|
| M5.1 / S | Corpus : pleine, trous, fentes, pont étroit, botanique, dense | Fait : cas JSON et attentes explicites, refus conservés |
| M5.2 / S | Appui périphérique uniquement sur métal présent | Fait : bord interrompu du pont refusé avant maillage |
| M5.3 / T | Pression, inversion et poids propre séparés | Fait sur plaque et panneau à trous : pression inversée, doublée et gravité orientée séparées ; autres motifs non assimilés à ces preuves |
| M5.4 / S | Contraintes avec composantes, unités, position et extraction | Fait : méthodes différentes explicitement décrites, aucun verdict de résistance |
| M5.5 / S | Signaler les limites du modèle linéaire | Fait : ratio flèche/épaisseur et avertissements ; aucune extrapolation qualifiée |
| M5.6 / T | Variantes d'épaisseur avec masse, flèche, réactions, temps | Fait : t=2/3/4/5 mm comparés avec masse, déplacement, réactions et temps ; calculs isolés, convergence propre à chaque variante non revendiquée |
| M5.7 / T | Rapports HTML/JSON avec hypothèses, maillage, convergence et provenance | Fait : rapports calcul/étude, liens vers preuves |
| M5.8 / T | Lier résultat, géométrie et DXF exacts | Fait : relecture DXF, hashes, source conservée et vérification des manifests |

Trois panneaux sont calculés séparément. Les supports communs ne sont pas vérifiés. Le résultat d'un cas trop coûteux ou non convergé reste exploitable pour le diagnostic.

## Backlog application et création — après J2

Ces lots ne sont pas déclarés livrés par l'existence du moteur en ligne de commande. Leurs portes de passage restent celles du plan accepté.

### P1 — Application Linux — 10–16 j-p — dépend de J2

| ID / IA | Travail | Critère de fin | État |
|---|---|---|---|
| P1.1 / T | Enveloppe Tauri, TypeScript, React | Démarrage réel Linux | Fait : exécutable autonome, worker doctor répond ; contournement graphique par lancement |
| P1.2 / T | Créer, ouvrir, enregistrer | Sources et historique autonomes, hors dossiers temporaires | Fait : copies locales, révisions immuables, écritures atomiques, réouverture testée |
| P1.3 / T | Import et aperçu 1–3 panneaux | Dimensions, polarité, intervalles visibles | Fait : sélection de panneau, dimensions et polarité explicites |
| P1.4 / T | Défauts géométriques localisés | Sélection d'un défaut pointe sa zone | Fait : marqueur pour les défauts avec position ; observations globales distinguées |
| P1.5 / S puis T | Configuration mécanique | Appuis et charges visibles avant lancement | Fait : appuis dessinés, pression signée, gravité XYZ et matériau |
| P1.6 / T | Progression, journaux, annulation | Interface réactive, état réel, arrêt du conteneur | Fait : événements par opération, chemin des journaux, SIGINT et nettoyage testés ; pas de faux pourcentage |
| P1.7 / T | Résultats et variantes | Unités, échelles, limites, comparaison | Fait : valeurs, bilans, historique, configuration obsolète, rapports et vue 3D avec masse/poids, épaisseur, von Mises par solveur, survol et déformée amplifiée explicitement. Voir docs/mechanics/VUE_3D.md |
| P1.8 / T | Export du dossier de revue | Export associé à la version calculée | Fait : uniquement calculs de la configuration courante, DXF, aperçu, rapports et manifeste |
| P1.9 / T | Recette complète | Nouveau projet → import → analyse → calcul → rapport → réouverture | Parcours worker testé avec solveur réel ; démarrage Tauri et rendu React vérifiés ; recette native interactive complète à compléter |

Espace unique, aperçu central, paramètres latéraux et résultats. Pas d'éditeur CAO généraliste. Worker distinct, commandes structurées, aucun serveur public.

### P2 — Imports et corrections — 8–14 j-p — dépend de J3

| ID / IA | Travail | Critère de fin | État |
|---|---|---|---|
| P2.1 / T | Intégrer 5–10 motifs réels | Sources et résultats attendus documentés | Données attendues |
| P2.2 / S | Échanges Illustrator/Inkscape | Sous-ensemble explicite, fonctions non supportées signalées | Sous-ensemble strict documenté ; validation sur exports réels des deux outils attendue |
| P2.3 / T | Avant/après vectorisation | Trous perdus, poussières, détails ambigus repérables | Fait : image maîtresse conservée visible et panneau vectorisé ; jugement opérateur requis |
| P2.4 / S | Proposition de pont | Géométrie bornée, aperçu, sélection explicite | Fait : deux positions, largeur bornée, métriques et bouton appliquer distinct |
| P2.5 / S | Épaissir localement / retirer un évidement | Métriques de différence et limites | Fait : rayon/distance bornés, évidement explicitement ciblé, différence de surface |
| P2.6 / T | Annuler/rétablir et variantes | Original récupérable | Fait : versions sources conservées, propositions obsolètes refusées |
| P2.7 / T | Réanalyser les corrections | Topologie et DXF recalculés, mécanique invalidée | Fait : nouvelle révision et relecture DXF, résultats antérieurs signalés |
| P2.8 / L puis T | Mesurer le gain opérateur | Même corpus, temps et défauts restants comparés | Données opérateur attendues |

Les propositions IA et les modifications manuelles passent les mêmes contrôles déterministes.

### P3 — Images et dossier atelier — 5–9 j-p — dépend de P2

| ID / IA | Travail | Critère de fin | État |
|---|---|---|---|
| P3.1 / T | Provenance image | Source et paramètres conservés avec projet | Fait : source copiée, empreinte, seuil/polarité par révision |
| P3.2 / L | Briefs de silhouettes | Dimensions et composition fixées avant génération | Fait : modèle dans docs/qualification/DONNEES_A_OBTENIR.md |
| P3.3 / T | Benchmark fournisseurs envisagés | Même corpus, défauts, nettoyage, coût et délai | Accès et corpus attendus |
| P3.4 / S | Choix d'un connecteur | Décision basée sur préparation géométrique mesurée | Après benchmark |
| P3.5 / T | Connecteur retenu | Erreurs, provenance, stockage, coût | Accès fournisseur requis |
| P3.6 / T | Paquet atelier | DXF séparés, plan, matière, épaisseur, quantité, rapport, manifeste | Fait comme dossier de revue : quantité unitaire par panneau, profil non confirmé |
| P3.7 / T | Profil atelier versionné | Règles provisoires distinctes des confirmées | Gabarit JSON versionné provisoire ; saisie et validation de règles réelles attendues |

Sans clé API, import d'images complet. Sans règles atelier, dossier de revue uniquement ; aucune valeur provisoire présentée comme une règle Oxymax.

### P4 — Mac ARM — 5–9 j-p — dépend de J3

| ID / IA | Travail | Critère de fin | État |
|---|---|---|---|
| P4.1 / T | Construire UI et worker ARM | Installation et lancement sur vrai Mac ARM | Machine requise |
| P4.2 / S | Imports, Gmsh, CalculiX ARM | Même corpus, comparaison physique | Nouvelle recette Mac requise |
| P4.3 / T | Paquet calcul transportable | Uniquement entrées utiles et empreintes | Fait : mechanical-pack, source relative, empreintes et archive contrôlée |
| P4.4 / S | Code_Aster via SSH vers Linux | Hôte et architecture vérifiés, résultat au bon projet | Client CLI et worker détaché implémentés ; protocole testé localement, SSH réel attend un hôte configuré |
| P4.5 / T | Coupures de connexion | Pas de faux succès, récupération identifiée | Identifiant persistant et reprise par statut/récupération ; panne simulée et finalisation testées, coupure réseau réelle à tester |
| P4.6 / L | Capacités dans l'application | Local et Linux distant clairement séparés | Fait pour capacités locales et besoin Linux x86 ; configuration SSH disponible en CLI |

Pas de portage natif Aster ARM dans cette tranche. Pas de service public ouvert automatiquement.

### Q1 — Qualification métier — dépend de J2 et des données physiques

| ID / IA | Travail | Critère de fin | Dépendance externe |
|---|---|---|---|
| Q1.1 / L | Nuance, épaisseurs, cadre et fixations | Données, sources, dates, inconnues listées | Fournisseur, atelier |
| Q1.2 / S | Domaine mécanique avec ingénieur | Montages, charges, critères, exclusions écrits | Ingénieur |
| Q1.3 / S | Souplesse cadre/assemblages | Comparaison au pourtour idéal | Géométrie et assemblages réels |
| Q1.4 / S | Charges réelles et combinaisons | Origine de chaque hypothèse | Ingénieur, site de pose |
| Q1.5 / S | Coupons et prototypes | Mesures, instrumentation, critères avant essais | Atelier et essais |
| Q1.6 / S + humain | Comparer calcul/mesure | Écarts expliqués, ajustements traçables | Mesures physiques |
| Q1.7 / A + méthode | Formaliser le domaine | Couvert / non couvert visible dans le produit | Responsable qualification |
| Q1.8 / T | Pilote professionnel | Sauvegardes, versions, distribution, licences, retours | Opérateur pilote |

L'IA prépare les outils et données ; elle ne remplace pas la qualification.

## Recette et preuves

| Niveau | Commande / portée | Déclencheur |
|---|---|---|
| Rapide | `python -m pytest -q -m 'not mesh and not docker and not campaign'` | Chaque modification concernée |
| Gmsh | `python -m pytest -q -m 'mesh and not campaign'` | Maillage et groupes |
| Échecs connus | `python -m pytest -q -m campaign --run-campaign` | Maillage / livraison moteur |
| Solveurs | `python -m pytest -q -m docker --run-docker` | Adaptateurs / runner |
| Références | `python scripts/run_mechanical_campaign.py --out artifacts/campagne-neuve` | Jalon mécanique |
| Panneaux | Même commande avec `--panels` | Corpus et ressources |
| Docker applicatif | Construire target `test`, puis `python -m pytest -q` dans l'image | Dépendances et distribution |
| Interface / plateformes | Parcours réel, annulation, réouverture et export | Après P1, puis avant livraison Mac |

Conditions J2 : 43 tests historiques préservés ; références sur deux solveurs ; unités/signes/appuis testés ; forces et moments ; convergence explicite ; comparaison physique ; ajourages traçables ; refus et limites identifiés ; aucune sortie ancienne réutilisée ; reproduction sans dépendre de la conversation.

Une tâche finit lorsque comportement, tests, preuves et état documentaire concordent. Les échecs attendus sont une preuve utile s'ils sont reproduits et expliqués. Une tâche partielle ne devient pas « faite » pour fermer un lot.

## Charge et ordre de réalisation

| Tranche | Jours-personnes indicatifs |
|---|---:|
| M0 | 1–2 |
| M1 | 2–4 |
| M2 | 4–6 |
| M3 | 4–7 |
| M4 | 5–8 |
| M5 | 4–7 |
| Premier moteur J2 | **20–34** |
| P1 | 10–16 |
| P2 | 8–14 |
| P3 | 5–9 |
| P4 | 5–9 |
| Ensemble logiciel hors Q1 | **48–82** |
| Avec réserve 25 % | **60–103** |

Ce sont des charges de développement assisté incluant tests et revue, pas des durées IA ni une promesse de livraison automatique. Réévaluer après J1. Q1 et les anciennes estimations de V1 qualifiée ne sont pas absorbés artificiellement dans ce budget de prototype.

Ordre : M0.1–.2 → M0.3–.5 → M1.1–.2 → M1.3–.7 → M2.1–.4 → M2.5–.8 → M3 → M4 et revue → M5 → porte J2 → P1. P2/P3 suivent J3 ; P4 réutilise leurs améliorations. Q1 avance lorsque ses données existent.

Exclusions : solveur maison, chantier GPU, refonte Python sans profilage, SaaS, comptes clients, collaboration multiutilisateur, vent automatique non sourcé, qualification de nuance générique, Code_Aster ARM natif. Linux x86 reste la référence initiale.
