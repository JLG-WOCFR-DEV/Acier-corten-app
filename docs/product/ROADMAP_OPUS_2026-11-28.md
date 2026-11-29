# Roadmap de reprise pour Opus — 28 novembre 2026

Document de passation (initialement préparé pour Astra, repris par Claude Opus 5.5) établi après le bilan complet de l’application et le lot de débogage / remise au vert du 28 novembre 2026 (branche `codex/professional-workbench`, sur base de `2ec1a4e` + modifications locales non commitées).

**Règles de conduite rappelées :** réponses en français, code et commits en anglais, **aucun `git push` sans accord de Jérôme**, toute valeur physique ou atelier non confirmée par Oxymax reste explicitement citée comme **provisoire**. Respecter les périmètres gelés ([docs/README.md](../README.md#périmètres-gelés)) sauf incident reproduit ou demande atelier.

---

## 1. Ce qui vient d’être fait le 28 novembre 2026

### Bugs P1/P2 corrigés, optimisations et fonctionnalités structurantes livrées
1. **Course critique d’annulation Rust & liens externes sécurisés ([desktop/src-tauri/src/main.rs](../../desktop/src-tauri/src/main.rs), [desktop/src/services/desktopService.ts](../../desktop/src/services/desktopService.ts), [desktop/src/OxymaxPublished.tsx](../../desktop/src/OxymaxPublished.tsx), [desktop/src/guide/TechnicalGuide.tsx](../../desktop/src/guide/TechnicalGuide.tsx))** *(inclus B3)*
   - `RequestCompletion` possède désormais un garde `armed: bool` : une requête rejetée par `prepare_request()` (ex. `worker_busy` avec un `request_id` en doublon) n’insère plus l’identifiant dans `state.completed` et ne bloque plus l’annulation du processus actif (`rejected_busy_request_does_not_poison_active_cancellation`).
   - `open_report` canonicalise le chemin avant vérification `.html` et récolte le processus `xdg-open`/`open` dans un thread dédié (zéro zombie).
   - Commande Tauri `open_external_url` + service Effect `openExternalUrl` strictement bornés aux URLs `https://` valides (refus de `http:`, `file:`, `javascript:`, caractères de contrôle, espaces ; tests Rust `external_url_allows_only_safe_https_urls` et TS dans [desktop/tests/desktopService.test.mjs](../../desktop/tests/desktopService.test.mjs)), branchés sur les liens externes de `OxymaxPublished` et `TechnicalGuide`.
2. **Traverses horizontales / raidisseurs end-to-end ([src/oxypanel/site_conditions.py](../../src/oxypanel/site_conditions.py), [src/oxypanel/flatness.py](../../src/oxypanel/flatness.py), [src/oxypanel/quotation.py](../../src/oxypanel/quotation.py), [desktop/src/services/contracts/primitives.ts](../../desktop/src/services/contracts/primitives.ts), [desktop/src/siteForm.ts](../../desktop/src/siteForm.ts), [desktop/src/SiteDialog.tsx](../../desktop/src/SiteDialog.tsx), [desktop/src/flatnessDisplay.ts](../../desktop/src/flatnessDisplay.ts))** *(ex-C1)*
   - Bloc optionnel `horizontal_stiffeners` (`count` 1 à 3, `profile` 1 à 120 car., défaut provisoire *« Tube carré 40 × 40 × 3 mm »*, interdit sur `ground_stakes`, rétrocompatible avec les `project.json` existants).
   - Mécanique rapide (`stiffened_beam` dans `flatness.py`) : découpe la hauteur en `count + 1` sous-portées égales, évalue la continuité du métal sur chaque sous-portée, réduit contrainte (÷ 4 avec 1 traverse) et flèche (÷ 16 avec 1 traverse) et documente l’hypothèse provisoire (*liaison sans jeu supposée*).
   - Report automatique dans la fiche de devis JSON et PDF (`quotation.py`), dans le dialogue *Site et pose* (`SiteDialog.tsx`) et dans l’affichage des indicateurs (`flatnessDisplay.ts`). Tests analytiques ajoutés dans [tests/test_flatness.py](../../tests/test_flatness.py), [tests/test_quotation_sheet.py](../../tests/test_quotation_sheet.py) et [desktop/tests/siteForm.test.mjs](../../desktop/tests/siteForm.test.mjs).
3. **Verrouillage et annulation automatique d’un calcul FEM obsolète ([desktop/src/shell/shellModel.ts](../../desktop/src/shell/shellModel.ts), [desktop/src/App.tsx](../../desktop/src/App.tsx), [desktop/src/hooks/useProjectWorker.ts](../../desktop/src/hooks/useProjectWorker.ts))** *(ex-B1)*
   - `calculating` est propagé à `shellModel` : le bouton principal du header et la commande `calculate` de la palette se désactivent pendant un calcul interactif ([desktop/tests/shellModel.test.mjs](../../desktop/tests/shellModel.test.mjs)).
   - Lorsqu’une opération mutante (`configure`, `apply_correction`, `set_import_framing`, `apply_import_candidate`, `undo`, `redo`, `apply_recipe`) réussit alors qu’un calcul FEM interactif tourne, le calcul devenu obsolète est annulé automatiquement avec un message explicite au lieu de consommer Docker jusqu’à `calculation_obsolete` ([desktop/tests/useProjectWorker.test.mjs](../../desktop/tests/useProjectWorker.test.mjs)).
4. **Brief IA relié au profil atelier & alerte de rétrogradation de stock ([src/oxypanel/workshop_profile.py](../../src/oxypanel/workshop_profile.py), [desktop/src/services/contracts/responses.ts](../../desktop/src/services/contracts/responses.ts), [desktop/src/WorkshopProfile.tsx](../../desktop/src/WorkshopProfile.tsx), [desktop/src/cuttingPrompt.ts](../../desktop/src/cuttingPrompt.ts), [desktop/src/CuttingPromptWorkflow.tsx](../../desktop/src/CuttingPromptWorkflow.tsx))** *(ex-B2)*
   - `workshop_profile.save()` renvoie `downgraded_stock_references` lorsqu’une confirmation de stock est ramenée à `quote`, et `WorkshopProfile.tsx` affiche un avis explicite indiquant les références concernées et la marche à suivre.
   - Nouveau bouton **« Appliquer les seuils du profil »** dans `CuttingPromptWorkflow.tsx` (via `applyWorkshopProfileToSpec`, testé dans [desktop/tests/cuttingPrompt.test.mjs](../../desktop/tests/cuttingPrompt.test.mjs)) préremplissant atelier, procédé, matière, ponts, ouvertures, bordures et tolérance en un clic.
5. **Action 1-clic « Épaissir cette zone » sur les zones fines ou coupes rapprochées ([desktop/src/hooks/useProjectActions.ts](../../desktop/src/hooks/useProjectActions.ts), [desktop/src/shell/InspectionPanel.tsx](../../desktop/src/shell/InspectionPanel.tsx), [desktop/src/views/GeometryView.tsx](../../desktop/src/views/GeometryView.tsx))** *(partie 1-clic de D2)*
   - Chaque constat localisé `THIN_METAL` ou `CLOSE_CUTS` propose désormais le bouton direct *« Épaissir cette zone »*, qui pré-calcule le rayon et l’ajout dans le plan, bascule sur l’étape Découpe et ouvre immédiatement l’aperçu réversible `thicken` avant application.
6. **Déblocage définitif des tests navigateur Chromium ([desktop/tests/browserMechanics.test.mjs](../../desktop/tests/browserMechanics.test.mjs), [desktop/tests/importFramingAsync.test.mjs](../../desktop/tests/importFramingAsync.test.mjs))**
   - Profil et `TMPDIR` courts sur `/tmp` si `tmpdir().length > 40` (évite `FATAL: Socket path too long` > 108 octets), détection immédiate de sortie prématurée de Chromium, et rejet de toutes les promesses `pending` sur `ws.onclose` / `ws.onerror`.
7. **Vue 3D et retour sous le budget bundle ([desktop/src/Plate3D.tsx](../../desktop/src/Plate3D.tsx), [desktop/src/view3d/captureCanvas.ts](../../desktop/src/view3d/captureCanvas.ts), [desktop/src/view3d/loadOverlayGroup.ts](../../desktop/src/view3d/loadOverlayGroup.ts), [desktop/scripts/check-bundle-budget.mjs](../../desktop/scripts/check-bundle-budget.mjs))**
   - Basculer *Voir le maillage*, *Référence non déformée* ou *Appuis et charges* ne détruit plus ni ne reconstruit plus la géométrie 3D ou le décor (`useEffect` séparés) ; `.catch(...)` ajouté sur `cachedSolidGeometryAsync`.
   - Chargement différé (`import()`) de `captureCanvas`, `loadOverlayGroup`, `findingSprites` et `AppearancePanel` : **`Plate3D` à 52,2 Kio** (< 56 Kio) et **total JS à 1 977,1 Kio** (< 1 990 Kio).
8. **Moteur Python, IA locale & corrections numériques/UI ([src/oxypanel/geometry.py](../../src/oxypanel/geometry.py), [src/oxypanel/local_generation.py](../../src/oxypanel/local_generation.py), [src/oxypanel/flatness.py](../../src/oxypanel/flatness.py), [src/oxypanel/verdict.py](../../src/oxypanel/verdict.py), [src/oxypanel/desktop_worker.py](../../src/oxypanel/desktop_worker.py), [desktop/src/nonlinearWeight.ts](../../desktop/src/nonlinearWeight.ts), [desktop/src/BrowserMechanics.tsx](../../desktop/src/BrowserMechanics.tsx), [desktop/src/WorkshopStock.tsx](../../desktop/src/WorkshopStock.tsx), [desktop/src/strictJson.ts](../../desktop/src/strictJson.ts))**
   - `_thin_metal` indexe paresseusement le seul anneau touché ; `local_generation._drawing` exclut `protected_zones` de la cible d’ajour et corrige les paramètres JSON en mode `parametric` ([tests/test_local_generation.py](../../tests/test_local_generation.py)) ; `CUT_DENSITY` secondaire porte `window_mm` ; `WORKSHOP_CONFLICT` déclaré dans `verdict.py` ; limite explicite 2 Mio dans `desktop_worker.py` ; boucle sûre dans `nonlinearWeight.ts` ; raccord de courbe d’hystérésis dans `BrowserMechanics.tsx` ; conservation de `to_confirm` ; garde `Number.isFinite` dans `WorkshopStock.tsx`.

**Vérifications passées au vert le 28 novembre 2026 :**
- Rust : `cargo test --quiet` → **29/29**
- Python : `bash scripts/lint-python.sh` (0 erreur) + suites ciblées → **201/201** (+ 250/250 passe 1)
- Frontend : `format:check`, `check:services`, `tsc --noEmit`, `lint`, `vite build`, `check:bundle` (`1 977,1 Kio <= 1 990 Kio`) et `npm --prefix desktop test` → **649/649**

---

## 1 bis. Reprise par Opus — état vérifié le 28 novembre 2026

- Vérification complète relancée : Rust 29/29, format, services, `tsc`, lint, build, budget et **tests frontend 649/649** au vert.
- Python : `test_workshop_exports` (SIGKILL) et `test_local_attachments_preserve_the_raw_vector_and_white_slots` échouent parfois sous charge xdist et passent seuls. `test_dxf_corpus[atelier-frondes]` (340 segments d’arc au lieu de 350) venait du `.venv` passé à Python 3.13 le 25 novembre : sur décision de Jérôme, le `.venv` est recréé en **Python 3.14** avec les versions exactes de `requirements.lock` (ancien environnement conservé dans `.venv.py313`, exclu localement) et le corpus DXF repasse (41/41).
- A1 fait en commits par couche (moteur Python, desktop, bancs d’essai, documentation) : les thèmes sont mêlés dans les mêmes fichiers.
- A2 : Oxlint à 0 avertissement (`textGuards.ts`). A3 : premier lot de 8 modules retirés de `extend-exclude` (141 → 133).
- Actifs `desktop/public/browser-mechanics/` et `browser-nonlinear/` (525 Mo) : hors Git sur décision de Jérôme, ignorés et documentés (reconstruction dans les README `docs/verification/gpt-site-*-2026-11-16/`).
- Essais raster versionnés (PNG ChatGPT d’origine, rapports, comparatif ChatGPT / ComfyUI) ; supprimés car dépassés : `bambou-attaches-locales/` (pont de 3 mm hors spécification, remplacé par `bambou-feuilles-longues/`), `reprise-retouches-2026-11-25/` (remplacé par `retouches-finales-2026-11-25/`) et `uv.lock` (environnement 3.13 abandonné). Champs bruts `.npz` ignorés.
- B4 et B5 faits (voir ci-dessous) : profil atelier schéma 6, traverses sur la planche cotée.

## 2. Livraison des lots A à D

Mise à jour du 29 novembre 2026. Les critères et les descriptions d’origine sont conservés ci-dessous.

| Lot | Livraison |
| --- | --- |
| A3 | Les 21 derniers modules de `src/oxypanel` exclus de Ruff sont contrôlés. Trois commits de sept modules ramènent le compteur de 133 à 112. Les exclusions restantes concernent les scripts et les tests. |
| C3 | Dans l’application native, la fiche d’un motif et les paramètres d’un projet catalogue ouvrent son modèle réduit de référence. Un projet personnel donne accès aux poses CalculiX couchée et dressée. |
| D1 | Les deux panneaux latéraux se replient indépendamment. Les six pastilles du verdict filtrent les détails. La vue 3D regroupe hypothèses, conventions et méthode de lecture. |
| D2 | Les deux extrémités du pont s’aimantent au contour analysé. Sa largeur est visible pendant le tracé. Les zones de métal réservé se dessinent dans les deux sens et restent modifiables en millimètres. |
| D3 | Le dépôt SVG, DXF ou PNG reprend le parcours d’import. L’assistant accepte le SVG ou l’image du presse-papiers. Depuis la bibliothèque ou un projet, le comparateur affiche les deux panneaux, la masse, l’occultation, la flèche estimée au vent et les constats laser. Chaque panneau conserve ses hypothèses d’appui. |
| D4 | La scène impérative est dans `view3d/sceneController.ts`. L’assistant est découpé en trois composants d’étape. Le comparateur utilise les contrôles partagés. La barre d’état suit les événements de maillage, de solveur et de lecture des champs, avec la durée écoulée. |

Vérifications du 29 novembre. Ruff passe sur le moteur. La suite Python rapide compte 2 307 réussites et un test ignoré. Les 22 tests ciblés de comparaison, de calcul interactif et de réutilisation passent également, dont le nouveau cas de comparaison géométrique. Rust passe 30/30. Formatage, contrats de services, types, lint, compilation et budget frontal passent. Le JavaScript livré pèse 1 984,6 Kio pour un plafond de 1 990 Kio.

Dans la campagne frontale sous charge, le test du poids propre sans WebGL a atteint son délai de 180 secondes et la triangulation de 6 669 trous a dépassé son plafond de 500 ms. Les deux contrôles ont réussi isolément, en 36 secondes et 337 ms respectivement.

Un calcul CalculiX réel a émis les phases Maillage, Solveur et Champs dans cet ordre. Les parcours d’interface ont été exercés dans Chromium sans fenêtre avec un pont Tauri de test. Le binaire macOS de développement et son reçu ont été construits et vérifiés. Depuis la racine du dépôt, `bash scripts/start-desktop.sh` lance cette version avec le worker Python du projet.



```mermaid
flowchart LR
  A[Lot A · Hygiène Git & CI] --> B[Lot B · Confirmation verdict & planche cotée]
  B --> C[Lot C · Flambement & aperçu poids propre natif]
  B --> D[Lot D · Interface Atelier, dessin souris & design system]
```

### Lot A — Hygiène Git, lint et base propre · 1–2 h · Priorité immédiate

#### A1 — Commiter l’arbre de travail par lots atomiques
- **Contexte :** plus de 100 fichiers modifiés et de nombreux modules non suivis accumulés sur `codex/professional-workbench` (sans push).
- **Faire :** regrouper en commits clairs et vérifiés (sans toucher aux fichiers temporaires ni pousser sans accord) :
  1. Capacités publiques Oxymax + stock atelier v5 (`oxymax_public.*`, `workshop_profile.py`, `WorkshopStock.tsx`, `OxymaxPublished.tsx`, `quotation.py`, `verdict.py`).
  2. Détection des cols internes et densité de coupe (`geometry.py`, `flatness.py`, `test_leaf_neck.py`).
  3. Calcul interactif hors verrou + guide technique (`worker_commands.py`, `useProjectWorker.ts`, `guide/`, `panelFormats.ts`).
  4. Aperçu navigateur poids propre & non linéaire (`BrowserMechanics.tsx`, `nonlinearWeight*`, `selfWeight*`, `SoftwarePlate3D.tsx`, `desktop/public/browser-*`).
  5. Corrections de robustesse, 3D, budget, traverses horizontales, sécurité IPC et ergonomie du 28 novembre (`main.rs`, `Plate3D.tsx`, `view3d/`, `site_conditions.py`, `flatness.py`, `quotation.py`, `SiteDialog.tsx`, `useProjectWorker.ts`, `useProjectActions.ts`, `CuttingPromptWorkflow.tsx`, `WorkshopProfile.tsx`, `desktopService.ts`, etc.).
- **Accepter :** `git status` propre (hors artefacts volontairement non suivis à trier ou ignorer), toutes les suites vertes.

#### A2 — Nettoyer les 9 avertissements Oxlint restants
- **Emplacements :** `variantNameDraft.ts`, `services/browserFiles.ts`, `services/contracts/requests.ts`, `services/contracts/dossierInputs.ts`, `services/contracts/reviewPeople.ts`, `materialCurve.ts` (règles `no-control-regex` intentionnelles à regrouper via une fonction utilitaire `hasControlChars()` partagée) + `no-useless-spread` dans `desktop/src/`.
- **Accepter :** `npm --prefix desktop run lint` affiche **0 warning, 0 error**.

#### A3 — Réduire la dette Ruff (`pyproject.toml`)
- **Faire :** retirer par petits lots (5–10 fichiers à la fois, commit dédié sans changement de comportement) les fichiers de `src/oxypanel/` listés dans `extend-exclude` de [pyproject.toml:100-128](../../pyproject.toml:100-128) et baisser `legacy_count` dans `scripts/lint-python.sh`.
- **Accepter :** `bash scripts/lint-python.sh` passe avec un compteur réduit.

---

### Lot B — Finitions métier & planche cotée · 2–3 h

*B1 à B5 sont terminés.*

#### B4 — Ouvrir un chemin de confirmation complet dans `verdict.py` · **fait le 28 novembre (Opus)**
- Décision de Jérôme : tout rendre confirmable. Schéma 6 du profil atelier : rubriques **Ponts longs** (largeur minimale au-delà d’une longueur, jamais sous le pont minimal en vigueur) et **Ajour global maximal** (%), et mesure de la rubrique **Manutention** (kg par personne). Chacune ne se confirme qu’avec sa mesure.
- Passage explicite au schéma 6 par le bouton « Déclarer les repères du verdict » (`enableReferenceWorkshop`) ou `workshop_profile.upgrade_v6` ; comme au schéma 3, une manutention confirmée sans masse repasse provisoire.
- Un profil entièrement confirmé donne une ligne Découpe « Découpable » sans qualificatif ; une seule règle provisoire le rétablit (`tests/test_workshop_v6.py`). Le verdict global reste qualifié tant que le site et la matière du projet sont seulement déclarés : ce sont des données du projet, pas de l’atelier.

- **Problème :** dans `src/oxypanel/verdict.py:104,169,248`, `long_bridges`, `open_percent` et `handling` forcent la source à `"default"` sans possibilité de confirmation atelier → le verdict global reste bloqué sur *« selon les seuils provisoires »* même si Oxymax confirme toutes les règles.
- **Faire :** permettre de déclarer/confirmer ces repères dans le profil atelier (ou distinguer clairement « Découpe confirmée atelier » vs « Repères indicatifs de planéité/manutention ») sans jamais masquer une hypothèse provisoire.
- **Accepter :** test dans `tests/test_verdict.py` prouvant qu’un profil entièrement confirmé produit un verdict `cutting` sans qualificatif provisoire, et qu’une seule règle provisoire maintient le qualificatif.

#### B5 — Reporter les traverses horizontales sur la planche cotée (`ViewSheet`) et le corpus contrat · **fait le 28 novembre (Opus)**
- `sheetStiffeners()` place les axes aux hauteurs du modèle de poutre rapide (`count + 1` sous-portées égales) ; la planche les trace en tirets sur la face et le dos (repères T1…T3), avec une note donnant les hauteurs depuis le bas et le profil, cité comme provisoire (liaison sans jeu supposée). Export SVG stylé, résumé accessible complété.
- Tests : `desktop/tests/viewSheetStiffeners.test.mjs` (hauteurs et rendu SSR) ; le corpus de contrats configure un site avec une traverse.
- **Contexte :** les traverses horizontales sont désormais modélisées end-to-end (C1 : `site_conditions.py`, `flatness.py`, `quotation.py`, `SiteDialog.tsx`, `flatnessDisplay.ts`).
- **Faire :** dessiner les lignes d’axe en pointillés des traverses (avec leur cote de hauteur et profil provisoire) sur la planche cotée `ViewSheet.tsx` et ajouter un cas `horizontal_stiffeners` dans `desktop/scripts/worker-contract-corpus.py`.
- **Accepter :** test de rendu dans `desktop/tests/viewSheet*.test.mjs` et validation `workerContracts.test.mjs`.

---

### Lot C — Stabilité (flambement) et aperçu poids propre natif · 4–6 h

*C1 à C3 sont terminés.*

#### C2 — Exposer l’étude de flambement (`mechanical-stability`) dans l’UI native · **fait le 28 novembre**
- **Livré.** Depuis Mécanique, une plaque dressée encastrée en pied sous son seul poids propre peut être étudiée à partir du calcul linéaire équilibré sélectionné. Résultats affiche les trois facteurs critiques et permet de sélectionner et tourner chaque déformée normale. Les formes sont normalisées, sur un maillage unique.
- **Vérification.** Le corpus du worker couvre le parcours avec sorties solveur simulées. Sur le Mac, un panneau ajouré de 200 × 300 mm a également été calculé avec CalculiX 2.20 sous Colima et les trois modes ont été affichés dans l’interface.
- **Faire :** ajouter une option « Étude de stabilité (modes de flambement) » dans l’écran Mécanique pour les cas en compression plane, exposer les 3 premiers facteurs critiques et la déformée modale dans `ResultsView` / `Plate3D` avec les mêmes garde-fous de portée.
- **Accepter :** contrat Effect Schema mis à jour (`requests.ts`, `responses.ts`, `worker-contract-corpus.py`) + test d’intégration mocké.

#### C3 — Rendre la simulation rapide « Poids propre » accessible depuis l’atelier natif
- **Problème :** `BrowserMechanics.tsx` (très visuel : 0°/90°, amplification, courbe charge-décharge) n’est accessible qu’en mode navigateur (`!native` dans `App.tsx:513`).
- **Faire :** proposer dans l’atelier natif un bouton *« Aperçu rapide poids propre »* (pour les motifs du catalogue disposant d’une base précalculée, ou en raccourci vers les préréglages CalculiX *plaque couchée / dressée* pour un dessin personnel), en gardant une séparation claire entre modèle réduit et vérification FEM complète.

---

### Lot D — Améliorations d’interface (UI / UX) et confort atelier · 6–9 h

#### D1 — Alléger la lecture principale (mode Atelier vs mode Expert)
- **Constat :** `Plate3D.tsx` empile jusqu’à 6 bandeaux d’informations/avertissements avant le canvas ; l’utilisateur perd la vue plein écran du panneau.
- **Faire :**
  - Maximiser la hauteur utile du canvas 2D/3D (panneaux latéraux repliables).
  - Regrouper les notes de portée/méthode dans un seul tiroir/popover *« Hypothèses & portée »* accessible depuis l’en-tête de la vue 3D.
  - Afficher le verdict 6 critères en barre de pastilles compactes en haut de l’inspecteur (clic → filtre/détail du critère).

#### D2 — Édition directe à la souris sur le plan 2D *(complément du bouton 1-clic déjà livré)*
- **Problème :** les ponts (`GeometryView.tsx:371-409`) et les zones protégées (`CuttingPromptWorkflow.tsx:333-360`) se saisissent encore par coordonnées numériques X/Y.
- **Faire :** outil interactif sur `DrawingCanvas` : cliquer-glisser pour tracer un pont (aimantation aux deux bords, prévisualisation largeur en mm) ou un rectangle de zone protégée.

#### D3 — Glisser-déposer, coller (`Ctrl+V`) et comparateur visuel
- Accepter le glisser-déposer d’un fichier `.svg`, `.dxf` ou `.png` sur la fenêtre principale et le collage direct d’un SVG ou d’une image dans *Décrire un motif*.
- Ajouter un mode **Comparateur côte à côte** accessible dès la bibliothèque/projet (ex. *Motif initial vs renforcé*, *4 mm avec traverse vs 5 mm sans traverse*) résumant les deltas : masse, occultation, flèche max, constats laser.

#### D4 — Découpage maintenable et finition Design System
- Scinder `Plate3D.tsx` (~1 400 lignes) en extrayant la scène Three.js impérative dans `desktop/src/view3d/sceneController.ts` et `CuttingPromptWorkflow.tsx` (~910 lignes) en 3 sous-composants d’étape.
- Remplacer progressivement les contrôles natifs (`button`, `select`, `dialog`) par les primitives déjà installées dans `desktop/src/components/ui/` (Base UI / shadcn) et enrichir `StatusBar.tsx` d’une progression par étape (Maillage → Solveur → Champs) avec durée écoulée.

---

## 3. Commandes de vérification pour Opus

```sh
# 1. Python (lint + suite rapide)
bash scripts/lint-python.sh
bash scripts/test-python.sh

# 2. Rust / Tauri
cargo test --locked --manifest-path desktop/src-tauri/Cargo.toml

# 3. Frontend (format, contrats, types, lint, build, budget, tests)
npm --prefix desktop run format:check
npm --prefix desktop run check:services
(cd desktop && npx tsc --noEmit)  # depuis la racine, npm exec lance tsc sans tsconfig
npm --prefix desktop run lint
npm --prefix desktop run build
npm --prefix desktop run check:bundle
npm --prefix desktop test
```
