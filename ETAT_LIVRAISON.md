# État de livraison — Linux, 27 septembre 2026

**Actualisation du 28 septembre 2026 :** consulter le [bilan courant](docs/implementation/BILAN_APP_2026-09-28.md) et les [missions Grok R1–R9](MISSIONS_GROK_2026-09-28.md). La synthèse ci-dessous conserve des états historiques antérieurs aux commits G0–G8 et au correctif `34b615e`.

Référence applicative actuelle : [PRO112 — threads explicites et traçabilité](docs/implementation/PRO112_THREAD_DIAGNOSTIC.md), installation `release-a815ed6fceb140f7`. Défaut à un thread conservé. Les correctifs [PRO110 — preuves des comparaisons](docs/implementation/PRO110_COMPARISON_EVIDENCE.md) sont inclus. 50 tests ciblés réussis ; paquet historique relu sans modification, copies incohérentes refusées par le worker installé. Frontend inchangé depuis PRO106.

Ce document sert de point d’entrée pour la prochaine tâche. Les roadmaps définissent toujours le périmètre ; les anciens bilans décrivent leur date de livraison, pas nécessairement les limites actuelles. **Le pilote professionnel n’est pas déclaré terminé. Mac est exclu de la suite demandée.**

Référence précédente : [PRO107 — comparaison physique des nombres JSON](docs/implementation/PRO107_NUMERIC_COMPARISON.md), installation `release-d159e7583b1f481e`. L’interface PRO106, les correctifs PRO99/101 et le profil atelier PRO96 sont conservés. PRO107 : 68 tests Python ciblés et comparaison installée réussis, sans solveur. PRO106 : 53 tests Python ciblés et 87 frontend réussis, recette du worker installé sur une copie Ramures et contrôle de l’export. [Passage global PRO108](docs/verification/pro108-integration/python-tests.log) après PRO107 : 671 tests Python réussis, 1 ignoré, 12 exclus ; interface inchangée depuis les 87 tests frontend de PRO106.

## Ce qui est présent et ce qui manque

« Présent » désigne une implémentation et les preuves indiquées, pas une recette native complète. Les contrôles scientifiques ne qualifient pas les montages réels.

