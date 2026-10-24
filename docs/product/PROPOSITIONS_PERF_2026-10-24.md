# Propositions d'amélioration et de performance — 24 octobre 2026

Mesures faites le 24 octobre sur la machine de développement (12 cœurs, charge ≈ 3), sur `codex/professional-workbench` (`d827104`). Motif de référence : grille de **6 669 trous** ronds sur 900 × 1 800 mm (le cas dense des budgets X1.07). Scripts de mesure jetables, non versionnés ; les chiffres sont reproductibles avec le même motif.

## 1. Où le temps passe vraiment

| Étape | Mesure | Constat |
|---|---|---|
| **Construction de la 3D** (`plateGeometry.solidGeometry`, `THREE.ExtrudeGeometry`) | 800 trous : 0,2 s · 3 200 : **4,2 s** · 6 669 : **27,5 s** | Coût quadratique (fusion des trous par earcut). Tout se passe sur le fil principal : **l'interface est figée** pendant ce temps. |
| Analyse complète (`geometry.analyze`) | **16,2 s** | 9 s dans `_thin_metal` (ouverture morphologique), 3,3 s dans `flatness` (dont 2,5 s pour une 2ᵉ ouverture, `cantilevers`), 2,9 s dans deux `unary_union` des trous. |
| Ouverture morphologique seule (`buffer(-r).buffer(r)`) | **5,3 s** d'un bloc | La dilatation d'une géométrie à des milliers de trous fusionnés domine. |
| Sections exactes de la poutre | 0,14 s | Déjà rapide (lot S). |
| Écriture DXF | 1,1 s | Correct. |
| Réponse du worker préchauffé | 0,13–0,19 s | Correct (A3). |
| Bundle | `main` 518–531 Kio pour 530 ; `three` 603 Kio ; `sheet` 498 Kio | Au plafond : chaque nouvel écran doit être chargé en différé. |

**Conclusion.** Les deux goulets sont **algorithmiques** et se corrigent sur place, avec des gains de 20× à 150× mesurés. Ni Rust, ni WASM, ni WebGPU n'est nécessaire pour les atteindre.

## 2. Gains mesurés en preuve de concept

| Remède | Avant | Après | Reste à faire |
|---|---|---|---|
| **3D par tuiles** : découper la plaque en tuiles de 150 mm, trianguler chaque tuile (`ShapeUtils.triangulateShape`), construire les chants à partir des contours d'origine seulement | 27,5 s | **0,19 s** (×145) | Découpage exact des polygones aux bords des tuiles (côté Python, `shapely.clip_by_rect`, ou côté TS) ; aucune paroi interne aux joints ; dans un Web Worker pour ne jamais figer l'interface. |
| **Ouverture morphologique par tuiles + fils** : tuiles de 150 mm avec marge de 3r, `buffer` par tuile, 8 fils (GEOS relâche le GIL) | 5,3 s | **0,27 s** (×20) ; 1,8 s en série | **Écart de 66 mm² aux joints à éliminer** avant adoption (comparer à la géométrie de référence sur tout le catalogue ; constats identiques exigés). |
| Triangulation de Delaunay contrainte de GEOS (`constrained_delaunay_triangles`) | — | 12,9 s (7,9 s par tuiles) | **Écartée** : plus lente que l'earcut par tuiles. |

## 3. Propositions, par priorité

### P1 — 3D instantanée sur les motifs denses · 1–2 j · gain ×100
- Python (`view3d.project_view`) : publier les polygones déjà découpés en tuiles (`clip_by_rect`, ≈ 0,1 s) avec les contours d'origine.
- TS (`plateGeometry.ts`) : faces par tuile (earcut local), chants depuis les contours d'origine, une seule `BufferGeometry` ; construction dans un **Web Worker** (`?worker` de Vite) avec transfert des `Float32Array`.
- Accepter : 6 669 trous en < 0,5 s, aucune paroi interne visible, volume et aire égaux à la géométrie (test Node), même rendu sur le catalogue (capture), aucune image figée > 100 ms.

### P2 — Analyse 3 à 4 fois plus rapide · 2–3 j · 16 s → ≈ 4 s visé
- Ouverture morphologique par tuiles et fils (`geometry._metal_residue`, `flatness.cantilevers`), exacte aux joints (marge, puis découpage du résultat à la tuile sans réunion inutile).
- Une seule ouverture quand `_thin_metal` et `cantilevers` utilisent le même rayon ; sinon les deux en parallèle.
- Supprimer les `unary_union` de trous déjà disjoints (`shapely.polygons(shell, holes)` ou `coverage_union_all`, GEOS 3.13).
- **Cache d'analyse** par empreinte (géométrie WKB + règles + matière + site) : réanalyse instantanée quand seul l'affichage change.
- Accepter : constats **identiques** sur tout le catalogue, les essais et la démonstration (test de non-régression qui compare les constats avant/après) ; les budgets X1.07 passent de `xfail` à `passed`.

