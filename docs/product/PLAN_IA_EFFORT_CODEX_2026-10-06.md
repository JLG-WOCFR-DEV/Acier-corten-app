# Plan détaillé IA et effort pour le Studio de découpe

**Historique depuis le 10 octobre 2026.** La [roadmap IA et effort courante](ROADMAP_IA_EFFORT_2026-10-10.md) et son [registre](ROADMAP_IA_EFFORT_2026-10-10.tasks.json) remplacent les affectations, charges et dépendances des tâches C1–C6. Les 11 tâches C0 vérifiées restent acquises. Les 56 anciennes tâches futures sont rapprochées des nouvelles via `replaces` ; les valeurs ci-dessous restent celles du plan précédent.

Version du 6 octobre 2026. Ce plan transforme le [plan produit ajusté](PLAN_CODEX_2026-10-06.md) en tâches exécutables, depuis l’assainissement jusqu’au paquet préparé pour Oxymax. Il fixe les contrats, affectations IA, dépendances, charges et preuves attendues. **Statut : exécution autorisée le 6 octobre.** **Lot 0 vérifié le 7 octobre** (C0.01 à C0.11), avec les limites de recette native consignées dans les preuves. Prochaine tâche : C1.01 ; les lots 1 à 6 restent planifiés. Le [registre JSON](PLAN_IA_EFFORT_CODEX_2026-10-06.tasks.json) porte les statuts courants, et la [baseline](../verification/baseline-2026-10-06/README.md) porte les preuves. Les tâches restantes ne sont pas réputées livrées.

Le premier résultat recherché est un parcours complet avec fournisseur factice ou image importée, deux revues utilisateur correctement périmées après modification et un ZIP relu. Le fournisseur réel est une extension conditionnée par un choix et un budget. L’envoi automatique, l’identité authentifiée, la signature cryptographique et la qualification physique ne font pas partie du socle chiffré.

## 1 Périmètre et état de départ

### Acquis à préserver

- SVG/DXF/raster, contrôles géométriques, corrections de ponts, révisions et export relu ; dossier atelier de revue/devis.
- Thème shadcn/Tailwind clair/sombre, icônes Lucide communes, rendu des matériaux, atelier et mécanique expérimentale.
- Dossier matière/outillage, courbes et banc de section indépendant ; transfert JSON récemment testé côté frontend. [Preuves du transfert](../verification/study-transfer-2026-10-06/README.md).
- Bilan Python transmis : 927 tests réussis, 1 ignoré et 16 désélectionnés. Dernière recette du transfert : 236 tests frontend et 65 contrôles navigateur. Ces résultats ont un périmètre daté ; une baseline courante sera vérifiée en C0.02.
- Travail réparti entre fichiers suivis modifiés et fichiers non suivis ; les comptages du bilan ne doivent pas servir de liste d’ajout git. Reconstruction native du dernier lot encore en attente.

### Défauts et contraintes à traiter

B1 protocole d’erreurs worker incomplet ; B2 écart fenêtre native/viewport responsive à mesurer ; B3 ratios raster/panneau ; B4 réglages VTracer ; B5 normalisation SVG explicite ; B7 URL dev ; B8 découverte des tests ; B9 lint. B6 documente le périmètre Unix. Les fuites React/Three et courses non reproduites restent des hypothèses de revue.

Les fichiers `src/oxypanel/mechanical*.py`, `solver*.py` et `mesh_worker.py` ne sont pas modifiés par cette tranche. Aucune campagne mécanique longue ou Docker n’est nécessaire à cette planification.

### Références qui font autorité

| Objet | Référence |
|---|---|
| Règles produit et choix retenus | [Plan produit](PLAN_CODEX_2026-10-06.md) |
| Tâches, dépendances, affectations et estimations de cette tranche | Présent document ; [registre machine](PLAN_IA_EFFORT_CODEX_2026-10-06.tasks.json) |
| Comportement réellement livré | Code et tests du commit concerné, preuves dans `docs/verification/` |
| Historique avant cette tranche | [Plan IA du 25 septembre](PLAN_IA_EFFORT_2026-09-25.md), [index d’exécution](../../PLAN_EXECUTION.md) |
| Flux image et conventions de dessin | [Pipeline images](../archive/PIPELINE_IMAGES.md), précisé par les contrats C2.01 et C3.01 |

Le présent routage IA remplace celui du 25 septembre **uniquement pour les tâches C0 à C6**. Le registre JSON reprend les champs de ces tâches pour additionner les charges et vérifier le graphe ; modifier simultanément ses données et le document si le périmètre change.

## 2 Affectation IA et effort

### Modèles et réglages prévus

