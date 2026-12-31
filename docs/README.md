# Documentation

**25 décembre 2026** · [Claustras Corten · De l’esquisse au dossier atelier](product/ROADMAP_CLAUSTRAS_2026-12-20.md) · [Suite · Lots I à L](product/ROADMAP_CLAUSTRAS_2026-12-20.md#suite) · [Pilote avec des personnes](../benchmarks/claustras-oxymax/pilote-h/README.md) · [Banc et cas de référence](verification/roadmap-2026-12-20/README.md) · [Rattle](product/ROADMAP_CLAUSTRAS_2026-12-20.md#rattle)

La [roadmap motifs et Oxymax](product/ROADMAP_MOTIFS_OXYMAX_2026-12-14.md#suite-proposée) conserve le détail des livraisons des 16 et 17 décembre.

Elle prolonge la [roadmap du 18 octobre](product/ROADMAP_2026-10-18.md) ; la [roadmap Codex du 19 octobre](product/ROADMAP_CODEX_2026-10-19.md) détaille les lots suivants et les tests à créer. Elle est fondée sur le [bilan du 17 octobre](product/BILAN_APP_2026-10-17.md) et son audit indépendant ; la [roadmap du 14 octobre](product/ROADMAP_2026-10-14.md) garde les règles de conduite et les jalons. L’état de chaque tâche vit dans le [registre](product/ROADMAP_IA_EFFORT_2026-10-10.tasks.json) ; l’[état du registre](product/ETAT_REGISTRE.md) en est généré, avec le lien vers la preuve datée de chaque livraison. Après une modification du registre, régénérer le tableau avec `python scripts/registry_status.py` ; la suite rapide refuse un tableau périmé.

La [roadmap du 10 octobre](product/ROADMAP_IA_EFFORT_2026-10-10.md) garde les contrats, garanties et affectations IA des tâches existantes ; la [décision Effect](implementation/EFFECT_SERVICES_2026-10-10.md) définit les frontières et la version utilisées. Le [bilan du 9 octobre](product/BILAN_APP_2026-10-09.md) fournit les constats et la comparaison laser. Le [plan produit du 6 octobre](product/PLAN_CODEX_2026-10-06.md) conserve les contrats métier et l’historique ; son [ancien plan IA](product/PLAN_IA_EFFORT_CODEX_2026-10-06.md) et son [registre](product/PLAN_IA_EFFORT_CODEX_2026-10-06.tasks.json) conservent notamment les acquis du lot 0.

| Besoin | Point d’entrée |
| --- | --- |
| Migration vers l’interface native NHS (GPUI, wgpu) | [Plan, phases et état de la phase 0](architecture/NHS_MIGRATION_PLAN.md) |
| Reprise Opus (28 novembre 2026) | [Bilan, corrections du 28 novembre et roadmap Opus](product/ROADMAP_OPUS_2026-11-28.md) |
| Revue de code du 12 novembre pour Claude | [Trois défauts reproduits et corrections attendues](product/BILAN_POUR_CLAUDE_2026-11-12.md), [preuves](verification/bilan-claude-2026-11-12/) |
| Corrections Sol/Astra et GPT Site du 16 novembre | [Trois défauts corrigés, tests et publication de l’aperçu](verification/corrections-2026-11-16/README.md) |
| État des tâches du plan d’octobre | [État du registre](product/ETAT_REGISTRE.md), [roadmap du 18 octobre](product/ROADMAP_2026-10-18.md), [registre](product/ROADMAP_IA_EFFORT_2026-10-10.tasks.json) |
| Installation et lancement | [README du projet](../README.md), [Linux/ARM](LINUX_ARM.md), [Mac/SSH](MAC_ARM_SSH.md) |
| Utilisation et commandes détaillées | [Guide](guide/UTILISATION.md) |
| ChatGPT, SVG et découpe laser | [Workflow](workflows/PROMPTS_DECOUPE_LASER.md) |
| Référence mécanique et unités | [Protocole](mechanics/PROTOCOL.md), [résolution Code_Aster](mechanics/ASTER_ITERATIVE_V1.md) |
| Données atelier encore nécessaires | [Données à obtenir](qualification/DONNEES_A_OBTENIR.md) |
| Photos du coupon, 25 décembre | [Relevé de J1](verification/photos-coupon-2026-12-25/README.md) |
| Origine des seuils, 25 décembre | [Relevé de J3](verification/origine-seuils-2026-12-25/README.md) |
| Poids de l’interface, 25 décembre | [Relevé de L3](verification/poids-interface-2026-12-25/README.md) |
| Registre des opérations, 25 décembre | [Relevé de L1](verification/registre-operations-2026-12-25/README.md) |
| Constats nommés, dessin retracé et petits restes, 25 décembre | [Relevé du lot I](verification/suite-2026-12-25/README.md) |
| Pilote du lot H, 24 décembre | [Temps du moteur, installation propre, défauts corrigés](verification/pilote-h-2026-12-24/README.md), [mode d’emploi des essais avec des personnes](../benchmarks/claustras-oxymax/pilote-h/README.md) |
| Vérification du lot 0 | [Baseline](verification/baseline-2026-10-06/README.md), [responsive natif](verification/native-audit-2026-10/README.md) |
| Matériaux et finitions de l’aperçu | [Recette](verification/materials-2026-10-02/README.md) |
| Dossier de pliage et transfert JSON | [Recette du dossier](verification/bending-study-2026-10-04/README.md), [transfert](verification/study-transfer-2026-10-06/README.md) |
| Historique des travaux | [Archives](archive/README.md), [journal utilisateur conservé](implementation/grok-worklog.jsonl) |

## Périmètres gelés

Depuis le 18 octobre 2026 ([bilan du 17 octobre](product/BILAN_APP_2026-10-17.md), constat A4), deux périmètres sont **gelés** :

- la **FEM** expérimentale, ≈ 4 700 lignes : maillage Gmsh, decks et exécution CalculiX/Code_Aster, champs de plaque et campagnes (notamment `mesh_*`, `mechanical*`, `solver*`, `plate_*`, `graded_plate`, `solid_plate_reference`, `nonlinear_experiment`, `remote_worker` et les scripts `run_*`/`verify_*` associés) ;
- la **traçabilité**, ≈ 5 000 lignes : journal de revue, reçus, révocations et reprises (notamment `review_*`, `journal_recovery`, `creation_receipt_recovery`).

Toute modification de ces périmètres répond à un **incident observé** ou à une **demande d’Oxymax**, citée dans le message de commit. Le reste de l’effort va au cœur métier : import, géométrie, verdict et export.

Exception accordée le 25 décembre 2026, pour la ligne L1 de la feuille de route : l’aiguillage de leurs opérations est passé dans `calculation_operations`, `review_operations` et `recovery_operations`. Le code gelé lui-même n’a pas changé.

Les protocoles et rapports anciens restent datés. Un succès numérique, une relecture DXF ou une empreinte de paquet ne prouvent pas une qualification mécanique ou l’acceptation d’Oxymax.

- [GPT Site : catalogue 3D et poids propre, 16 novembre 2026](verification/gpt-site-poids-propre-2026-11-16/README.md)
- [GPT Site : flambement global et décharge élastoplastique, 16 novembre 2026](verification/gpt-site-nonlineaire-2026-11-16/README.md)
