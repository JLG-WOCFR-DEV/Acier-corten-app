# Roadmap d’amélioration pour Codex — 16 octobre 2026

Document d’exécution destiné à Codex. Il complète la [roadmap du 14 octobre](ROADMAP_2026-10-14.md), qui garde l’ordre des phases, les jalons et les décisions D1–D4. Il ajoute ce que la recette native du 16 octobre a révélé, détaille chaque tâche jusqu’au fichier et au critère d’acceptation, et fixe la façon de travailler dans un dépôt partagé avec d’autres agents.

Le statut de chaque tâche vit dans le [registre](ROADMAP_IA_EFFORT_2026-10-10.tasks.json) et dans l’[état du registre](ETAT_REGISTRE.md) généré. Ce document ne porte aucun statut : il décrit le travail.

---

## 0. À lire avant toute action

### 0.1 Interdits absolus (consignes de l’utilisateur)

1. **Ne jamais dépenser d’argent.** Aucun service payant, aucun abonnement, aucune clé d’API facturée, aucun achat.
2. **Ne pas créer de GitHub Actions.** Ni nouveau workflow, ni nouveau job, ni nouvelle matrice dans `.github/workflows/`. Les minutes sont payantes. Tout nouveau contrôle s’exécute **localement** via un script de `scripts/` ou de `desktop/package.json`. Ajouter une étape à un job existant demande l’accord explicite de l’utilisateur.
3. **Ne rien commander sur internet, ne pas utiliser la boîte mail ni les réseaux sociaux de l’utilisateur.** La « transmission » du dossier atelier reste une déclaration locale ; aucun envoi réel.
4. **Répondre en français** à l’utilisateur. Le code, les identifiants et les messages de commit restent en anglais, comme l’historique.
5. **Pas de `git push` sans accord.** Chaque push déclenche la CI existante. Demander avant, et regrouper les commits pour un seul push.

### 0.2 Règles de conduite (rappel de la roadmap du 14 octobre)

- Rien n’est `verified` sans commit poussé, CI verte et preuve liée.
- Au plus **2 tâches** à l’état `implemented` en même temps. Au-delà, la tâche suivante est une recette.
- Le périmètre d’intégrité (journal, reçus, révocations, récupérations) est **gelé** : on raccorde, on n’invente pas de nouveau protocole.
- Une preuve = un `README.md` dans `docs/verification/<tâche>-<date>/`, captures compressées, budget ~1 Mo.
- Chaque tâche consigne `actual_hours` et `sessions` dans le registre, puis `python scripts/registry_status.py` régénère `ETAT_REGISTRE.md`. Ne jamais éditer `ETAT_REGISTRE.md` à la main.

### 0.3 Dépôt partagé avec d’autres agents

Le 16 octobre, deux chantiers non commités cohabitent dans l’arbre de travail :

| Chantier | Fichiers propres | Fichiers partagés |
|---|---|---|
| **A. Placement SVG, dossier automatique, aperçu 3D** (session Claude) | `PlatesPreview3D.tsx`, `platesPreview.ts`, `platesPreview.css`, `projectsFolder.ts`, `tests/platesPreview.test.mjs`, `import_framing.py`, `cli.py`, `projects.py`, `tests/test_import_framing.py`, contrats `framing.ts` / `project.ts` / `sourceImport.ts`, `importFraming.ts`, `importFraming.css`, fixtures d’import | `App.tsx`, `WorkbenchPreview.tsx`, `workbench.css`, `ActionIcon.tsx`, `ImportFramingDialog.tsx`, `desktopService.ts`, `vite.config.ts`, `check-bundle-budget.mjs`, `check-service-boundaries.mjs`, `format.mjs`, `actionableError.ts` |
| **B. Lint oxlint + `@shadcn/lint`, refonte des boutons et styles** (autre agent) | `.oxlintrc.json`, `package.json`, `package-lock.json`, `components/ui/button.tsx`, `components/ui/dropdown-menu.tsx`, `theme/*.css`, `style.css`, `view3d.css`, `motifGallery.css`, `actionIcon.css`, `probe/shadcn.css`, `LibraryView.tsx`, `tests/actionIcons.browser.mjs`, autres CSS | Mêmes fichiers partagés que A |

Règles :

- **Avant de commencer**, lancer `git status --short` et `git diff --stat`. Si des fichiers changent pendant que vous travaillez sans que vous les ayez touchés, un autre agent est actif : ne pas les reformater, ne pas les annuler, ne pas les inclure dans vos commits.
- Ne jamais lancer `git checkout -- <fichier>`, `git restore`, `git stash` sans `--keep-index` ciblé, `git reset --hard` ou `git clean` sur un fichier que vous n’avez pas écrit.
- `npm ci` réinstalle `node_modules` selon `package-lock.json` : ne pas le lancer tant que le chantier B n’est pas commité, sauf demande de l’utilisateur.
- Le reçu de build (`oxypanel.desktop_build record`) échoue si une source change pendant la construction. C’est le signe d’une écriture concurrente : relancer la séquence, ne pas contourner la vérification.

---

