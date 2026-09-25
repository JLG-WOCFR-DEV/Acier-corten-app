# Campagne sans Git dans les images Linux minimales

## Défaut observé

Le [workflow du commit 7c69c0b](https://github.com/JLG-WOCFR-DEV/Acier-corten-app/actions/runs/36137629476) réussit ses tests et sa construction frontend. Sur Linux x86 et ARM, les tests du runner et la démonstration géométrique réussissent, mais les tests dans Docker échouent tous deux au même endroit : `run_g2_campaign.py --prepare-only` appelle `git rev-parse HEAD`, alors que l’image minimale ne contient ni Git ni métadonnées de dépôt. Bilan de chaque conteneur : 382 tests réussis, 1 échec et 12 ignorés.

Les étapes suivantes, dont le contrôle de la bibliothèque installée et les calculs CalculiX, sont alors ignorées. Cette première exécution ne prouve donc pas leur réussite sur le nouveau commit.

## Correction

La préparation ne dépend plus de Git. Elle conserve `commit: null` et une cause explicite lorsque Git, HEAD ou le dépôt sont indisponibles. L’observation Git est bornée à cinq secondes. Les empreintes du script et des fichiers Python du paquet effectivement importé sont enregistrées dans `bounds.json` et le résumé de campagne, y compris lorsque HEAD est connu : un commit seul ne décrit pas les modifications locales.

Deux régressions couvrent une préparation réelle avec `PATH` sans Git, sans lancement de solveur, et une observation hors dépôt. Les entrées, tolérances et calculs mécaniques ne changent pas. Aucun ajout de Git dans l’image minimale ni masquage du test en échec.

Le workflow publie désormais aussi le JSON de contrôle de la bibliothèque installée dans ses artefacts. Le guide Linux a été corrigé : il ne déclare plus l’interface Tauri inexistante, et distingue ses vérifications restantes des essais du worker.

## Validation

Les cinq tests ciblés G2 réussissent localement. Le contrôle avec Git présent conserve le vrai HEAD et les empreintes des 44 fichiers Python importés. L’image minimale reconstruite sur Linux x86 passe **385 tests, 12 ignorés**, avec réseau désactivé. [Journal et bilan](../verification/pro68-ci-2026-09-25/verification.json). Le workflow corrigé doit encore être exécuté sur les deux architectures ; aucune réussite ARM n’est déduite de cet essai local x86.

Périmètre IA prévu : Sol `medium`, correction d’intégration localisée. Aucun agent parallèle ni escalade Astra. Modèle/effort effectifs et consommation de tokens non mesurés. Pas de nouveau calcul Code_Aster, pas de changement des critères numériques ou de qualification physique.
