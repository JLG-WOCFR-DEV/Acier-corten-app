# Acier-corten-app — roadmap d'exécution pour Grok 4.7

**Prochaine exécution : [ROADMAP_GROK_4_7_SUITE.md](ROADMAP_GROK_4_7_SUITE.md).** Le présent document conserve le plan IF d'origine et son historique ; ne pas reprendre son ordre initial comme si les fonctions n'existaient pas.

**Revue du 23 septembre :** voir le [bilan consolidé](docs/implementation/BILAN_2026-09-23.md). Les incréments IF sont présents, mais la recette R1 convergée, certaines interactions natives et l'édition complète des recettes restent partielles. Les descriptions de réussite du journal ci-dessous doivent être lues avec leurs limites, sans assimiler un lot terminé à une étude convergée.

Date : **22 septembre 2026**. Statut d'exécution : **IF0–IF6 ont des preuves dans le journal**, avec trois écrans de feuillage (`examples/10` à `12`). **IF7 a sa recette Linux** : palette, panneaux, profil, cache d’extrusion, et dans Tauri un lot Code_Aster annulé puis repris, une comparaison, une correction qui comble une fente, un export de revue et une réouverture. Le Mac n’est pas testé. **M6.3–M6.5 bloqués**, voir [docs/mechanics/M6_NONLINEAIRE.md](docs/mechanics/M6_NONLINEAIRE.md). Le texte des lots ci-dessous reste le plan d'origine. L'état vérifié est dans [docs/implementation/grok-worklog.jsonl](docs/implementation/grok-worklog.jsonl).

Exécutant demandé par l'utilisateur : **Grok 4.7**. Ce nom désigne l'exécutant souhaité ; ce document ne vérifie pas sa disponibilité, ne configure aucune API et ne déclenche aucun agent. Le prompt de démarrage est dans [GROK_START.md](GROK_START.md).

## 1. Mission, priorités et documents de référence

Améliorer l'application existante avec les idées utiles observées dans ImplicitForge : comparaison de variantes, édition paramétrique, historique de construction, inspection 3D, motifs gradués et navigation efficace. Conserver le moteur mécanique Python/Gmsh/Code_Aster/CalculiX.

Premier résultat attendu : **comparer une même tôle à 1, 1,5, 2 et 3 mm avec sa masse, sa déformée et ses contraintes calculées**, sans confondre aperçu, calcul isolé, convergence et qualification.

Deuxième résultat : corriger directement un motif et comprendre l'effet de chaque opération, avec retour à l'original et invalidation fiable des résultats devenus anciens.

Le besoin de l'utilisateur concernant une tôle qui reste pliée demeure dans la roadmap : **M6.3–M6.5** du plan général. Il nécessite un calcul et des données supplémentaires ; une animation ou un dépassement de limite élastique ne le remplace pas.

Hiérarchie documentaire :

1. [PLAN_EXECUTION.md](PLAN_EXECUTION.md) : référence générale, conventions, lots M0–M6/P1–P4/Q1.
2. Ce document : séquencement détaillé de la nouvelle tranche **IF0–IF7** et articulation avec M6.
3. [BILAN_EXECUTION.md](BILAN_EXECUTION.md) : résultats effectivement obtenus.
4. [PROTOCOL.md](docs/mechanics/PROTOCOL.md), [VUE_3D.md](docs/mechanics/VUE_3D.md), [LIMITES_ELASTIQUES.md](docs/mechanics/LIMITES_ELASTIQUES.md) : méthodes et limites à préserver.

En cas de différence entre une ancienne description et le code, reproduire le comportement, documenter l'écart et corriger le document concerné. Ne pas marquer un lot livré sur la seule présence de fichiers.

## 2. Point de départ vérifié par lecture du dépôt

Inspection du 22 septembre ; **aucune nouvelle campagne de tests exécutée pour rédiger ce plan**. Les nombres ci-dessous sont ceux des preuves précédentes, à recontrôler à IF0.

| Domaine | Présent | Travail supplémentaire réel |
|---|---|---|
| Géométrie | SVG/DXF/PNG/JPEG, 1–3 panneaux, contrôles, DXF relu | Édition visuelle et recette paramétrique |
| Projets | Sources copiées, révisions, historiques, empreintes | Études de variantes immuables et opérations éditables |
| Corrections | Pont, épaississement dans le plan, suppression d'évidement ; aperçu, appliquer, undo/redo | Poignées sur le dessin, édition des paramètres et recalcul des étapes suivantes |
| Mécanique | Deux solveurs, bilan des forces/moments, convergence, comparaison | Orchestration de variantes dans l'application |
| Variantes d'épaisseur | Calculs de campagne existants ; M5.6 | Parcours utilisateur complet et comparaison 3D synchronisée |
| 3D | Masse, poids, épaisseur, contraintes, survol, déformée ×1/amplifiée | Échelles communes, caméras synchronisées, coupes et sondes persistantes |
| Limites physiques | Données fy sourcées/plage d'épaisseur, alertes, cycles informatifs | Plasticité/déchargement, géométrie non linéaire et fatigue restent à développer |
| Tests | Bilan précédent : 130 Python, 5 rendu Three.js | Réexécution ciblée et nouvelles preuves par comportement |
| Plateformes | Développement Linux x86 ; SSH préparé | Mac ARM réel et transport SSH réel non qualifiés |