## 1. État mesuré au 16 octobre

| Mesure | Valeur | Commentaire |
|---|---|---|
| Branche | `codex/professional-workbench`, 1 commit local non poussé (`86abb42`) | Vérification de S0.01 et S0.03 |
| Registre | 32 vérifiées, 10 livrées en attente de recette native, 26 à faire | Prochaine tâche du registre : F1.01 |
| Recette F1.01 | Démarrée le 16 octobre, **première ligne KO** (U2.06 dialogues) | Corrections du chantier A en attente de nouvelle observation |
| Tests Python rapides | 1 663 passés, 1 ignoré, **13 min 48 s** en local (12 cœurs, séquentiel) | `pytest-xdist` absent du `.venv` |
| Tests Node | 427 passés, ~90 s, `--test-concurrency=1` | |
| `App.tsx` | **2 280 lignes, 55 `useState`, 10 `useEffect`** | Cible T3.01 < 600 lignes |
| Autres gros fichiers | `Plate3D.tsx` 1 289, `workbench.css` 1 389, `style.css` 1 277, `variant_study.py` 1 143 | |
| Bundle JS | 1 762,9 Kio pour un budget de 1 850 | `probe-*.js` et `probe-*.css` encore livrés dans `dist/` |
| Lint Python | Ruff sur une **liste explicite** de fichiers (`scripts/lint-python.sh`) | Tout fichier oublié échappe au lint |
| Prettier | Liste explicite dans `desktop/scripts/format.mjs` | Même défaut |
| Binaire natif | `54fedd6a…dcdb`, reçu cohérent (252 entrées) | Construit sans `npm ci` (voir 0.3) |

### Constats de la recette du 16 octobre (Omarchy / Hyprland, portail de fichiers `flea`)

| Réf. | Constat | Traitement |
|---|---|---|
| R16-1 | L’import demandait un dossier parent ; le sélecteur du portail `flea` ne permet pas de créer un dossier. | Corrigé dans le chantier A : création automatique dans `~/Documents/Acier Corten/`, dossier modifiable dans Outils. À observer en natif. |
| R16-2 | Un SVG carré était refusé sur une plaque 900 × 1 800 mm (« Rapport largeur/hauteur différent »). | Corrigé : mode de cadrage `place` pour les SVG. À observer. |
| R16-3 | Impossible de placer et mettre à l’échelle le motif sur la plaque « comme InDesign ou Illustrator ». | Corrigé : glisser, poignées, Ajuster / Remplir / Centrer, cotes en mm, clavier. À observer. |
| R16-4 | Demande : aperçu 3D permanent des plaques selon la configuration. | Livré : `PlatesPreview3D` dans l’établi et le dialogue de placement. À observer. |
| R16-5 | `baseten-icon.svg` refusé : « Contour auto-intersecté ou de surface nulle. » | Défaut du fichier (pointe en fin de tracé). Le message ne dit ni quel contour ni quoi faire : tâche I4.01. |

---

## 2. Ordre d’exécution

```mermaid
flowchart LR
  C0[C0 Remettre l'arbre au propre] --> F1[F1.01 Recette native reprise]
  F1 --> F2[F1.02 Corrections]
  F2 --> I4[I4 Import et placement robustes]
  F2 --> P2[P2 Parcours visible]
  I4 --> U26[U2.06 Session utilisateur]
  P2 --> U26
  U26 --> P26[P2.06 Blocages U2.06]
  P26 --> T[T Qualité, tests, performances]
  T --> V[V Valeur devis]
  V --> G[G Génération, bloquée par D1]
```

Un seul agent actif par défaut. Les tâches marquées « parallélisable » peuvent être confiées à un second agent **dans un worktree séparé** (`git worktree add`), jamais dans le même arbre.

| Ordre | Lot | Charge estimée | Porte de sortie |
|---|---|---|---|
| 1 | C0 Remettre l’arbre au propre | 3–6 h | Arbre propre, commits séparés, accord de push |
| 2 | F Recette native et corrections | 10–18 h | 10 tâches A4/D5 `verified` |
| 3 | I4 Import et placement robustes | 14–24 h | Import SVG/PNG sans impasse |
| 4 | P Parcours visible | 21–37 h | M1 |
| 5 | T Qualité, tests, performances | 40–68 h | M2 |
| 6 | V Valeur devis | 8–14 h | MV |
| 7 | G Génération | 30–48 h | M3, **bloqué par D1** |

Charges avant réserve de 25 %. Réestimer à la fin de chaque lot avec les `actual_hours` réels.

---

## 3. Lot C0 — Remettre l’arbre au propre (immédiat)

### C0.01 — Commiter le chantier A en commits autonomes · SM · 2–3 h

**Pourquoi.** Le placement SVG, le dossier automatique et l’aperçu 3D représentent ~1 500 lignes hors git. Ils sont mélangés au chantier B dans onze fichiers partagés.

**Préalable.** L’utilisateur a demandé d’attendre la fin de sa recette et du chantier B. Ne pas commencer C0.01 avant son feu vert.

**Étapes.**