| Tâches de la roadmap professionnelle | État observable / preuve | Reste à établir |
|---|---|---|
| PRO-0.1 — contrat catalogue | Catalogue partagé et validation dans `motif_catalog.py`, tests `test_motif_catalog.py` | Recette avec les futures ressources ajoutées |
| PRO-0.2 — ressources embarquées | 27 entrées actuelles ; [paquet installé](docs/implementation/PRO69_LOCAL_RELEASE_2026-09-25.md) | Parcours graphique depuis installation propre |
| PRO-0.3 — brouillons | Création indépendante, reprise et erreurs testées ; [bibliothèque](docs/implementation/PRO0_LIBRARY_2026-09-25.md) | Fermeture/réouverture depuis Tauri |
| PRO-0.4 — galerie | Miniatures, familles, détail ; `MotifGallery.tsx` | Recette native |
| PRO-0.5 — choix sans sélecteur | `create_motif_draft`, copie du motif par le worker | Clic « Utiliser ce motif » et retour au projet dans Tauri |
| PRO-0.6 — import / exemples | Catégories décorative et technique séparées | Recette native de l’import |
| PRO-0.7 — navigateur | Consultation, filtres et limites documentés | Ne pas l’assimiler à l’application native |
| PRO-1.1 — direction visuelle | [Direction atelier](docs/product/DIRECTION_ATELIER.md), composants présents | Revue des écrans non couverts |
| PRO-1.2 — tokens | Fondations et contrastes corrigés sur les vues inspectées | Audit de tous les états et écrans |
| PRO-1.3 — navigation | Bibliothèque/atelier et palette ; [PRO89](docs/implementation/PRO89_KEYBOARD_ACCESSIBILITY.md) | Recette native |
| PRO-1.4 — panneau visible | [Mesures à 1366 et 1024 px](docs/implementation/PRO1_WORKBENCH_2026-09-25.md) | Même contrôle natif et autres contextes |
| PRO-1.5 — paramètres contextuels | Contrôles conditionnés au format et à l’étape dans `main.tsx` | Parcours raster natif complet |
| PRO-1.6 — accessibilité | Focus, clavier et petits écrans examinés, PRO65/89 | Lecteur d’écran réel, zoom texte 200 %, Tauri |
| PRO-2.1 — familles | Douze motifs atelier définis ; [corpus](docs/implementation/PRO2_CORPUS_2026-09-25.md) | Essais opérateur sur motifs métier |
| PRO-2.2 — sources | Sources SVG canoniques et contrôlées | Aucune promesse de résistance fondée sur la silhouette |
| PRO-2.3 — vignettes | Vignettes liées aux sources ; tests de catalogue | Toute nouvelle ressource doit garder ces liens |
| PRO-2.4 — corpus géométrique | Topologie, dimensions et DXF relus selon le bilan corpus | Corpus réel fourni par l’atelier à compléter |
| PRO-2.5 — propriétés | [Épaisseur/densité interactives et transmission au projet](docs/implementation/PRO2_PROPERTIES_2026-09-25.md) | Recette native de la transmission |
| PRO-3.1 — résumé mécanique | Masse, poids, unités, provenance ; [PRO3 résultats](docs/implementation/PRO3_RESULTS_2026-09-25.md) | Recette native sur les cas de référence |
| PRO-3.2 — appuis/charges | Repères, flèches, résultantes ; [PRO3 charges](docs/implementation/PRO3_LOADS_2026-09-25.md) | Recette native, sans extrapolation aux fixations réelles |
| PRO-3.3 — déformée/couleurs | ×1/amplification, coupes, sondes ; [correction PRO93](docs/implementation/PRO93_VISIBLE_PROBES.md) et [mode dégradé PRO99](docs/implementation/PRO99_WEBGL_CONTROLS.md) | Recette GPU du clic après coupe ; WebGL indisponible dans le navigateur de contrôle |
| PRO-3.4 — verdicts | Exécution, vérification et qualification séparées ; [PRO3 verdict](docs/implementation/PRO3_VERDICT_2026-09-25.md) | Recette de leurs états dans Tauri |
| PRO-3.5 — comparaison | Lots et projets, contextes incompatibles refusés ; [PRO86](docs/implementation/PRO86_PROJECT_RESULTS.md) | Recette native des deux vues et de leurs sélections |
| PRO-4.1 — récupération | [Réglages](docs/implementation/PRO4_RECOVERY_2026-09-25.md) et [noms PRO70](docs/implementation/PRO70_NAME_RECOVERY_2026-09-25.md) présents | Les saisies locales non appliquées ne voyagent pas dans le ZIP ; recette native |
| PRO-4.2 — variantes | Noms/historique, [copies indépendantes](docs/implementation/PRO84_PROJECT_VARIANTS.md), [comparaison des réglages](docs/implementation/PRO85_PROJECT_COMPARISON.md) | Recette native des mutations |
| PRO-4.3 — erreurs | Causes structurées, diagnostic des capacités et identité installée, PRO80/90 | Recette native des pannes et de la reprise |
| PRO-4.4 — dossier autonome | Plan coté, pièces, matière et quantités ; [PRO94](docs/implementation/PRO94_REVIEW_COMPLETENESS.md), [export de comparaison PRO87](docs/implementation/PRO87_COMPARISON_EXPORT.md) et [présentations contrôlées PRO101](docs/implementation/PRO101_COMPARISON_PRESENTATION.md) | Recette du clic d’export ; quantités finales atelier non définies |
| PRO-4.5 — profil atelier | [PRO96](docs/implementation/PRO96_WORKSHOP_PROFILE.md) : dix rubriques, sources/dates/personnes, confirmations déclarées, historique, formulaire et export versionné ; sauvegarde/restauration installée vérifiée | Règles réelles à obtenir de l’atelier ; recette Tauri. Aucun seuil géométrique ou mécanique modifié automatiquement |
| PRO-5.1 — Linux | Worker autonome, installation et CLI contrôlés | **Parcours graphique natif complet non exécuté** |
| PRO-5.2 — mises à jour | Sauvegardes/restauration, retour de version et [reprise après interruption PRO91](docs/implementation/PRO91_RELEASE_INTERRUPTION.md) | Migrations vers de futurs schémas à définir quand ils existent ; parcours GUI |
| PRO-5.3 — distribution | Empreintes et [versions réellement utilisées PRO90](docs/implementation/PRO90_RUNTIME_IDENTITY.md) | Distribution signée et recette sur un second poste ; dernier état de CI distante à vérifier |
| PRO-5.4 — Mac | Exclu à la demande de l’utilisateur | Aucune validation Mac revendiquée |
| PRO-5.5 — SSH | Transport et protections dans `transport.py`, tests simulés | Cible Linux réelle configurée, coupure/reprise réellement exécutées |
| PRO-6.1 — références | Cas analytiques/solveurs et diagnostics documentés | Domaine des références à compléter, cas refusés conservés |
| PRO-6.2 — panneaux | Études historiques plein/Frondes/Fentes et variante Ramures, PRO6 | Ramures : étude canonique PRO105 et parcours worker installé PRO106 satisfaisants ; option exposée explicitement, ancien échec conservé. Recette gestuelle Tauri et qualification physique ouvertes |
| PRO-6.3 — non-linéaire | Protocoles et essais charge/décharge PRO71–92 ; [champ commun PRO97](docs/implementation/PRO97_COMMON_NODAL_FIELDS.md) confirme le refus | **Convergence spatiale globale non établie**, grandes rotations combinées à la plasticité encore à vérifier |
| PRO-6.4 — résidu 3D | Champs et surfaces réellement calculés, PRO79/92 | Intégration produit du pli permanent attend les critères scientifiques ; les figures ne sont pas une fonction UI livrée |
| PRO-6.5 — métier | Inconnues matière/cadre/fixations/charges identifiées | Ingénieur, atelier, données et essais physiques ; fatigue non implémentée comme prédiction fiable |

