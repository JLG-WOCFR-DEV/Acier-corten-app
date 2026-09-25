# PRO-5.1 — Installation Linux indépendante du dépôt

État : binaire reconstruit, worker installé et protocole vérifié hors checkout. La porte native L1 reste ouverte : aucune nouvelle recette graphique Tauri n’est revendiquée.

## Défaut corrigé

L’installateur copiait le binaire présent dans `target/debug` sans vérifier son origine. Le fichier local datait du 24 septembre, avant les modifications de la bibliothèque et des résultats, alors que pip installait les sources Python actuelles. Ce mélange pouvait livrer une ancienne interface avec un nouveau worker.

Le script de construction enregistre maintenant les empreintes des entrées avant compilation, puis refuse de produire sa preuve si elles changent pendant la construction. La preuve lie sources frontend/Rust, configuration, dépendances verrouillées, motifs, ressources publiques, frontend compilé et empreinte du binaire. Le manifeste du préfixe la conserve.

Avant toute modification du préfixe, l’installation refuse une preuve absente/illisible, un binaire différent ou des sources modifiées. Elle revérifie la concordance avant copie. Si une interface est déjà installée, l’absence de binaire source ne permet pas de la conserver silencieusement en mettant seulement à jour le worker. Il s’agit d’une protection contre les incohérences accidentelles, sans signature cryptographique de distribution.

## Recette exécutée

Le binaire Linux a été reconstruit avec `custom-protocol`. Le préfixe de test se trouve hors du dépôt, dans `/tmp/acier-pro51.T2XDwn/prefix`. La première tentative d’installation a échoué sur la résolution DNS de PyPI dans l’environnement restreint ; la reprise avec accès réseau autorisé a réussi. Aucun `docker pull` ni calcul solveur.

Depuis `/tmp`, avec le Python installé en mode isolé `-I` :

- 27 motifs créés et réouverts, empreintes sources concordantes, sans import du checkout ;
- anciens alias conservés et géométrie des trous ronds analysée ;
- catalogue et brouillons consultés par des processus worker distincts ;
- Canopée créée à 1,5 mm et 8 000 kg/m³, options retrouvées après redémarrage ; analyse des trois panneaux : 13,11672755530644 kg, conforme à la surface de référence ;
- 37 modules Python installés identiques aux sources actuelles ;
- CLI installée accessible ; diagnostic avec PATH dépourvu de Docker : Docker absent et deux solveurs `docker_unavailable`, sans téléchargement ;
- aucune bibliothèque dynamique déclarée manquante par `ldd` sur le binaire installé.

Tests rapides : **277 réussis, 1 ignoré, 12 désélectionnés** en 27,64 s. Après ajout de quatre cas de preuve illisible, tests ciblés de construction/distribution : **14 réussis, 1 ignoré**. Build TypeScript/Vite et compilation Rust réussis. L’avertissement existant sur la taille du chunk Three.js reste présent. `git diff --check` réussi.

[Relevé vérifiable](PRO5_INSTALL_2026-09-25.json). Journaux et manifeste installés recopiés dans `artifacts/pro51-install-2026-09-25/`.

## Limites restantes

Les outils disponibles ne pilotent pas l’application native. L’absence de dépendances dynamiques manquantes ne prouve pas que la fenêtre s’ouvre ou que les clics Tauri fonctionnent. Restent à exécuter : lancement graphique depuis le préfixe, choix d’un motif sans dialogue, import, modification, fermeture et réouverture, annulation et export.

Le préfixe reste un pilote local avec environnement Python. Il ne remplace pas un installateur signé, une mise à jour atomique, une validation Mac ARM ou un test SSH. Les données métier et la qualification mécanique restent hors de cette recette.

IA prévue : Sol medium pour installation et recette, revue ciblée du refus d’une interface périmée. Aucune escalade Astra. Modèle/effort réels et coût non observables consignés nuls.