1. Vérifier que le chantier B est commité (ou explicitement abandonné par l’utilisateur). Sinon, s’arrêter et demander.
2. Découper en trois commits, chacun compilable et testé seul :
   - `Store new projects in the Documents folder without a parent dialog` : `projectsFolder.ts`, `desktopService.ts` (driver `documentsDir`), `check-service-boundaries.mjs` (`@tauri-apps/api/path`), hunks de `App.tsx` liés à `create()`, `chooseProjectsFolder`, `resetProjectsFolder` et au groupe « Nouveaux projets ».
   - `Place SVG motifs freely on the plate, as cut-out or metal` : `import_framing.py`, `cli.py`, `projects.py`, `tests/test_import_framing.py`, fixtures et tests d’import, contrats `framing.ts` / `project.ts` / `sourceImport.ts`, `importFraming.ts`, `importFraming.css`, `ImportFramingDialog.tsx`, `actionableError.ts`, icônes `move` / `fill` / `fit` d’`ActionIcon.tsx`, hunks `framingInput` / `framingAvailable` d’`App.tsx`.
   - `Show a live 3D preview of the plates beside the drawing` : `PlatesPreview3D.tsx`, `platesPreview.ts`, `platesPreview.css`, `tests/platesPreview.test.mjs`, `WorkbenchPreview.tsx`, règles `.drawing-and-overview` / `.plates-overview` de `workbench.css`, `vite.config.ts`, `check-bundle-budget.mjs`, hunks `platesConfig` / `platesMotif` d’`App.tsx`.
3. Pour chaque commit, utiliser `git add -p` sur les fichiers partagés, puis vérifier dans un worktree propre :
   ```bash
   git worktree add /tmp/ac-check HEAD && cd /tmp/ac-check/desktop
   npm ci && npx tsc --noEmit -p . && npm test && npm run check:services && npm run build && npm run check:bundle
   cd .. && python -m pytest -q tests/test_import_framing.py tests/test_source_import.py tests/test_projects.py
   ```
   Supprimer le worktree ensuite (`git worktree remove /tmp/ac-check`).
4. Mettre à jour `format.mjs` et `lint-python.sh` si un fichier nouveau manque.

**Acceptation.** Trois commits dont chacun passe `tsc`, `npm test`, `check:services`, `check:bundle` et les tests Python d’import. `git diff` résiduel ne contient plus que le chantier B (ou rien).

**Pièges.** `App.tsx` mélange les trois commits et le chantier B : relire chaque hunk. `ImportFramingDialog.tsx` utilise `IconButton`, dont la signature change dans le chantier B (`className` supprimé, `size="icon"`, `data-compact-action`).

### C0.02 — Mettre `importFraming.css` et `platesPreview.css` aux règles du chantier B · LM · 1–2 h

**Pourquoi.** Le chantier B introduit `shadcn/no-raw-colors`, `no-arbitrary-values` et `no-inline-styles`. Le chantier A contient cinq couleurs hexadécimales brutes dans `importFraming.css` (`.framing-plate`, `.framing-metal`, `.framing-gap`, `.framing-selection`, `.framing-handle`) et cinq dans `platesPreview.css`. Le seul style en ligne (`--delta-mask` dans `WorkbenchPreview.tsx`, ligne ~332) est antérieur au chantier A.

**Étapes.**

1. Après commit du chantier B, lancer `npm run lint` dans `desktop/`.
2. Remplacer chaque couleur brute par un jeton de `theme/tokens.css` ; créer les jetons manquants (`--plate-metal`, `--plate-gap`, `--selection`) dans ce fichier plutôt qu’en dur.
3. Pour les attributs SVG (`fill`, `stroke`), utiliser une classe CSS. Le masque `--delta-mask` doit rester dynamique : s’il est refusé par `no-inline-styles`, documenter l’exception dans `.oxlintrc.json` (`overrides`) plutôt que de le contourner.
4. `PlatesPreview3D.tsx` utilise la couleur `#8b4a26` pour le matériau three.js : elle est hors DOM, donc légitime, mais la lire depuis le jeton CSS (`getComputedStyle(document.documentElement).getPropertyValue('--corten')`) garde une seule source.

**Acceptation.** `npm run lint` sans erreur ; rendu identique (capture avant/après du dialogue de placement et de l’aperçu 3D).

### C0.03 — Pousser après accord · SM · 0,5 h

1. Demander l’accord de l’utilisateur.
2. `git push`, puis suivre la CI existante avec `gh run watch`.
3. Si un job échoue, corriger localement et pousser un seul correctif.
4. Passer S0.01/S0.03 et les commits C0 dans le registre ; régénérer l’état.

**Acceptation.** Les sept jobs existants sont verts sur le commit poussé.

---

## 4. Lot F — Recette native et corrections

### F1.01 — Reprendre la recette native sur le nouveau build · SH · 6–10 h (dont présence utilisateur)

**Pourquoi.** Dix tâches (A4.03–A4.07, D5.01–D5.05) attendent leur porte native ; la ligne U2.06 a été KO le 16 octobre.

**Étapes.**