### P3 — Transport binaire de la scène 3D · 0,5–1 j
La scène part en JSON (≈ 3 Mo pour 6 669 trous). Tauri 2 sait renvoyer des octets bruts (`tauri::ipc::Response`) : `Float32Array` / `Uint32Array` sans `JSON.parse`. À faire après P1, dont il reprend le format.

### P4 — Retour visuel pendant le placement du SVG · 3–5 j
Aujourd'hui, placer le motif puis analyser est un aller-retour. Avec P2 (tuiles + cache), on peut recalculer **seulement les tuiles touchées** pendant qu'on déplace ou qu'on met à l'échelle le motif : carte des ponts fins en surimpression, verdict de découpe provisoire mis à jour en < 300 ms.

### P5 — Worker persistant (optionnel) · 1 j
Un worker qui sert plusieurs requêtes (lignes JSON) ramènerait 0,13 s à quelques ms. L'annulation par SIGINT et l'isolement d'une requête par processus (choix A3) sont des garanties à garder : ne le faire que si une mesure montre que ces 0,13 s gênent.

### P6 — Bundle et démarrage · 0,5 j
- `main` est au plafond (530 Kio) : sortir en différé les dialogues restants et les vues rarement ouvertes.
- `probe-*.js` (66 Kio) est encore produit dans `dist/` : l'exclure du build de production.
- Identifier ce que porte le morceau `sheet` (498 Kio) et le charger à la première ouverture de la planche seulement.

### P7 — Défauts trouvés par les tests de Codex (lot X1/X2) · 1 j
À corriger avant la recette native (détail dans les rapports de l'intégration) :
1. export d'un panneau sans garde de révision relue ;
2. aperçu de correction qui contourne `requireSaved` ;
3. marqueurs de constats acceptés hors du panneau ;
4. exception GEOS sur les arcs bruts de Frondes (lecture DXF).

### P8 — Confort d'usage
- **Matière par défaut avec nuance proposée** (S355J2W, limite élastique de la norme, à confirmer) à la création du projet : aujourd'hui, la ligne Rigidité de chaque nouveau projet affiche « À faire valider » faute de limite élastique.
- Progression par étape pendant une analyse longue (lecture, contours, métal fin, tenue) au lieu d'un indicateur unique.
- Flèche : la démonstration est à 18,7 mm pour 9 mm admissibles (L/100). C'est un indicateur seulement, mais il mérite d'être affiché dans le verdict avec son caractère provisoire.

## 4. Technologies évaluées

| Piste | Verdict | Pourquoi |
|---|---|---|
| **Rust** (réécrire le moteur géométrique : `geo`, `i_overlay`, Clipper2) | **Non, pas maintenant** | Des semaines de travail, et toutes les règles à revalider, pour un gain que P1 et P2 obtiennent en quelques jours. Rust reste utile côté Tauri : transport binaire (P3), gestion du worker. |
| **Rust par PyO3** pour un noyau précis | Plus tard, si une mesure le justifie | Candidat : l'ouverture morphologique, si P2 ne suffit pas sur des motifs encore plus denses. |
| **WASM** (GEOS ou Rust compilé dans la webview) | Seulement pour P4, et pas d'emblée | Il permettrait des contrôles instantanés côté interface pendant le placement. Coût : 2 à 3 Mo de bundle (budget dépassé) et un second moteur à maintenir. À reconsidérer si P2 + cache ne donnent pas un retour < 300 ms. |
| **WebGPU** | **Non** | Sous Linux, Tauri utilise WebKitGTK (2.54 ici), où WebGPU n'est pas activé par défaut ; il n'est pas garanti sur les trois plateformes. Le maillage statique (2 M de sommets) tient très bien en WebGL2. Le seul gain réel serait du calcul (FEM) sur GPU : hors sujet. |
| **Python sans GIL (3.14t)** | Inutile | GEOS relâche déjà le GIL : de simples fils suffisent (preuve P2). |
| **Raster** (morphologie `scipy.ndimage` à 0,2 mm) en pré-filtre | Plan B de P2 | `scipy` est installé. Il servirait de filtre rapide, la géométrie exacte confirmant ensuite les zones candidates ; à garder si le découpage en tuiles ne devient pas exact. |

## 5. Ordre proposé

1. **P1** (3D) et **P2** (analyse), en parallèle : fichiers disjoints (`view3d.py`, `plateGeometry.ts`, `Plate3D.tsx`, d'un côté ; `geometry.py`, `flatness.py`, de l'autre).
2. **P7**, avec l'intégration des lots Codex en cours.
3. P3, puis P6 et P8.
4. P4 quand P2 et le cache sont en place.
