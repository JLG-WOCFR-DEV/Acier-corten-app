# Roadmap Codex — 19 octobre 2026 : améliorations suivantes et tests à créer

Document d'exécution destiné à Codex. Il s'appuie sur la [roadmap du 18 octobre](ROADMAP_2026-10-18.md) (lots S et T livrés et intégrés en `1b4b343`, lot O en cours dans une session séparée) et sur l'[audit indépendant](BILAN_APP_2026-10-17.md#8-audit-indépendant-du-18-octobre-fable-51). Il détaille ce qui vient **après** le lot O, et surtout **les tests à créer** : la couverture a reculé à mesure que l'interface a été découpée et que de nouveaux modules métier sont arrivés.

Les interdits et règles de conduite de la [roadmap Codex du 16 octobre](ROADMAP_CODEX_2026-10-16.md#0-à-lire-avant-toute-action) restent en vigueur : pas d'argent dépensé, pas de GitHub Actions, pas d'envoi réel, réponses en français, code et commits en anglais, **pas de `git push` sans accord**, pas de nouveau protocole dans le périmètre journal/reçus/révocations (gelé, voir `docs/README.md`).

---

## 0. Dépôt partagé : ce que Codex ne touche pas tant que le lot O n'est pas intégré

Le lot O (session Opus, arbre de travail séparé) modifie : `src/oxypanel/workshop_profile.py`, `projects.py`, `geometry.py`, `flatness.py`, `cli.py`, `cutting_workflow.py`, `workshop_package.py`, `dossier_*.py`, le nouveau `verdict.py`, `desktop/src/services/contracts/{geometry,workshop,project}.ts`, `WorkshopProfile.tsx`, un nouveau `SiteDialog.tsx`, `shell/InspectionPanel.tsx`, `views/GeometryView.tsx`, `cuttingReadiness.ts`. **Codex ne modifie aucun de ces fichiers** avant que `git log` montre le merge « lot O ». Les lots ci-dessous sont choisis pour ne pas les croiser ; les tests à créer qui les visent (§6.1 D, §6.2 B) attendent ce merge.

Avant chaque séance : `git fetch origin && git log --oneline origin/codex/professional-workbench -5`, `git status --short`. Un fichier qui change sans que Codex l'ait touché appartient à une autre session : ne pas le reformater, ne pas le commiter.

Commandes de vérification (toutes locales) :

```sh
.venv/bin/python -m pytest -q -n auto -m 'not mesh and not docker and not campaign'   # ≈ 3 min
bash scripts/lint-python.sh
npm --prefix desktop test          # ≈ 90 s
npm --prefix desktop run format:check && npm --prefix desktop run lint
npm --prefix desktop run build && npm --prefix desktop run check:bundle
cargo test --manifest-path desktop/src-tauri/Cargo.toml   # ≈ 30 s
```

Les recettes `*.browser.mjs` se lancent dans l'aperçu (`npm --prefix desktop run dev`, ou `.claude/launch.json` → « desktop-preview » sur le port 5180) via leur page `tests/<nom>.fixture.html`.

---

## 1. Ordre d'exécution

```mermaid
flowchart LR
  X1[X1 Tests manquants, métier] --> V[Lot V · constats sur la 3D, aperçu, occultation]
  X2[X2 Tests manquants, interface] --> V
  X1 --> I[Lot I · import tolérant]
  O[Lot O, autre session] --> X3[X3 Tests du verdict et du devis]
  V --> R[Recette native]
  I --> R
  X3 --> R
```

Commencer par **X1 et X2** (tests sans changement de comportement) : ils ne croisent pas le lot O, ils protègent les refontes suivantes et ils font remonter les défauts avant les nouvelles fonctions. Les lots V et I suivent, puis X3 quand le lot O est intégré.

---

## 2. Lot X1 — Tests manquants, côté métier (Python) · 8–12 h

Modules sans aucun test aujourd'hui, et comportements prouvés seulement par des sondes jetables.

### X1.01 — `tests/test_dossier_checklist.py` · 2 h
`dossier_checklist.build` (266 lignes, sans test) : un projet à deux panneaux, revue de découpe acceptée ou non, quantités présentes ou absentes, profil atelier vide ou renseigné → lignes `cutting`, `piece:n`, `material`, états `complete` / `missing` / `invalid`, drapeau `blocking`, action proposée. Cas d'erreur : projet modifié entre deux lectures (`review_context_conflict`).

### X1.02 — `tests/test_creation_receipt_recovery.py` · 2–3 h
577 lignes sans test, chemin de récupération après une création interrompue. Fixtures : reçu complet, reçu tronqué, reçu d'un projet déjà déplacé, deux reçus concurrents. Vérifier qu'aucun fichier utilisateur n'est supprimé et que le journal n'est jamais réécrit (lire les garanties dans le module ; ne pas en inventer).

### X1.03 — `tests/test_report_html.py` · 1 h
`report.write_html` : échappement HTML des noms de projet et des messages de constats (`<`, `&`, guillemets), un panneau rejeté, un panneau avec constats regroupés (`count`, `cluster_bounds_mm`), absence de chemin absolu dans la page.

### X1.04 — `tests/test_review_diagnostics.py`, `tests/test_project_artifacts.py`, `tests/test_solvers.py` · 2 h
Les trois petits modules restants : entrées valides, entrées refusées, et pour `solvers` la résolution des images Docker **sans** lancer Docker (marqueur `docker` réservé aux vrais lancements).

### X1.05 — Corpus de non-régression SVG · 2–3 h
Déplacer en tests ce qui n'existe que dans les sondes du bilan : `tests/corpus/svg/` avec un fichier par cas (Illustrator `<style>`+`class`, Inkscape `namedview`, Figma `<use>`, `mm` sans `viewBox`, `opacity="100%"`, trait fin, `<symbol>` référencé, gradient refusé, XML tronqué) et un test paramétré qui lit chacun avec `read_svg` et compare à une géométrie attendue (`.wkt` voisin) ou à un code de refus. Ajouter `scripts/check_svg_corpus.py` qui régénère les `.wkt` **sur demande explicite** et montre le diff d'aire.

### X1.06 — Corpus de relecture DXF · 1–2 h
Pour chaque motif du catalogue et la démonstration : `write_dxf` avec arcs → `read_dxf` → `compare` ≤ tolérance ; compte des entités `CIRCLE`/`LWPOLYLINE` stable (snapshot JSON versionné, mis à jour volontairement). Un test de performance : 6 669 trous écrits en < 5 s.

### X1.07 — Budgets de performance mesurés (Q7.01) · 1–2 h
`tests/test_performance_budgets.py`, marqueur `budget`, exclu de la suite rapide : `analyze` sur 3 000 et 6 669 trous (< 5 s / < 15 s), `flatness` (< 1 s), `read_svg` du plus gros motif (< 2 s), démarrage du worker préchauffé (< 0,3 s) ; les valeurs sont enregistrées dans `docs/verification/budgets-<date>.json`.

---

## 3. Lot X2 — Tests manquants, côté interface · 10–16 h

Après le découpage d'`App.tsx`, 40 modules de `desktop/src/` n'ont aucun test. Priorité à la logique pure (testable en Node), puis aux recettes navigateur.

### X2.01 — Modèles du shell · 2–3 h
`tests/shellModel.test.mjs`, `tests/workbenchModel.test.mjs`, `tests/workbench.test.mjs` : fonctions pures de `src/shell/*.ts` (dérivation des étapes, de l'action principale, des libellés d'état, des compositions de panneaux). Un cas par transition : sans projet, projet non enregistré, résultats disponibles, mode variantes, fenêtre basse.

### X2.02 — Actions projet · 3–4 h
`tests/useProjectActions.test.mjs` avec un `perform` simulé (comme `tests/projectSession.test.mjs`) : `save`, `abandon`, `analyze`, `calculate` (choix de vue après calcul), `exportPanel` (refus sans révision relue), `prepareBridge`/`previewCorrection` (proposition conservée ou invalidée), `backupProject`/`restoreProject`, `duplicateProject`. Vérifier les messages d'erreur et qu'aucune action n'est lancée si `requireSaved()` refuse.

### X2.03 — Commandes et raccourcis · 1–2 h
`tests/useShellCommands.test.mjs` : palette (Ctrl/⌘ K), Alt + 1–4, Échap sur la galerie, blocage quand un dialogue est ouvert, `isTypingTarget`.

### X2.04 — Hooks extraits · 1–2 h
`tests/usePanelLayout.test.mjs` (largeurs bornées, persistance, fenêtre basse → volet), `tests/useProjectScene.test.mjs` (une lecture par clé de scène, réponse tardive ignorée, réessai), `tests/useProjectWorker.test.mjs`.

### X2.05 — Planche cotée rendue · 2 h
`tests/viewSheet.fixture.tsx` + `tests/viewSheet.browser.mjs` : monter `ViewSheet` sur la géométrie de `pairedViews.fixture.json` ; vérifier dans le DOM les titres des vues, la présence du symbole de projection, le cartouche, la coupe B-B quand un constat vertical existe, le curseur, l'export SVG (taille et absence de `class` dépendant de l'app), lisibilité clair/sombre (`themeContrast.browser.mjs` étendu à la planche).