1. Reconstruire (`bash scripts/build-desktop.sh`, ou la séquence sans `npm ci` si le chantier B n’est pas commité) et relever l’empreinte du binaire et du reçu dans `docs/verification/recette-f101-2026-10-14/README.md`.
2. Ajouter au tableau de recette les lignes suivantes, avant A4.03 :

| Référence | Action | Résultat attendu |
|---|---|---|
| R16-1 | Importer un SVG depuis l’écran Projets. | Aucun dialogue de dossier ; projet créé dans `~/Documents/Acier Corten/<motif> <date>` ; chemin visible. |
| R16-1b | Outils › Nouveaux projets › Choisir un dossier, puis réimporter ; puis Revenir au dossier par défaut. | Le nouveau dossier est utilisé, conservé après redémarrage ; le retour au défaut fonctionne. |
| R16-2 | Importer un SVG carré sur une plaque 900 × 1 800 mm. | Le dialogue « Placer le motif sur la plaque » s’ouvre ; aucun refus de proportions. |
| R16-3 | Glisser le motif, tirer une poignée d’angle, utiliser Ajuster, Remplir, Centrer, saisir X/Y et la largeur, flèches et +/−. | Le motif suit la souris ; les proportions sont gardées ; les cotes en mm correspondent au rendu ; motif hors plaque refusé avec « Motif hors de la plaque ». |
| R16-3b | Basculer « Évider le motif » / « Garder le motif en métal », confirmer, puis Analyser. | Surface ajourée cohérente avec le choix (vérifier le pourcentage). |
| R16-4 | Modifier largeur, hauteur, nombre de panneaux et écart dans l’établi. | L’aperçu 3D suit sans saccade ; Masquer / Afficher fonctionne et est mémorisé. |
| R16-4b | Ouvrir un projet de 3 panneaux analysés. | L’aperçu montre les panneaux analysés, pas la source brute. |

3. Dérouler ensuite A4.03 → HDPI comme prévu. Pour chaque ligne : résultat, capture, message exact, étapes de reproduction.

**Acceptation.** Chaque ligne a un « Observé » daté. Un cas non rencontré reste « À faire » ; jamais de succès présumé.

### F1.02 — Corriger les défauts de la recette · SH · 4–8 h

**Étapes.** Un commit par défaut, titré par sa référence (`Fix R16-3: …`). Pour chaque correction : test automatique qui échouait avant, nouvelle observation native de la ligne touchée, mise à jour de la colonne « Observé ».

**Acceptation.** Toutes les lignes KO repassées OK ou converties en tâche du registre avec justification. Les dix tâches passent à `verified` après push et CI verte.

---

## 5. Lot I4 — Import et placement robustes (nouveau)

Ce lot traite les impasses d’import constatées le 16 octobre. Il passe avant U2.06 : la session utilisateur doit tester un import qui ne bloque pas.

### I4.01 — Expliquer et proposer de réparer un contour auto-intersecté · SH · 4–6 h

**Constat.** `src/oxypanel/geometry.py:28` lève `InputError("Contour auto-intersecté ou de surface nulle.")`. L’utilisateur ne sait ni quel contour est fautif ni comment réparer.

**Étapes.**

1. Backend : quand un polygone est invalide, produire un diagnostic structuré : index du contour, point d’intersection (`shapely.validation.explain_validity`), boîte englobante en unités source et en mm.
2. Calculer une réparation candidate avec `shapely.make_valid` (puis ne garder que les `Polygon`/`MultiPolygon`), et sa différence de surface en mm² et en %.
3. Nouvelle erreur `svg_self_intersection` avec ces données ; ne **jamais** appliquer la réparation sans accord. Ajouter l’opération au contrat du worker (`check:operations` doit passer) et l’inscrire au journal comme les autres corrections, sans nouveau protocole.
4. Front : `actionableError.ts` → titre « Contour qui se recoupe », étape suivante « Réparez automatiquement ou corrigez le fichier (Inkscape : Chemin › Union) ». Dans l’aperçu d’import, surligner le point fautif et proposer « Réparer (surface −0,4 %) ».
5. Si la variation de surface dépasse 2 %, afficher l’avant/après et demander une confirmation explicite.

**Tests.** Fixture SVG « nœud papillon » et fixture « pointe de fin de tracé » (reproduire `baseten-icon.svg` sans le copier) ; test de contrat Effect ; test que la réparation refusée laisse le projet inchangé.

**Acceptation.** `baseten-icon.svg` s’importe après « Réparer » ; le message désigne le contour ; aucune réparation silencieuse.

### I4.02 — Compléter le placement façon logiciel de mise en page · SM · 4–7 h

**État.** `ImportFramingDialog.tsx` gère glisser, poignées d’angle, Ajuster / Remplir / Centrer, X/Y/largeur. Il manque :

