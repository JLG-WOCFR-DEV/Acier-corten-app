# Migration de l’interface vers la pile native NHS

3 décembre 2026 · plan accepté par Jérôme, phase 0 terminée le 14 décembre 2026

## But et règle de conduite

L’application de bureau quitte progressivement Tauri et sa WebView (React, Three.js, 261 fichiers TS/TSX sous `desktop/src`) pour une interface native Rust : GPUI par `gpui-kit` et `gpui-fast`, rendu `wgpu` par `gpui-fast-wgpu`. C’est la pile déjà employée dans `singularity` : `gpui-kit 0.12`, `gpui-fast-wgpu 0.1.20` et `wgpu 30.0.1` épinglé à la version exacte de `gpui-fast-wgpu`, pour que la fenêtre et les vues 3D partagent un seul `wgpu`. La coquille `native-shell` sera décrite dans ce plan au moment de son adoption.

Le moteur Python (`src/oxypanel`) reste **l’unique source de vérité** pendant toute la transition. Il porte les 101 opérations du worker, la géométrie, les seuils et le verdict, le DXF, les solveurs, le devis et le journal de revue. Aucune règle de découpe, aucun verdict et aucune empreinte de révision ne seront recopiés en Rust : la nouvelle interface est un client du même worker, comme l’interface actuelle.

Tauri et la nouvelle interface cohabitent jusqu’à la parité. Chaque phase laisse l’application Tauri construite, testée et publiable.

## Architecture cible

```text
crates/acier-worker     transport du worker Python et services natifs, sans interface   (phase 0, fait)
crates/acier-contracts  types serde des réponses du worker, vérifiés sur le corpus       (phase 0, fait)
crates/acier-render     wgpu seul : solide, matériaux Corten, champs, plan 2D, capture   (phases 1-2)
crates/acier-gpui       application GPUI : coquille, vues, dialogues                     (phases 1-3)
desktop/src-tauri       coquille Tauri, réduite au routage des commandes                (jusqu’à la phase 4)
```

### Workspace Cargo

La racine du workspace reste provisoirement `desktop/src-tauri/Cargo.toml`. Ainsi, `Cargo.lock` et `target/` restent là où les attendent `scripts/build-desktop.sh`, `src/oxypanel/releases.py`, `src/oxypanel/distribution.py` et les reçus de construction. Les crates partagées déclarent `workspace = "../../desktop/src-tauri"`. Elles font partie des membres par défaut : `cargo test --manifest-path desktop/src-tauri/Cargo.toml` lance donc tous leurs tests.

Le workspace remontera à la racine du dépôt en phase 4, avec les chemins de construction et de publication.

## Phases

Les durées sont des ordres de grandeur, réévalués à la fin de chaque phase.

| Phase | Livrables | Critère de fin |
| --- | --- | --- |
| **0 · Socle Rust partagé** | `acier-worker` extrait de `main.rs` (fait). `acier-contracts` : types serde, avec `float_roundtrip`, des structures centrales (`ProjectSnapshot`, `PanelReport`, `Finding`, `Verdict`, `View3D`, `Site`, `WorkshopProfile`). Les opérations secondaires restent en `serde_json::Value` validé. | Tauri construit et passe ses tests sans changement de comportement. Un test Rust décode le corpus réel de `desktop/scripts/worker-contract-corpus.py`. |
| **1 · Coquille native, motif et découpe 2D** | `acier-gpui` : en-tête, étapes, barre d’état, palette de commandes, ouverture, création et import (fichier, glisser-déposer, presse-papiers). Plan 2D sur GPU : déplacement, zoom, cotes, constats, ponts aimantés, zones réservées, aperçu des corrections. | Ouvrir un projet réel, régler, analyser, localiser un constat, tracer un pont, appliquer, annuler et rétablir. La fluidité est mesurée sur le motif le plus dense du catalogue, avec la même mesure prise d’abord sous Tauri. |
| **2 · Vue 3D wgpu** | `acier-render` : solide extrudé, finitions Corten, décor, champs de flèche et de contrainte, modes de flambement, appuis et charges, constats. Capture hors écran. | Rendu sans WebView. Test sans fenêtre de la capture et de ses métriques. Le rendu est vérifié sur la GTX 1070, sans fenêtre visible. |
| **3 · Parcours métier complets** | Mécanique et suivi de calcul, résultats, variantes et comparateur, site et pose (traverses), profil atelier et stock, capacités Oxymax, brief IA et masque PNG, dossier, planche cotée, pliage. | Parcours complet, du motif au devis Oxymax, dans le binaire natif, avec les mêmes empreintes et les mêmes mentions provisoires que sous Tauri. |
| **4 · Parité et retrait de la WebView** | Tests d’intégration Rust à la place des tests navigateur. Paquet Linux sans WebKitGTK ni Node à l’exécution. Workspace à la racine. Retrait de `desktop/` une fois la parité validée à l’usage. | Suites Python et Rust vertes. Démarrage et mémoire comparés aux mesures Tauri relevées en phase 1, et publiés. |