## Autres engagements conservés

Les lots [G0–G8](ROADMAP_GROK_4_7_SUITE.md) et le [plan mécanique initial](PLAN_EXECUTION.md) ne sont pas supprimés par cette synthèse. Leurs critères de recette, de comparaison numérique, d’édition, de persistance et de transport restent applicables. Les mentions historiques « todo » ou « done » doivent être confrontées aux preuves récentes avant reprise. Un journal d’agent ne suffit pas à fermer une porte.

Les fonctions de recettes/retouches sont présentes dans `recipe.py` et l’éditeur ; leur recette gestuelle native n’est pas close. Les importations de motifs réels, le benchmark opérateur et les fournisseurs d’images du plan initial ne sont pas déclarés livrés par la seule galerie intégrée. Les cas combinés grande déformation/plasticité et la fatigue ne sont pas couverts par les résultats séparés de barre G8.

## Prochaine séquence et affectation économique

1. **Profil atelier — données métier** : outils de saisie et export livrés par PRO96 ; obtenir les règles réelles et leur provenance, puis recette avec l’atelier. Ne pas remplacer les données manquantes par les fixtures fictives.
2. **Recette Linux — Sol medium prévu**, quand l’interaction native est disponible : bibliothèque → paramètres → import/analyse → calcul explicite → 3D → export → sauvegarde/réouverture. Utiliser les résultats existants pour les vérifications qui ne nécessitent pas de nouveau calcul. Tester les sondes PRO93 avec WebGL actif.
3. **Accessibilité — Sol medium prévu** : lecteur d’écran et zoom 200 % réels, puis corrections observées.
4. **Non-linéaire — Sol high prévu** : la relecture PRO97 confirme 1,649 % sur 7 565 positions communes. Le [diagnostic intérieur PRO100](docs/implementation/PRO100_INTERIOR_DIAGNOSTIC.md) est terminé et relu : 0,628 % sous charge, 0,363 % après décharge sur les positions communes, à bords PRO79 fixes. Ce diagnostic ne clôt pas la convergence globale. La sensibilité Z de 0,683 % ne supprime pas le refus des bords.
5. **SSH — Sol high prévu** : recette sur la cible fournie/configurée, sans service public.
6. **Qualification — atelier/ingénieur**, Sol pour préparation et analyse : matière, assemblages, charges et essais avant toute promesse de résistance ou durée de vie.

Aucune tâche n’exige Astra d’emblée. Ce tableau ne change pas le modèle de la conversation et ne mesure pas les tokens. Accord explicite reçu pour la mission [GROK_TESTS_PRO87.md](GROK_TESTS_PRO87.md), transmise via Ghostty le 27 septembre. Session `01a0e3ca-bb7b-7683-9603-dec33d9c66ac` : introduction seule au premier lancement, puis reprise bornée de la même session. Aucun résultat de cette revue encore accepté. Voir aussi le [bilan synthétique](docs/implementation/BILAN_APP_2026-09-27.md).

Reprise Ghostty interactive ouverte après annulation de la commande terminal en mode non interactif. Modèle observé lors de cette reprise : `grok-4.7-build`. Les éventuelles permissions du CLI sont visibles dans Ghostty. Aucun test livré ou accepté à ce stade ; preuve de transmission : `docs/verification/pro87-grok-tests/dispatch.json`.

