# PRO89 — sélection et navigation clavier accessibles

27 septembre 2026. Correction locale Codex, sans appel Grok et sans calcul mécanique.

## Défauts reproduits

Dans la palette, Flèche bas changeait le bouton surligné mais aucun état sélectionné n’apparaissait dans l’arbre d’accessibilité : le champ de recherche n’avait pas de descendant actif et le bouton choisi n’avait pas d’état ARIA de sélection. Les étapes de l’atelier, le panneau affiché et le résultat de l’historique utilisaient également seulement une classe visuelle.

Le parcours corrigé a révélé deux autres détails : le conteneur défilant pouvait entrer dans le parcours Tab du navigateur ; après réduction de fenêtre, la dernière commande choisie pouvait devenir partiellement masquée.

## Changements

La recherche expose un combobox lié à une liste d’options, avec une seule option sélectionnée, son identifiant actif et son indisponibilité explicite. Les flèches conservent le focus de saisie ; Entrée n’exécute que les commandes disponibles ; Échap ferme et restitue le focus. Une recherche sans résultat ne conserve pas d’identifiant actif. L’index reste borné même après Flèche bas sur une liste vide.

Tab circule entre la recherche et Fermer ; les options se parcourent aux flèches. La commande active est amenée dans la zone visible lors du changement de sélection, de recherche ou de taille de liste. Un observateur de taille est déconnecté à la fermeture. L’aide clavier est visible et reliée à la recherche.

Les boutons d’étape, de panneau et d’historique exposent leur état pressé. La navigation est nommée « Étapes de travail ». Les calculs et leurs états ne sont pas modifiés.

Référence utilisée pour la gestion du focus actif, les rôles et la navigation : [W3C APG — Combobox](https://www.w3.org/WAI/ARIA/apg/patterns/combobox/). Cela ne remplace pas une recette avec un lecteur d’écran réel.

## Recette effectuée

- Dans l’application navigateur réelle, Flèche bas jusqu’à la dernière commande : une seule option sélectionnée, focus conservé dans la recherche, défilement de la liste et sélection présents dans l’arbre d’accessibilité.
- Recherche sans résultat puis Flèche bas/Entrée : aucune exécution, palette conservée, aucun descendant actif.
- Commande « Lancer le calcul » indisponible dans le navigateur : état sélectionné/indisponible exposé, Entrée sans effet.
- Échap : fermeture et retour au bouton « Outils & commandes ».
- Tab puis Maj+Tab : Fermer puis recherche, sans arrêt dans le conteneur de défilement.
- « Capacités » et « Configuration mécanique » exécutées depuis la recherche : destination correcte, dialogue fermé.
- Démonstration réelle conservée : étape Résultats sélectionnée puis Configuration mécanique ; panneau 01 sélectionné ; passage au calcul Aster historique 3 mm, état pressé cohérent avec le sélecteur du calcul.
- Réduction de 1280 à 320 px après choix de la dernière commande : option entièrement visible après correction. Document 305/305 px, sans débordement horizontal.
- 78 tests frontend existants réussis ; construction TypeScript/Vite et Tauri. Aucun test d’instantané CSS ajouté. L’avertissement de taille du module 3D > 500 kB reste connu.

[Résultats de la recette](../verification/pro89-keyboard/browser.json), captures [desktop](../verification/pro89-keyboard/01-selected-command.png) et [320 px](../verification/pro89-keyboard/02-palette-320.png). La première capture précède l’ajout de l’observateur de taille ; la seconde vérifie la version finale après redimensionnement.

## Limites restantes

La recette vérifie le navigateur, le clavier et l’arbre d’accessibilité. La synthèse vocale d’un lecteur d’écran et les interactions dans la fenêtre Tauri installée ne sont pas revendiquées. Le raccourci de zoom essayé dans le navigateur intégré n’a pas changé les dimensions observées : **zoom 200 % toujours non vérifié**, et la largeur 320 px ne s’y substitue pas.

Les comparaisons et l’export ne font pas l’objet d’une nouvelle recette complète dans ce lot ; leurs preuves PRO85–PRO87 restent distinctes. La recette native de bout en bout et la validation du pli résiduel restent ouvertes. Mac exclu de la tranche demandée. Le routage de modèle n’a pas été modifié ; aucune escalade Astra.

Installation vérifiée : `release-de4da467424f4946`, 84 fichiers worker ; version précédente `release-9a4fce46a9f64851`. [Preuve](../verification/pro89-keyboard/installation.json). Le paquet contient aussi le module expérimental PRO88 ; aucun résultat de cette campagne n’est ajouté à l’interface.
