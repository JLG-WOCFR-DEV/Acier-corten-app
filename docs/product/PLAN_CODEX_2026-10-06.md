# Plan Codex — du prompt IA à l'envoi Oxymax avec deux validations — 6 octobre 2026

**Planification remplacée le 10 octobre.** La [roadmap courante](ROADMAP_IA_EFFORT_2026-10-10.md) et son [registre](ROADMAP_IA_EFFORT_2026-10-10.tasks.json) prennent en charge le reste à faire, Effect TS et une navigation en trois étapes. Ce document conserve les contrats des revues, l’invalidation, les paquets et l’historique. Les travaux C0 livrés restent acquis ; les constats initiaux ci-dessous sont datés.

Document d'exécution pour Codex, ajusté le 6 octobre après relecture. Il fixe les règles produit ; le [plan détaillé IA et effort](PLAN_IA_EFFORT_CODEX_2026-10-06.md) fixe les tâches, dépendances, modèles, charges et critères de recette. Chaque lot est livrable seul. La présente mise à jour porte sur la planification ; les fonctionnalités ci-dessous restent à réaliser.

**Objectif produit.** Un utilisateur décrit un motif, l'IA génère des images, il en choisit une, l'app la vectorise et contrôle la découpe en direct.
- **Validation 1 (revue découpe)** : l’utilisateur approuve le motif analysé et les observations de la révision courante. La création du projet précède cette décision ; un projet refusé peut rester ouvert pour correction.
- **Validation 2 (pré-industrielle)** : seconde revue, avec checklist, juste avant l'envoi à Oxymax.
- L’interface privilégie les icônes usuelles pour les actions reconnues, des libellés visibles pour les décisions métier et des détails accessibles à la demande.

---

## 1. Bilan (état au 6 octobre, branche `codex/professional-workbench`)

Les comptages initiaux ci-dessous sont ceux du bilan transmis, pas une nouvelle mesure exhaustive. Les deux sous-agents de revue annoncés n’ont pas démarré ; les risques de courses et de fuites restent à reproduire. Le dernier lot de transfert du dossier de pliage ajoute des preuves distinctes : [236 tests frontend et 65 contrôles navigateur](../verification/study-transfer-2026-10-06/README.md), reconstruction native encore à terminer.

### Ce qui est solide
- **Tests verts.** 927 tests Python passent (1 ignoré, 16 désélectionnés : mesh/docker/campaign). `tsc --noEmit` passe. Les 40+ fichiers de test Node passent.
- **Chaîne géométrique complète.** SVG, DXF et raster (vtracer) alimentent shapely. L'app détecte les îlots, les ponts et la bordure. L'export DXF/SVG est relu et comparé avant publication (publication exclusive par `os.link`).
- **Dossier atelier ZIP.** Il est vérifié (empreintes, relecture) : `cutting_package.py`.
- **Isolation et traçabilité.** Projets versionnés par révision. Worker Python isolé (`-I`, un seul JSON par requête). Annulation propre.
- **Surface fonctionnelle déjà large.** Bibliothèque de 27 motifs, corrections réversibles, recettes, pliage, 3D, mécanique, variantes d'épaisseur.

### Les trois écarts avec l'objectif
1. **Aucune génération d'image IA dans l'app.**
   - Le « workflow IA » actuel est un copier-coller vers ChatGPT. Il demande du **code SVG** à un LLM (`CuttingPromptWorkflow.tsx`, `cutting_workflow.py`).
   - C'est fragile pour des motifs organiques. `check_svg` exige `width`/`height` en mm exacts et un `viewBox` exact.
   - Il n'existe ni clé API, ni connecteur, ni galerie de candidats.
   - `PIPELINE_IMAGES.md` décrit la cible (fournisseurs interchangeables, provenance, polarité noir = métal), mais rien n'est branché.
2. **Aucune notion de validation.**
   - `manufacturing_status` vaut toujours `not_evaluated_supplier_profile_unconfirmed` (`geometry.py`).
   - Les revues mécaniques et comparaisons utilisent `review_only_not_approved_for_manufacturing`. Le ZIP de découpe utilise `review_and_quote_not_manufacturing_authorization`. Aucun ne porte une approbation utilisateur. `review_package.py` accepte déjà les schémas 1 et 2 ; les autres formats doivent être inventoriés séparément avant migration.
   - Il n'y a ni journal d'approbation, ni auteur, ni date, ni lien entre une validation et une révision.
   - Il n'y a pas d'« envoi » Oxymax : seulement un ZIP à transmettre à la main.
