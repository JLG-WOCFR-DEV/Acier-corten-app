# Campagne sans Git dans les images Linux minimales

Suite de la vérification : [bilan local final et blocage externe de la CI](PRO69_LOCAL_RELEASE_2026-09-25.md). Les étapes ci-dessous conservent l’historique des deux défauts corrigés.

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

## Deuxième défaut révélé après correction

Le [workflow c868337](https://github.com/JLG-WOCFR-DEV/Acier-corten-app/actions/runs/36138457120) franchit les tests et démonstrations Docker sur les deux architectures. Il s’arrête ensuite au contrôle des ressources : `preset-dense:source` et `preset-dense:thumbnail` diffèrent des empreintes embarquées.

La démonstration appelait `create_corpus.create()` avant l’analyse, réécrivant les exemples et leur manifeste. Le défaut est reproduit dans le conteneur local Python 3.12 : génération suivie de `sync_motif_library.py` échoue avec les mêmes deux différences. La cause exacte de la différence de sérialisation du motif dense n’est pas attribuée à l’architecture ; le défaut fonctionnel démontré est la modification des sources pendant une opération de consultation.

`run_demo.py` lit maintenant le manifeste et les fichiers versionnés. La régénération demeure une commande d’auteur explicite. Le test en sous-processus échoue avant correction parce que les fichiers sont remplacés, puis réussit après : même manifeste, mêmes octets, seulement les cas demandés et DXF produit. Les six tests ciblés G2/démonstration passent.

Les **16 cas avec maillage**, puis le contrôle de synchronisation, réussissent dans Docker x86 sans réseau et avec le seul script corrigé monté en lecture seule : `differences: []`. Aucun catalogue ni seuil numérique n’a été réécrit pour faire passer le contrôle. Les preuves sont conservées dans le [bilan JSON](../verification/pro68-ci-2026-09-25/verification.json). La nouvelle CI complète reste nécessaire avant de conclure sur les deux architectures.
