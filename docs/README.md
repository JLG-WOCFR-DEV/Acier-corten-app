# Documentation

La planification courante est la [roadmap du 18 octobre](product/ROADMAP_2026-10-18.md) ; la [roadmap Codex du 19 octobre](product/ROADMAP_CODEX_2026-10-19.md) détaille les lots suivants et les tests à créer. Elle est fondée sur le [bilan du 17 octobre](product/BILAN_APP_2026-10-17.md) et son audit indépendant ; la [roadmap du 14 octobre](product/ROADMAP_2026-10-14.md) garde les règles de conduite et les jalons. L’état de chaque tâche vit dans le [registre](product/ROADMAP_IA_EFFORT_2026-10-10.tasks.json) ; l’[état du registre](product/ETAT_REGISTRE.md) en est généré, avec le lien vers la preuve datée de chaque livraison. Après une modification du registre, régénérer le tableau avec `python scripts/registry_status.py` ; la suite rapide refuse un tableau périmé.

La [roadmap du 10 octobre](product/ROADMAP_IA_EFFORT_2026-10-10.md) garde les contrats, garanties et affectations IA des tâches existantes ; la [décision Effect](implementation/EFFECT_SERVICES_2026-10-10.md) définit les frontières et la version utilisées. Le [bilan du 9 octobre](product/BILAN_APP_2026-10-09.md) fournit les constats et la comparaison laser. Le [plan produit du 6 octobre](product/PLAN_CODEX_2026-10-06.md) conserve les contrats métier et l’historique ; son [ancien plan IA](product/PLAN_IA_EFFORT_CODEX_2026-10-06.md) et son [registre](product/PLAN_IA_EFFORT_CODEX_2026-10-06.tasks.json) conservent notamment les acquis du lot 0.

| Besoin | Point d’entrée |
| --- | --- |
| État des tâches, preuves et prochaines tâches | [État du registre](product/ETAT_REGISTRE.md), [roadmap courante](product/ROADMAP_2026-10-18.md), [registre](product/ROADMAP_IA_EFFORT_2026-10-10.tasks.json) |
| Installation et lancement | [README du projet](../README.md), [Linux/ARM](LINUX_ARM.md), [Mac/SSH](MAC_ARM_SSH.md) |
| Utilisation et commandes détaillées | [Guide](guide/UTILISATION.md) |
| ChatGPT, SVG et découpe laser | [Workflow](workflows/PROMPTS_DECOUPE_LASER.md) |
| Référence mécanique et unités | [Protocole](mechanics/PROTOCOL.md) |
| Données atelier encore nécessaires | [Données à obtenir](qualification/DONNEES_A_OBTENIR.md) |
| Vérification du lot 0 | [Baseline](verification/baseline-2026-10-06/README.md), [responsive natif](verification/native-audit-2026-10/README.md) |
| Matériaux et finitions de l’aperçu | [Recette](verification/materials-2026-10-02/README.md) |
| Dossier de pliage et transfert JSON | [Recette du dossier](verification/bending-study-2026-10-04/README.md), [transfert](verification/study-transfer-2026-10-06/README.md) |
| Historique des travaux | [Archives](archive/README.md), [journal utilisateur conservé](implementation/grok-worklog.jsonl) |

## Périmètres gelés

Depuis le 18 octobre 2026 ([bilan du 17 octobre](product/BILAN_APP_2026-10-17.md), constat A4), deux périmètres sont **gelés** :

- la **FEM** expérimentale, ≈ 4 700 lignes : maillage Gmsh, decks et exécution CalculiX/Code_Aster, champs de plaque et campagnes (notamment `mesh_*`, `mechanical*`, `solver*`, `plate_*`, `graded_plate`, `solid_plate_reference`, `nonlinear_experiment`, `remote_worker` et les scripts `run_*`/`verify_*` associés) ;
- la **traçabilité**, ≈ 5 000 lignes : journal de revue, reçus, révocations et reprises (notamment `review_*`, `journal_recovery`, `creation_receipt_recovery`).

Toute modification de ces périmètres répond à un **incident observé** ou à une **demande d’Oxymax**, citée dans le message de commit. Le reste de l’effort va au cœur métier : import, géométrie, verdict et export.

Les protocoles et rapports anciens restent datés. Un succès numérique, une relecture DXF ou une empreinte de paquet ne prouvent pas une qualification mécanique ou l’acceptation d’Oxymax.