1. **Magnétisme** sur les bords, le centre et les axes de la plaque (seuil 2 mm à l’écran converti selon le zoom), désactivable avec Alt. Guides visibles pendant le glisser.
2. **Hauteur éditable** avec verrou de proportions (activé par défaut). Déverrouiller autorise une déformation : afficher alors un avertissement « Motif déformé ».
3. **Rotation par pas de 90°** et **miroir horizontal/vertical**. Backend : étendre `Framing` avec `rotation` ∈ {0, 90, 180, 270} et `mirror` ∈ {none, x, y}, sérialisés dans `asdict(Framing)` avec valeurs par défaut pour que les anciens hachages d’intégrité restent valides. Mettre à jour `mapping()` (matrice affine complète) et le contrôle miroir dans `sourceImport.ts`.
4. **Annuler / Rétablir** dans le dialogue (Ctrl+Z / Ctrl+Maj+Z), pile locale effacée à la fermeture.
5. **Alignements prédéfinis** : neuf points (coins, milieux, centre) en un clic.
6. **Marges de sécurité** : afficher en pointillé une bordure de sécurité. Aucun réglage dédié n’existe : partir du seuil de ligament (`settings.ligament_alert_mm`, déjà utilisé comme bordure par `patterns.py`) et le rendre réglable si l’utilisateur le demande. Avertir si le motif empiète sur la bordure en mode « Garder en métal ».

**Tests.** Unitaires sur `importFraming.ts` (magnétisme, rotation, miroir, pile d’annulation) ; fixtures Python des matrices rotées et miroir comparées au front ; test que les anciennes options sans `rotation` se valident encore.

**Acceptation.** Les six fonctions marchent au clavier et à la souris ; un projet créé avant I4.02 se rouvre sans erreur d’intégrité.

### I4.03 — Fiabiliser l’aperçu 3D · SH · 3–5 h

**État.** `PlatesPreview3D.tsx` crée un `WebGLRenderer` par instance, deux plans par panneau, une alphaMap issue d’un canvas. `motifKey` identifie une image par longueur et extrait de l’URL, ce qui peut confondre deux images.

**Étapes.**

1. Remplacer `motifKey` par une empreinte fiable et bon marché : hachage FNV-1a des données de l’URL, calculé une fois par image et mis en cache dans une `WeakMap` ou par chaîne.
2. Plafonner la taille de la texture (2 048 px sur le grand côté) et la réutiliser entre panneaux identiques.
3. Écouter `webglcontextlost` / `webglcontextrestored` : afficher « Aperçu 3D suspendu » puis reconstruire. Libérer géométries, matériaux et textures au démontage (vérifier avec `renderer.info.memory`).
4. Ne rendre qu’à la demande (sur changement de config ou interaction OrbitControls), pas en boucle continue ; suspendre si la vue n’est pas visible (`IntersectionObserver`).
5. Afficher l’épaisseur réelle (extrusion des bords) et la coter dans la légende.
6. Une seule instance du renderer quand le dialogue de placement est ouvert au-dessus de l’établi : masquer celui de l’établi.

**Tests.** Unitaires sur l’empreinte (deux images de même longueur → clés différentes) ; contrôle navigateur qui monte et démonte 20 fois l’aperçu et vérifie `renderer.info.memory.textures` stable.

**Acceptation.** Aucune fuite mesurée ; CPU au repos proche de zéro avec l’aperçu affiché ; rendu correct après perte de contexte simulée (`WEBGL_lose_context`).

### I4.04 — Robustesse du dossier de projets automatique · SM · 2–3 h

**État.** `projectsFolder.ts` construit `~/Documents/Acier Corten/<motif> <date>` ; `documentDir()` peut échouer (pas de dossier Documents, XDG mal configuré).

**Étapes.**

1. Si `documentDir()` échoue : repli sur le dossier personnel, `~/Acier Corten`, avec un message d’information unique.
2. Si le dossier parent n’est pas inscriptible : erreur actionnable `projects_folder_unwritable` qui propose « Choisir un autre dossier ».
3. Collision de nom (deux imports dans la même seconde) : suffixe ` (2)`, ` (3)`… côté backend, de façon atomique.
4. Afficher le chemin du projet dans l’en-tête de l’établi, avec « Copier le chemin ». Aucun plugin d’ouverture de dossier n’est installé (`@tauri-apps/plugin-opener` absent) : un bouton « Ouvrir le dossier » demande d’ajouter cette dépendance gratuite, avec l’accord de l’utilisateur et une permission Tauri limitée au dossier de projets.
5. Préférence `oxypanel.projectsFolder` : valider au chargement que le dossier existe encore ; sinon revenir au défaut en le signalant.

**Tests.** Unitaires `projectName` / `newProjectPath` (caractères interdits, noms très longs tronqués à 80 caractères, noms vides) ; test Python de collision.

**Acceptation.** Aucun cas ne laisse l’utilisateur sans projet créé ni sans explication.

### I4.05 — Gros SVG et sources lourdes · SM · 1–3 h

**État.** `projects.py` n’intègre l’aperçu SVG en base64 que sous `MAX_SVG_PREVIEW_BYTES = 2 Mio`. Au-delà, le dialogue de placement n’a pas d’image.