3. **UI dense en texte.**
   - 172 `<button` dans les `.tsx`, dont seulement 41 passent par `ActionIcon`/`IconButton`.
   - Le registre d'icônes contient 21 icônes.
   - Les libellés d'action sont des phrases (« Préparer les ponts pour tous les îlots… », « Reprendre le SVG du projet courant »).
   - 5 `<dialog>` natifs coexistent avec le `Dialog` shadcn, qui n'est pas utilisé.

### Dette qui ralentit tout le reste
- **Travail non versionné.**
  - 105 chemins modifiés ou non suivis (78 non suivis).
  - Des fonctionnalités marquées « Livré » n'existent que dans l'arbre de travail : `CuttingPromptWorkflow.tsx`, pliage, courbes matière, `tokens.css`, `ActionIcon.tsx`…
  - Les commits portent tous `[skip ci]`.
- **Code illisible et difficile à relire.**
  - `main.tsx` fait 70 Ko en 449 lignes (ligne max 2 070 caractères).
  - `style.css` fait 17 Ko en 12 lignes.
  - `RecipePanel.tsx` fait 17 Ko en 56 lignes.
- **CSS peu thémable.**
  - 187 `font-size` en px contre 58 en rem.
  - 18 couleurs hex codées en dur, alors que `theme/tokens.css` existe.
- **Documentation en désordre.** 16 `.md` à la racine (fichiers « GROK_* », roadmaps qui se recoupent) et 92 dossiers dans `docs/verification`. Le README est un mur de texte. Une seule source de vérité manque.
- **Poids du dépôt.** `artifacts/` pèse 5,6 Go et `src-tauri/target` 4 Go (ignorés par git, mais pénibles).

---

## 2. Bugs et risques vérifiés

B1 et l’écart de dimensions B2 sont confirmés par lecture. B3 à B9 décrivent des contraintes ou dettes identifiées ; leur impact doit être reproduit sur le parcours concerné. Des tests worker existent déjà dans `tests/test_worker_errors.py` : les compléter sur les exceptions et champs absents, sans prétendre que tout le protocole est non testé.