**Point critique de reprise :** l'arbre de travail contient beaucoup de modifications et de fichiers non suivis, notamment `desktop/`, les modules mécaniques et les tests. Un clone du dernier commit peut être très incomplet. Travailler dans ce dossier ou transporter une copie contrôlée comprenant ces fichiers, les locks et les sources utiles. Ne jamais utiliser `git reset --hard`, `git clean`, ni écraser cet état pour repartir du distant. Ne pas transférer `.venv`, `node_modules`, cibles Rust ou données locales privées sans besoin explicite.

## 3. Invariants de conception

1. Python reste l'autorité géométrique et physique ; React/Three.js affiche et pilote les commandes structurées.
2. Aucun remplacement silencieux de solveur, téléchargement automatique d'image, serveur public ou clé API nécessaire à cette tranche.
3. mm, N, MPa, N·mm, kg ; X horizontal, Y vertical, Z normal. Conversion SVG/mécanique une seule fois aux frontières définies.
4. Épaisseur de tôle uniforme dans IF0–IF7. Un pont élargi ou un motif gradué modifie la géométrie **dans le plan**.
5. Exécution, vérification numérique et qualification physique restent trois états séparés.
6. Une prévisualisation n'est ni une révision appliquée, ni un résultat mécanique ; une ancienne version reste consultable avec sa provenance.
7. Aucun champ de contrainte fabriqué à partir d'une couleur, d'une interpolation entre épaisseurs ou d'une simple loi en t³. Chaque variante mécanique a ses calculs réels.
8. Conserver les contraintes Aster aux faces et l'enveloppe Gauss CalculiX avec leur méthode d'extraction. Ne pas annoncer une égalité de leurs maxima.
9. Aucun seuil réduit pour faire passer un cas ; ressources et nombre de calculs bornés ; sorties neuves et manifests vérifiés.
10. Pression conservée selon sa convention sur le métal ; poids propre recalculé avec la masse de chaque variante. Le poids affiché n'ajoute pas une charge cachée.
11. Pas de verdict « fabricable », « sûr », « durée de vie garantie » ou « pli permanent » tiré du moteur élastique actuel.
12. Les contours destinés au DXF restent vectoriels et contrôlés. Ne pas substituer une voxelisation implicite approximative au dessin de fabrication.

## 4. Organisation de Grok et maîtrise de l'effort

Un seul exécutant par défaut. Pas de délégation parallèle ou de changement de fournisseur implicite. Les niveaux suivants sont des **catégories de travail**, pas des noms de réglages supposés de l'API Grok :

| Niveau | Travail | Discipline |
|---|---|---|
| E1 — ciblé | Documentation, libellés, branchement d'une commande existante | Contexte local, contrôle ciblé, aucune revue mécanique globale |
| E2 — développement | Contrats, interface, persistance, tests d'intégration | Lire producteurs/consommateurs, réaliser un comportement complet |
| E3 — sensible | Repères, champs, appuis, comparaison, migration et non-linéaire | Cas réduit, hypothèses écrites, validation indépendante avant généralisation |

Après deux tentatives sans progrès mesurable : conserver les sorties, isoler le défaut et reformuler l'hypothèse avant de poursuivre. Une donnée matière absente devient une dépendance explicite ; augmenter l'effort de raisonnement ne la remplace pas.

Pour chaque tâche : charger son extrait et les fichiers concernés, pas toute la conversation ; utiliser les scripts pour agréger les résultats ; conserver les journaux complets hors du contexte. Ne pas relancer Docker après un changement de texte.

Journal d'exécution : créer `docs/implementation/grok-worklog.jsonl` à IF0, avec `task_id`, dates, modèle réellement exposé ou `null`, effort réel ou `null`, tentatives, temps de travail/calcul séparés, tokens réellement accessibles ou `null`, commandes, résultats, chemins des preuves, limites et état final. Ne pas créer maintenant de ligne laissant croire à une exécution Grok.

États des tâches : `todo`, `in_progress`, `done`, `blocked`. Un blocage indique la donnée ou capacité manquante et les tâches indépendantes poursuivables. « Done » exige comportement, tests appropriés, preuve et documentation synchronisée.

## 5. Ordre de livraison