**Étapes.** Au-delà du seuil, produire côté worker une vignette raster (PNG 1 024 px) à partir de la géométrie lue, et l’utiliser pour le placement. Afficher « Aperçu simplifié (fichier volumineux) ».

**Acceptation.** Un SVG de 10 Mo se place ; le snapshot reste sous 1 Mo.

---

## 6. Lot P — Parcours visible (tâches existantes, détaillées)

### P2.01 — Distinguer Motif et Découpe · SM · 4–6 h

- **Motif** : aperçu du motif placé (réutiliser `PlatesPreview3D` en grand), dimensions, nombre de panneaux, écart, épaisseur, « Garder » / « Changer de motif » / « Replacer sur la plaque » (rouvre `ImportFramingDialog`).
- **Découpe** : `DrawingCanvas`, `DrawingToolbar`, points à examiner, corrections. Aucun outil de dessin dans Motif.
- Fichiers : `views/WorkbenchPreview.tsx`, `App.tsx` (état d’étape), `workbench.css`.
- Acceptation : capture des deux étapes ; test de transition « Motif → Découpe → Motif » sans perte de saisie ; `actionIcons.browser.mjs` passe.

### P2.02 — Réduire la navigation · SM · 2–4 h

- Fusionner « Avancé », « Paramètres » et « Outils » dans un seul menu (`dropdown-menu.tsx`), groupes : Projet, Nouveaux projets, Affichage, Diagnostic.
- Une seule action principale par étape dans l’en-tête : Motif → « Analyser », Découpe → « Préparer le dossier », Dossier → « Télécharger ».
- Acceptation : au plus deux niveaux de navigation ; tous les anciens points d’entrée restent atteignables au clavier.

### P2.03 — Démonstration utile · SM · 3–5 h

- Remplacer le carré plein de 100 × 100 mm par un motif réel à deux îlots et un passage étroit (s’appuyer sur `examples/04-island.svg`).
- Aperçu navigateur : projet de démonstration éditable en mémoire (fixture worker), import simulé avec un SVG embarqué pour montrer le placement.
- Acceptation : en 30 s, la démo montre un îlot détecté, une liaison proposée et l’aperçu 3D.

### P2.04 — Libellés cibles · LM · 1–2 h

- « Aperçu 3D » sur une géométrie, « Résultats 3D » après calcul ; supprimer « 3D · masse & contraintes ».
- Nom de projet sans épaisseur ; épaisseur dans les propriétés.
- Passe de jargon : « Révision conservée », « Contours vérifiés », « Contenu et revues », « Enregistrer une version ».
- Acceptation : `rg` sur les anciens libellés ne trouve plus rien dans `desktop/src`.

### U2.06 — Session utilisateur · SM · 3–5 h + 1–2 h utilisateur

- **Date à fixer par l’utilisateur (D3).** Ne pas la planifier soi-même.
- Préparer : motif simple, motif à îlots, triptyque, un SVG aux proportions différentes de la plaque, un PNG. Grille de relevé : temps par étape, hésitations, erreurs, verbatim.
- Acceptation : compte rendu daté, liste des blocages convertie en P2.06.

### P2.05 — Mode « seul » · SH · 4–7 h · bloqué par D4

- Une validation explicite couvre découpe et dossier ; seconde relecture en option d’équipe dans le profil atelier.
- Backend identique : mêmes contrôles, mêmes révocations ; seule la règle « autre identité » devient optionnelle.
- Acceptation : un artisan seul obtient le PDF en une validation ; activer l’option d’équipe rétablit les deux revues ; tests d’invalidation inchangés et verts.

### P2.06 — Blocages de U2.06 et checklist cliquable · SM · 4–8 h

- Chaque élément de « Avant la transmission » devient un lien qui ouvre l’étape et met le focus sur le champ concerné.
- Corriger les blocages relevés, un commit par blocage.

---

## 7. Lot T — Qualité, tests, performances

### T3.04 — Accélérer la suite Python locale · SM · 2–4 h · **à faire en premier dans ce lot**

**Constat.** 1 663 tests en 13 min 48 s, en séquentiel sur 12 cœurs. Chaque cycle de vérification coûte un quart d’heure.

**Étapes.**

1. Mesurer : `python -m pytest -q -m 'not mesh and not docker and not campaign' --durations=40` et consigner les 40 tests les plus lents dans la preuve.
2. Ajouter `pytest-xdist` aux dépendances de test (`pyproject.toml`, `requirements.lock`) ; c’est un paquet gratuit de PyPI.
3. Rendre les tests indépendants du parallélisme : chemins temporaires via `tmp_path`, aucun fichier écrit dans le dépôt, aucun port fixe, aucun état global partagé. Corriger ceux qui échouent sous `-n auto`.
4. Mettre en cache les fixtures coûteuses (`scope="session"`) quand elles sont en lecture seule.
5. Script local `scripts/test-fast.sh` : `pytest -n auto -m 'not mesh and not docker and not campaign'`.
6. **Ne pas modifier la CI** sans accord (consigne 0.1). Si l’utilisateur l’accepte, `-n auto` dans le job existant réduit aussi les minutes consommées.

