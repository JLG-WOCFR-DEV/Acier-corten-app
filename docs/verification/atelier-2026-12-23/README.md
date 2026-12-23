# D2 · Atelier en trois volets

23 décembre 2026. Tâche D2 de la [feuille de route](../../product/ROADMAP_CLAUSTRAS_2026-12-20.md).

## Ce qui change

- **La tôle au centre**, réglages à gauche, constats à droite. La plaque entière tient dans sa zone, quelle que soit la hauteur de la fenêtre.
- **Trois tailles**, mesurées en points à l’échelle d’affichage choisie : trois volets à partir de 1 050, un volet à côté de la tôle de 700 à 1 049, un volet par-dessus la tôle en dessous de 700. L’ancienne feuille « Paramètres » disparaît.
- **Une barre unique** : « Réglages », panneaux, état du projet, vues, « Constats » avec leur nombre.
- **Une proposition se décide en haut** : « Abandonner la proposition » et « Appliquer et réanalyser » restent visibles quel que soit le volet ouvert. « Enregistrer » et « Abandonner » restent au bas des réglages tant qu’une saisie attend.
- **Rien ne se perd en changeant d’écran** : zoom et centre par panneau, constat choisi par panneau, défilement, critère ouvert et valeurs tapées, y compris derrière la bibliothèque. Cette mémoire dure le temps de la session.
- **Le clavier revient au bon endroit** : rouvrir un volet rend le champ ou la commande qu’on y avait laissé ; Échap ferme le volet et revient à son bouton. Une proposition prend le focus, l’abandonner le rend à la commande de départ, un refus aussi.

## Défauts trouvés pendant la revue

| Défaut | État |
|---|---|
| Après 0,7 s de pause dans la saisie, la copie de récupération bloquait les réglages environ 0,4 s : le champ perdait le focus et la suite de la frappe | Corrigé. Présent avant D2 |
| Une copie d’une session précédente affichait « Opération interrompue » alors que rien n’avait échoué | Corrigé : le message demande un choix |
| « Copie d’une autre configuration » ne pouvait pas être écartée et occupait l’atelier en permanence | Bouton « Écarter cette copie » ajouté |
| La cote de largeur passait sur deux lignes au-dessus d’une plaque étroite | Corrigé |
| Le parcours `journey.browser.mjs` s’arrêtait à l’étape Découpe | Corrigé, il va au bout |

## Vérification

Revu dans l’application installée, sans écran, sur une copie de test :

| Contrôle demandé par D2 | Résultat |
|---|---|
| Appliquer et Abandonner à 960 × 540 | Visibles tous les deux, sans défilement. Atteints aussi à 200 % (1 366 × 768) |
| Parcours au clavier seul, à 200 % | Entrée sur « Relier l’îlot » → proposition → Tab, Entrée : abandonnée, retour sur « Relier l’îlot » ; puis appliquée, retour dans les constats |
| Message visible | Refus de proportions dans les réglages s’ils sont ouverts, sinon en bandeau de 92 px |
| Réouvrir rend le focus | Champ « Épaisseur » retrouvé, avec sa valeur 4,55 non enregistrée |
| Saisie continue | « 4 », pause, « .5 », pause, « 5 » → 4,55, sans perte de focus |
| Contexte par panneau | Zoom et constat choisi retrouvés sur chacun des deux panneaux ; triptyque et vues 3D et Planche cotée parcourus |

Fenêtres vues : 1 440 × 940, 1 366 × 768, 1 024 × 700, 960 × 540, 720 × 540, en clair et en sombre.

Tests : 756 tests de l’interface ; huit parcours de navigateur, dont l’atelier à quatre tailles (Chromium sans fenêtre). La suite Python n’a pas été relancée : aucun fichier Python ne change.

Non vu : écran réel, macOS, Windows, lecteur d’écran.

## Limites

- Une fois zoomé, le dessin reste coupé au cadre de la plaque. Sur une plaque étroite dans une petite fenêtre, la zone utile est mince. Sujet de D3.
- La vue 3D reste serrée à côté du plan à 960 points de large. Sujet de D5.
- Une saisie enregistrée peut revenir comme « Copie d’une autre configuration » au changement de réglages suivant : le moteur ne ferme pas la copie quand elle est enregistrée. Elle peut maintenant être écartée, la cause reste.
- Un pont proposé annonçait 45 constats restants ; la nouvelle analyse en compte 46, un « Métal fin » de plus. L’écran affiche bien le résultat de l’analyse. L’écart vient du moteur et reste à expliquer.
- Un pont refusé parce que la pièce est trop étroite s’affiche encore « Opération interrompue » ; la vraie raison est dans « Détails ».