| Jalon | Lots | Porte de passage |
|---|---|---|
| R0 — reprise fiable | IF0 | État local préservé, capacités et recette de départ enregistrées |
| R1 — comparer les épaisseurs | IF1 puis IF2 | Calculs isolés, échelles communes, erreurs/annulation, réouverture et export |
| R2 — édition visuelle | IF3 puis IF4 | Corrections manipulables puis étapes éditables, avec résultats invalidés correctement |
| R3 — inspection et motifs | IF5 puis IF6 | Coupes/sondes exactes à leur niveau d'interpolation ; motifs contrôlés |
| R4 — confort et plateformes | IF7 | Navigation, performances mesurées, recette native ; Mac déclaré seulement si testé |
| R5 — au-delà de l'élasticité | M6.3, M6.4 puis M6.5 selon leurs dépendances | Protocoles et données requis, références passées, domaine explicitement limité |

Commencer par **IF0 → IF1 → IF2**, livrer R1, puis poursuivre l'ordre. IF5 peut avancer après IF2 si IF4 est bloqué. M6 peut être préparé après R1 ; aucun retard de donnée matière ne doit bloquer les lots d'interface indépendants. Ne pas lancer une refonte globale avant de livrer le comparateur.

## 6. IF0 — Reprise, diagnostic et contrat de la tranche

Dépendance : aucune. Taille indicative : **0,5–1,5 j-p**. Tous les IDs de ce lot sont `todo`.

| ID / niveau | Travail | Acceptation et preuve |
|---|---|---|
| IF0.1 / E1 | Lire instructions locales, statut Git, locks, plan et bilan ; inventorier fichiers suivis/non suivis utiles | Inventaire daté, commit de base et liste des modifications ; aucune perte de fichier |
| IF0.2 / E2 | Diagnostiquer Python, Gmsh, Docker/images, Node/Rust et architecture | Sortie `doctor` conservée ; indisponibilités distinguées ; pas de fallback automatique |
| IF0.3 / E2 | Rejouer tests rapides et rendu puis construire le frontend | Comptage réel, versions et journaux ; échecs de base séparés des futures régressions |
| IF0.4 / E3 | Écrire les contrats de variantes et compatibilité avant modification de persistance | Schéma, états, identités et cas refusés documentés ; tests prévus sur ces décisions |
| IF0.5 / E1 | Établir corpus et journal | Pleine, trous, fentes, motif dense, refus historique ; fichiers retrouvables et hashes |

Fichiers : `pyproject.toml`, `tests/conftest.py`, `desktop/package.json`, locks, `src/oxypanel/doctor.py`, documents de mécanique. Ne pas interpréter les tests Docker ignorés comme réussis.

## 7. IF1 — Études de variantes d'épaisseur dans le worker

Dépendance : R0. Taille : **3–5 j-p**. Statut de chaque ID : `todo`.

### Contrat proposé à stabiliser à IF0.4

Introduire un objet versionné `VariantStudy`, distinct de `MechanicalStudy` qui représente déjà la convergence d'un cas. Proposition de stockage : `variant-studies/<id>/`, avec résumé JSON léger, manifeste, copies d'entrées et références vers les calculs individuels. Ne pas modifier le sens des objets existants.

Champs nécessaires : ID, date, projet/panneau, révision et empreinte de géométrie, cas de base immuable, liste d'épaisseurs, solveur explicite, mode `run`/`study`, ressources, progression et état par variante, références relatives, hashes des entrées/résultats et méthodes d'extraction. Valeur absente = `null` avec raison, jamais zéro.

Liste par défaut proposée : `[1, 1.5, 2, 3]` mm. Accepter une liste de 2 à 8 valeurs finies, strictement positives et distinctes ; conserver l'ordre choisi. Refuser une liste invalide plutôt que la corriger silencieusement. Un panneau et un solveur par lot dans cette première version.

Le mode de livraison scientifique est l'étude de convergence. Le calcul isolé reste une option explicitement « exploratoire ». Montrer le coût maximal avant lancement : nombre de variantes × niveaux autorisés ; limites initiales par solveur inchangées (2 CPU, 3 Go, 360 s), limites Gmsh distinctes. Exécution séquentielle par défaut ; annulation entre et pendant les calculs ; pas de reprise automatique au redémarrage.

| ID / niveau | Travail | Critères de fin / tests |
|---|---|---|
| IF1.1 / E3 | Valider et sérialiser `VariantStudy` | Versions/valeurs inconnues, doublons, NaN, infinis, bornes et chemins hors projet refusés avant exécution |
| IF1.2 / E3 | Construire des cas depuis une même géométrie figée | Seule l'épaisseur varie ; E, ν, densité, appuis et pression restent identiques ; gravité identique mais force de poids recalculée |
| IF1.3 / E2 | Exécuter une file bornée de calculs/studies | Aucun écrasement, IDs uniques ; progrès réel « variante i/n, niveau j » ; arrêt après annulation sans lancer les suivantes |
| IF1.4 / E2 | Gérer panne, annulation et reprise explicite | Résultats réussis conservés ; non démarrés visibles ; reprise crée de nouvelles tentatives ; résultat partiel jamais présenté comme lot entièrement réussi |
| IF1.5 / E3 | Agréger résultats vérifiés | Masse, poids, U maximal, min/max Uz, σVM maximale/méthode, fy applicable, σ/fy, bilans, convergence, temps et états indépendants |
| IF1.6 / E2 | Exposer commandes worker et historique | Création, lecture et lancement de lot versionnés ; ne pas muter la configuration active pour calculer successivement les variantes |
| IF1.7 / E3 | Vérifier avec calculs réels | Plaque pleine puis ajourée, 2 épaisseurs au minimum, mêmes charges ; masse proportionnelle à t ; bilans ; pression seule distincte de gravité seule |

