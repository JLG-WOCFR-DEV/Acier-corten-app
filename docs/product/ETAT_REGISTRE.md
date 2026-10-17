# État du registre

<!-- Généré par scripts/registry_status.py depuis ROADMAP_IA_EFFORT_2026-10-10.tasks.json ; ne pas modifier à la main. -->

Source : [registre](ROADMAP_IA_EFFORT_2026-10-10.tasks.json), ordre et règles : [roadmap du 14 octobre](ROADMAP_2026-10-14.md). Prochaine tâche : **F1.01**.

| État | Tâches |
|---|---|
| vérifiée | 34 |
| livrée, recette attendue | 10 |
| en cours | 3 |
| à faire | 30 |

## Jalons

| Jalon | Vérifiées | Livrées, recette attendue | Restantes |
|---|---|---|---|
| **M0** Travail sécurisé | 5/6 | 0 | 1 |
| **M1** Parcours simple et import assisté | 27/39 | 0 | 12 |
| **M2** Dossier atelier local livré | 31/65 | 10 | 24 |
| **MV** Estimation pour devis | 0/2 | 0 | 2 |
| **M3** Génération réelle livrée | 31/72 | 10 | 31 |

## Phase S — Sécuriser → M0

| ID | Tâche | État | Porte | Estimé (h) | Réel (h) | Preuve |
|---|---|---|---|---|---|---|
| S0.01 | Committer l’arbre de travail par lots | vérifiée | — | 1–2 | 0,5 | [preuve](../../docs/verification/implementation-s001-2026-10-15/README.md) |
| S0.02 | Réparer la CI | vérifiée | — | 2–4 | — | [preuve](../../docs/verification/implementation-s002-2026-10-14/README.md) |
| S0.03 | Rendre le registre lisible | vérifiée | — | 1–2 | — | [preuve](../../docs/verification/implementation-s003-2026-10-14/README.md) |
| C0.01 | Commiter le placement SVG, le dossier automatique et l’aperçu 3D | vérifiée | — | 2–3 | 0,62 | [preuve](../../docs/verification/c001-2026-10-16/README.md) |
| C0.02 | Aligner les styles du placement sur le lint shadcn | en cours | WebView native | 1–2 | 0,14 | [preuve](../../docs/verification/c002-2026-10-16/README.md) |
| C0.03 | Pousser les commits locaux après accord | vérifiée | — | 0.5–0.5 | 0,32 | [preuve](../../docs/verification/c003-2026-10-16/README.md) |

## Phase F — Fermer M2

| ID | Tâche | État | Porte | Estimé (h) | Réel (h) | Preuve |
|---|---|---|---|---|---|---|
| A4.03 | Brancher la revue de découpe dans les corrections | livrée, recette attendue | WebView native | 4–7 | — | [preuve](../../docs/verification/implementation-a403-2026-10-12/README.md) |
| A4.04 | Persister matière profil et dossier de pliage | livrée, recette attendue | WebView native | 5–8 | — | [preuve](../../docs/verification/implementation-a404-2026-10-12/README.md) |
| A4.05 | Calculer la checklist du dossier atelier | livrée, recette attendue | WebView native | 5–8 | — | [preuve](../../docs/verification/implementation-a405-2026-10-12/README.md) |
| A4.06 | Ajouter auteurs relecteur et révocation | livrée, recette attendue | WebView native | 3–5 | — | [preuve](../../docs/verification/implementation-a406-2026-10-12/README.md) |
| A4.07 | Exposer et recetter les états de revue | livrée, recette attendue | WebView native | 4–6 | — | [preuve](../../docs/verification/implementation-a407-2026-10-12/README.md) |
| D5.01 | Geler les pièces et versionner les paquets | livrée, recette attendue | WebView native | 5–8 | — | [preuve](../../docs/verification/implementation-d501-2026-10-12/README.md) |
| D5.02 | Produire le plan coté imprimable | livrée, recette attendue | WebView native | 4–6 | — | [preuve](../../docs/verification/implementation-d502-2026-10-12/README.md) |
| D5.03 | Assembler et inspecter le ZIP autonome | livrée, recette attendue | WebView native | 5–8 | — | [preuve](../../docs/verification/implementation-d503-2026-10-13/README.md) |
| D5.04 | Journaliser préparation et reprise des exports | livrée, recette attendue | WebView native | 3–5 | — | [preuve](../../docs/verification/implementation-d504-2026-10-13/README.md) |
| D5.05 | Simplifier téléchargement et transmission | livrée, recette attendue | WebView native | 3–5 | — | [preuve](../../docs/verification/implementation-d505-2026-10-14/README.md) |
| F1.01 | Recetter A4.03–D5.04 dans la WebView native | en cours | WebView native | 6–10 | — | [preuve](../../docs/verification/recette-f101-2026-10-14/README.md) |
| F1.02 | Corriger les défauts de la recette native | en cours | WebView native | 4–8 | 0,5 | [preuve](../../docs/verification/f102-r17-2026-10-17/README.md) |