La documentation officielle distingue les tâches circonscrites, les travaux techniques complexes et les analyses les plus exigeantes ; elle recommande de comparer les réglages sur les mêmes entrées. Les affectations ci-dessous sont des choix de projet à calibrer, pas des performances garanties. [Documentation officielle OpenAI sur la sélection de modèle](https://developers.openai.com/api/docs/guides/model-selection).

| Code | Modèle prévu | Effort de raisonnement | Mission dans cette tranche |
|---|---|---|---|
| LL | `gpt-6-luna` | `low` | Index, liens, bilan depuis des preuves et tâches documentaires bornées |
| LM | `gpt-6-luna` | `medium` | Formatage, composants et branchements dont le contrat est déjà fixé |
| SM | `gpt-6.1-sol` | `medium` | Développement courant, intégration et recette ; réglage initial usuel |
| SH | `gpt-6.1-sol` | `high` | Intégrité, transactions, géométrie, course asynchrone et contrats multi-couches |
| SX | `gpt-6.1-sol` | `xhigh` | Diagnostic local difficile, réduit et étayé ; escalade ponctuelle |
| AH | `gpt-6-astra` | `high` | Arbitrage transversal ou blocage persistant après réduction ; mission séparée |
| AX | `gpt-6-astra` | `xhigh` | Dernier recours sur une question précise encore non résolue par AH |

Les slugs et niveaux ci-dessus sont exposés par l’environnement de cette conversation ; vérifier leur disponibilité à la reprise. Ce document ne change pas le modèle actif. Si le réglage prévu n’est pas sélectionnable, consigner le réglage réel et l’écart ; ne pas inventer un changement ou son coût. Aucun `max`/`ultra` prévu. Astra n’est pas une revue obligatoire à chaque commit.

« Revue SH » désigne une passe ciblée sur un risque avec tests et contre-exemples, réalisable séquentiellement. Elle ne prouve pas une indépendance humaine. **Un seul agent actif par défaut** ; les zones parallélisables décrivent des dépendances techniques, pas une autorisation de lancer des sous-agents. Les crédits disponibles conditionnent les sessions réelles.

### Règle de choix et d’escalade

1. Commencer au niveau de la tâche ; charger les contrats et fichiers concernés, pas tout l’historique du dépôt.
2. Un échec local reproductible se corrige au même niveau. Après deux hypothèses distinctes testées sans progrès, écrire un cas réduit et une question unique.
3. LM → SM pour une intégration imprévue. SM → SH dès qu’apparaît un risque d’écrasement, d’approbation périmée ou d’unité géométrique mal définie.
4. SH → SX pour une difficulté locale réduite ; SH → AH pour un conflit avéré entre transport, stockage et état ou deux architectures aux garanties incompatibles. Ne pas franchir systématiquement tous les niveaux.
5. AX seulement si AH a réduit la question et qu’un travail supplémentaire peut la résoudre. L’absence de budget API, certificat matière, canal Oxymax ou machine native exige une ressource ; aucun effort IA ne la remplace.
6. Après résolution, revenir au niveau initial pour les tâches ordinaires. Un script exécute les calculs et agrégations ; le modèle interprète les écarts utiles.

### Charge humaine assistée et consommation IA

Les heures ci-dessous représentent la **charge d’ingénierie assistée par IA**, incluant conception, implémentation, tests de la tâche, revue de code indiquée et rédaction des preuves. Elles ne sont ni une durée de génération de tokens, ni une promesse de calendrier. Une journée de planification vaut **7 heures productives**. Les tâches de recette finale couvrent l’intégration globale ; les tests unitaires propres aux fonctions sont déjà inclus dans les tâches correspondantes.

La revue produit/atelier est comptée séparément à la section 7. Le temps d’attente fournisseur, téléchargement, compilation longue ou machine indisponible est relevé à part. Aucun taux de gain IA, nombre de tokens ou prix en euros n’est supposé. La réserve couvre reprises et incertitudes ; elle ne finance pas de nouvelles fonctionnalités.

## 3 Contrats et invariants à figer avant les écrans

### Approvisionnement des deux contextes

**C1, revue découpe.** Identité du projet et génération de contexte ; révision ; empreintes source originale/normalisée et candidat retenu ; crop/ajustement/polarité/paramètres ; composition et paramètres physiques ; géométries, rapport, version du contrôleur, seuils applicables ; observations identifiées et examinées. La source peut être externe : aucun faux fournisseur requis pour l’import.

**C2, dossier pré-industriel.** C1 courant et empreinte de son événement ; inventaire des bytes exacts des SVG/DXF et documents préparés ; résultats de relecture ; matière/état/épaisseur ; profil complet et provenance ; quantités par panneau ; fiche de pliage si demandée ; sélection des résultats mécaniques ; politique d’auteur/relecteur et version de checklist. Conserver les valeurs explicites plutôt qu’une simple case « OK ».

**Statuts géométriques admis.** Dans le contrat actuel, seuls `checked_in_supported_scope` et `review_required` sont éligibles, le second imposant l’examen de toutes ses observations. `rejected`, champ absent, statut inconnu ou analyse périmée ferment la porte. Toute nouvelle valeur future demande une règle versionnée.

**Autorité.** Les entrées proviennent des fichiers et réglages persistés. Le frontend envoie `expected_revision`, `expected_context`, `expected_head`, `request_id` et les accusés de revue ; le backend recalcule sous verrou. Une saisie locale non sauvegardée désactive l’approbation dans l’interface, et le backend n’approuve que l’état persisté effectivement reçu. Il n’est pas supposé connaître un brouillon qui ne lui a jamais été transmis.

### Matrice d’invalidation

| Modification | Revue découpe C1 | Dossier C2 | Paquet préparé | Action nécessaire |
|---|---|---|---|---|
| Image sélectionnée, source, cadrage, polarité ou vectorisation | Périmée | Périmé | Historique | Reconvertir, analyser, revoir les deux portes |
| Pont, contour, découpage panneaux, dimensions, épaisseur | Périmée | Périmé | Historique | Réanalyse et deux revues |
| Seuils effectifs ou version de contrôle géométrique | Périmée | Périmé | Historique | Recontrôler et deux revues |
| Profil atelier hors seuils géométriques, quantité, référence matière documentaire | Conservée si C1 identique | Périmé | Historique | Actualiser pièces et revoir C2 |
| Fiche de pliage, sélection d’un rapport mécanique, politique du second relecteur | Conservée si géométrie/règles C1 identiques | Périmé | Historique | Préparer la nouvelle sélection et revoir C2 |
| Nouveau calcul non sélectionné, caméra, thème, zoom, favori | Conservée | Conservé | Courant si empreintes identiques | Aucune approbation automatique nouvelle |
| Undo/redo ou restauration par l’app d’un ancien contexte | Ancien accord non réactivé | Ancien accord non réactivé | Historique | Nouvelle génération et nouvelles revues utiles |
| Projet dupliqué | Historique conservable avec provenance, aucun accord courant | Absent | Paquet source historique | Nouvelle identité projet et nouvelles revues |
| Fichier attendu modifié hors app ou journal incohérent | Périmée/invalide selon la pièce | Périmé/invalide | Refus comme paquet courant | Diagnostiquer, récupérer explicitement et recontrôler |

La conservation C1 n’est pas une règle basée sur le nom du champ : toute modification qui change en pratique son contexte le périme. Les modifications purement visuelles ne doivent pas invalider une étude. Toute dérogation future demande une nouvelle version du contrat et un test de matrice.

### Journal local et reprise

Événement envisagé : `schema_version`, `event_id`, `sequence`, `previous_hash`, `request_id`, `kind`, `project_id`, `context_generation`, `revision_id`, `context_digest`, `author_id`, `author_display_name`, `occurred_at`, payload typé et hash d’événement. `append_event` reste interne au backend ; pas de route permettant de soumettre un accord arbitraire.

Définir précisément le JSON canonique et les champs couverts. Le hash de l’événement exclut son propre champ hash ; une approbation couvre les pièces gelées avant sa création, et le ZIP extérieur couvre ensuite ces pièces et les événements inclus. Ainsi aucun hash n’exige de connaître sa propre valeur. L’horloge locale n’est pas un tiers de confiance ; séquence et préconditions ordonnent les décisions.

Le verrou actuel `project_writer` assure l’exclusion, pas l’atomicité de plusieurs fichiers. Une génération de contexte doit être liée à la mutation persistée et à un protocole de reprise : intent/staging, publication durable, entrée journal et récupération testées. En cas de divergence ou de queue tronquée, la lecture expose le problème et refuse l’approbation ; elle ne répare pas silencieusement l’historique. Une restauration complète du projet et de son journal par un acteur externe n’est pas détectable sans référence indépendante : c’est une limite explicite du socle.

### Provenance des images et repères

Image originale conservée avec SHA-256 ; normalisation EXIF/alpha tracée ; mode généré/importé/synthétique explicite ; fournisseur/modèle/prompt/paramètres/graine connus ou `null` selon leur disponibilité. Un prompt demandant des branches épaisses ne garantit aucun pont minimal.

La transformation uniforme pixel → mm est déterminée après cadrage/ajustement. Les espaces entre panneaux font partie de la composition mais pas du métal. Stocker la transformation réversible utilisée pour afficher les défauts. La poussière est une aire en mm² ; lissage et simplification sont des longueurs en mm. Le nombre de contours fermés est un indicateur géométrique, pas le nombre garanti d’amorçages FAO.

### Paquets et transmission

| Famille | Lecture existante à conserver | Extension prévue |
|---|---|---|
| `AcierCortenReview` | v1 et v2, `review_only_not_approved_for_manufacturing` | Pas de changement d’objet décidé pour cette famille |
| Comparaison de projets/résultats | Contrat v1 existant et même objet de revue | Conserver la lecture stricte et les relations de résultats |
| `CuttingReviewPackage` | v1, `review_and_quote_not_manufacturing_authorization` | v2 avec objet explicite, contexte et preuves de décision utilisateur |

Le lecteur dispatchera par kind/version/purpose puis vérifiera fichiers **et relations métier**. Conserver un export de revue/devis sans approbation. L’intégrité interne et l’auteur déclaré ne sont pas une signature cryptographique. Une option ultérieure de signature demande des clés, une vérification indépendante et sa propre recette.

`prepared` ne signifie pas envoyé. Une déclaration manuelle crée `sent_declared` pour le paquet concerné. `sent_confirmed` reste réservé à un futur reçu de connecteur. Ouvrir un mailto ou copier un résumé ne crée pas d’événement d’envoi. Aucun de ces états ne modifie le statut d’acceptation d’Oxymax.

## 4 Registre détaillé des tâches

Chaque charge inclut la revue indiquée. Les dépendances sont des IDs de tâche ; D1 désigne la décision de fournisseur réel/budget. Les futurs chemins de fichiers sont des emplacements proposés, à confirmer après l’inventaire. Les dépendances sont acycliques même lorsque des écrans et exports se construisent en alternance.

## Lot 0 Assainissement et baseline native

**11 tâches · 29–48 h d’ingénierie assistée.**

### C0.01 Inventorier et protéger la baseline

IA **SM** · revue **SM** · charge **2–3 h** · dépendances : aucune.

**Livraison.** Inventaire git daté, provenance des modifications, fichiers privés/volumineux et état des outils. Lire les instructions applicables ; distinguer sources, fixtures et preuves. Conserver le journal utilisateur `docs/implementation/grok-worklog.jsonl`. Relever les versions Node/Python/Rust et le SHA courant.

**Recette de sortie.** Liste explicite des chemins retenus et exclus ; aucune suppression ni réinitialisation. Comparer les modifications avant/après inventaire. Les comptages du bilan initial ne deviennent pas une constante du script.

### C0.02 Vérifier et versionner les acquis

IA **SM** · revue **SH** · charge **3–5 h** · dépendances : C0.01.

**Livraison.** Exécuter Q0, grouper les fichiers cohérents dans des commits locaux thématiques, sans `[skip ci]`. Conserver les preuves utiles et leurs liens. Créer un tag de baseline uniquement sur le commit testé et si son nom est libre. Aucun push automatique.

**Recette de sortie.** Q0 vert ; relecture du diff indexé, absence de secrets et d’artefacts ignorés. Les résultats CI distants restent distincts des tests locaux. Aucun changement utilisateur oublié ou inclus sans examen.

### C0.03 Terminer la livraison native du transfert de pliage

IA **SM** · revue **SM** · charge **2–4 h** · dépendances : C0.02.

**Livraison.** Reconstruire avec `scripts/build-desktop.sh`, vérifier le reçu puis lancer `scripts/start-desktop.sh`. Reprendre `docs/verification/study-transfer-2026-10-06/` : export/import du dossier complet, aperçu, remplacement et reprise après fermeture dans Tauri.

**Recette de sortie.** Binaire et sources concordants ; worker `doctor` et `list_drafts` répondent. Import/export et refus d’un dossier incompatible vérifiés dans WebKit natif. Une fenêtre visible seule ne suffit pas à déclarer ce parcours testé.

### C0.04 Corriger le protocole des erreurs B1

IA **SH** · revue **SH** · charge **3–5 h** · dépendances : C0.02.

**Livraison.** Compléter `desktop_worker.py` et `tests/test_worker_errors.py` : validation explicite des entrées, erreur interne structurée, code et opération. Préserver les erreurs métier et `KeyboardInterrupt`. Diagnostiquer aussi le retour d’un worker mort sans JSON côté Rust.

**Recette de sortie.** Requêtes sans path, JSON invalide, RuntimeError, GEOSException, BadZipFile et erreur métier ; aucun succès après erreur. Debug désactivé : pas de traceback public. Débogage : secret sentinelle absent des traces. SIGKILL/pipe fermé traités par le parent sans promesse d’émission JSON.

### C0.05 Aligner le serveur et le lanceur de tests B7 B8

IA **LM** · revue **SM** · charge **1–2 h** · dépendances : C0.02.

**Livraison.** Aligner `tauri.conf.json` sur `127.0.0.1:5173`. Utiliser la découverte Node des `.test.mjs`, au départ en concurrence 1. Tester séparément les recettes navigateur. Garder `strictPort` pour éviter un port silencieusement changé.

**Recette de sortie.** Un échec artificiel dans un dépôt temporaire produit un code non nul et ne masque pas les fichiers suivants. Même corpus découvert ; aucune fixture navigateur exécutée comme test Node. Démarrage dev et port occupé correctement signalés.

### C0.06 Installer un lint Python progressif B9

IA **SM** · revue **SM** · charge **2–3 h** · dépendances : C0.02.

**Livraison.** Ajouter une version Ruff compatible à l’extra test et aux contraintes verrouillées, puis une commande et un job CI ciblés. Faire l’inventaire initial des erreurs et établir un périmètre explicite avant élargissement. Séparer formatage et corrections sémantiques.

**Recette de sortie.** Installation propre reproductible ; règle témoin détectée en CI. Aucune suppression globale de règles pour masquer l’héritage ; pas de réécriture des solveurs ou conventions physiques.

### C0.07 Formater les fichiers denses

IA **LM** · revue **SM** · charge **2–3 h** · dépendances : C0.04, C0.05.

**Livraison.** Fixer Prettier et sa configuration 120 colonnes ; formater `main.tsx`, `RecipePanel.tsx`, les nouveaux formulaires et CSS ciblés. Ne changer ni logique ni dépendances runtime dans ce commit. Garder les noms et attributs utilisés par les tests.

**Recette de sortie.** Diff de formatage isolé, contrôle AST lorsque disponible, tests et build. Deuxième passage du formateur sans diff. Aucun remplacement de CSS par une autre bibliothèque.

### C0.08 Extraire le transport et les états projet

IA **SH** · revue **SH** · charge **5–8 h** · dépendances : C0.07.

**Livraison.** Extraire progressivement `hooks/useWorker.ts` et `hooks/useProject.ts` depuis `main.tsx` : abonnements, identifiant de requête, annulation, sélection de projet et invalidation. Capturer d’abord le comportement existant dans des scénarios reproductibles.

**Recette de sortie.** Ouvrir A puis B avec réponse A tardive ; double lancement ; annulation pendant fermeture ; démontages répétés ; une seule réception d’événement. Compter listeners/requests et vérifier le nettoyage. Aucun diagnostic de fuite sans reproduction.

### C0.09 Extraire les vues sans refaire le produit

IA **SM** · revue **SH** · charge **4–7 h** · dépendances : C0.08.

**Livraison.** Créer `App.tsx` et les vues Library, Geometry, Mechanics, Results, Variants selon les responsabilités réelles. Garder le shell et les commandes existants ; déplacer une vue à la fois. Les calculs et exports continuent à passer par les mêmes fonctions.

**Recette de sortie.** Parcours de chaque vue, saisie non enregistrée, sélection, export, erreurs et reprise. Captures comparables avant/après ; aucune dépendance circulaire nouvelle. Une extraction validée avant la suivante.

### C0.10 Reproduire puis corriger le responsive natif B2

IA **SM** · revue **SH** · charge **3–5 h** · dépendances : C0.03, C0.09.

**Livraison.** Mesurer fenêtre et viewport CSS réels à 1050×700, 1440×940 et 1920×1080, thèmes clair/sombre, zoom 100/200 %. Relever les contraintes de l’écran disponible. Ajuster `shellFrame.ts`, `workbench.css`, `studyPreview.css` selon ces mesures.

**Recette de sortie.** Actions accessibles, panneau visible, focus et scroll cohérents ; aucun contenu indispensable coupé. Un zoom ou facteur d’échelle peut modifier la correspondance pixels fenêtre/CSS. Une dimension native impossible à mesurer reste explicitement non testée ; les captures navigateur restent une preuve complémentaire.

### C0.11 Organiser les documents et fermer la baseline

IA **LL** · revue **SM** · charge **2–3 h** · dépendances : C0.03, C0.04, C0.05, C0.06, C0.09, C0.10.

**Livraison.** Indexer le guide, les preuves et les roadmaps historiques ; archiver les documents désignés avec mise à jour des liens entrants. Garder le plan produit et le présent registre comme références de cette tranche. Exécuter la recette de fin de lot et consigner le point de reprise.

**Recette de sortie.** Liens relatifs résolus, aucune preuve détruite, README orienté installation/lancement. Q0 et QN sur l’état final ; statut précis pour les plateformes non vérifiées. Réestimer les lots restants avec l’effort réellement observé.

## Lot 1 Contextes approbations et intégrité

**12 tâches · 47–78 h d’ingénierie assistée.**

### C1.01 Fixer les contrats des deux approbations

IA **SH** · revue **SH** · charge **4–6 h** · dépendances : C0.11.

**Livraison.** Définir `workflow_context.py` et les schémas versionnés : contexte C1/C2, identités locales, politique de relecture, états et raisons. Fixer la matrice d’invalidation de la section 3 avant d’écrire le journal. Cartographier les chemins de modification existants.

**Recette de sortie.** Exemples JSON complets pour création, correction, profil modifié, quantité seule, undo et copie de projet. Chaque entrée des portes a une source backend. Relecture produit des libellés et de la mécanique informative.

### C1.02 Construire les empreintes du contexte courant

IA **SH** · revue **SH** · charge **4–7 h** · dépendances : C1.01.

**Livraison.** Canonicalisation documentée des objets JSON et empreintes des octets SVG/DXF/WKT, rapports et pièces retenues. Inclure unités, paramètres, versions de contrôles, révision et identité du projet. Refuser NaN/Inf, clés dupliquées, champs inconnus et fichiers attendus absents.

**Recette de sortie.** Mutations isolées de chaque entrée de la matrice ; ordre des clés sans effet ; valeurs réellement distinctes jamais fusionnées par arrondi. Référence de digest calculée indépendamment, pas uniquement par la fonction testée.

### C1.03 Écrire le journal avec contrôle de concurrence

IA **SH** · revue **SH** · charge **5–8 h** · dépendances : C1.01, C1.02.

**Livraison.** Implémenter `approvals.py` : lecture bornée, numéro monotone, previous hash, schéma strict et ajout sous `project_writer`. Recevoir expected head/context/revision et request_id. Définir fsync, queue de journal partielle et politique de récupération.

**Recette de sortie.** Chaîne interne cassée, clé dupliquée, séquence manquante, ligne tronquée, version inconnue. Deux processus sur la même tête : un refus explicite. Même requête rejouée : réponse identique sans nouvelle entrée ; même identifiant avec contenu différent : refus.

### C1.04 Rendre les mutations et reprises cohérentes

IA **SH** · revue **SH** · charge **5–9 h** · dépendances : C1.03.

**Livraison.** Intégrer une génération de contexte persistée et les événements de mutation aux réglages, corrections, undo/redo et autres écritures utiles. Préparer un protocole transactionnel compatible avec le stockage actuel ; états partiels fermés à l’approbation et reprise explicite.

**Recette de sortie.** Injection d’arrêts à chaque frontière d’écriture/publication. Le simple verrou ne sert pas de preuve d’atomicité. Après undo/redo, aucune ancienne approbation ne redevient actuelle automatiquement. Une copie de projet a une nouvelle identité et aucun accord courant hérité.

### C1.05 Implémenter la revue découpe courante

IA **SH** · revue **SH** · charge **3–5 h** · dépendances : C1.02, C1.03, C1.04.

**Livraison.** `validate_cut` exige une analyse complète et actuelle de tous les panneaux, un statut autorisé et les identifiants/empreintes de chaque observation. Créer d’abord le projet, y compris s’il faut corriger le candidat ; la porte reste fermée tant que les critères ne passent pas.

**Recette de sortie.** Observation omise, inconnue, changée ou accusée sur un autre panneau : refus. Statut manquant ou non reconnu : refus. Cas sans observation approuvable avec source et contrôles valides ; aucun contournement par appel worker direct.

### C1.06 Persister le contexte matière et pliage utile

IA **SH** · revue **SH** · charge **4–7 h** · dépendances : C1.01, C1.04.

**Livraison.** Intégrer au projet les déclarations matière, quantités par panneau et, si un pli est demandé, la fiche préparatoire persistée avec son BendSpec, séquence et révision. Réutiliser les parseurs du dossier et de transfert existants ; importer la saisie locale sur action explicite.

**Recette de sortie.** Ancien projet sans ces champs encore ouvrable ; zéro, quantité invalide et champ vide refusés où requis. Fiche d’une autre révision/épaisseur périmée ; courbe synthétique identifiée. Les fichiers SVG/DXF ne deviennent pas des développés de pliage.

### C1.07 Calculer la checklist et la seconde porte

IA **SH** · revue **SH** · charge **4–7 h** · dépendances : C1.05, C1.06.

**Livraison.** `validate_preindustrial` calcule les critères backend ; le client ne fournit que les accusés de revue et commentaires. Exiger C1 courant, fichiers relus, profil renseigné, matière/quantités et fiche si pli. Résultats mécaniques sélectionnés actuels ou exclus explicitement.

**Recette de sortie.** Matrice profil absent/provisoire, sans calcul/avec calcul ancien, plein/ajouré, avec/sans pli. Un rapport absent n’est pas favorable. Modifier quantité ou document invalide C2 ; modifier la géométrie invalide C1 et C2.

### C1.08 Ajouter auteur relecteur et révocation

IA **SM** · revue **SH** · charge **3–5 h** · dépendances : C1.03, C1.05, C1.07.

**Livraison.** Préférences d’identité locale stable, nom d’affichage et politique optionnelle de relecteur distinct. Validation sous la politique courante, commentaire limité et révocation par nouvel événement. Aucun texte libre d’auteur ne devient une identité authentifiée.

**Recette de sortie.** Même identifiant avec nom modifié ne compte pas comme second relecteur. Politique modifiée rend l’accord concerné périmé. Révocation visible sans suppression de l’entrée initiale. Texte échappé dans les rapports.

### C1.09 Exposer les états et opérations du worker

IA **SM** · revue **SH** · charge **3–5 h** · dépendances : C1.05, C1.07, C1.08.

**Livraison.** Étendre `desktop_worker.py` et `projects.snapshot()` : état courant, raisons, contexte attendu et journal consultable. Ajouter des types frontend et erreurs lisibles. Les vérifications de mutation demeurent côté backend, y compris sans interface.

**Recette de sortie.** Contrat JSON réel via processus worker ; requête périmée, journal invalide et opération inconnue. Aucune fuite de chemin privé ou de contenu secret dans le payload public. Relecture du contexte à chaque action sensible.

### C1.10 Spécifier les schémas des paquets sans collision

IA **SH** · revue **SH** · charge **3–5 h** · dépendances : C1.01, C1.07.

**Livraison.** Inventorier chaque kind/version/purpose existant. Définir CuttingReviewPackage v2 et son contexte approuvé ; garder CuttingReviewPackage v1 revue/devis, AcierCortenReview v1/v2 et comparaisons existantes. Définir le périmètre exact des empreintes sans cycle entre accord et ZIP.

**Recette de sortie.** Fixtures anciennes acceptées ; purpose nouveau injecté dans un ancien schéma refusé. Tableau exhaustif des versions prises en charge. Le futur lecteur ne cherche pas une approbation dans un nom de fichier ou un texte libre.

### C1.11 Geler et relire le contenu approuvé

IA **SH** · revue **SH** · charge **5–8 h** · dépendances : C1.03, C1.04, C1.07, C1.10.

**Livraison.** Préparer un bundle immuable des pièces déterministes ; C2 couvre son inventaire et C1. Joindre ensuite les preuves d’accord et l’inventaire extérieur au paquet. Vérifier sous verrou avant publication exclusive, sans réexport différent de la pièce approuvée.

**Recette de sortie.** Fichier modifié pendant préparation, nouvel accord concurrent, destination existante, espace disque insuffisant et interruption avant/après publication. Aucun ZIP approuvé avec bytes différents. Une préparation incompletement journalisée n’est jamais déclarée envoyée.

### C1.12 Recetter le domaine des approbations

IA **SH** · revue **SH** · charge **4–6 h** · dépendances : C1.09, C1.10, C1.11.

**Livraison.** Ajouter le corpus `test_approvals.py`, la matrice d’invalidation et les tests multiprocessus. Refaire Q0 après intégration, conserver fixtures v1 et preuves des refus. Geler le contrat pour les interfaces.

**Recette de sortie.** V1 → correction → réanalyse : V2 refusée jusqu’à nouvelle V1. Changement externe observé : accord périmé. Journal réécrit entièrement : limite documentée, aucune revendication de protection anti-fraude. Résultats détaillés par scénario, pas seulement un nombre total.

## Lot 2 Génération et provenance des images

**9 tâches · 29–49 h d’ingénierie assistée.**

### C2.01 Fixer le brief image et la composition

IA **SH** · revue **SH** · charge **3–5 h** · dépendances : C0.11, C1.01.

**Livraison.** Contrat de brief partagé avec vectorisation : panneau unique ou image maîtresse pour 1–3 panneaux, dimensions, intervalles, bordures, zones réservées et polarité. Distinguer dimensions demandées, dimensions réellement obtenues et transformation choisie.

**Recette de sortie.** Composition continue avec fenêtres de coupe par panneau ; intervalles non traités comme métal. Source externe sans fournisseur valide possible. Un résultat du fournisseur ne certifie aucune largeur minimale.

### C2.02 Implémenter fournisseur factice et capacités

IA **SM** · revue **SM** · charge **3–5 h** · dépendances : C2.01.

**Livraison.** Créer `imagegen/base.py` et `fake.py`, modèle de résultat et capacités explicites. Le faux fournisseur produit plusieurs fixtures déterministes et permet timeout, erreur et interruption. Les options non supportées ne sont pas silencieusement ignorées.

**Recette de sortie.** 1 et 8 candidats, demande hors limites, graine non supportée, sortie partielle et erreur contrôlée. Aucun accès réseau dans la suite par défaut ; galerie/testables sans clé.

### C2.03 Conserver les générations et leur provenance

IA **SH** · revue **SH** · charge **4–6 h** · dépendances : C2.01, C2.02, C1.04.

**Livraison.** Publication atomique de `generations/<id>/`, image originale et normalisée, métadonnées, hashes et droits déclarés. Distinguer generated/imported/synthetic ; source absente reste inconnue. Import externe, consultation, favoris et archivage explicite.

**Recette de sortie.** Crash avant publication, ID concurrent, image substituée, dossier incomplet ; pas de candidat prêt si contenu invalide. Aucun effacement d’une image référencée par révision/accord/paquet ; le retrait l’archive.

### C2.04 Protéger les clés et sorties sensibles

IA **SH** · revue **SH** · charge **3–5 h** · dépendances : C2.02.

**Livraison.** Clé issue du trousseau système ou de l’environnement, backend seulement. Choisir et tester le backend de trousseau par OS ; variable d’environnement comme solution documentée si indisponible. Réponses HTTP, logs et URL nettoyés.

**Recette de sortie.** Secret sentinelle recherché dans tout arbre projet, journaux, stderr, captures et ZIP ; keyring absent ; clé vide/révoquée. Aucun stockage clair de remplacement ni clé incluse dans le prompt ou la commande affichée.

### C2.05 Gérer jobs annulation et limites de dépenses

IA **SH** · revue **SH** · charge **4–7 h** · dépendances : C2.03, C2.04.

**Livraison.** IDs de jobs/request, timeout, taille/pixels/quantité bornés, nombre d’appels borné et état indéterminé si annulation après soumission. Reprise sûre, retry uniquement si absence de double facturation démontrée ; conserver l’ID fournisseur s’il existe.

**Recette de sortie.** Annulation avant/après requête, réponse tardive sur candidat quitté, timeout après paiement possible, quota, 429/5xx, réponse trop grosse. Un timeout ne crée pas de retry payant automatique. Le plafond de l’app ne prétend pas borner une facturation non observable.

### C2.06 Construire les prompts et normaliser les images

IA **SM** · revue **SH** · charge **3–5 h** · dépendances : C2.01, C2.03.

**Livraison.** Gabarit image frontal binaire sans patine, dimensions/ratio, noir métal et zones réservées. Corriger EXIF et transparence sur une politique explicite, conserver les transformations. Décoder avec limites avant de publier le candidat.

**Recette de sortie.** Image retournée au mauvais ratio : elle est conservée et signalée pour cadrage. Formats corrompus, image démesurée, orientation EXIF, canal alpha et refus fournisseur. Le contenu généré est traité comme donnée, sans commandes exécutables.

### C2.07 Choisir et brancher un fournisseur réel

IA **SH** · revue **SH** · charge **4–7 h** · dépendances : C2.04, C2.05, C2.06, D1.

**Livraison.** Après décision D1, consulter la documentation officielle du fournisseur retenu et figer l’identifiant de modèle configurable. Ajouter un seul adaptateur distant dans le socle chiffré ; convertir capacités, erreurs, usage et réponses vers le contrat interne.

**Recette de sortie.** Tests contractuels sur réponses enregistrées et appels limités au budget accepté. Dimensions et formats annoncés vérifiés contre réponses réelles. Aucun engagement ici sur Google/xAI/local ni tarif inventé ; un moteur local complet relève de l’option O1.

### C2.08 Relier les opérations au worker

IA **SM** · revue **SM** · charge **2–4 h** · dépendances : C2.03, C2.05, C2.06.

**Livraison.** Opérations generate/list/import/archive avec progression et annulation selon le transport existant. Renvoi de références de fichiers autorisées plutôt que de secrets ou chemins arbitraires. Garantir le parcours factice indépendamment de C2.07.

**Recette de sortie.** Requêtes invalides, parcours hors dossier, réponses tardives et candidat archivé. Un processus worker réel crée puis recharge les mêmes métadonnées. Favori/renommage cosmétique ne modifie pas le résultat géométrique.

### C2.09 Recetter les candidats et le fournisseur

IA **SM** · revue **SH** · charge **3–5 h** · dépendances : C2.08.

**Livraison.** Corpus hors ligne pour toutes les pannes plus recette réelle après C2.07. Mesurer coût par image acceptée et taux de candidats convertibles sur un même brief. Journaliser modèle et paramètres réellement renvoyés ; graine inconnue à null.

**Recette de sortie.** Au moins silhouette, arbre et motif dense ; comparer provenance, polarité et ratio. La partie réelle reste en attente si D1 absent. Ni une belle image ni une réponse API réussie ne constitue une validation découpe.

## Lot 3 Vectorisation et préflight

**10 tâches · 36–61 h d’ingénierie assistée.**

### C3.01 Définir le contrat de transformation physique

IA **SH** · revue **SH** · charge **4–6 h** · dépendances : C1.01, C2.01.

**Livraison.** `vectorization.py` et schéma des paramètres : dimensions en mm, repère image/panneau, ROI, modes cadrer/ajuster, marges, seuil, polarité et versions. Une unique échelle uniforme ; expliciter la couleur des marges et son effet métal/vide.

**Recette de sortie.** Dériver indépendamment mm/pixel X et Y après EXIF et cadrage. Tolérance de ratio documentée, zéro déformation anisotrope implicite. Les unités physiques ne dépendent pas du zoom écran.

### C3.02 Implémenter cadrage et ajustement explicites

IA **SH** · revue **SH** · charge **4–7 h** · dépendances : C3.01, C2.06.

**Livraison.** Appliquer les transformations validées à l’image normalisée sans écraser la source. Pour un triptyque, cadrer l’image maîtresse puis produire les fenêtres de chaque panneau avec leurs intervalles. Journaliser tout contenu éliminé ou marge ajoutée.

**Recette de sortie.** Portrait vers paysage, image carrée, cadrage hors image, EXIF tourné, transparence, ratio proche de la limite. Rectangle de référence connu conserve ses proportions. Le bouton appliquer exige le choix visible du mode.

### C3.03 Définir le nettoyage en unités physiques

IA **SH** · revue **SH** · charge **4–7 h** · dépendances : C3.01, C3.02.

**Livraison.** Filtrage des poussières en mm² et simplification en mm après définition de l’échelle. Distinguer poussières de métal, petits trous et ponts ; exposer l’effet sur la topologie. Conserver paramètres et masque binaire de référence.

**Recette de sortie.** Même motif à deux résolutions : effet physique comparable sous tolérance définie. Un pont ou trou utile supprimé est signalé et recontrôlé ; négatif/NaN/hors borne refusés. Aucun seuil présenté comme règle Oxymax sans source.

### C3.04 Encapsuler VTracer sans perdre le contournement existant

IA **SM** · revue **SH** · charge **3–5 h** · dépendances : C3.01.

**Livraison.** Adapter `raster.py` par options nommées internes traduites en arguments positionnels testés. Garder subprocess et version verrouillée ; mesurer stdout/stderr et limites. Établir les fixtures avant tout changement de moteur.

**Recette de sortie.** Contrat comportemental de chaque paramètre, timeout et crash du sous-processus ; sorties absentes/incomplètes rejetées. Vérification Linux native ; Mac signalé non vérifié si non disponible. Pas de remplacement aveugle par kwargs.

### C3.05 Produire un aperçu géométrique contrôlé

IA **SH** · revue **SH** · charge **4–7 h** · dépendances : C3.02, C3.03, C3.04, C1.02.

**Livraison.** `preview_vectorization` réutilise normalisation, topologie et préflight existants. Retourner SVG, géométrie, unités, rapport et provenance du calcul. Reconstituer les trous réels ; l’ordre de couches visuelles ne suffit pas.

**Recette de sortie.** Îlot, col fin, bordure interrompue, longue languette, trous imbriqués et contour rejeté. Comparer à un corpus géométrique indépendant, SVG/DXF relus. Aucune approbation persistée par l’aperçu.

### C3.06 Rendre les aperçus asynchrones fiables

IA **SH** · revue **SH** · charge **4–7 h** · dépendances : C3.05, C2.05.

**Livraison.** Jeton de demande et empreinte d’entrées, debounce, annulation et cache borné. Inclure pixels normalisés, transformations, dimensions, seuils, profil et versions. Éviter le recalcul lors d’un simple changement de zoom ; invalider lors d’une entrée métier modifiée.

**Recette de sortie.** Réponse N après N+1, changement de panneau, fermeture, profil modifié à image égale, échec cache, quota disque. Aucun ancien aperçu présenté comme actuel ; fichiers temporaires nettoyés après annulation.

### C3.07 Projeter les défauts dans le bon repère

IA **SM** · revue **SH** · charge **3–5 h** · dépendances : C3.05, C3.06.

**Livraison.** Coordonnées des défauts en mm et transformation vers image/viewport ; surbrillance, focus depuis la liste et légende métal/vide. Reprendre CorrectionOverlay et les gestes existants avec résultats du vrai worker.

**Recette de sortie.** Point connu avant/après crop, zoom, pan et redimensionnement. Les zones hors ROI ne sont pas projetées dans le panneau. Différence entre approximation visuelle et localisation géométrique explicitée.

### C3.08 Appliquer le candidat et recontrôler chaque panneau

IA **SH** · revue **SH** · charge **4–7 h** · dépendances : C3.05, C1.04, C1.05, C2.03.

**Livraison.** Créer une révision depuis le candidat et son contexte attendu. Découpe de l’image maîtresse, ponts locaux et réanalyse utilisent les opérations existantes. Toute application modifie les générations de contexte nécessaires et rend les anciens accords historiques.

**Recette de sortie.** Double clic applique au plus une fois ; paramètre changé depuis l’aperçu refuse l’application. Connexité de l’ensemble n’implique pas celle des panneaux séparés. Aucun pont à travers l’espace entre tôles.

### C3.09 Améliorer la normalisation du SVG manuel B5

IA **SH** · revue **SH** · charge **3–5 h** · dépendances : C3.01, C1.04.

**Livraison.** Proposer dans le parcours manuel la normalisation mm/viewBox d’un SVG déterminable, avec aperçu et source conservée. Garder les refus pour éléments non supportés, géométrie ambiguë et changement de proportions. Reprendre cutting_workflow plutôt qu’un second validateur.

**Recette de sortie.** Origine viewBox non nulle, unités compatibles, ratio différent, transformations imbriquées, image incorporée et script. Même normalisé, le SVG est contrôlé avant application ; aucun contournement des règles de découpe.

### C3.10 Mesurer qualité et latence de vectorisation

IA **SM** · revue **SH** · charge **3–5 h** · dépendances : C3.06, C3.07, C3.08, C3.09.

**Livraison.** Corpus versionné silhouette/arbre/dense/bruité/transparence/ratios/triptyque ; machine, taille image, nombre de contours et versions enregistrés. Mesurer latence complète froide/chaude p50/p95 et pire cas sur protocole fixé.

**Recette de sortie.** Cible proposée p95 <1,5 s pour cas usuels 2048 px ; dépassements explicités, interface réactive et annulation obligatoire. Comparaison de surfaces/topologie et déterminisme à versions identiques ; aucun objectif de temps validé à partir d’un seul exemple.

## Lot 4 Interface Studio et accessibilité

**10 tâches · 34–57 h d’ingénierie assistée.**

### C4.01 Définir les écrans et la charte des actions

IA **SM** · revue **SM** · charge **3–5 h** · dépendances : C0.10, C1.01, C2.01, C3.01.

**Livraison.** Inventaire des actions et maquettes dans les composants existants : Brief, Générer, Découpe, Atelier, Pré-industriel. Distinguer icônes connues, décisions métier et messages contextuels. Définir états absent/en cours/à revoir/périmé et unités.

**Recette de sortie.** Chaque action a une destination et une conséquence ; aucun quota de 60 icônes ni suppression générale de libellés. Une action primaire dominante et secondaires compréhensibles. Ne pas commencer par réécrire tout le CSS.

### C4.02 Construire la coque Studio et ses transitions

IA **SM** · revue **SH** · charge **4–7 h** · dépendances : C4.01, C0.09, C1.09.

**Livraison.** App, navigation en cinq étapes, barre contextuelle via shellPrimary et garde des saisies. Conserver les vues mécaniques et variantes. La navigation peut rester dans Atelier quand une approbation expire ; l’état de porte est affiché séparément.

**Recette de sortie.** Retour arrière, ouverture d’ancien projet, projet sans génération, approbation périmée et tâche en cours. Aucun bouton d’étape ne fabrique une validation. Les états viennent du snapshot et des commandes backend.

### C4.03 Construire brief et galerie de candidats

IA **SM** · revue **SM** · charge **4–6 h** · dépendances : C4.02, C2.08.

**Livraison.** Brief compact, grille candidats, favoris, origine, état de génération et mode externe/factice. Préserver le chemin ChatGPT SVG et l’import classique. Les boutons régénérer/varier dépendent des capacités réelles ; afficher le coût estimé ou inconnu avant action payante.

**Recette de sortie.** Grille vide, 1/8 candidats, chargement partiel, erreur, annulation, clavier et image hors ratio. Les métadonnées manquantes restent inconnues. Aucune galerie statique de démo présentée comme connecteur réel.

### C4.04 Construire l’inspecteur de vectorisation

IA **SM** · revue **SH** · charge **4–7 h** · dépendances : C4.03, C3.06, C3.07.

**Livraison.** Image source/masque/résultat, cadrage explicite, polarité, seuil et poussières en mm². Champs et slider partagent les mêmes paramètres. Informations secondaires dans des panneaux dépliables ; appliquer devient possible uniquement pour le contexte courant.

**Recette de sortie.** Changer vite trois réglages, quitter puis revenir, zoomer et appliquer. Aperçu en attente clairement séparé du résultat validé. Aucune perte de paramètres par réponse tardive ; commandes clavier des réglages accessibles.

### C4.05 Construire la revue découpe et les corrections

IA **SM** · revue **SH** · charge **3–5 h** · dépendances : C4.04, C3.08, C1.05, C1.09.

**Livraison.** Dialogue de revue par panneau, observations individuelles et bouton textuel Approuver la revue découpe. Relier propositions de ponts et retour à l’analyse. Mettre en évidence la raison d’un refus backend arrivé après affichage.

**Recette de sortie.** Observation non examinée, révision changée pendant dialogue, correction appliquée et seconde revue. Nom accessible et libellé visible pour l’approbation ; aucun état favorable sur simple fermeture de la fenêtre.

### C4.06 Construire la checklist pré-industrielle

IA **SM** · revue **SH** · charge **4–7 h** · dépendances : C4.05, C1.07, C1.08, C1.09.

**Livraison.** Checklist calculée, liens vers champs à corriger, auteur déclaré et option de relecteur. Matière, quantités, profil et pliage éditables via les contrats persistés. Afficher la portée de l’approbation et les données provisoires.

**Recette de sortie.** Chaque ligne bloquante pointe vers une correction utile. Mécanique non sélectionnée n’impose pas de calcul ; rapport périmé sélectionné bloque le dossier jusqu’à exclusion/recalcul. Même identité renommée refusée comme deuxième relecteur.

### C4.07 Adapter les commandes et dialogues existants

IA **LM** · revue **SM** · charge **3–5 h** · dépendances : C4.01, C4.02.

**Livraison.** Appliquer ActionIcon/Button/Tooltip aux actions retenues et centraliser tailles/couleurs. Choisir le système de dialogue après preuve du focus, portails et tests existants ; migrer par groupe cohérent, sans mélange accidentel top-layer/portal.

**Recette de sortie.** Fermer/Escape, focus de retour, disabled, double clic, cible tactile et nom accessible. Les actions métier gardent leurs mots. Géométrie scientifique SVG distincte des icônes dans les sélecteurs de test.

### C4.08 Relier le plan coté et la préparation de paquet

IA **SM** · revue **SH** · charge **3–5 h** · dépendances : C4.06, C5.02, C5.03.

**Livraison.** Vue du plan dimensionné, choix de téléchargement, pièces du dossier et action Préparer le paquet. Le panneau d’envoi utilise les statuts de paquet ; le verso reste une vue explicitement étiquetée.

**Recette de sortie.** Export physique en mm, lien vers le bon panneau et paquet courant. Une vue 3D ne devient pas une preuve de développé. Pas de statut envoyé après téléchargement ou ouverture de messagerie.

### C4.09 Recetter thèmes accessibilité et fenêtres

IA **SM** · revue **SM** · charge **3–5 h** · dépendances : C4.04, C4.05, C4.06, C4.07, C4.08.

**Livraison.** Recette clavier complète, modes clair/sombre/système, zoom 200 %, reduced motion, dialogues et lecteurs accessibles disponibles. Vérifier les vues natives cibles et les vues navigateur étroites, chaque preuve identifiée.

**Recette de sortie.** Texte courant ≥4,5:1 et icônes utiles ≥3:1 dans le protocole de contrôle ; focus visible ; cible compacte 36 px bureau/44 px tactile selon charte existante. Les couples background/foreground sont mesurés, y compris muted et overlays.

### C4.10 Recetter le parcours Studio avec le vrai worker

IA **SM** · revue **SH** · charge **3–5 h** · dépendances : C4.09, C1.12, C2.08, C3.10.

**Livraison.** Enchaîner création factice/externe, traitement, revue, correction, nouvelle revue et préparation via le transport worker réel. Recettes spécifiques fermeture/reprise et anciennes données. Documenter temps de prise en main et ambiguïtés rencontrées.

**Recette de sortie.** Pas de backend remplacé par des états favorables simulés ; seul le fournisseur image peut être factice. Assertions sur journal, empreintes, sorties et état réouvert. Aucun clic utilisateur de validation inventé par le système.

## Lot 5 Paquets et préparation de transmission

**8 tâches · 24–40 h d’ingénierie assistée.**

### C5.01 Construire le contenu préparatoire du paquet

IA **SH** · revue **SH** · charge **4–7 h** · dépendances : C1.06, C1.10, C1.11, C3.08.

**Livraison.** Assembler pièces SVG/DXF relues, contexte, profil, quantités, provenance source, fiche de pliage si requise et sélection documentaire. Garder les annotations hors contours de coupe. Inventorier tailles, MIME attendus et dépendances.

**Recette de sortie.** 1–3 panneaux, quantités différentes, source externe, profil provisoire et fichier absent. Aucun chemin utilisateur ou secret dans l’archive ; fichiers de fabrication et documents explicatifs identifiables sans ambiguïté.

### C5.02 Produire le plan coté imprimable

IA **SM** · revue **SH** · charge **3–5 h** · dépendances : C5.01.

**Livraison.** Plan vectoriel en mm réutilisant le dessin existant, cotes, panneau/révision, orientation et témoin de mesure. Mode 1:1 documenté ; aperçu écran indiqué comme aperçu. Si PDF ajouté, validation du rendu et du format physique dans la recette dédiée.

**Recette de sortie.** Relecture largeur/hauteur avec un outil indépendant, cotes cohérentes avec DXF, absence d’inversion silencieuse, marges d’impression et instruction 100 %. Aucun développé ou tolérance atelier inventé.

### C5.03 Finaliser export et inspecteur du ZIP v2

IA **SH** · revue **SH** · charge **4–7 h** · dépendances : C5.01, C5.02, C1.11.

**Livraison.** Assembler le paquet extérieur à partir du bundle approuvé et des preuves, contrôler inventaire, contextes et portes ; publier exclusivement après relecture. Rendre disponibles export revue/devis et export pré-industriel comme deux intentions explicites.

**Recette de sortie.** ZIP v1 toujours relu ; v2 falsifié refusé même si ses hashes simples ont été recalculés mais que les relations contexte/accord/pièces divergent. Doublons, traversée de chemin, archives excessives et champs inconnus refusés. Aucune prétention de signature cryptographique.

### C5.04 Journaliser préparation et reprise d’export

IA **SH** · revue **SH** · charge **3–5 h** · dépendances : C5.03, C1.03, C1.04.

**Livraison.** Événement dispatch_prepared avec hash ZIP, inventaire, accord C2, date et chemin local conservé hors paquet si nécessaire. Prévoir idempotence et réconciliation si le processus s’arrête après publication avant le journal.

**Recette de sortie.** Interruption à chaque frontière, chemin existant, fichier déplacé et fichier substitué. Relance ne duplique pas un événement confirmé. Un ZIP orphelin n’est ni envoyé ni approuvé par déduction du nom.

### C5.05 Construire les aides à la transmission manuelle

IA **LM** · revue **SM** · charge **2–3 h** · dépendances : C5.04.

**Livraison.** Résumé copiable pour Oxymax, chemin du ZIP et son empreinte, ouverture facultative mailto sans pièce jointe automatique. Champ destinataire renseigné par l’utilisateur quand disponible, sans adresse supposée.

**Recette de sortie.** Clipboard indisponible, caractères réservés dans mailto, texte long et paquet périmé. Ouvrir le courriel ou copier le résumé laisse l’état prepared. Aucune communication externe réellement envoyée par les tests.

### C5.06 Enregistrer une transmission déclarée

IA **SM** · revue **SH** · charge **3–5 h** · dépendances : C5.04, C5.05.

**Livraison.** Action explicite Déclarer la transmission avec canal/date/commentaire, liée au hash du paquet contrôlé. Afficher sent_declared dans l’historique et réserver sent_confirmed à un reçu d’intégration future.

**Recette de sortie.** Paquet manquant/modifié, double clic, date/identité invalide, projet modifié après préparation. Une transmission historique reste visible mais ne valide pas le nouvel état du projet. Aucune assimilation à une acceptation fournisseur.

### C5.07 Préparer le contrat d’un futur connecteur

IA **SM** · revue **SH** · charge **2–3 h** · dépendances : C5.06.

**Livraison.** Interface Dispatcher et types de reçu/échec/état inconnu, uniquement avec faux transport de recette. Identifier ce que devra apporter le canal retenu : idempotence, accès, taille max, identité du destinataire et preuve de transmission.

**Recette de sortie.** Faux succès/refus/timeout après soumission ; statut inconnu conservé au lieu d’un retry non contrôlé. Aucun SMTP/SFTP/portail réel implémenté ou configuré dans cette tâche ; cela relève de D2 et O2.

### C5.08 Recetter les paquets et compatibilités

IA **SH** · revue **SH** · charge **3–5 h** · dépendances : C5.03, C5.04, C5.06, C5.07.

**Livraison.** Matrice de tous les kinds/versions/purpose historiques et nouveaux, paquets copiés hors projet et relecture autonome. Dossier avec pli et sans pli, image synthétique/externe, source modifiée et retour à une ancienne révision.

**Recette de sortie.** ZIP autonome lisible après déplacement ; checksums et relations sémantiques contrôlés ; export revue/devis utilisable sans approbation. Q0 puis preuve des limites du journal local conservée dans la documentation produit.

## Lot 6 Recette et livraison

**7 tâches · 20–33 h d’ingénierie assistée.**

### C6.01 Recetter le parcours complet hors ligne

IA **SM** · revue **SH** · charge **4–6 h** · dépendances : C4.10, C5.08.

**Livraison.** Automatiser brief → fournisseur factice → candidat → vectorisation → V1 → correction → réanalyse → nouvelle V1 → V2 → paquet préparé → relecture. Refaire avec import externe et anciens projets, en navigateur et sur l’application native.

**Recette de sortie.** Assertions backend après chaque étape ; aucune étape favorable simulée. Tester fermeture/réouverture entre deux portes. Si l’automatisation native est limitée, distinguer les clics vérifiés manuellement des contrôles navigateur.

### C6.02 Recetter pannes et concurrence de bout en bout

IA **SH** · revue **SH** · charge **4–7 h** · dépendances : C6.01.

**Livraison.** Interrompre worker/vectorisation/export, modifier source/profil pendant un dialogue, relancer deux commandes, bloquer stockage et changer de projet avec réponse tardive. Utiliser les points d’injection créés dans les lots, pas des attentes chronométrées fragiles.

**Recette de sortie.** Pas d’écrasement silencieux, de statut courant injustifié ni de double approbation/envoi déclaré. Reprise reproductible et absence de données temporaires publiées comme sorties définitives.

### C6.03 Comparer trois cas réels avec un fournisseur

IA **SM** · revue **SH** · charge **3–5 h** · dépendances : C6.01, C2.07, D1.

**Livraison.** Exécuter silhouette simple, composition trois panneaux et motif dense avec le fournisseur réel choisi, sous budget. Relever qualité, temps, erreurs, nombre de reprises et coût connu. Ouvrir DXF dans un lecteur indépendant ; atelier si disponible.

**Recette de sortie.** Le faux fournisseur ne valide ni disponibilité API ni qualité réelle. Les seuils restent provisoires si Oxymax ne les a pas confirmés. Sans accès atelier, indiquer ouverture indépendante et conserver la qualification fournisseur en attente.

### C6.04 Exécuter la matrice native et de compatibilité

IA **SM** · revue **SH** · charge **3–5 h** · dépendances : C6.01, C6.02.

**Livraison.** Build reproductible Linux x86, reçu interface/worker, installation hors checkout, anciennes données, zoom et tailles ciblées. Matrice Mac/ARM séparée selon matériel disponible ; aucune campagne mécanique ou Docker ajoutée au périmètre.

**Recette de sortie.** Q0, QN et sélection QA nécessaires. Vérifier export/import du dossier de pliage dans le binaire final. Les plateformes indisponibles restent non testées ; version navigateur et version native identifiées dans chaque preuve.

### C6.05 Relire le produit avec un utilisateur

IA **SM** · revue **SM** · charge **2–4 h** · dépendances : C6.01, C6.04.

**Livraison.** Protocole observable : retrouver une erreur, poser un pont, reprendre après fermeture, comprendre deux approbations et préparer la transmission. Chronométrer et noter hésitations sans dicter les clics. Revue produit humaine requise pour l’acceptation ergonomique.

**Recette de sortie.** Aucune confusion entre fiche renseignée, mécanique vérifiée, utilisateur approbateur et acceptation Oxymax. Prioriser les blocages et corriger dans des tickets bornés ; ne pas déduire la qualité UX du nombre d’icônes.

### C6.06 Documenter et versionner la livraison

IA **LL** · revue **SM** · charge **2–3 h** · dépendances : C6.02, C6.04, C6.05.

**Livraison.** Guide concis, captures finales, formats, limites, commandes de reprise, journal d’exécution et références de commits. README/ROADMAP/PLAN_EXECUTION pointent vers le bilan actuel. Liste séparée des scénarios réels encore dépendants de D1/D2.

**Recette de sortie.** Liens vérifiés, aucune fonctionnalité future marquée livrée, compte rendu séparant tests réussis/non exécutés. Tag local seulement après contrôles ; aucune suppression du dossier d’origine ni des fixtures historiques.

### C6.07 Clore le jalon selon ses preuves

IA **SM** · revue **SH** · charge **2–3 h** · dépendances : C6.06.

**Livraison.** Comparer les critères du jalon hors ligne ou connecté aux résultats, inventorier défauts ouverts et décisions différées. Fournir un handoff exécutable indiquant ce qui peut être repris sans réanalyse du dépôt et où sont les preuves.

**Recette de sortie.** Jalon hors ligne peut être clos sans fournisseur réel si annoncé ainsi ; livraison connectée ne peut l’être sans C6.03. Envoi direct et acceptation Oxymax restent exclus tant que leurs travaux et preuves manquent. Aucun goal marqué complet avec recette requise encore ouverte.

## 5 Ordre de réalisation et points d’arrêt

### Jalons de livraison

| Jalon | Entrée et tâches | Preuve minimale de sortie | Décision après la sortie |
|---|---|---|---|
| J0 Baseline native reproductible | C0.01 à C0.11 | Acquis versionnés, B1/B7/B8 corrigés, lint borné, extractions testées, binaire et worker identifiés, audit natif documenté | Réestimer les lots restants ; traiter les défauts révélés avant d’étendre le produit |
| J1 Contrats et domaine fiables | C1.01 à C1.12 ; contrats C2.01/C3.01 | Matrice d’invalidation, journal/reprise et portes testés sans dépendance à l’UI ; formats historiques encore relus | Stabiliser les payloads frontend/worker |
| J2 Parcours vertical hors ligne | C2.02–C2.06/C2.08 ; C3.02–C3.08 ; C4.01–C4.06 ; C5.01–C5.04 ; scénario initial de C6.01 | Image factice/externe → aperçu → revue → correction → nouvelle revue → dossier approuvé → ZIP relu | Revue produit du parcours ; pas encore de déclaration de lot Studio complet |
| J3 Studio et dossiers terminés | C2.09 hors ligne ; C3.09–C3.10 ; C4.07–C4.10 ; C5.05–C5.08 ; C6.01–C6.02 | Interface complète, mode manuel conservé, envoi déclaré distinct de préparation, pannes recettées | Autoriser la recette réelle si D1 est renseignée ; fermer le jalon hors ligne sinon |
| J4 Recette connectée et livraison | C2.07, C6.03 si D1 ; C6.04–C6.07 | Trois cas réels si connecté, matrice native, guide, versions et limites | Décider séparément du connecteur Oxymax et des données atelier |

C2.09 comporte un volet hors ligne et un volet réel : ne pas marquer le second réussi avant C2.07. Le registre donne les dépendances minimales de travail ; ces jalons ajoutent les portes de livraison. C6.07 peut clore explicitement un jalon hors ligne, jamais annoncer la génération réelle si C6.03 n’a pas été exécutée.

Le premier jalon visible n’exige pas toute la finition des anciennes vues. J2 fournit déjà la chaîne utile. Les scénarios construits dans J2 sont enrichis dans C6.01 ; leur implémentation n’est pas facturée une seconde fois comme un autre parcours.

### Chemin à protéger

Le chemin d’intégration principal est **baseline → contrats et invalidation → portes backend → application du candidat courant → dialogues de revue → inventaire approuvé → paquet relu → recette native**. Reporter une de ces briques sous un bouton simulé rendrait le parcours incomplet.

La galerie peut avancer avec le fournisseur factice pendant la préparation géométrique une fois C2.01/C3.01 fixés. Le plan coté et certains composants peuvent avancer avec des fixtures une fois leur contrat stable. Si une exécution parallèle est demandée ultérieurement, attribuer des branches/fichiers distincts et un responsable d’intégration ; préserver un point unique d’écriture pour `main.tsx`/`App.tsx`, les schémas et les verrous projet. Aucune réduction de calendrier fondée sur ce parallélisme n’est incluse dans l’estimation.

### Séquence du lot 0 exécuté

1. C0.01 : lire l’état réel, préserver les modifications et enregistrer l’inventaire.
2. C0.02 : exécuter la baseline et créer les commits locaux cohérents.
3. C0.03 : reconstruire et recetter le dernier lot de pliage natif ; actualiser sa preuve.
4. C0.04 puis C0.05 : corriger B1 et simplifier démarrage/tests avec une recette ciblée.
5. C0.06/C0.07 : lint borné et formatage isolé ; ensuite seulement les extractions.
6. C0.08–C0.11 : extractions, vérification native, documents et décision de fin J0.

Un échec de baseline devient un sous-ticket identifié avec effort consommé et cause ; ne pas masquer l’échec en régénérant une fixture favorable. Si un contrôle matériel ne peut pas être réalisé, livrer la preuve partielle et garder la tâche concernée ouverte.

## 6 Vérification et preuves attendues

### Niveaux de contrôle

| Code | Contenu | Fréquence |
|---|---|---|
| QT | Tests ciblés du comportement touché ; cas positif, refus et récupération | À chaque modification fonctionnelle |
| Q0 | Suite Python hors mesh/docker/campaign, tests Node, TypeScript et build frontend | Baseline et fin de chaque lot ; nouvelle exécution si modifications pertinentes depuis la dernière réussite |
| QB | Parcours React avec vrai worker quand il intervient, tests asynchrones, contraste et clavier | Intégration d’un écran ou transport ; captures finales après stabilisation |
| QN | Construction Tauri, reçu, identité worker, ouverture puis clics du parcours dans l’app native | J0, changements de transport et livraison finale |
| QA | Relecture SVG/DXF/ZIP déplacés, versions historiques, corruption et interruptions | Modification des contrats géométriques, approbations ou export |
| QR | Appels fournisseur réel sous budget et revue de cas représentatifs | Après D1, une fois les contrats hors ligne vérifiés |

Commandes Q0 actuelles, depuis la racine :

```sh
.venv/bin/python -m pytest -q -m 'not mesh and not docker and not campaign'
npm --prefix desktop test
npm --prefix desktop run build
```

`npm run build` exécute déjà `tsc` avant Vite dans le script actuel. Un `tsc --noEmit` séparé est utile pour isoler une erreur de typage, pas requis une seconde fois après un build réussi identique. La CI historique contient aussi des vérifications mesh : ne pas les déclarer exécutées par Q0 ni affaiblir leur job sous prétexte de ce périmètre local. Ruff et la commande de format seront ajoutés en C0.06/C0.07 avec leur portée déclarée.

Commandes QN :

```sh
bash scripts/build-desktop.sh
bash scripts/start-desktop.sh
```

La compilation n’est pas la recette native. Identifier le binaire et le worker utilisés, puis vérifier le parcours annoncé. Un test navigateur en transport simulé ne devient pas une preuve Tauri. Les tests automatisés utilisent des dossiers temporaires et restaurent les seuls stockages de fixture qu’ils modifient.

### Matrice des cas prioritaires

| ID recette | Cas à déclencher | Résultat observable attendu | Tâches responsables |
|---|---|---|---|
| R01 | Worker lève RuntimeError après progression | Erreur structurée interne, aucun résultat final favorable | C0.04 |
| R02 | Path absent ou mal typé | Champ nommé et code schema, pas un simple `'path'` | C0.04 |
| R03 | Worker tué sans JSON | Parent termine la tâche avec cause explicite et récupération possible | C0.04, C6.02 |
| R04 | Fenêtre minimale et zoom 200 % | Action primaire et issues accessibles, mesures CSS consignées | C0.10, C4.09 |
| R05 | Deux validations fondées sur la même tête | Une écriture gagne, l’autre doit relire le contexte | C1.03 |
| R06 | Même request_id répété | Même résultat sans double écriture ; autre payload refusé | C1.03 |
| R07 | Journal tronqué entre deux écritures | Diagnostic et porte fermée ; reprise testée, aucun effacement silencieux | C1.03, C1.04 |
| R08 | Correction après première revue | Deuxième porte fermée jusqu’à nouvelle analyse et première revue | C1.05, C1.12 |
| R09 | Quantité seule changée | C1 conservée si contexte identique, C2 périmée | C1.07 |
| R10 | Profil ou version de seuil modifié | Invalidation selon les entrées réellement couvertes | C1.02, C1.07 |
| R11 | Undo retrouve une ancienne géométrie | Ancien accord consultable mais non réactivé | C1.04 |
| R12 | Deux noms pour la même identité | Politique de relecteur distinct non satisfaite | C1.08 |
| R13 | Fichier remplacé avec ancien chemin | Empreinte différente détectée, export courant refusé | C1.02, C1.11 |
| R14 | Pas de mécanique sélectionnée | Absence visible, pas d’obligation de calcul dans le mode informatif | C1.07, C4.06 |
| R15 | Résultat mécanique ancien sélectionné | Exclusion explicite ou recalcul exigé avant C2 | C1.07, C4.06 |
| R16 | Pli déclaré sans fiche persistée correspondante | Checklist bloquante avec lien vers le dossier | C1.06, C1.07 |
| R17 | Fournisseur indisponible ou crédits épuisés | Erreur actionable ; import externe et mode factice restent utilisables | C2.05, C4.03 |
| R18 | Annulation après soumission potentiellement facturée | État incertain conservé, pas de retry payant automatique | C2.05 |
| R19 | Image retournée au mauvais ratio | Choix de cadrage/ajustement visible, aucune déformation implicite | C2.06, C3.02 |
| R20 | Même motif à deux résolutions | Filtre physique comparable dans la tolérance fixée | C3.03 |
| R21 | Réponse de vectorisation N après N+1 | N ne remplace pas l’aperçu courant et ne déverrouille pas appliquer | C3.06 |
| R22 | Motif maître connexe mais un panneau a un îlot | Défaut identifié pour le panneau concerné | C3.08 |
| R23 | Source SVG sans unités déterminables | Demande de réglage explicite/refus expliqué, pas de mm inventés | C3.09 |
| R24 | Image archivée mais utilisée dans un paquet | Référence conservée ; suppression destructive refusée | C2.03 |
| R25 | Export v2 avec purpose nouveau sous schéma v1 | Refus strict ; paquets historiques intacts encore relus | C1.10, C5.08 |
| R26 | Hashes corrects mais contexte et approbation divergent | Refus sémantique du paquet | C5.03 |
| R27 | Arrêt après publication du ZIP avant journal | Reprise idempotente après vérification, jamais état envoyé implicite | C5.04 |
| R28 | Ouvrir mailto ou copier le résumé | Paquet reste prepared | C5.05 |
| R29 | Transmission manuelle déclarée puis modification | Transmission historique distincte du nouvel état courant | C5.06 |
| R30 | Icônes, thèmes et portail de dialogue | Noms accessibles, focus, contraste et libellés métier préservés | C4.07, C4.09 |
| R31 | Reprise d’un projet historique sans nouvelles données | Ouverture possible, revues absentes ; export revue/devis conservé | C1.06, C5.08, C6.01 |
| R32 | Dossier de pliage importé pendant une ancienne lecture de courbe | Pas d’écrasement tardif ; binaire final contient le correctif déjà écrit | C0.03, C6.04 |

Ajouter des tests pour les invariants et défaillances, pas pour figer un découpage interne de React. Une référence géométrique ou numérique doit être indépendante du code testé. Les performances sont mesurées sur un corpus décrit ; les moyennes seules ne masquent pas les échecs.

### Dossier de preuve par lot

Créer `docs/verification/studio-lot-N-YYYY-MM-DD/` avec un résumé court, commandes, versions et SHA testés, résultats structurés, captures de parcours et cas non exécutés. Les logs volumineux vont dans les artefacts ignorés ou la CI avec chemin/empreinte ; ne pas ajouter plusieurs gigaoctets au dépôt.

Une tâche passe de `planned` à `in_progress`, puis `verified` seulement avec ses preuves. Utiliser `awaiting_input` pour D1/D2 et `partial` pour une recette dont une plateforme manque. Le résumé précise ce qui est devenu utilisable, comment reprendre et ce qui reste ouvert. Aucun statut documentaire ne remplace les tests d’un nouveau commit.

## 7 Charges consolidées et jalons

### Estimation recalculée

| Lot | Tâches | Charge h | Journées de 7 h |
|---|---:|---:|---:|
| 0 Assainissement et baseline native | 11 | 29–48 | 4.1–6.9 |
| 1 Contextes approbations et intégrité | 12 | 47–78 | 6.7–11.1 |
| 2 Génération et provenance des images | 9 | 29–49 | 4.1–7.0 |
| 3 Vectorisation et préflight | 10 | 36–61 | 5.1–8.7 |
| 4 Interface Studio et accessibilité | 10 | 34–57 | 4.9–8.1 |
| 5 Paquets et préparation de transmission | 8 | 24–40 | 3.4–5.7 |
| 6 Recette et livraison | 7 | 20–33 | 2.9–4.7 |
| **Total** | **67** | **219–366** | **31.3–52.3** |
| **Avec réserve de 25 %** | — | **273.8–457.5** | **39.1–65.4** |

Cette enveloppe remplace les 19,5–29 jours du premier jet : le détail inclut notamment le refactor progressif, la reprise transactionnelle, la validation native et les cas négatifs. Ce n’est pas un délai annoncé par un modèle. Recalculer après C0.11 et après le premier parcours vertical ; conserver estimé initial, réel et reste à faire séparés.

Répartition des **démarrages de tâches** : LL 2, LM 4, SM 32, SH 29. Aucun démarrage Astra prévu par défaut. Les revues sont incluses dans les heures et peuvent faire intervenir un niveau différent ; ce comptage ne décrit pas la consommation de tokens.

Le total inclut C2.07 et C6.03, soit le branchement et les trois recettes d’un fournisseur distant réel. Le jalon hors ligne peut omettre ces deux tâches tant que D1 reste ouverte ; il ne sera pas présenté comme une génération connectée livrée. Un fournisseur local avec moteur/modèles à installer n’est pas inclus dans ces deux tâches.

**Périmètre hors ligne complet : 212–354 h**, soit 30.3–50.6 jours avant réserve. Il inclut les finitions et recettes complètes ; ce total n’est pas l’effort du seul premier prototype visible.

### Revue produit et atelier en complément

Ces heures sont des créneaux humains supplémentaires aux revues de code déjà incluses dans les tâches. Les échanges peuvent être préparés avec l’IA, mais les décisions et réponses doivent venir des personnes concernées.

| Revue | Responsable attendu | Charge estimée | Éléments à trancher |
|---|---|---:|---|
| Contrats des portes et vocabulaire | Responsable produit/utilisateur | 2–3 h | Portée des revues, données provisoires et option de relecteur |
| Fournisseur réel et budget | Utilisateur propriétaire du compte | 1–2 h | Fournisseur/modèle, plafond d’essai, accès sans divulgation de clé |
| Parcours Studio et compréhension | Utilisateur avec développeur | 3–5 h | Hésitations, libellés, corrections et reprise |
| Dossier Oxymax et fiche de pliage | Utilisateur puis atelier si disponible | 2–4 h | Canal, formats, données matière et besoin de fiche |
| Acceptation de la livraison logicielle | Utilisateur/responsable produit | 2–3 h | Preuves, limites restantes et priorité suivante |
| **Total complémentaire** | — | **10–17 h** | Attente des interlocuteurs exclue |

Avec une seule personne remplissant tous les rôles, ajouter cette charge à son effort. Ne pas l’assimiler à une qualification mécanique ou à des essais d’atelier. Le délai d’Oxymax est inconnu ; le jalon hors ligne reste réalisable sans sa réponse.

### Options hors socle

| Option | Déclencheur | Estimation exploratoire additionnelle | Critère minimal |
|---|---|---:|---|
| O1 Fournisseur local et installation du moteur/modèles | Choix explicite D1, matériel identifié | 14–28 h | Installation reproductible, licences examinées, mémoire/latence et annulation mesurées |
| O2 Connecteur d’envoi réel | D2 avec canal, destinataire et accès | 14–28 h | Reçu/état incertain, idempotence, permissions et test de transmission autorisée |
| O3 Identité authentifiée et vraie signature | Besoin de preuve d’auteur ou de protection contre réécriture complète | Étude de 7–14 h avant chiffrage de réalisation | Menace définie, clé protégée, vérification externe et récupération |
| O4 Qualification matière pliage ou structure | Données réelles, ingénieur et protocole acceptés | Chiffrage séparé | Essais et domaine de validité ; aucune extrapolation de l’animation |

Le socle prévoit un adaptateur distant réel. Si D1 choisit exclusivement le local, retirer C2.07/C6.03 de la variante distante et rechiffrer leurs équivalents avec O1 ; ne pas additionner automatiquement deux implémentations du même besoin. O2 dépend de la complexité du canal : un portail sans API peut exiger une autre conception, la fourchette ne vaut alors plus devis.

### Calendrier et réestimation

À 7 h productives par jour et un développeur, le total de journées est la conversion de charge du tableau, pas une date de livraison garantie. Ajouter disponibilité produit, attente d’accès et pannes d’environnement. Deux intervenants ne divisent pas cette durée par deux : les contrats, l’intégration et les recettes ont des dépendances séquentielles.

Après C0.11, relever pour chaque tâche temps actif, revue, reprises et attente. Comparer le réel au milieu de sa fourchette initiale, puis réestimer les tâches de même nature encore ouvertes. Ne pas appliquer un facteur unique issu d’un petit correctif à toute la géométrie ou aux transactions. Revoir la réserve après J2 selon les risques effectivement résolus.

## 8 Budget IA et suivi de l’effort

### Trois budgets distincts

1. **Développement assisté** : heures du registre et consommation des sessions Codex. La table de modèles guide les prochains réglages ; elle n’autorise ni abonnement ni dépassement de quota.
2. **Images dans l’application** : nombre d’appels/candidats, retries explicites, prix unitaire ou usage facturé lorsque disponible. D1 doit fixer le plafond avant appel réel.
3. **Exécution technique** : temps CPU/GPU, stockage, builds et tests. Aucun solveur mécanique coûteux n’est ajouté par ce plan.

Conserver les tokens d’entrée non mis en cache, mis en cache et de sortie uniquement lorsqu’une mesure fiable les expose. Si le fournisseur donne des tokens de raisonnement comme sous-ensemble de sortie, ne pas les compter deux fois. Calculer les coûts avec les tarifs datés réellement applicables au compte et au mode d’exécution ; un abonnement ou quota de crédits n’est pas automatiquement convertible en prix API. Le prix reste `null` en l’absence d’information.

Formule possible lorsque ces catégories sont explicitement disponibles :

```text
coût_tokens = (entrée_non_cache × tarif_entrée
              + entrée_cache × tarif_cache
              + sortie_facturée × tarif_sortie) / 1 000 000
coût_total = coût_tokens + coûts_outils_facturés + génération_images + infrastructure
```

Aucun tarif chiffré n’est fixé dans ce plan. La documentation officielle de sélection sert au choix de départ ; chaque compte, tarif et limite doivent être vérifiés lors de la configuration. [Documentation officielle OpenAI](https://developers.openai.com/api/docs/guides/model-selection).

### Fiche d’exécution à renseigner

Le journal proposé `docs/implementation/codex-studio-worklog.jsonl` est propre à cette tranche et n’écrase aucun journal existant. Le fichier sera créé à la reprise opérationnelle ; l’exemple ci-dessous décrit ses champs.

```json
{
  "task_id": "C0.04",
  "status": "in_progress",
  "model_planned": "gpt-6.1-sol",
  "effort_planned": "high",
  "model_actual": null,
  "effort_actual": null,
  "started_at": null,
  "finished_at": null,
  "active_minutes": null,
  "review_minutes": null,
  "waiting_minutes": null,
  "attempts": null,
  "tokens_input_uncached": null,
  "tokens_input_cached": null,
  "tokens_output_billed": null,
  "cost_actual": null,
  "currency": null,
  "pricing_source_date": null,
  "commits": [],
  "checks": [],
  "evidence_paths": [],
  "remaining": [],
  "escalation_reason": null
}
```

`null` signifie inconnu ou non mesuré, jamais zéro. Le temps de revue indiqué dans le journal est une partie des heures d’ingénierie de la tâche ; ne pas l’ajouter une seconde fois au total. Un redémarrage après crédits épuisés reprend l’ID, les preuves et le diff, sans annoncer une revue indépendante qui n’a pas eu lieu.

### Calibration sans gaspillage

Prendre les premiers travaux déjà nécessaires comme échantillon : C0.05 pour LM, C0.04 pour SH et C0.09 pour SM. Comparer résultat accepté, reprises, temps actif et consommation mesurée. Ne pas réimplémenter toutes les tâches sur plusieurs modèles pour produire un classement. Si une tâche légère échoue plusieurs fois, la faire monter ; si une tâche forte est devenue une simple déclinaison d’un contrat éprouvé, redescendre pour ses répétitions.

Une revue supplémentaire doit nommer son risque : perte de données, contexte périmé, géométrie incorrecte, clé exposée, mauvaise publication. Relire systématiquement les mêmes fichiers avec plusieurs modèles sans question précise consommerait des crédits sans critère d’arrêt.

## 9 Décisions et déclencheurs

| ID | Sujet | Hypothèse de travail | Ce qui reste en attente | Travail qui peut continuer |
|---|---|---|---|---|
| D1 | Images réelles | Factice déterministe et import externe d’abord | Fournisseur exact, modèle, budget d’essai, accès protégé ; distant ou local | J0 à J3 hors connexion réelle |
| D2 | Transmission Oxymax | ZIP préparé, résumé et transmission manuelle déclarée | Canal et coordonnées confirmés, formats/contraintes DXF, besoin d’un connecteur | Tous les lots du socle ; O2 attend |
| D3 | Relecteur | Identité locale déclarée ; second relecteur désactivé par défaut | Activation éventuelle ou besoin d’authentification réelle | Modèle de politique et tests des deux modes |
| D4 | Mécanique | Informative ; aucun résultat périmé joint comme actuel | Éventuelle future exigence structurelle séparée | Deux portes documentaires et exports |
| D5 | Pliage | Fiche préparatoire requise si un pli est déclaré | Nuance, épaisseur, outillage et sources réelles pour évaluation atelier | Persistance et contrôle de présence/cohérence |
| D6 | Refactor | Formatage isolé puis extractions testées | Pas d’autre arbitrage pour préparer les tâches | Lot 0 à la reprise de l’exécution |

L’ajustement du plan retient ces hypothèses. Une décision future met à jour le contrat, ses versions et les tests associés ; elle ne requalifie pas rétroactivement les paquets existants. Les réponses atelier ne sont pas remplacées par une recherche générique sur un acier ou un procédé.

## 10 Passer une tâche à Codex

### Prompt de lancement borné

```text
Exécute la tâche <ID> du plan docs/product/PLAN_IA_EFFORT_CODEX_2026-10-06.md.
Lis ses dépendances et les règles produit dans docs/product/PLAN_CODEX_2026-10-06.md.
Vérifie l’état git et les instructions applicables ; préserve les travaux existants.
Modèle/effort prévu : <code du plan> ; consigne le réglage réel s’il est connu.
Réutilise les modules indiqués. Ne lance pas de sous-agent ni de campagne solveur.
Définis le cas observable avant correction, implémente la livraison et exécute sa recette.
Ajoute les preuves du périmètre testé et les limites réelles.
Termine avec : comportement livré, chemins modifiés, tests et résultat,
risques ouverts, effort mesuré et prochain ID éligible.
Ne marque pas une tâche vérifiée sur la seule base d’un build ou d’un mock favorable.
```

### Dossier d’escalade

Fournir l’ID, la question unique, les fichiers/symboles, le cas réduit, la commande reproductible, le résultat attendu et observé, les deux hypothèses déjà testées, le risque restant et les preuves. Une escalade propose le modèle/effort adapté ; elle ne prétend pas avoir changé le moteur de la conversation.

### Définition d’une tâche terminée

Le comportement demandé est utilisable ; ses dépendances et données sont actuelles ; les cas de refus et de reprise annoncés passent ; les tests pertinents sont réussis ; les preuves sont reliées au code testé ; les modifications sont relues et versionnées selon le jalon ; les effets restants ou conditions externes sont écrits. Le routage IA, le nombre de lignes ou un intitulé « livré » ne constituent pas des preuves de résultat.

Le lot 0 est terminé et versionné localement. La prochaine exécution commence à **C1.01**, contrats des deux approbations, puis C1.02/C1.03. Le fournisseur réel et le canal Oxymax restent à déterminer ; ces choix ne bloquent pas les contrats backend. Les approbations, la génération intégrée et le Studio des lots suivants ne sont pas livrés par le lot 0.

## 11 Point de reprise après le lot 0 — 7 octobre

C0.01 à C0.11 sont vérifiés dans la [preuve de clôture](../verification/baseline-2026-10-06/README.md). Le modèle réellement utilisé est `gpt-6.1-sol`, effort `high`, pour toutes les tâches ; aucune revue indépendante ni comparaison de modèles n’a été exécutée. Le journal utilisateur est intact. Les solveurs n’ont pas été modifiés, et aucune campagne lourde n’a été lancée.

Réestimation : **56 tâches, 190–318 heures d’ingénierie**, soit **237,5–397,5 heures avec la réserve de 25 %** (environ 34–57 journées de 7 heures). Les fourchettes initiales des lots 1 à 6 sont conservées après revue : les courses et les particularités natives rencontrées confirment la nécessité de la réserve, sans fournir un facteur mesuré applicable à la géométrie ou aux transactions. Le temps actif par tâche, la consommation facturée et le coût API n’ont pas été mesurés ; aucune durée d’exécution de cette session n’est convertie en charge humaine. Réexaminer ces estimations après le premier parcours vertical J2.

À reprendre : C1.01, puis les empreintes et le journal sous verrou. Lire les contrats du §3 et cartographier les mutations avant de créer les écrans d’approbation. Le clavier natif/focus, Windows/macOS et Wayland sans XWayland restent des recettes ouvertes ; la matrice native et ses limites doivent être reprises lors de C4.09/C6.02.

Point ouvert supplémentaire : l’[audit npm](../verification/baseline-2026-10-06/final-dependency-audit.json) relève sept paquets `high` (deux avis propagés). Prévoir une passe ciblée sur les dépendances shadcn et source-map-js avant une livraison connectée. Elle requiert une estimation séparée après analyse de compatibilité ; les 56 tâches restantes n’incluent pas une résolution déjà réalisée de ces alertes.