Fichiers à réutiliser : `projects.py` (`active`, `calculate_project`, `snapshot`), `mechanical_case.py`, `mechanical.py` (`run_case`, `run_study`), `solver_runner.py`, `mechanical_results.py`, `mechanical_limits.py`, `desktop_worker.py`. Nouveau module suggéré : `variant_study.py`, tests `test_variant_study.py`.

Pièges à traiter explicitement :

- `calculate_project` écrit actuellement l'historique dans le projet actif : extraire le minimum de logique réutilisable, sans boucle `configure → calculate` qui laisserait la dernière épaisseur active.
- Les écritures atomiques ne résolvent pas à elles seules les écritures concurrentes : un écrivain par projet ou verrou explicite ; refuser une opération incompatible pendant une mutation.
- Ne pas réutiliser `compare_studies` sans vérifier ses préconditions : sa comparaison de deux solveurs au même cas n'est pas forcément un contrat de comparaison d'épaisseurs différentes.
- La limite élastique peut être hors de sa plage d'épaisseur pour certaines variantes : conserver le calcul élastique mais désactiver σ/fy avec raison visible.
- Un arrêt brutal peut laisser `running` sur disque : à la réouverture détecter l'absence de processus, conserver un état interrompu explicite et les preuves récupérables.
- La conformité d'un déplacement à une loi de plaque n'est attendue que sur une référence à hypothèses compatibles ; ne pas imposer t⁻³ aux cas de poids propre ou aux panneaux quelconques.

## 8. IF2 — Comparateur dans l'application et vues 3D synchronisées

Dépendance : IF1. Taille : **3–5 j-p**. Tous les IDs : `todo`.

Parcours cible : ouvrir projet → choisir panneau/solveur → « Comparer les épaisseurs » → vérifier variantes/charges/mode/coût → lancer → suivre/annuler → comparer deux variantes → exporter → rouvrir.

| ID / niveau | Travail | Critères de fin / tests |
|---|---|---|
| IF2.1 / E2 | Formulaire et lancement | Liste d'épaisseurs éditable, erreurs localisées, appuis/charges rappelés ; pas de calcul à chaque mouvement de curseur |
| IF2.2 / E2 | Tableau de résultats | Une ligne par variante, y compris refus/échec/non démarrée ; unités et méthode ; sélection indépendante A/B |
| IF2.3 / E3 | Définir la compatibilité de comparaison | Même géométrie, repère, appuis, matériau hors fy par plage, charges, solveur/méthode et politique de calcul ; écarts de contexte expliqués avant toute superposition |
| IF2.4 / E3 | Caméra et échelles partagées | Deux vues synchronisées, même cadrage/projection, amplification identique, 0 et ×1 ; plage de contraintes commune par défaut, option locale clairement annoncée |
| IF2.5 / E2 | Courbes épaisseur → masse/U/σ | Uniquement points calculés ; points invalides absents avec raison ; segments éventuels purement visuels ; aucun « optimum » inventé |
| IF2.6 / E2 | Exports HTML/JSON/CSV | Cas, valeurs, unités, avertissements, échelles et provenance ; absence de données distinguée de zéro ; captures utiles facultatives |
| IF2.7 / E3 | Recette R1 et restauration | Ancien projet relu, lot partiel rouvert, changement de motif signalé, lot figé inchangé, annulation réelle, lecteur navigateur distinct du worker natif |

Fichiers : `desktop/src/main.tsx`, `Plate3D.tsx`, `plateGeometry.ts`, `ModelAssessment.tsx`, `style.css`, `view3d.css`, `src/oxypanel/view3d.py`, `projects.py`, `desktop/src-tauri/src/main.rs`.

Extraire des composants ciblés (`VariantStudyPanel`, `VariantTable`, état de caméra partagé) plutôt que grossir encore `main.tsx`. Aujourd'hui `Plate3D` reconstruit le renderer quand données/échelle/champ changent : séparer cycle de vie du renderer, données et contrôles pour conserver la caméra et éviter les boucles de synchronisation.

Étendre `resultGeometry` pour recevoir une échelle d'affichage commune explicite. Ne pas changer les valeurs physiques ni le survol. En cas de maximum nul, échelle finie et légende cohérente. σ/fy garde sa plage fixe, sans comparaison favorable si fy est absent.

Deux variantes ne partagent pas forcément les mêmes nœuds. Superposer des géométries dans le repère commun ; pour une différence de champ ultérieure, échantillonner aux mêmes positions physiques, jamais soustraire des tableaux par indice. La différence de champ point à point n'est pas requise pour R1.