## Phase P — Parcours visible → M1

| ID | Tâche | État | Porte | Estimé (h) | Réel (h) | Preuve |
|---|---|---|---|---|---|---|
| I4.01 | Expliquer et réparer un contour auto-intersecté | à faire | — | 4–6 | — | — |
| I4.02 | Compléter le placement sur la plaque | à faire | WebView native | 4–7 | — | — |
| I4.03 | Fiabiliser l’aperçu 3D des plaques | à faire | WebView native | 3–5 | — | — |
| I4.04 | Fiabiliser le dossier de projets automatique | à faire | — | 2–3 | — | — |
| I4.05 | Placer les SVG volumineux | à faire | — | 1–3 | — | — |
| U2.06 | Recetter le premier parcours simplifié | à faire | session utilisateur | 3–5 | — | [preuve](../../docs/verification/implementation-u206-2026-10-11/README.md) |
| P2.01 | Distinguer Motif et Découpe | à faire | — | 4–6 | — | — |
| P2.02 | Réduire la navigation | à faire | — | 2–4 | — | — |
| P2.03 | Rendre la démonstration utile | à faire | — | 3–5 | — | — |
| P2.04 | Appliquer les libellés cibles | à faire | — | 1–2 | — | — |
| P2.05 | Ajouter le mode « seul » | à faire | — | 4–7 | — | — |
| P2.06 | Corriger les blocages de U2.06 | à faire | — | 4–8 | — | — |

## Phase T — Qualité et performances → M2

| ID | Tâche | État | Porte | Estimé (h) | Réel (h) | Preuve |
|---|---|---|---|---|---|---|
| T3.04 | Accélérer la suite Python locale | à faire | — | 2–4 | — | — |
| Q7.01 | Fixer les budgets de performance mesurés | à faire | — | 3–5 | — | — |
| Q7.02 | Réduire les reconstructions 3D | à faire | — | 5–8 | — | — |
| Q7.03 | Alléger snapshots chargement et stockage | à faire | — | 4–7 | — | — |
| Q7.04 | Recetter le parcours complet et la version native | à faire | — | 6–10 | — | — |
| Q7.05 | Documenter et fermer les jalons prouvés | à faire | — | 3–5 | — | — |
| T3.01 | Découper l’état de App.tsx | à faire | — | 8–14 | — | — |
| T3.02 | Alléger le bundle | à faire | — | 2–4 | — | — |
| T3.03 | Généraliser Ruff et Prettier | à faire | — | 1–3 | — | — |

## Phase V — Valeur devis → MV

| ID | Tâche | État | Porte | Estimé (h) | Réel (h) | Preuve |
|---|---|---|---|---|---|---|
| V1.01 | Estimer coupe, amorçages et matière | à faire | — | 5–8 | — | — |
| V1.02 | Exposer l’estimation dans le dossier | à faire | — | 3–6 | — | — |

## Phase G — Génération intégrée → M3

| ID | Tâche | État | Porte | Estimé (h) | Réel (h) | Preuve |
|---|---|---|---|---|---|---|
| G6.01 | Définir le générateur et un fournisseur factice | à faire | — | 4–6 | — | — |
| G6.02 | Conserver candidats prompts et provenance | à faire | — | 4–6 | — | — |
| G6.03 | Protéger secrets et sorties sensibles | à faire | — | 4–7 | — | — |
| G6.04 | Gérer les tâches de génération avec Effect | à faire | — | 5–8 | — | — |
| G6.05 | Brancher un fournisseur réel | à faire | décision externe | 5–8 | — | — |
| G6.06 | Intégrer la galerie dans Motif | à faire | — | 4–7 | — | — |
| G6.07 | Recetter génération factice et réelle | à faire | décision externe | 4–6 | — | — |

## Livré avant la roadmap du 14 octobre