### X2.06 — Aperçu 3D des plaques et marqueurs · 2 h
`tests/platesPreview.browser.mjs` (canvas présent, cadrage sans plaque coupée, épaisseur réelle affichée) et `tests/findingMarkers.test.mjs` (numérotation, sélection clavier, positions hors format ignorées).

### X2.07 — Bloc « Tenue et planéité » · 1 h
`tests/flatnessDisplay.test.mjs` existe ; ajouter les cas `missing_from_project_material`, `all_metal_max_stress_MPa` absent (ancienne analyse), et un test de rendu dans `workbenchViews.browser.mjs` (bloc ouvert quand une ligne est en alerte).

### X2.08 — Recette navigateur du parcours complet · 2 h
`tests/journey.browser.mjs` : Bibliothèque → démonstration atelier → Motif (2 constats) → 3D → Planche → Découpe → Dossier atelier, sans erreur console, avec les libellés attendus ; sert de base à la recette native.

---

## 4. Lot V — Vues (après X1/X2, sans croiser le lot O) · 10–17 h

Reprend V8, V3, V7, V6 de la roadmap du 18 octobre (§5), inchangés. Précisions pour Codex :

- **V8** : `Plate3D` reçoit `findings` et `selected`/`onSelect` ; marqueurs en `THREE.Sprite` à `position_mm` (convertir Y bas → Y haut comme `viewSheet.cutTarget`), même numérotation que `FindingMarkers`. Fichiers : `Plate3D.tsx`, `view3d/FindingSprites.tsx` (nouveau), `views/WorkbenchPreview.tsx`. Test : `tests/findingSprites.test.mjs` (positions) + clic dans `pairedViews.browser.mjs`.
- **V3** : `PlatesPreview3D.tsx`, `platesPreview.ts` : chant visible, ombre, marge de cadrage, retrait du plancher d'épaisseur à 1 mm ou mention « épaisseur affichée à 1 mm minimum ». Tests dans `tests/platesPreview.test.mjs`.
- **V7** : `src/oxypanel/occlusion.py` (nouveau) : part du regard arrêtée à 0°, 30°, 45°, 60° en projetant le métal et ses chants ; exposé dans `analyze()` sous `metrics.occlusion` (**après** le merge du lot O, car `geometry.py` est à lui) ; sinon livrer le module et son test d'abord, le branchement ensuite. Test analytique : grille de fentes verticales de largeur w et pas p → occlusion de face = 1 − w/p, à 45° = min(1, 1 − w/p + t/p).
- **V6** : conventions des miniatures de `LibraryView.tsx` ; test de snapshot du SVG de miniature.