**Recette R1 minimale :** 1/1,5/2/3 mm sur une pleine et une ajourée compatible ; campagne principale Aster, contrôle indépendant d'au moins deux épaisseurs CalculiX. Consigner les écarts de contraintes sans imposer le seuil de 5 % réservé aux déplacements de références compatibles. Géométrie refusée, résultat tronqué, annulation et limite matière hors plage doivent rester visibles.

## 9. IF3 — Corrections directement manipulables sur le dessin

Dépendance : R1. Taille : **3–5 j-p**. Tous les IDs : `todo`.

| ID / niveau | Travail | Critères de fin / tests |
|---|---|---|
| IF3.1 / E3 | Contrat écran → coordonnées du panneau | Zoom, translation, dimensions, inversion SVG et index de panneau testés ; points aux quatre coins et au centre |
| IF3.2 / E2 | Outil pont à deux points et largeur | Poignées visibles, largeur numérique/clavier, aperçu d'ajout de métal ; impossibilité de créer une opération hors panneau |
| IF3.3 / E2 | Outil épaississement local dans le plan | Centre/rayon/quantité manipulables ; l'épaisseur physique n'est pas modifiée |
| IF3.4 / E2 | Sélection d'évidement | Surbrillance et suppression proposée sur un seul trou fermé ; clic sur métal/vide extérieur refusé avec explication |
| IF3.5 / E3 | Aperçu borné et protection des réponses asynchrones | Débounce, une prévisualisation active, ID de requête/révision ; une réponse tardive ne remplace jamais l'aperçu courant |
| IF3.6 / E2 | Appliquer/annuler et annuler/rétablir | Un glisser = une transaction ; clic « appliquer » distinct ; résultats antérieurs conservés mais marqués anciens |
| IF3.7 / E3 | Recette sur corpus et trois panneaux | Seul le panneau visé change ; validité/topologie/DXF relu ; surfaces avant/après ; annulation restaure source et géométrie |

Fichiers : `corrections.py` (`propose`, `apply`, `history`), `projects.py`, contrôles SVG dans `main.tsx`, tests existants `test_corrections.py` et `test_projects.py`.

Le `propose` actuel crée un dossier à chaque appel. Pour le glissement, introduire un aperçu transitoire borné sans centaines de dossiers persistants ; ne conserver une proposition immuable qu'à la fin du geste ou à une action explicite. Aucun changement silencieux des règles d'acceptation des ponts.

## 10. IF4 — Recette de construction éditable et historique

Dépendance : IF3. Taille : **4–7 j-p**. Tous les IDs : `todo`.

Première version : **liste ordonnée d'opérations**, suffisamment claire pour la tôle plane. Ne construire un éditeur de graphe généraliste que si un besoin de branchements est démontré ensuite.

Modèle proposé `PanelRecipe` versionné : source immuable, identités d'étapes stables, type/version d'opération, paramètres/unités, panneau ciblé, étapes activées, dépendances explicites, hashes d'entrée/sortie et limites de ressources. La géométrie calculée reste un artefact ; la recette explique comment la reconstruire.

| ID / niveau | Travail | Critères de fin / tests |
|---|---|---|
| IF4.1 / E3 | Schéma et lecture des anciens projets | Anciennes sources/historiques ouvrables ; adoption explicite dans une nouvelle version ; aucune réécriture destructive des anciens artefacts |
| IF4.2 / E3 | Évaluateur déterministe et borné | Import/échelle/corrections existantes d'abord ; résultat reproductible à versions identiques ; arête de dépendance invalide ou cycle refusé si autorisé par le schéma |
| IF4.3 / E2 | Liste des étapes et aperçu intermédiaire | Sélection, paramètres, activation, duplication et diagnostic ; la sélection d'aperçu ne change pas la sortie exportée |
| IF4.4 / E3 | Modification et invalidation des étapes suivantes | Modifier un pont recalcule ses dépendants ; étape devenue impossible reste visible avec cause ; aucun résultat antérieur réassocié à la nouvelle sortie |
| IF4.5 / E2 | Transactions et sauvegarde | Undo/redo d'un geste entier, réouverture après écriture interrompue ; dernière version valide préservée |
| IF4.6 / E3 | Sortie appliquée, rapports et export | Seule la sortie désignée et analysée alimente FEM/DXF ; empreinte de recette + géométrie enregistrée |
| IF4.7 / E3 | Recette R2 | Modifier une étape ancienne, invalider une suivante, corriger, exporter, rouvrir et retrouver la même géométrie |

Ne pas supposer qu'un ancien SVG corrigé permet de retrouver son historique paramétrique complet. Importer ce SVG comme étape de base lorsque les paramètres ne sont pas disponibles ; afficher cette limite.