| ID | Tâche | État | Porte | Estimé (h) | Réel (h) | Preuve |
|---|---|---|---|---|---|---|
| R0.01 | Conserver la baseline et le corpus de défauts | vérifiée | — | 1–2 | — | [preuve](../../docs/verification/implementation-r0-2026-10-10/inventory.json) |
| R0.02 | Corriger les dépendances signalées | vérifiée | — | 2–4 | — | [preuve](../../docs/verification/implementation-r0-2026-10-10/audit-before.json) |
| R0.03 | Aligner aperçu raster et vectorisation | vérifiée | — | 2–4 | — | [preuve](../../docs/verification/implementation-r0-2026-10-10/raster-before.log) |
| R0.04 | Réarmer les corrections au clavier | vérifiée | — | 1–2 | — | [preuve](../../docs/verification/implementation-r0-2026-10-10/browser-checks.json) |
| R0.05 | Fiabiliser la clé du cache 3D | vérifiée | — | 2–3 | — | [preuve](../../docs/verification/implementation-r0-2026-10-10/cache-before.log) |
| R0.06 | Corriger le repère du dessin | vérifiée | — | 1–2 | — | [preuve](../../docs/verification/implementation-r0-2026-10-10/browser-checks.json) |
| R0.07 | Vérifier les observations et gestes interrompus | vérifiée | — | 3–5 | — | [preuve](../../docs/verification/implementation-r0-2026-10-10/interaction-before.json) |
| R0.08 | Recetter le lot de fiabilisation | vérifiée | — | 3–5 | — | [preuve](../../docs/verification/implementation-r0-2026-10-10/checks.json) |
| E1.01 | Fixer le périmètre et la version Effect TS | vérifiée | — | 3–5 | — | [preuve](../../docs/verification/implementation-e1-2026-10-10/README.md) |
| E1.02 | Typer les contrats et erreurs avec Schema | vérifiée | — | 5–8 | — | [preuve](../../docs/verification/implementation-e102-2026-10-10/README.md) |
| E1.03 | Migrer le transport Tauri et son cycle de vie | vérifiée | — | 6–10 | — | [preuve](../../docs/verification/implementation-e103-2026-10-10/README.md) |
| E1.04 | Coordonner les aperçus et les délais | vérifiée | — | 4–7 | — | [preuve](../../docs/verification/implementation-e104-2026-10-10/README.md) |
| E1.05 | Migrer les services existants vers Effect | vérifiée | — | 6–10 | — | [preuve](../../docs/verification/implementation-e105-2026-10-10/README.md) |
| E1.06 | Empêcher les contournements et recetter Effect | vérifiée | — | 4–6 | — | [preuve](../../docs/verification/implementation-e106-2026-10-10/README.md) |
| U2.01 | Définir les trois écrans et leurs états | vérifiée | — | 3–5 | — | [preuve](../../docs/verification/implementation-u2-2026-10-10/README.md) |
| U2.02 | Construire la navigation et préserver les saisies | vérifiée | — | 5–8 | — | [preuve](../../docs/verification/implementation-u2-2026-10-10/README.md) |
| U2.07 | Ajouter un mode HDPI pour les écrans 4K | vérifiée | — | 4–6 | — | [preuve](../../docs/verification/implementation-hdpi-2026-10-11/README.md) |
| U2.03 | Rendre les outils compacts et accessibles | vérifiée | — | 4–6 | — | [preuve](../../docs/verification/implementation-u203-2026-10-11/README.md) |
| U2.04 | Raccourcir les statuts et messages | vérifiée | — | 3–5 | — | [preuve](../../docs/verification/implementation-u204-2026-10-11/README.md) |
| U2.05 | Simplifier bibliothèque et création manuelle | vérifiée | — | 3–5 | — | [preuve](../../docs/verification/implementation-u205-2026-10-11/README.md) |
| I3.01 | Figer source et transformation physique | vérifiée | — | 4–6 | — | [preuve](../../docs/verification/implementation-i301-2026-10-11/README.md) |
| I3.02 | Ajouter recadrage marges et format assisté | vérifiée | — | 5–8 | — | [preuve](../../docs/verification/implementation-i302-2026-10-11/README.md) |
| I3.03 | Exprimer le nettoyage en unités physiques | vérifiée | — | 4–7 | — | [preuve](../../docs/verification/implementation-i303-2026-10-11/README.md) |
| I3.04 | Encapsuler VTracer et normaliser ses sorties | vérifiée | — | 3–5 | — | [preuve](../../docs/verification/implementation-i304-2026-10-11/README.md) |
| I3.05 | Produire les aperçus courants avec Effect | vérifiée | — | 5–8 | — | [preuve](../../docs/verification/implementation-i305-2026-10-11/README.md) |
| I3.06 | Appliquer et localiser les défauts de chaque panneau | vérifiée | — | 4–7 | — | [preuve](../../docs/verification/implementation-i306-2026-10-11/README.md) |
| I3.07 | Livrer l’inspecteur et mesurer la conversion | vérifiée | — | 4–6 | — | [preuve](../../docs/verification/implementation-i307-2026-10-11/README.md) |
| A4.01 | Définir les contextes des deux revues | vérifiée | — | 4–6 | — | [preuve](../../docs/verification/implementation-a401-2026-10-11/README.md) |
| A4.02 | Persister le journal et les reprises | vérifiée | — | 7–11 | — | [preuve](../../docs/verification/implementation-a402-2026-10-11/README.md) |

## Décisions attendues

| ID | Décision | Bloque |
|---|---|---|
| D1 | Choix du fournisseur image, accès secret et plafond de dépenses ; le jalon hors ligne reste indépendant. | G6.05, G6.07 |
| D2 | Données/tarifs atelier confirmés pour calibrer les estimations ; pas requis pour exporter pour revue. | O8.02 |
| D3 | Date de la session U2.06 et participant. | U2.06 |
| D4 | Le mode « seul » peut-il être le réglage par défaut ? | P2.05 |