---

## 5. Lot I — Import tolérant, suite (après X1) · 5–7 h

Reprend I1 et I2 de la roadmap du 18 octobre (§6). `svg.py` est **partagé** avec le lot T déjà intégré (style) mais pas avec le lot O : Codex peut le modifier. Tests : étendre `tests/test_svg_design_exports.py` (traits convertis en métal avec `buffer`, traits ignorés, `<symbol>` par `<use>`), et `tests/importPreview.fixture.tsx` pour l'avant/après.

---

## 6. Lot X3 — Tests du lot O (après son merge) · 4–6 h

### 6.1 Python
- **D** `tests/test_verdict.py` : les quatre fixtures de la roadmap (démo R7, peigne alterné, 1 300 × 2 600 sur formats 1 250 × 2 500, profil vide) ; le pire critère l'emporte ; aucune source « confirmée » n'apparaît sans profil confirmé ; `geometry_status` inchangé pour les anciens lecteurs.
- `tests/test_workshop_profile_v4.py` : migration v3 → v4 sans perte, refus d'un v5, procédé inconnu → facteur le plus strict.
- `tests/test_site_parameters.py` : vent × cp × γ reflété dans `flatness`, appuis `top_bottom_rails` → constat sur les rails, flèche admissible.
- `tests/test_quotation_sheet.py` : la fiche de devis contient nuance, épaisseur, format, quantité, masse, longueur de coupe, verdict et empreintes ; un paquet sans verdict est refusé ; aucun chemin absolu dans le PDF ni le JSON.

### 6.2 Interface
- **B** `tests/verdictPanel.test.mjs` : six lignes, libellés « Découpable / À faire valider / Non découpable », qualificatif « selon les seuils provisoires » quand une source l'est.
- `tests/siteDialog.fixture.tsx` + `.browser.mjs` : saisie, bornes, enregistrement.

---

## 7. Après ces lots : ce qui attend une décision ou Oxymax

- **Valeurs Oxymax** : tant qu'elles manquent, tout verdict reste « selon les seuils provisoires ». Prévoir une séance de saisie du profil v4 avec le document Oxymax, puis un commit « profile confirmed » avec sa preuve.
- **Physique** (critiques de l'audit non planifiées) : flambement local des ponts comprimés, poussée ponctuelle sur les ponts (pas seulement sur les porte-à-faux), fatigue au vent, rayon intérieur ≥ kerf/2, distance d'amorçage. À traiter après O1, qui en crée les champs.
- **DXF** : micro-attaches optionnelles, extrémités de fentes polygonisées (Fentes décalées), validation des conventions par la FAO d'Oxymax (R16).
- **Recette native** R1–R25 : reste la seule preuve qui compte pour l'utilisateur final ; aucun lot ne la remplace.

## 8. Estimation

| Lot | Heures |
|---|---|
| X1 | 8–12 |
| X2 | 10–16 |
| V | 10–17 |
| I | 5–7 |
| X3 | 4–6 |
| **Total** | **37–58 h** |

Consigner les durées réelles dans le registre (`actual_hours`), comme le demande la roadmap du 14 octobre.