Réutilisation ImplicitForge : examiner éventuellement `@forge/document` ou `@forge/graph` à ce stade. Décider sur un essai limité et une note coût/bénéfice. Aucun ajout de dépendance ou portage du noyau implicite par principe. Si code repris : version/commit, licence et mentions d'origine conservés, tests adaptés ; la licence annoncée MIT est à recontrôler sur le fichier effectivement copié.

## 11. IF5 — Inspection 3D, coupes et sondes

Dépendance : IF2 ; peut avancer indépendamment d'IF4. Taille : **2–4 j-p**. Tous les IDs : `todo`.

| ID / niveau | Travail | Critères de fin / tests |
|---|---|---|
| IF5.1 / E2 | Projection orthographique et vues X/Y/Z/isométrique | Unités/orientation persistantes ; caméra synchronisable ; cadrage incluant la déformée |
| IF5.2 / E3 | Plan de coupe X/Y/Z déplaçable | Contrôle borné, orientation/position indiquées ; export géométrique inchangé ; aucune face de coupe colorée comme contrainte non calculée |
| IF5.3 / E3 | Superposer référence et déformée | Référence neutre, déformée ×1 ou facteur explicite ; même repère, épaisseur réelle, aucune confusion avec pli permanent |
| IF5.4 / E3 | Sonde persistante | Position physique, élément/face, Ux/Uy/Uz en mm, norme, σVM/méthode ; hors métal = aucune valeur ; interpolation documentée |
| IF5.5 / E2 | Captures annotées | PNG accompagné du calcul/variante, unités, échelle, facteur, solveur et état numérique ; légende jamais coupée |
| IF5.6 / E3 | Vérifier valeurs et limites | Sonde aux sommets et point intérieur connu ; trous/arêtes/faces ; changement de maillage ; aucun recyclage d'un indice d'élément ancien |

Les triangles de rendu utilisent actuellement les sommets des coques, sans interpolation quadratique complète S6 ni rotation des normales. Conserver cette limite visible. Une coupe du rendu montre cette approximation, pas une nouvelle solution dans l'épaisseur. Réutiliser `sample_fields` seulement après vérification de ses conventions et de son domaine.

## 12. IF6 — Motifs paramétriques et densité d'ajourage graduée

Dépendance : IF4 ; IF1/IF2 réutilisés pour les variantes. Taille : **3–6 j-p**. Tous les IDs : `todo`.

Premiers motifs : trous ronds en grille et fentes arrondies. Ajouter un gradient linéaire simple de dimensions/espacement dans des bornes documentées. Pas de gyroid 3D, d'optimisation topologique, d'épaississement variable de matière ou de génération IA nécessaire à ce lot.

| ID / niveau | Travail | Critères de fin / tests |
|---|---|---|
| IF6.1 / E3 | Paramètres de motif et bordure conservée | Dimensions, marges, pas, orientation, rayon et nombre bornés ; règle atelier provisoire explicitement distincte d'une donnée confirmée |
| IF6.2 / E3 | Génération vectorielle déterministe | Même entrée = même géométrie à versions égales ; aucune découpe hors plaque, bordure ou zone protégée |
| IF6.3 / E3 | Gradient local borné | Min/max et direction visibles ; pas d'îlot ou pont trop fin accepté silencieusement ; rejet expliqué si contraintes incompatibles |
| IF6.4 / E2 | Aperçu et métriques | Taux d'ajourage, surface, masse, largeur minimale contrôlée ; différence géométrique avant/après |
| IF6.5 / E3 | Intégration recette et mécanique | Application explicite, nouveaux hashes/résultats ; ajourage accru jamais présenté automatiquement comme moins sollicité par le vent |
| IF6.6 / E3 | Recette R3 géométrique | Motif régulier, gradient maximal, petit panneau, triptyque, limite de ressources ; DXF exporté/relu et mécanique d'un exemple compatible |

Une zone densifiée près d'un appui est une proposition géométrique. Son intérêt mécanique doit être mesuré ; pas de prétention d'optimisation ou de renforcement garanti.

## 13. IF7 — Navigation, performance et recette des plateformes

Dépendance : R1 pour les premières mesures ; intégration finale après IF3–IF6. Taille : **2–4 j-p**, hors empaquetage complet Mac. Tous les IDs : `todo`.

| ID / niveau | Travail | Critères de fin / tests |
|---|---|---|
| IF7.1 / E2 | Palette de commandes et raccourcis | Rechercher une action et voir son indisponibilité motivée ; raccourcis non actifs dans les champs texte ; accès clavier et focus restauré |
| IF7.2 / E2 | Panneaux redimensionnables | Paramètres et résultats lisibles sur écran étroit ; dimensions restaurées sans cacher les actions essentielles |
| IF7.3 / E2 | Profiler interface et rendu | Au moins 3 répétitions sur motif dense : chargement, construction buffers, rotation, changement de champ, mémoire approximative si accessible |
| IF7.4 / E3 | Optimiser le poste dominant | Réutiliser renderer/buffers, plafonner pixel ratio et coût du survol si utile ; gain mesuré, mêmes valeurs physiques et pics consultables |
| IF7.5 / E2 | Absence/perte de WebGL | 2D/tableaux/rapports utilisables, cause affichée ; restauration testée ; pas de nouvelle dépendance de rendu CPU sans justification mesurée |
| IF7.6 / E3 | Recette native Linux et diagnostic ARM | Import→lot→annulation→comparaison→correction→export→réouverture dans Tauri ; relever GPU/backend/versions et erreurs |
| IF7.7 / E2 | Documents et bilan de R4 | Journal des preuves, tâches restantes et limitations ; « Mac testé » seulement sur machine réellement ARM |