Revue Grok PRO87 : deux régressions proposées dans la session ont été reproduites puis intégrées par Codex dans PRO101 (HTML/CSV incohérents malgré inventaire renouvelé). La mission complète de Grok et son appel d’écriture restent distincts de cette intégration partielle.

Ramures : [PRO103](docs/implementation/PRO103_RAMURES_CANONICAL_SOLVE.md) termine un calcul isolé sur le maillage canonique PRO102 en 23,669 s, avec extraction et équilibres satisfaisants ; 18 tests ciblés passent et la relecture des résultats est identique. Flèche maximale 0,881712 mm pour 3 mm d’épaisseur sous +10 Pa. Convergence et qualification non évaluées ; l’étude projet échouée reste inchangée. Une étude homogène et un contrat versionné de normalisation restent nécessaires avant adoption dans le produit.

[PRO104](docs/implementation/PRO104_CONTOUR_CONTRACT.md) introduit ce contrat versionné comme option expérimentale explicite du moteur, sans changer le défaut ni l’installation. 76 tests ciblés passent ; deux maillages Ramures reproduisent exactement PRO102 par le parcours de préparation courant. L’étude homogène reste à exécuter avant adoption dans le parcours utilisateur ; aucun nouveau calcul solveur effectué dans PRO104.

[PRO105](docs/implementation/PRO105_RAMURES_CANONICAL_STUDY.md) termine cette étude homogène sur trois niveaux : écart final 0,320399 % sur le maximum et 0,348959 % aux 69 positions communes, sous le seuil fixé de 1 %. Champs, équilibres et relecture satisfaisants ; quatrième niveau non exécuté. Portée : protocole linéaire et positions échantillonnées, qualification toujours non évaluée. À suivre : exposition explicite de l’option et recette du parcours projet. Défaut distinct identifié avant lancement : les identités numériques distinguent encore une densité `7850` de `7850.0` ; corriger cette équivalence sans réattribuer les historiques.

[PRO106](docs/implementation/PRO106_CONTOUR_UI.md) expose l’option dans l’interface installée et corrige la récupération de saisies contenant des options absentes du projet historique. La recette du worker installé termine le parcours copie → récupération → configuration → étude → réouverture → données 3D → revue vérifiée, avec 116 fichiers source inchangés. Le parcours gestuel Tauri et le rendu GPU restent ouverts ; l’ancien échec est conservé. Le défaut d’identité numérique PRO105 reste distinct et ouvert.

[PRO107](docs/implementation/PRO107_NUMERIC_COMPARISON.md) résout le refus de comparaison entre les densités JSON `7850` et `7850.0` en vérifiant une équivalence physique distincte, sans modifier les empreintes historiques. Les études PRO105/106 se comparent avec zéro écart, depuis le moteur source et l’installation ; leurs 104 fichiers chacune restent inchangés. Les vraies différences et preuves manquantes sont refusées. Les identités exactes d’entrée et de sélection restent conservées ; aucune réutilisation automatique de calcul n’est ajoutée.

[PRO108](docs/implementation/PRO108_INTEGRATION_CI.md) : passage global après PRO107, 671 tests Python réussis, 1 ignoré, 12 exclus, sans solveur. Docker et la bande CalculiX sont séparés de la CI automatique et conservés dans un workflow manuel Linux x86/ARM. Syntaxe et étapes vérifiées localement. Nouvelle exécution distante 36340208335 sur `ece02c8` refusée avant démarrage des trois jobs pour paiement/plafond GitHub ; aucun test distant déclaré passé. Les vérifications physiques et natives restantes ne sont pas closes par ce passage global.

[PRO111](docs/implementation/PRO111_COMBINED_DIAGNOSTIC.md) : essai combiné de 5 408 éléments expiré à 1 800 s avant la fin de décharge, sans relance. 54 tests ciblés réussis ; relecture des empreintes et de l’état `timed_out` réussie. Capture partielle conservée et effectivement refusée comme résultat complet. Conteneur nettoyé, session 19206 terminée. Convergence globale et qualification inchangées. Suite : essai borné de parallélisme sur une référence plus petite avant autre maillage coûteux ; le lanceur reste actuellement à un thread.

[PRO112](docs/implementation/PRO112_THREAD_DIAGNOSTIC.md) : essai de référence à quatre threads terminé en 170,621 s (historique 340,518 s, comparaison de durée indicative). Critères de reproductibilité satisfaits sur tous les nœuds et points d’intégration aux deux fins de phase ; réextraction identique, 73 tests ciblés réussis. Installation mise à jour, défaut à un thread inchangé. PRO111 reste expiré ; nouvel essai combiné à préparer séparément, sans validation physique ou spatiale déduite de ce benchmark.