| # | Prio | Constat | Où | Correctif |
|---|---|---|---|---|
| B1 | P1 | **Le worker ne renvoie pas d'erreur structurée pour toute exception hors `ValueError/OSError/KeyError/TypeError/StopIteration`.** Une `GEOSException` de shapely, une `RuntimeError`, une `AttributeError`, une `BadZipFile` ou une `MemoryError` font tomber le worker avec une trace brute et sans événement JSON `error`. Un `KeyError` sur un champ manquant s'affiche comme `'path'`. | `desktop_worker.py:158-167`, `dispatch` | Ajouter un dernier recours `Exception` avec code `internal`, message public sobre et opération. Préserver `KeyboardInterrupt` et les codes métier. Traces nettoyées uniquement en debug ; champs requis validés explicitement. Les arrêts natifs, `SIGKILL`, un pipe cassé ou un épuisement mémoire ne permettent pas de garantir un événement JSON : le parent Tauri doit également les traiter. |
| B2 | P1 | **Les preuves des modes « petite fenêtre » ne couvrent pas les dimensions natives nominales.** `tauri.conf.json` impose `minWidth 1050` et `minHeight 700`, alors que `workbench.css`/`studyPreview.css` basculent à `max-height:599px` / `max-width:899px`, et `isShortWindow` teste `<600`. Les constats UX01/UX02 du bilan du 29/09 ont été mesurés dans un navigateur à 551 px de haut. L’effet réel dépend du viewport CSS, du zoom et du facteur d’échelle ; une capture navigateur de 551 px ne suffit pas à qualifier la fenêtre native de 940 px. | `tauri.conf.json`, `workbench.css:54,112,146`, `shellFrame.ts:3` | Refaire l'audit sur captures de la fenêtre native (1050×700, 1440×940, 1920×1080). Mesurer fenêtre native, viewport CSS, zoom et facteur d’échelle avant de réaligner les points de rupture ; conserver les modes navigateur utiles. |
| B3 | P2 | **L'import d'une image IA sera refusé si ses proportions diffèrent de celles du panneau** (>0,5 %). C'est voulu pour la sûreté, mais sans écran de recadrage, le parcours IA bloquerait presque à chaque fois. | `svg.py:149-151` | Générer au ratio du panneau (voir lot 2) et fournir un recadrage explicite (voir lot 3). Ne pas déformer automatiquement. |
| B4 | P2 | **Vectorisation raster peu contrôlable.** Seuil global unique (128 par défaut). Filtre de poussières exprimé en pixels, donc dépendant de la résolution. Appel `vtracer` en arguments positionnels (contournement d'un crash PyO3 documenté en commentaire), fragile à toute mise à jour. Seul `mm_per_pixel_y` est reporté. | `raster.py:13-32`, `cli.py:40-43` | Voir lot 3. |
| B5 | P2 | **Contrôle SVG de ChatGPT trop strict pour un LLM.** | `cutting_workflow.py:137-143` | Proposer une normalisation explicite et réversible du viewBox lorsque unités et ratio sont déterminés ; conserver la source et refuser une ambiguïté dimensionnelle. Rester strict sur les éléments non supportés. Le mode « SVG de ChatGPT » devient un mode secondaire après le lot 4. |
| B6 | P2 | **Le signal d'interruption est propre à Unix.** `interrupt` lance `kill -INT`. L'app est annoncée Linux et Mac, ce qui est cohérent. Une cible Windows demanderait un autre mécanisme. | `src-tauri/src/main.rs:168-176` | Documenter la limite. Pas de travail immédiat. |
| B7 | P2 | **`devUrl` pointe sur `localhost:5173`** alors que `npm run dev` écoute sur `127.0.0.1` (`--host 127.0.0.1`). Ça passe selon la résolution IPv6/IPv4 du poste. | `tauri.conf.json`, `package.json` | Aligner sur `http://127.0.0.1:5173`. |
| B8 | P2 | **Les 40+ tests Node sont chaînés par `&&` dans un seul script `test`** de plusieurs Ko. Un échec masque les suivants, et l'ajout d'un fichier exige de modifier le script. | `desktop/package.json` | Passer au lanceur `node --test` avec découverte des `.test.mjs` ; commencer en concurrence 1 et vérifier l’isolation avant de paralléliser. Exclure les recettes `.browser.mjs`. |
| B9 | P2 | **Pas de linter Python installé** (`ruff` absent du venv alors que `.ruff_cache` existe). | `pyproject.toml` | Ajouter `ruff` à l'extra `test` et un job CI. |

Points à contrôler avant de les déclarer bugs (non vérifiés) :
- Fuites d'écouteurs et courses asynchrones dans `main.tsx` : trop dense pour une revue fiable sans refactor (lot 0).
- Libération des ressources three.js dans `Plate3D.tsx`.
- Accessibilité des `<dialog>` natifs, déjà partiellement traitée par R5 pour la bibliothèque seulement.

---

## 3. Cible : workflow en 5 étapes avec 2 portes

```
 ① Brief ─▶ ② Générer ─▶ ③ Découpe ──[Validation 1]──▶ ④ Atelier ─▶ ⑤ Pré-industriel ──[Validation 2]──▶ Envoi Oxymax
 support    N images IA    vectoriser   "retenu pour la     corrections,    checklist, plan coté,         ZIP + manifeste
 profil     galerie        + préflight   découpe"           pliage, 3D,     dossier complet                vérifié, journal
                           en direct                         mécanique                                       d'envoi
```

### Règles de validation côté backend

| | Validation 1 revue découpe | Validation 2 dossier pré-industriel |
|---|---|---|
| Quand | Après création/import et analyse courante, y compris après correction | Après la revue découpe de la même révision et du contexte courant |
| Condition | Statut `checked_in_supported_scope` ou `review_required` pour chaque panneau ; analyse complète et actuelle ; observations identifiées examinées une par une | Validation 1 actuelle ; tous les panneaux contrôlés ; SVG/DXF relus et empreintes actuelles ; profil atelier, matière et quantités renseignés ; checklist calculée |
| Contexte couvert | Identité du projet, génération du contexte, révision, source, paramètres de conversion, géométrie, réglages et seuils de découpe, versions des contrôles, observations | Empreinte de la validation 1, même génération/révision, pièces exactes du dossier, profil complet, quantités, matière, sélection des pièces mécaniques éventuelles et fiche de pliage requise |
| Invalidation | Géométrie, source retenue, conversion ou réglage de découpe modifié ; nouvelle révision ; retour par undo/redo à un ancien cas exigeant une nouvelle revue | Toute invalidation de la porte 1 ; changement de profil, quantité, matière, pièces sélectionnées, checklist ou fiche de pliage |
| Auteur | Identifiant local stable, nom déclaré et horodatage ; identité non authentifiée | Même dispositif ; second identifiant distinct si la politique de relecture est activée |

**Actualité.** `workflow_state` est une projection recalculée à partir du journal vérifié et des empreintes des fichiers/réglages courants. Les états non calculés, inconnus, incomplets, corrompus ou périmés ne satisfont aucune porte. Une comparaison `status != rejected` seule est insuffisante. Aucun booléen React ni cache de statut ne fait autorité. Le contrôle est refait sous verrou lors de la décision et de l’export, avec révision, empreinte de contexte et tête de journal attendues.

**Après correction.** Réanalyse → nouvelle validation 1 → nouvelle validation 2 → nouveau paquet. Une approbation de la révision de base reste consultable dans l’historique mais ne déverrouille pas la révision corrigée. Une modification portant seulement sur la quantité invalide la porte 2 ; une modification de seuil de découpe invalide les deux.

**Intégrité et auteur.** `approvals.jsonl` est écrit uniquement par ajout dans l’app, sous `project_writer`, avec numéro de séquence et chaînage SHA-256. Ce mécanisme vérifie la cohérence interne ; une personne ayant accès aux fichiers peut réécrire toute la chaîne ou restaurer une ancienne copie. L’auteur et la date sont des déclarations locales. Ce lot ne fournit pas de signature cryptographique, d’horodatage de confiance ni de preuve d’identité. Une telle extension demanderait une clé protégée et un ancrage indépendant, hors périmètre chiffré.

**Écriture et reprise.** Le verrou seul ne rend pas plusieurs fichiers transactionnels. Définir un protocole de préparation/publication/récupération pour mutations de contexte, approbations et paquets ; tout état interrompu reste non approuvé jusqu’à récupération vérifiée. L’annulation d’une décision se journalise ; elle n’efface pas l’histoire. Aucun ancien accord ne se réactive silencieusement après retour à une ancienne révision via l’app.

**Mécanique et pliage.** La mécanique est informative par défaut. Son absence ou son résultat défavorable reste explicite, sans garantie structurelle. Un résultat périmé ne peut pas être joint comme actuel : l’exclure du dossier courant ou le recalculer, sans imposer un calcul si aucune pièce mécanique n’est sélectionnée. Si un pli est déclaré, la fiche de pliage préparatoire doit être persistée dans le projet, liée au cas et revue ; sa présence ne qualifie pas l’opération. Le dossier actuellement stocké dans le navigateur devra donc être intégré au backend avant ce contrôle.

**Vocabulaire.** Préférer « Découpe revue » et « Dossier approuvé par l’utilisateur ». Les approbations utilisateur, les contrôles géométriques, `manufacturing_status`, la qualification mécanique et l’acceptation Oxymax sont des états distincts. Un profil renseigné n’est pas un profil confirmé par Oxymax. Les seuils provisoires et les incertitudes restent visibles dans l’interface et le paquet.

**Paquets.** `CuttingReviewPackage` v1 conserve son objet revue/devis. Le format v2 ajoute un objet explicite `preindustrial_validated_by_user` avec contexte et preuves vérifiables. Les inspecteurs dispatchent strictement par `(kind, schema_version, purpose)` ; aucune valeur nouvelle n’est tolérée dans les anciens schémas. `AcierCortenReview` v1/v2 et les comparaisons historiques conservent leur contrat propre. L’export revue/devis reste disponible sans les nouvelles portes.

**Envoi.** Préparation du ZIP = `prepared`. Ouverture d’un `mailto:` = aucune preuve d’envoi. Transmission manuelle déclarée = `sent_declared` ; reçu d’un futur connecteur = `sent_confirmed`. Aucun de ces états ne signifie « reçu ou accepté par Oxymax ». Les événements couvrent un paquet identifié par empreinte ; ils demeurent historiques si le projet change.

---

## 4. Lots

Ordre : **0 → contrats 1/2/3 → parcours vertical avec fournisseur factice → finition 2/3/4 → 5 → 6**. Les lots 2 et 3 partagent les contrats d’image, de dimensions et de provenance : leurs réalisations peuvent être séparées une fois ces contrats fixés. Un agent actif par défaut ; aucun démarrage de sous-agents n’est autorisé par ce document. Les charges sont détaillées et recalculées dans le plan IA/effort lié en tête.

### Lot 0 — Assainir avant de construire (charge détaillée dans le plan IA/effort)
Sans ce lot, chaque lot suivant produit des diffs illisibles.

0.1 **Figer l'existant.** Inventorier de nouveau les chemins modifiés/non suivis, repérer leur provenance, les données privées et les artefacts ; préserver notamment le journal de travail fourni par l’utilisateur. Créer des commits locaux thématiques relus, sans `[skip ci]`, sans ajout global aveugle. Vérifier la baseline localement : `pytest -m 'not mesh and not docker and not campaign'`, `npm --prefix desktop test`, `npm --prefix desktop run build`. Enregistrer les résultats locaux ; la CI distante ne peut être déclarée verte qu’après une exécution effective. Poser un tag de baseline non existant sur le commit contrôlé, sans déplacer un tag existant. Terminer aussi la reconstruction native différée du transfert du dossier de pliage. **Ne rien supprimer.**

0.2 **Corriger B1, B7, B8, B9.**
- Test : un worker qui lève `RuntimeError` renvoie un événement `error` avec code `internal`.
- Test : une requête sans `path` renvoie un message lisible.

0.3 **Rendre le frontend lisible.**
- Formater `main.tsx`, `RecipePanel.tsx`, `style.css`, etc. avec Prettier (config minimale, largeur 120). Commit **sans autre changement**.
- Découper ensuite `main.tsx` en modules : `App.tsx` (shell), `views/Library`, `views/Geometry`, `views/Mechanics`, `views/Results`, `views/Variants`, `hooks/useWorker`, `hooks/useProject`. Aucun changement de comportement.
- Critère : `npm test` et `build` inchangés. Les fichiers de test existants continuent de passer.

0.4 **Audit natif (B2).** Captures de la fenêtre Tauri sur 3 tailles, puis mise à jour des points de rupture. Résultat dans `docs/verification/native-audit-2026-10/`.

0.5 **Ranger la documentation.** Déplacer les `GROK_*`, `MISSIONS_*`, `ROADMAP_GROK_*` et `DOSSIER_CONFRONTATION_*` vers `docs/archive/`. Garder à la racine `README.md`, `ROADMAP.md`, `PLAN_EXECUTION.md`. Réduire le README à l'installation, au lancement et aux liens. Le détail d'usage va dans `docs/guide/`.

### Lot 1 — Modèle de workflow et validations (backend) (charge détaillée dans le plan IA/effort)

1.1 Nouveau module `src/oxypanel/approvals.py`.
- `append_event(...)` interne, appelé uniquement après validation du contexte et des préconditions ; aucun événement d’approbation libre fourni par le frontend.
- `list(root)`.
- `verify_chain(root)`.
- `current_state(root)` : dérivé du journal vérifié et de l’ensemble des empreintes du contexte courant, pas uniquement de la révision active.
- Exposer séparément étape de navigation, actualité des deux approbations et état du paquet (`prepared`, `sent_declared`, `sent_confirmed`). Conserver pour chaque porte `absent`, `current`, `stale`, `revoked`, `invalid` et les raisons calculées.
- Une révision ou une entrée du contexte modifiée périme les approbations concernées sans imposer une navigation vers un autre écran.

1.2 Règles de porte.
- `validate_cut(root, expected_revision, expected_context, expected_head, accepted_findings, request_id, comment)` refuse si rejeté, si une observation n'est pas accusée, ou si la révision a changé.
- `validate_preindustrial(root, expected_revision, expected_context, expected_head, reviewed_items, request_id, comment)` applique la checklist de la section 3.
- Les opérations passent par `project_writer` (même verrou que les exports).

1.3 Opérations du worker.
- `validate_cut`, `validate_preindustrial`, `approvals_list`, `workflow_state`, `record_dispatch`.
- `snapshot()` expose `workflow_state` et les approbations.
- Validation stricte des entrées.

1.4 Paquets.
- L’export explicitement pré-industriel exige la validation 2 et les mêmes empreintes courantes ; la commande existante de revue/devis garde son comportement et son objet.
- Le manifeste inclut les approbations et `approvals.jsonl`.
- Garder un export « revue / devis » sans validation, avec `purpose` inchangé, pour ne casser personne.
- Ajouter `CuttingReviewPackage` v2 ; conserver les versions et objets déjà pris en charge pour les autres familles, avec tests de non-régression.

1.5 Tests (`tests/test_approvals.py`).
- Chaînage altéré refusé.
- Correction après validation 1 : portes 1 et 2 périmées ; nouvelle revue de la révision corrigée nécessaire, historique conservé.
- Changement de quantité après Validation 2 : état invalidé.
- Observation non accusée : refus.
- Révision obsolète : refus.
- Concurrence : deux demandes différentes fondées sur la même tête attendue, une seule gagne ; même `request_id` et même contenu, réponse idempotente ; identifiant réutilisé pour un contenu différent, refus.
- ZIP v2 relu par `inspect_package`. ZIP v1 toujours lisible.

### Lot 2 — Génération d'images IA (charge détaillée dans le plan IA/effort)
S'appuie sur `PIPELINE_IMAGES.md`. Les appels fournisseur restent **côté worker** ; la CSP actuelle du frontend autorise les connexions IPC (`ipc:` et `http://ipc.localhost`), pas les API image externes.

2.1 Interface fournisseur : `src/oxypanel/imagegen/base.py` avec `ImageProvider.generate(brief, width_px, height_px, n, seed?) -> list[GeneratedImage]` et `capabilities()`.

2.2 Premier fournisseur, derrière un drapeau, avec identifiant de modèle exact configurable : Google (Gemini/Imagen) **ou** xAI (Grok Imagine). Les deux sont à décider (voir §6). Un faux fournisseur déterministe sert aux tests et à la démo hors ligne.

2.3 **Secrets.** Clé API lue dans le trousseau système ou la variable d'environnement. **Jamais** dans le projet, le journal, le manifeste ou le ZIP. Le champ de saisie de la clé est en `type=password`. Le journal de debug masque la clé.

2.4 Construction du prompt.
- Reprendre la logique de `cuttingPrompt.ts`, mais pour une **image** : vue de face, aplats noir/blanc, noir = métal conservé, sans texture ni ombre, branches reliées, ratio du panneau.
- Générer au **ratio du panneau** le plus proche supporté. Un recadrage explicite sert de sécurité (lot 3).

2.5 Stockage : `generations/<id>/` avec l'image (PNG), le prompt, le fournisseur, l'identifiant de modèle, les paramètres, la graine éventuelle, la date et le SHA-256. Écriture atomique. Journal d'une génération par dossier.

2.6 Opérations : `generate_images` (progression, annulation via le mécanisme existant), `list_generations`, `import_generation` (image externe), `discard_generation`. Limites : N ≤ 8 par lot, taille maximale d'image, timeout, message clair pour quota/erreur réseau/refus de contenu.

2.7 Tests : fournisseur factice (succès, timeout, image corrompue, réponse hors format, annulation) ; clé jamais présente dans les fichiers écrits (test sur tout l'arbre du projet) ; aucun accès réseau dans la suite par défaut.

### Lot 3 — Vectorisation interactive et préflight en direct (charge détaillée dans le plan IA/effort)

3.1 `preview_vectorization(image, params)`. Retour : SVG normalisé, rapport de préflight, miniature d'aperçu. Paramètres : seuil, polarité, **suppression des poussières en mm²** (pas en pixels), lissage/simplification en mm, **recadrage ou ajustement** (cadrer / ajuster sans déformation) pour traiter B3.

3.2 Encapsuler l’appel `vtracer` positionnel dans un adaptateur nommé et testé, en conservant le contournement PyO3 tant qu’un correctif n’est pas vérifié. Contrôler le comportement de chaque paramètre exposé et isoler le processus. La version est déjà figée.

3.3 Préflight par candidat : îlots, ligaments minimum, ouvertures minimum, bordure, longueur de coupe, nombre de contours de coupe (indicateur géométrique ; les amorçages réels dépendent de la FAO), masse, % ajouré. Les seuils viennent du profil atelier ou du brief. **Sans confirmation Oxymax, ils restent affichés comme provisoires.**

3.4 Performance : cible < 1,5 s par aperçu sur 2 048 px. Le cache couvre SHA des pixels normalisés, transformations, paramètres, dimensions physiques, profil/seuils et versions des algorithmes. Une mesure sur corpus définit p50/p95, latence complète et pire cas ; cette cible ne constitue pas un résultat acquis.

3.5 Superposition des défauts : îlots, cols fins et bordure interrompue sont marqués sur l'aperçu, avec coordonnées en mm. La proposition de pont existante (`suggest_bridges`) est proposée depuis cet écran.

3.6 Tests : cas dorés (silhouette simple, arbre, motif dense, image bruitée, image avec fond non blanc, image de ratio différent) ; déterminisme (mêmes entrées → même SVG) ; aucune déformation silencieuse.

### Lot 4 — Nouvelle interface « Studio » (charge détaillée dans le plan IA/effort)
Cœur de la demande « plus pro, plus d'icônes, moins de texte ». Utiliser les composants shadcn déjà présents (`components/ui`) et `tokens.css`. Ne pas dupliquer de CSS.

4.1 **Charte des actions** (`docs/guide/ui-charter.md`).
- Utiliser les icônes Lucide cohérentes avec le thème shadcn/Tailwind existant. Fermer, recentrer, zoomer et lire/pause peuvent être compacts avec nom accessible et infobulle.
- Garder un libellé visible pour appliquer des ponts, remplacer un dossier, approuver, révoquer, exporter et déclarer une transmission. La réduction de texte ne doit pas déplacer une ambiguïté dans une infobulle.
- Une action primaire dominante par zone de travail ; plusieurs actions secondaires textuelles sont possibles si elles rendent les conséquences compréhensibles.
- Ajouter uniquement les icônes réellement nécessaires, sans quota minimal. Aucun symbole « pont », « îlot » ou « signature » n’est supposé universel.
- Raccourcis affichés uniquement lorsqu’ils existent. Nom accessible pour toute commande ; infobulle pour chaque commande en icône seule ; focus et cibles tactiles vérifiés.
- Réutiliser `Button`/`IconButton` progressivement, après vérification des états disabled, événements, portails et retours de focus. L’audit porte sur les actions rendues et les parcours, pas sur le nombre brut de balises.

4.2 **Coque.** Barre d'étapes supérieure à 5 icônes (Brief · Générer · Découpe · Atelier · Pré-indus.), chaque étape avec un pastille d'état (vide / en cours / à revoir / validé / périmé). Une seule action primaire contextuelle à droite, reprise de `shellPrimary`. Navigation latérale repliable avec les vues existantes. Thème clair/sombre/système conservé.

4.3 **Écran Générer.**
- Gauche : brief court + réglages en icônes (ratio du panneau, nombre de variantes, fournisseur).
- Centre : grille de miniatures générées. Chaque vignette montre l'image et un badge de préflight (icône + 1 chiffre : îlots, ligament mini).
- Droite : inspecteur du candidat (seuil, poussières, recadrage, aperçu vectoriel côte à côte).
- Actions sur une vignette : ★ favori, ⟳ regénérer à partir de celle-ci, ⚖ comparer, ✓ choisir.
- Mode manuel (copier-coller ChatGPT, import fichier) disponible dans un menu secondaire. L'ancienne modale est conservée mais déplacée.

4.4 **Porte 1 — dialogue de validation découpe.**
- Résumé avec icônes, libellés et unités : pièces, évidements, % ajouré, ligament min, ouverture min, masse.
- Liste des observations avec case « j'ai examiné » par ligne.
- Bouton « Approuver la revue découpe » indisponible tant que le contexte n’est pas actuel et que chaque observation n’est pas examinée ; refus autoritaire côté backend.
- Mention de portée courte : « décision utilisateur — ni qualification mécanique, ni acceptation atelier ».

4.5 **Écran Pré-industriel (porte 2).**
- Checklist **calculée** (icône ✔ / ⚠ / ✖ + libellé court + lien « aller corriger »).
- Plan vectoriel coté en mm, export imprimable avec échelle documentée et témoin de mesure ; la taille physique sur écran n’est pas qualifiée. Le verso est un aperçu étiqueté, jamais un miroir appliqué silencieusement aux fichiers de coupe.
- Zone d’approbation déclarative (identifiant local, nom, commentaire et date) ; aucune mention de signature cryptographique.
- Option « second relecteur » : un bouton « Demander une relecture » exporte un ZIP de revue, et la validation 2 exige un identifiant local distinct de celui de la validation 1. Renommer le même identifiant ne suffit pas ; ce contrôle reste déclaratif sans authentification. Une relecture distante n’est pas importée comme approbation exécutable dans cette tranche.

4.6 **Panneau d'envoi Oxymax.** Voir lot 5.

4.7 Écrans existants (Géométrie, Mécanique, Résultats, Variantes) : reprendre les icônes et la hiérarchie, sans changer leur logique. Remplacer les `<dialog>` natifs par le `Dialog` shadcn quand c'est faisable, en gardant le retour du focus et Échap.

4.8 Accessibilité et rem : conversion des `font-size` px → rem, contraste vérifié dans les deux thèmes (cible 4,5:1), navigation clavier complète du parcours, `prefers-reduced-motion`.

4.9 Tests : tests Node pour la logique d'état des étapes ; `actionIcons.browser.mjs` étendu (nom accessible obligatoire) ; captures de référence (clair/sombre, 3 tailles) dans `docs/verification/studio-2026-10/`.

### Lot 5 — Pré-industriel complet et envoi Oxymax (dépend des contrats du lot 1 et de la décision de canal pour un connecteur réel)

5.1 **Paquet d'envoi.** ZIP v2 : DXF et SVG relus, plan coté, rapport, profil atelier, brief/prompt/image source avec provenance, approbations (v1 et v2), manifeste avec empreintes.

5.2 **Action « Préparer l'envoi ».** Crée le ZIP, calcule son SHA-256 et affiche le chemin. Fournit « Copier le résumé » (texte pour e-mail) et un `mailto:` pré-rempli sans pièce jointe (limite connue des liens `mailto:`). Enregistre `dispatch_prepared` avec l’empreinte du ZIP ; une ouverture de messagerie ne crée aucun événement d’envoi.

5.3 **Connecteur direct** (e-mail SMTP, SFTP ou portail) : **ne pas commencer** avant d'avoir la réponse d'Oxymax. La structure du code doit juste permettre d'ajouter un `Dispatcher`.

5.4 Une action explicite peut enregistrer une transmission manuelle déclarée (`sent_declared`) avec date et canal. `sent_confirmed` est réservé à une preuve d’un connecteur ultérieur. Une modification invalide les approbations concernées et le caractère courant du paquet ; les preuves historiques restent consultables.

5.5 Tests : préparation pré-industrielle refusée sans validation 2 actuelle ; déclaration liée à un paquet vérifié et identifiable ; événement journalisé une seule fois ; ZIP relu ; modification du projet rend le paquet historique sans effacer la déclaration passée.

### Lot 6 — Recette et passage de relais (charge détaillée dans le plan IA/effort)

6.1 Test de bout en bout (navigateur + vrai worker + fournisseur factice) : brief → génération → choix → validation 1 → correction → réanalyse → nouvelle validation 1 → validation 2 → ZIP préparé → relecture. Un second scénario vérifie que la correction après validation 1 invalide les portes.

6.2 Cas réels : au moins 3 images (silhouette simple, triptyque 3 panneaux, motif dense) passées de bout en bout avec un vrai fournisseur, et un fichier ouvert dans le logiciel atelier si disponible.

6.3 Mise à jour de `README.md`, `ROADMAP.md`, `PLAN_EXECUTION.md`. Écrire dans `docs/verification/` la liste de ce qui a été et n'a pas été vérifié.

---

## 5. Garde-fous pour Codex

- **Ne pas toucher** aux solveurs, au maillage ni aux conventions mécaniques (`mechanical*.py`, `solver*.py`, `mesh_worker.py`). Aucun calcul Docker coûteux sans demande explicite.
- **Ne jamais affirmer** « conforme », « qualifié » ou « accepté par Oxymax ». Les seuils atelier restent « provisoires » tant que le profil n'est pas confirmé.
- **Ne rien déformer en silence** : proportions, polarité et recadrages sont visibles et enregistrés.
- **Rétrocompatibilité** : les projets et ZIP existants (schéma v1) doivent rester lisibles.
- **Secrets** : aucune clé dans un fichier de projet, un ZIP, un journal, un test ou un commit.
- **Commits petits et thématiques**, sans `[skip ci]` sur les changements de code. Un lot = une série de commits, la suite de tests verte à chaque fin de lot.
- **Commandes de contrôle** avant chaque fin de lot :
  - `.venv/bin/python -m pytest -q -m 'not mesh and not docker and not campaign'`
  - `npm --prefix desktop test`
  - `npm --prefix desktop run build`
  - TypeScript est déjà vérifié par `npm run build` ; utiliser `tsc --noEmit` séparément pour isoler une erreur si nécessaire.
- **Langue de l'interface** : français, tutoiement exclu, libellés courts. Unités toujours visibles (mm, MPa, kg).

---

## 6. Hypothèses retenues et décisions différées

L’accord sur l’ajustement du plan permet de retenir les hypothèses de travail suivantes. Elles ne constituent pas un choix de fournisseur payant ni une instruction d’envoyer des fichiers.

| Sujet | Base de planification | Décision encore nécessaire | Lot concerné |
|---|---|---|---|
| Images | Fournisseur factice déterministe et import externe d’abord | Fournisseur réel, modèle exact, budget maximal et gestion de clé avant tout appel payant | 2 |
| Oxymax | Préparation du paquet et transmission manuelle déclarée | Canal, coordonnées et contraintes DXF réelles avant tout connecteur ou envoi automatisé | 5 |
| Auteur | Un utilisateur local ; option de second relecteur désactivée par défaut | Activer la politique si souhaité ; identité authentifiée hors périmètre | 1 et 4 |
| Mécanique | Informative ; aucune pièce périmée présentée comme actuelle | Exigence structurelle spécifique à définir dans un autre domaine de qualification | 1 et 5 |
| Pliage | Fiche préparatoire obligatoire si un pli est déclaré | Données matière/outillage réelles restent à obtenir pour évaluer le pliage | 1 et 5 |
| Refactor | Formatage isolé puis extractions progressives de `main.tsx` | Aucune décision métier supplémentaire requise | 0 |

## 7. Charge et premier jalon

L’ancienne enveloppe de 19,5–29 jours était une estimation globale. Elle est remplacée par la somme des tâches du [plan détaillé IA et effort](PLAN_IA_EFFORT_CODEX_2026-10-06.md), incluant reconstruction native, tests d’interruption, migration par famille de paquet et revue des extractions React. Ce plan distingue charge de développement assisté, revue produit/atelier, réserve, consommation IA et temps d’attente externe.

Premier jalon : baseline native reproductible, puis une tranche verticale **image importée ou factice → vectorisation → revue découpe → correction → nouvelle revue → dossier approuvé → ZIP préparé et relu**. Il dépend de sous-tâches des lots 0 à 6 ; afficher des boutons de validation sans contrat backend ou sans relecture du paquet ne suffit pas. Le fournisseur réel et le connecteur Oxymax peuvent être ajoutés ensuite selon les décisions ci-dessus.