L'aperçu navigateur est une démonstration de lecture et ne prouve pas le fonctionnement du worker natif. Le rendu WebGPU d'ImplicitForge ne justifie ni une migration graphique immédiate ni une promesse de compatibilité ARM. Garder le parcours Code_Aster Linux ; poursuivre P4 pour empaquetage et SSH réels, sans compter ces livraisons comme déjà réalisées par IF7.

## 14. Continuité mécanique — M6.3, M6.4, M6.5

Ces travaux prolongent les IDs existants. Ils ne sont pas remplacés par IF0–IF7 et ne font pas partie de son estimation.

### M6.3 — Charge, décharge et déformation permanente

1. **M6.3a / E3 :** inventorier les données matière : nuance réelle, E, ν, fy selon épaisseur, loi d'écrouissage et origine. Définir un protocole avant d'implémenter. Une loi fictive peut servir aux tests avec label explicite ; aucune courbe réelle inventée.
2. **M6.3b / E3 :** vérifier dans la documentation officielle du solveur sa formulation compatible et son extraction ; choisir une voie expérimentale explicite. Ne pas supposer que les decks DKT/S6 actuels peuvent être étendus par un simple drapeau.
3. **M6.3c / E3 :** calculer un cas réduit en charge puis décharge avec incréments, convergence, équilibre et variables plastiques. Démontrer le retour quasi nul sous fy et un résidu au-delà sur une référence pertinente.
4. **M6.3d / E3 :** vérifier indépendamment la réponse, sensibilité au maillage/incréments, contraintes/efforts et état final ; ne pas confondre un incrément non convergé et une déformation permanente physique.
5. **M6.3e / E2 :** afficher phase, charge réelle, déplacement résiduel après décharge, loi matière et limites ; animation fondée uniquement sur incréments calculés. Intégrer au projet sans réinterpréter ses anciens résultats linéaires.

Porte de passage : un cycle charge-décharge reproductible et vérifié, avec données traçables. Sans matériau réel, livraison limitée à une démonstration avec matière fictive.

### M6.4 — Grandes déformations et instabilité

1. **M6.4a / E3 :** distinguer grande déformation géométrique, bifurcation/instabilité et plasticité ; fixer les cas de référence et données nécessaires.
2. **M6.4b / E3 :** définir la convention de charge déformée : pression suiveuse ou direction fixe ; ne pas changer silencieusement les forces nodales du cas linéaire.
3. **M6.4c / E3 :** développer solveur/incrémentation bornés et extractions ; imperfections prescrites avec amplitudes et provenance lorsque nécessaires.
4. **M6.4d / E3 :** comparer petite charge à la référence linéaire, grande charge à une référence indépendante, puis tester sensibilité au maillage et aux imperfections.
5. **M6.4e / E2 :** afficher la courbe charge-déplacement et les arrêts ; divergence numérique ≠ preuve de flambement. Porter les limites du domaine dans les rapports.

M6.3 et M6.4 demandent ensuite un cas combiné si l'application prétend représenter une grande flexion plastifiante. La réussite séparée de chacun ne valide pas leur combinaison.

### M6.5 — Chargements répétés et fatigue

1. **M6.5a / E3 + métier :** obtenir amplitude, signe, cycles/spectre, détail de fixation/soudure, état de surface et données matière applicables.
2. **M6.5b / E3 + ingénieur :** choisir méthode et critères adaptés avec leurs sources ; distinguer fatigue et accumulation de déformation plastique sous cycles.
3. **M6.5c / E3 :** implémenter des références de calcul de dommage/cycles uniquement lorsque le protocole est fixé ; vérifier comptage, unités et domaine.
4. **M6.5d / E2 :** présenter résultats et inconnues sans transformer le nombre de cycles actuellement saisi en simulation de fatigue.

Sans données : conserver le statut « évaluation nécessaire/données manquantes ». La qualification du montage réel reste Q1, avec ingénieur et essais.

## 15. Stratégie de validation et commandes de départ

Ces commandes correspondent au dépôt inspecté ; adapter uniquement après avoir vérifié l'environnement. Utiliser des dossiers de sortie neufs. Conserver code retour et sortie ; ne pas masquer un échec dans un pipeline shell.