## Décisions techniques

1. **Flottants exacts.** `serde_json` avec `float_roundtrip` dans toutes les crates qui relisent ou renvoient des coordonnées. Un écart d’un ULP invalide les aperçus de correction du worker. Le test `coordinate_echo_keeps_the_exact_decimal_across_native_json` le garde.
2. **Typage progressif.** Les structures centrales sont typées dès la phase 0. Les autres opérations le sont au moment où leur écran est porté, et le corpus réel du worker sert de référence à chaque étape.
3. **Plan 2D et planche cotée.** Le plan interactif est tessellé sur GPU (`lyon` ou `earcutr`). La planche cotée et les vignettes rasterisent le SVG que l’application produit déjà (`resvg`), sans réécrire sa mise en page.
4. **Aucune logique métier recopiée.** Une règle nécessaire à l’interface (seuil, verdict, libellé de constat) vient de la réponse du worker, jamais d’une copie en Rust.
5. **Tests sans fenêtre.** Comme pour les tests navigateur actuels, aucun test n’ouvre de fenêtre visible ni ne prend le focus. Les rendus se vérifient hors écran.

## Phase 0 · Terminée (14 décembre 2026)

- `crates/acier-worker` reprend sans modification de comportement le transport du worker qui était dans `desktop/src-tauri/src/main.rs` :
  - processus Python par requête, worker préchauffé et sa garde ;
  - échange NDJSON, verrou de processus, annulation par SIGINT, rejet des requêtes en double ;
  - journal de débogage ;
  - ouverture de rapport et d’URL https, cache des masques collés.
  
  La seule nouveauté est `run_request`, le corps de l’ancienne commande `request`, qui reçoit les événements de progression par une fonction au lieu de l’`AppHandle` Tauri. `main.rs` passe de 1 676 à 135 lignes : les commandes Tauri, l’état et le routage des événements.
- `crates/acier-contracts` porte les contrats `serde` typés (avec `serde_json` `float_roundtrip` et préservation sans perte clé absente / `null` via `OptionalField`) des réponses centrales : `ProjectSnapshot`, `PanelReport`, `Finding`, `Verdict`, `View3D` (`geometry` + `result`), `Site` (dont `horizontal_stiffeners`), `WorkshopProfile` (schémas 2 à 6), `CorrectionProposal`, `CorrectionPreview`, `JunctionVariants`, `PrivacySightlines`, `DraftList`, `Diagnosis`, `MotifCatalog`, `SvgCheck`, exports DXF/SVG/lot, `StabilityStatus` et `WorkerProgress`. Les opérations secondaires restent en `serde_json::Value` validé sur l’inventaire exact des 101 opérations.
- Les 35 tests Rust du workspace passent (`31` dans `acier-worker`, `4` dans `acier-contracts`, dont la vérification de l’inventaire des 101 opérations, le décodage sans perte des 127 réponses réelles sur les 94 opérations du corpus et des 121 événements de progression, ainsi que `preview-project.json` en géométrie et en résultat FEA). Le build `--features custom-protocol` compile sans avertissement.
- Les sources de `crates/` entrent dans l’empreinte de construction (`oxypanel.desktop_build`) : modifier l’une des crates rend le binaire installé obsolète.
- Prochaine étape : **Phase 1** (`crates/acier-render` + `crates/acier-gpui` — coquille native, plan 2D GPU, ouverture/analyse/correction).