**Acceptation.** Suite rapide < 4 min en local ; deux exécutions consécutives sous `-n auto` vertes ; mêmes nombres de tests qu’en séquentiel.

### Q7.01 — Budgets de performance mesurés · SM · 3–5 h

- Mesurer et consigner : démarrage de l’app jusqu’au premier écran, démarrage du worker par requête (T05), analyse d’un panneau 900 × 1 800 mm, analyse d’un triptyque, ouverture d’un projet, premier rendu 3D, rendu de `PlatesPreview3D`.
- Script `scripts/benchmark_desktop.py` qui produit un JSON ; budgets fixés à la médiane mesurée + 30 %.
- Acceptation : budgets dans le registre ; le script échoue au-delà.

### T3.01 — Découper `App.tsx` · SH · 8–14 h

**Constat.** 2 280 lignes, 55 `useState`, 10 `useEffect`.

**Découpage cible** (un commit par domaine, tests de transitions à chaque étape) :

| Module | Contenu actuel d’`App.tsx` à déplacer | Forme |
|---|---|---|
| `state/journey.ts` | étape courante, projet ouvert, bibliothèque, navigation | `useReducer` + tests de transitions purs |
| `state/correction.ts` | corrections en cours, aperçu, annuler/rétablir | `useReducer` |
| `state/scene.ts` | sélection, zoom, outil, vue 3D | `useReducer` |
| `state/dialogs.ts` | ouverture des dialogues (import, cadrage, revues, dossier) | union discriminée d’un seul dialogue ouvert |
| `state/layout.ts` | HDPI, panneaux masqués, aperçu 3D, préférences `localStorage` | hook `usePreference(key, default)` |
| `state/projectCreation.ts` | `create()`, dossier de projets, reprise de création | hook dédié |
| `App.tsx` | composition et routage uniquement | < 600 lignes |

- Garder tous les appels au worker dans les services Effect existants ; aucun import Tauri hors des adaptateurs (`check:boundaries`).
- Acceptation : `App.tsx` < 600 lignes ; 0 régression sur `npm test` et les contrôles navigateur ; tests de transitions par reducer.

### T3.02 — Alléger le bundle · SM · 2–4 h

- Retirer `probe.html` de `rollupOptions.input` en build produit (le garder en `vite dev` ou via une variable `ACIER_CORTEN_PROBE=1`). `dist/` ne doit plus contenir `probe-*`.
- Charger à la demande les dialogues de revue et de dossier (`React.lazy`).
- Analyser `motifProperties` (le runtime React y est tombé) et `metalRendering` ; documenter la répartition dans `check-bundle-budget.mjs`.
- Acceptation : `check:bundle` passe avec un budget total abaissé à la nouvelle mesure + 5 %.

### Q7.02 — Réduire les reconstructions 3D · SH · 5–8 h

- `Plate3D.tsx` (1 289 lignes) reconstruit toute la scène à chaque changement. Mesurer d’abord (Q7.01), puis ne reconstruire que la géométrie touchée ; mutualiser avec `PlatesPreview3D` le chargement de three et les matériaux.
- Acceptation : temps de mise à jour divisé par deux sur le triptyque, mesuré.

### Q7.03 — Alléger snapshots, chargement et stockage · SM · 4–7 h

- Les snapshots portent l’image source en base64 (`original_image`) : la servir à la demande par une opération dédiée plutôt que dans chaque snapshot.
- Mesurer la taille des projets d’exemple avant/après.

### T3.03 — Ruff et Prettier par défaut · LM · 1–3 h

- `scripts/lint-python.sh` : `ruff check src tests scripts desktop/tests` avec une liste `extend-exclude` des fichiers hérités dans `pyproject.toml`, qui ne peut que diminuer.
- `format.mjs` : tous les `src/**/*.{ts,tsx,css}` et `tests/**/*.mjs`, avec une liste d’exclusions héritées (dont `check-bundle-budget.mjs` et les tests navigateur au style compact).
- Test qui échoue si la liste d’exclusions grandit (`tests/test_lint_scope.py`).
- Acceptation : un fichier nouveau est lint et formaté sans être listé.

### Q7.04 — Recette complète native · SH · 6–10 h · Q7.05 — Documenter et fermer les jalons · LL · 3–5 h

Inchangées. Q7.04 rejoue la totalité de F1.01 + R16 sur le build final.

---

## 8. Lot V — Valeur devis

### V1.01 — Estimer coupe, amorçages et matière · SM · 5–8 h

- Données déjà calculées : longueur de contour (m), nombre d’évidements, masse.
- Estimation : longueur de coupe totale, amorçages minimaux (un par contour, signalé comme minorant), masse matière brute et nette, quantité.
- Tarifs saisis par l’utilisateur dans le profil atelier, chacun marqué « À confirmer » ; aucune valeur par défaut chiffrée.
- Acceptation : tests sur trois motifs d’exemple ; libellé « Estimation provisoire, pas un devis ».

### V1.02 — Exposer l’estimation dans le dossier · SM · 3–6 h