```sh
.venv/bin/python -m oxypanel.cli doctor
.venv/bin/python -m pytest -q -m "not mesh and not docker and not campaign"
npm --prefix desktop test
npm --prefix desktop run build
```

Selon le changement :

```sh
.venv/bin/python -m pytest -q tests/test_projects.py tests/test_corrections.py tests/test_view3d.py tests/test_mechanical_limits.py
.venv/bin/python -m pytest -q -m mesh
.venv/bin/python -m pytest -q --run-docker -m docker
.venv/bin/python -m pytest -q --run-campaign -m campaign
cargo build --locked -j 2 --features custom-protocol --manifest-path desktop/src-tauri/Cargo.toml
```

Ajouter les nouveaux tests au script `desktop/package.json` : `npm test` ne lance actuellement que `plateGeometry.test.mjs`. Une compilation TypeScript ne remplace pas la recette des gestes, caméras, annulations et reprises.

| Risque | Vérification obligatoire |
|---|---|
| Comparaison trompeuse | Échelles/caméras communes ; calculs incompatibles refusés ou clairement séparés |
| Mauvais résultat associé | Hashes, révision, configuration, tentative ; fichier tronqué/modifié refusé |
| Mutation pendant un lot | Instantané immuable, écrivain unique, résultat courant/ancien exact |
| Données absentes | `null`/raison ; pas de zéro ou de couleur favorable par défaut |
| Erreur de repère | Coins/centre, Y SVG, signe Uz, faces +Z/−Z, découpe et triptyque |
| Annulation/crash | Pas de nouvelle variante, processus nettoyé, résultats partiels conservés, reprise explicite |
| Édition rapide | Réponses hors ordre, glissement long, undo en un geste, validation finale |
| Maillage différent | Comparaison en positions physiques, pas en indices de nœuds |
| Matériau hors plage | σ/fy désactivé et raison affichée ; σMPa du calcul conservée |
| Performance | Mesures avant/après sur mêmes entrées, aucune altération silencieuse des maxima physiques |
| Vieilles données | Projets/rapports initiaux toujours lisibles, migration non destructive |

Preuves par lot : `artifacts/iforge-roadmap/<ID>-<identifiant-neuf>/` pour sorties volumineuses ; synthèses légères dans `docs/implementation/`. Corpus connu, hashes, machine/versions, commandes, nombres de succès/échecs/skips et captures pertinentes. Ne pas publier les dessins de l'utilisateur pour obtenir une preuve.

## 16. Charge indicative et recalage

Estimations de **travail de développement, tests et revue**, pas de temps d'inférence ou de durée garantie de Grok.

| Lot | Jours-personnes indicatifs |
|---|---:|
| IF0 | 0,5–1,5 |
| IF1 | 3–5 |
| IF2 | 3–5 |
| IF3 | 3–5 |
| IF4 | 4–7 |
| IF5 | 2–4 |
| IF6 | 3–6 |
| IF7 | 2–4 |
| Total IF0–IF7 | **20,5–37,5** |
| Avec réserve indicative de 25 % | **environ 26–47** |

Recalibrer après R1 avec le temps réel, les reprises et les ressources des calculs. M6 non linéaire/fatigue, données atelier/qualification Q1, empaquetage Mac P4 et éventuelle migration volumineuse ne sont pas absorbés dans ce total. Aucune enveloppe fiable de tokens avant mesure.

## 17. Définition de livraison et sources d'inspiration

Une tâche est livrée lorsque son comportement est présent, ses contrôles pertinents passent, les limites restantes sont écrites et la preuve est retrouvable. Mise à jour de ce fichier pour IF0–IF7, du plan général pour les jalons/M6/P4 concernés et du bilan uniquement pour les résultats effectivement vérifiés. Conserver les dates des preuves historiques.

À chaque restitution : **modifié / vérifié / limites / tâche suivante**. À la fin d'un jalon, fournir son parcours utilisateur reproductible. Si un lot est bloqué par donnée ou matériel, poursuivre ceux qui n'en dépendent pas ; ne pas annoncer la roadmap entière terminée.

Sources consultées lors de l'analyse d'ImplicitForge :

- [Présentation et modules](https://github.com/wieslawsoltes/ImplicitForge) : notebook/graphe, paramètres, transactions, rendu et modules séparés.
- [Guide](https://github.com/wieslawsoltes/ImplicitForge/blob/main/docs/USER_GUIDE.md) : aperçus intermédiaires, sortie exportée distincte, coupe, sauvegarde et études paramétriques de volume/masse.
- [Méthodes numériques](https://github.com/wieslawsoltes/ImplicitForge/blob/main/docs/NUMERICS.md) : limites de voxelisation, élasticité Hex8, optimisation SIMP, absence de plasticité/fatigue.

Les propositions pour Acier-corten-app sont des adaptations. ImplicitForge ne fournit pas notre comparateur de contraintes de tôles ni la solution de M6. Vérifier un commit et sa licence avant toute reprise de code ; aucune copie externe n'a été intégrée lors de la rédaction de cette roadmap.
