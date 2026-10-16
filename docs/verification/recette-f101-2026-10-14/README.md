# F1.01 — Recette native groupée à exécuter

**Commencée, non terminée.** La ligne U2.06 a été observée KO le 16 octobre ; les autres lignes restent à exécuter. Le contrôle des applications natives est désactivé dans les outils de cette session. Une fixture navigateur, le worker réel ou un test Rust ne remplacent pas l’observation des fenêtres et dialogues Tauri.

## Préparer la séance

Utiliser un répertoire d’exercice distinct et le lancement habituel `bash scripts/start-desktop.sh`. Le build local antérieur porte l’empreinte `54fedd6ac5911129c7d4391b97cd082d9cf8d3fa414f5948b02475cfbd54dcdb` ; son [reçu](../implementation-d505-2026-10-14/native-receipt.json) comporte 248 entrées natives. Les sources ont changé avec les trois commits C0 du 16 octobre et le chantier B : ce reçu ne décrit plus le build courant, consigné ci-dessous. La [CI du commit poussé `32a4e07`](https://github.com/JLG-WOCFR-DEV/Acier-corten-app/actions/runs/38745065931) documente S0.03 et D5.05 ; elle ne valide pas les changements locaux du 16 octobre.

Le **nouveau build du 16 octobre**, construit après B et les couleurs du thème, porte l’empreinte `5fce989174248768605be5cd71f8116f5d518181fcacc56b7e0e449247497387`. Son [reçu courant](../c002-2026-10-16/native-receipt.json) contient 252 entrées ; son empreinte est `2ed10015008759c7ddf19601f2935861f95810ae7047ce7845e50255280fadf0`. La vérification binaire/sources passe. `native_ui_tested` reste `false` : toutes les lignes R16 ci-dessous attendent une observation de la fenêtre native. Si les sources changent, reconstruire de nouveau avant de les observer.

Prévoir les motifs du dépôt `examples/04-island.svg` (900 × 1 800 mm, îlot à relier), un motif simple et un triptyque. Relever OS, écran, facteur système, taille d’interface, version, empreinte du binaire et date. Garder une capture de chaque résultat observé, la copie d’exercice et le ZIP final ; noter les erreurs réelles plutôt qu’un succès présumé.

## Parcours sur le même build

| Référence | Action dans la fenêtre native | Résultat attendu | Observé |
|---|---|---|---|
| U2.06 — dialogues | Importer le SVG par le sélecteur système, puis annuler une seconde sélection. | Source et dimensions conservées ; annulation sans mutation ni message d’erreur. | **KO** le 16 octobre (Omarchy/Hyprland, portail de fichiers `flea`). L’import demande un dossier parent sans dire que le dossier du projet est créé automatiquement ; le sélecteur ne permet pas d’en créer un. Un SVG carré (`baseten-icon.svg`) est refusé sur la plaque 900 × 1 800 mm : « Rapport largeur/hauteur différent ». Le cadrage n’existe que pour PNG/JPEG ; aucun placement ni mise à l’échelle d’un SVG sur la plaque. |
| R16-1 | Importer un SVG depuis l’écran Projets. | Aucun dialogue de dossier ; projet créé dans `~/Documents/Acier Corten/<motif> <date>` ; chemin visible. | À faire sur le nouveau build |
| R16-1b | Outils › Nouveaux projets › Choisir un dossier, réimporter, puis revenir au dossier par défaut. | Le dossier choisi est utilisé et conservé après redémarrage ; le retour au défaut fonctionne. | À faire sur le nouveau build |
| R16-2 | Importer un SVG carré sur une plaque de 900 × 1 800 mm. | Le dialogue « Placer le motif sur la plaque » s’ouvre sans refus de proportions. | À faire sur le nouveau build |
| R16-3 | Glisser le motif, tirer une poignée d’angle, utiliser Ajuster, Remplir, Centrer, saisir X/Y et largeur, utiliser flèches et +/−. | Déplacement fidèle, proportions conservées et cotes en mm cohérentes ; motif hors plaque refusé avec « Motif hors de la plaque ». | À faire sur le nouveau build |
| R16-3b | Basculer « Évider le motif » / « Garder le motif en métal », confirmer, puis Analyser. | Le pourcentage de surface ajourée correspond au choix. | À faire sur le nouveau build |
| R16-4 | Modifier largeur, hauteur, nombre de panneaux et écart dans l’établi ; masquer puis afficher l’aperçu. | L’aperçu 3D suit sans saccade ; le choix Masquer / Afficher est mémorisé. | À faire sur le nouveau build |
| R16-4b | Ouvrir un projet de trois panneaux analysés. | L’aperçu montre les panneaux analysés, pas la source brute. | À faire sur le nouveau build |
| A4.03 | Analyser l’îlot, préparer une liaison dans Découpe, relire avant/après puis confirmer. Ouvrir « Revoir la découpe ». | Défaut localisé et changement explicite ; revue liée au dessin courant. | À faire |
| A4.04 | Renseigner le profil atelier et les paramètres de pliage utiles, fermer puis rouvrir le projet. | Valeurs conservées ; confirmation à renouveler après modification pertinente. | À faire |
| A4.05 | Ouvrir « Revoir le dossier » avant puis après renseignement de ses champs requis. | Checklist explicable et validation indisponible tant qu’une exigence manque. | À faire |
| A4.06 | Déclarer l’auteur et le relecteur d’exercice, valider puis retirer une revue. | Identités et historique visibles ; retrait explicite et accord rendu non courant. | À faire |
| A4.07 | Refaire les accords, modifier la quantité, enregistrer, puis reprendre la relecture. Observer aussi une erreur réelle et une action en cours si elles surviennent. | Accord périmé après changement ; consigne courte ; aucun ancien accord réactivé par erreur. Les états non rencontrés restent non recettés. | À faire |
| D5.01–02 | Après les accords courants, préparer le dossier puis ouvrir « Plans et versions ». Exporter et ouvrir le plan PDF. | Même révision, dimensions, unités, quantité et pièces ; cotations lisibles. | À faire |
| D5.03 | Télécharger le ZIP, le déplacer dans un autre dossier et l’ouvrir hors du projet. | PDF, SVG/DXF, manifeste et fiches accessibles ; contrôle du paquet déplacé cohérent. | À faire |
| D5.04 | Si une préparation/publication est réellement interrompue sur l’exercice, relancer et utiliser la reprise proposée. Consigner le point atteint. | Copie préservée, issue explicite, pas de faux succès ni seconde publication involontaire. Une simple annulation ne valide pas ce cas. | À faire |
| D5.05 | Préparer, annuler le dialogue Télécharger, télécharger effectivement, copier le résumé puis déclarer une transmission d’exercice. | Annulation silencieuse ; téléchargement/copie sans envoi ; déclaration séparée ; réception et accord atelier non confirmés. Aucun envoi réel. | À faire |
| HDPI et clavier | Refaire les actions principales à 200 %, en 4K puis fenêtre étroite ; utiliser Tab et rouvrir le projet. | Commandes lisibles et atteignables ; choix de taille conservé ; aucun contrôle masqué. | À faire |

## Consigner et décider

Pour chaque ligne : résultat, capture, révision/projet, message exact en cas d’échec, étapes de reproduction et correction nécessaire F1.02. Un cas non rencontré reste à faire. Les captures navigateur et résultats automatiques déjà disponibles peuvent aider au diagnostic, sans remplir la colonne Observé.

Les dix tâches A4.03–A4.07/D5.01–D5.05 gardent leur porte native tant que leurs critères ne sont pas observés. Le passage à `verified` exige aussi commit poussé et CI verte sur le travail concerné. Aucun de ces statuts n’est changé par la préparation de cette liste.

La session utilisateur U2.06 reste séparée, à organiser plus tard selon la demande de l’utilisateur. Cette recette technique ne compte pas comme test autonome par une personne sans aide.
