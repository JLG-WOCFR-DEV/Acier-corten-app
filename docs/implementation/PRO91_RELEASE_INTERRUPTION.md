# PRO91 — reprise des mises à jour Linux interrompues

27 septembre 2026. PRO-5.2 ; poursuite locale des tests de panne envisagés pour PRO82. Grok n’a pas participé à ce lot.

## Défaut reproduit

Avant correction, une activation préparait `previous` puis remplaçait `current`. Si le second remplacement échouait, la version courante restait utilisable mais `previous` pointait désormais vers cette même version : le retour à la version antérieure était perdu. Le test de reproduction échouait avec `release-222…` au lieu de `release-111…` ([sortie avant correction](../verification/pro91-release-interruption/before.log)).

## Correction

La bascule conserve un journal écrit atomiquement avant toute modification des sélecteurs. Il enregistre la version courante, la précédente et la cible. Le remplacement atomique de `current` détermine si la nouvelle version a été activée.

- Avant activation : la reprise restaure le sélecteur précédent d’origine.
- Après activation : la reprise conserve la nouvelle version et le retour vers celle qui la précédait.
- En cas d’erreur ordinaire : la reprise est tentée immédiatement. Une activation réellement effectuée n’est pas présentée comme non effectuée parce que le nettoyage du journal échoue.
- Après arrêt brutal : `installation-recover` reprend la bascule sous verrou, sans demander un autre changement de version. La prochaine installation ou activation traite aussi le journal avant de poursuivre.
- `installation-list` expose `pending_activation` sans modifier les sélecteurs.

Un journal tronqué, un chemin extérieur, un fichier inconnu remplaçant `previous` ou des sélecteurs modifiés entre-temps provoquent un refus conservant les éléments pour examen. Un lien symbolique de lanceur, même pendant vers une cible inexistante, est refusé avant installation.

La commande publique est `acier-corten installation-recover --prefix PREFIXE`. Depuis des sources à jour, le secours `.venv/bin/python -m oxypanel.releases recover --prefix PREFIXE` reste disponible lorsqu’aucune version active ne fournit cette commande. Le README précise ces parcours.

## Preuves

42 tests Python ciblés réussis, 1 test d’intégration ignoré. Ils couvrent versions, diagnostic, distribution et 15 nouveaux cas de panne/reprise. Les arrêts forcés sont de vrais `SIGKILL` dans des processus séparés sur des préfixes synthétiques, avant/après remplacement de `current`, y compris lors d’une première activation. Le système libère bien le verrou ; les processus suivants reprennent la transaction. Les contenus des versions et des projets témoins restent identiques.

Les essais incluent le CLI public, le code de sortie 2 sur journal tronqué, le verrou entre processus, une erreur de nettoyage après activation, une nouvelle activation après interruption, un sélecteur étranger et un lien de lanceur pendant.

Installation réelle : `release-94db0bdbc4cf475c`, précédente `release-d9cb19e584754f02`. Les 85 fichiers worker concordent avec les sources. Le binaire graphique de PRO90 est réutilisé après vérification de son reçu, ses sources n’ayant pas changé. Les commandes installées `installation-list` et `installation-recover` réussissent sans journal en attente ; les deux sélecteurs et les 81 fichiers du projet de test réel restent inchangés.

[Preuve de l’installation](../verification/pro91-release-interruption/installation.json), [recette reproductible](../verification/pro91-release-interruption/verify_installed.py). Cette recette prend le verrou du préfixe et nécessite les droits correspondants. Aucune interruption forcée n’a été appliquée au préfixe utilisateur.

## Limites et suite

La garantie testée porte sur les erreurs de fichiers et l’arrêt d’un processus. Elle ne constitue pas une qualification de résistance à une coupure électrique ou à une corruption du système de fichiers. Le journal ne migre aucun projet et ne rend pas compatibles des schémas différents. La récupération des sélecteurs ne remplace pas la vérification des fichiers d’une version avant son activation.

Aucun calcul mécanique lancé, aucun changement visuel ni nouvelle recette Tauri. Le parcours graphique installé, les données atelier et la convergence du résidu plastique restent ouverts. Tests frontend/Rust non répétés pour ce changement Python. Aucune consommation de tokens ou affectation réelle de modèle/effort non mesurée n’est revendiquée.