- Afficher dans Dossier atelier ; inclure au ZIP comme `estimation.json` + section du PDF, toujours marquée hypothèse.
- Comparer deux variantes d’épaisseur côte à côte.

---

## 9. Lot G — Génération intégrée (bloqué)

G6.01–G6.04 (fournisseur factice, provenance, secrets, tâches Effect) peuvent avancer sans dépense. **G6.05 et G6.07 restent bloquées** : un fournisseur d’images réel implique une clé et des frais, ce que la consigne 0.1 interdit sans décision explicite D1 de l’utilisateur. Ne jamais saisir, demander ou tester une clé payante de sa propre initiative.

---

## 10. Inscription au registre

Ajouter dans `docs/product/ROADMAP_IA_EFFORT_2026-10-10.tasks.json`, champ `tasks`, au format des tâches existantes :

| ID | Phase | Titre | Modèle | Heures | Dépend de | Porte |
|---|---|---|---|---|---|---|
| C0.01 | S | Commiter le placement SVG, le dossier automatique et l’aperçu 3D | SM | 2–3 | — | — |
| C0.02 | S | Aligner les styles du placement sur le lint shadcn | LM | 1–2 | C0.01 | — |
| C0.03 | S | Pousser les commits locaux après accord | SM | 0,5 | C0.02 | `external` (accord utilisateur) |
| I4.01 | P | Expliquer et réparer un contour auto-intersecté | SH | 4–6 | F1.02 | — |
| I4.02 | P | Compléter le placement sur la plaque | SM | 4–7 | F1.02 | `native` |
| I4.03 | P | Fiabiliser l’aperçu 3D des plaques | SH | 3–5 | F1.02 | `native` |
| I4.04 | P | Fiabiliser le dossier de projets automatique | SM | 2–3 | F1.02 | — |
| I4.05 | P | Placer les SVG volumineux | SM | 1–3 | I4.02 | — |
| T3.04 | T | Accélérer la suite Python locale | SM | 2–4 | — | — |

Chaque entrée a `status: "planned"`, `actual_hours: null`, `sessions: null`, `evidence: []`, `delivery` reprenant la première phrase « Pourquoi » de la tâche et `checks` le critère d’acceptation. Puis `python scripts/registry_status.py` et `python -m pytest -q tests/test_registry_status.py`.

---

## 11. Définition de « terminé » (à cocher pour chaque tâche)

- [ ] Test automatique ajouté, qui échouait avant la modification quand c’est un défaut.
- [ ] `cd desktop && npx tsc --noEmit -p . && npm test && npm run check:services && npm run format:check && npm run build && npm run check:bundle`
- [ ] `npm run lint` (une fois le chantier B commité)
- [ ] `bash scripts/lint-python.sh`
- [ ] Tests Python ciblés, puis suite rapide complète avant le commit final du lot.
- [ ] Si l’interface native est touchée : rebuild, empreinte et reçu relevés, observation native datée.
- [ ] Preuve `docs/verification/<tâche>-<date>/README.md` (≤ 1 Mo).
- [ ] Registre mis à jour (`status`, `gate`, `actual_hours`, `sessions`, `evidence`), état régénéré.
- [ ] Commit ne contenant que les fichiers de la tâche ; message en anglais à l’impératif, comme l’historique.
- [ ] Aucun push sans accord ; aucune modification de `.github/workflows/`.

## 12. Commandes de référence

| Besoin | Commande |
|---|---|
| Lancer l’app | `bash scripts/start-desktop.sh` |
| Construire l’app native | `bash scripts/build-desktop.sh` |
| Tests Python rapides | `.venv/bin/python -m pytest -q -m 'not mesh and not docker and not campaign'` |
| Tests Python d’import | `.venv/bin/python -m pytest -q tests/test_import_framing.py tests/test_source_import.py` |
| Tests Node | `cd desktop && npm test` |
| Frontières Effect/Tauri | `cd desktop && npm run check:services` |
| Budget bundle | `cd desktop && npm run build && npm run check:bundle` |
| Lint Python | `bash scripts/lint-python.sh` |
| État du registre | `python scripts/registry_status.py` |

## 13. Risques connus

| Risque | Effet | Parade |
|---|---|---|
| Agents concurrents dans le même arbre | Commits mélangés, reçu de build refusé | Section 0.3 ; worktree séparé pour tout travail parallèle |
| Portail de fichiers `flea` (Hyprland) | Dialogues natifs limités (pas de création de dossier) | Éviter les dialogues de dossier dans le parcours principal ; tester aussi avec le portail GTK |
| Hachages d’intégrité des cadrages | Un champ ajouté à `Framing` sans défaut invalide les anciens projets | Toujours une valeur par défaut ; test de réouverture d’un projet ancien |
| WebGL indisponible dans la WebView | Aperçu 3D vide | Message de repli déjà présent ; tester `WEBKIT_DISABLE_DMABUF_RENDERER=1` |
| Durée de la suite Python | Vérifications sautées par lassitude | T3.04 en tête du lot T |
| Consommation de minutes CI | Coût pour l’utilisateur | Pas de nouveau job ; pushes groupés et après accord |