[PRO113](docs/implementation/PRO113_COMBINED_THREADS_DIAGNOSTIC.md) : préparation et 49 tests terminés ; mêmes entrées que PRO111, quatre threads explicites, budget 4 CPU / 6 Gio / 1 800 s conservé. Essai terminé en 1 140,051 s : charge/décharge complètes, bilans satisfaisants, réextraction identique et extrema CSV recalculés. Écart sous charge 0,679 %, après décharge **1,242 % > 1 %**, localisé près d’un appui. Critère résiduel non satisfait ; aucune promotion de convergence globale/qualification. Session 32439 terminée, conteneur nettoyé. Figure de diagnostic disponible, installation inchangée.

[PRO114](docs/implementation/PRO114_EDGE_ANALYSIS.md) : localisation sans solveur, 32 tests ciblés et quatre copies altérées refusées. Huit nœuds communs dépassent 1 %, à 0,03125 mm des appuis sur les faces supérieure/inférieure. Symétrie X/Y du champ de différence mesurée. Les volumes de bandes coupant des éléments peuvent être mal estimés malgré un volume total exact ; contrôle géométrique ajouté au diagnostic. Suite proposée : vérifier l’équivalence d’un quart de plaque avant de l’utiliser pour réduire le coût des prochains essais. Aucun nouveau calcul ou changement d’installation.

[PRO115](docs/implementation/PRO115_QUARTER_EQUIVALENCE.md) : équivalence quart/complet satisfaite pour la plaque fictive au même maillage local. 39 tests préparatoires réussis, un calcul de 160,519 s, réextraction identique, CSV de 50 058 lignes contrôlé et quatre copies altérées refusées. Tous les nœuds et points d’intégration du modèle complet couverts après réflexion ; contraintes et déplacements sous la tolérance relative 10⁻⁴. Refus spatial PRO113 inchangé, aucune qualification ou installation nouvelle. Suite : sensibilité temporelle au même maillage du quart sous protocole borné.

[PRO116](docs/implementation/PRO116_QUARTER_TIME.md) : pas divisé par deux au même maillage du quart, 42 tests ciblés réussis, un calcul de 319,320 s et 160 incréments. Critères temporels aux deux fins de phase satisfaits : déplacement ≤0,271128 %, PEEQ ≤0,677058 %. Résumé et CSV relus à l’identique, aucun autre solveur. Refus spatial PRO113 inchangé ; prochaine comparaison spatiale à faire au même pas fin, sans mélange des effets. Installation inchangée.


[PRO117](docs/implementation/PRO117_QUARTER_EDGE.md) : un raffinement des bords au même pas fin, 49 tests ciblés, calcul terminé en 417,559 s et réextraction identique. Écarts de déplacement sur 25 029 positions communes : 0,053352 % sous charge, 0,806799 % après décharge ; critère de cette paire satisfait. Les maxima de déformation plastique restent sensibles au maillage. Convergence globale et qualification non évaluées ; aucune modification de l’installation. Suite scientifique : sensibilité en épaisseur du maillage final sous protocole séparé, sans relance automatique.


[PRO118](docs/implementation/PRO118_QUARTER_THICKNESS.md) : raffinement uniforme de 8 à 16 couches Z, 70 tests préparatoires et 15 tests du vérificateur CSV. Calcul terminé en 1 315,621 s, réextraction identique et arithmétique des 57 826 lignes contrôlée séparément. Écart sous charge 0,115813 %, résiduel **1,635372 % > 1 %** ; critère en épaisseur insuffisant. 3 157 positions dépassent le seuil, majoritairement à l'intérieur. Aucun nouveau raffinement lancé, installation et qualification inchangées. Examiner les champs existants avant de préparer un autre essai coûteux.


[PRO119](docs/implementation/PRO119_THICKNESS_PROFILES.md) : profils des sorties PRO117/118 sans solveur ; 31 tests ciblés, volumes des tranches contrôlés analytiquement, sommes identiques aux résumés sources, réextraction identique, figure inspectée. Refus en épaisseur et absence de qualification conservés. Pause demandée après cette étape ; [missions de reprise Grok](MISSIONS_GROK_APRES_PAUSE.md). Des changements concurrents dans `tests/test_project_comparison_package.py` et le journal PRO87 restent hors commit, à relire en G0. Aucun nouveau lancement Grok.
