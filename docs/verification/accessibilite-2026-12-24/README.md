# D7 · Accessibilité

24 décembre 2026. Tâche D7 de la [feuille de route](../../product/ROADMAP_CLAUSTRAS_2026-12-20.md).

## Ce qui change

- **Vue 3D au clavier** : flèches pour tourner de 10° (2° avec Maj), + et − pour zoomer, 0 pour recadrer, Entrée pour sonder le centre ou choisir un constat. Les touches s’affichent quand la vue a le focus. L’aperçu d’assemblage, le pliage et les modes de flambement tournent aussi aux flèches.
- **Vue 3D décrite en texte** : panneau, dimensions, champ affiché, échelle, constats, direction du regard.
- **Sonde par coordonnées** : X, Y et la face, au lieu de viser à la souris.
- **Annonces** : une zone dédiée dit comment une action se termine, sans répéter chaque étape. Les erreurs restent des alertes.
- **Focus visible** partout, vues 3D comprises, avec une croix au point que lira Entrée.
- **Contrastes** : texte secondaire, bords de champs et focus renforcés dans les deux thèmes.
- **Mouvement réduit** : plus d’animation ni de transition ; la séquence de pliage avance par étapes. Les couleurs forcées du système sont prises en charge.
- **Titres et noms** : un seul titre principal par écran, le nom du projet quand il est ouvert. Le nom lu d’un bouton reprend son texte visible.
- **Numéros des constats** lisibles à toute échelle du plan.
- **Couleurs** : les échelles scientifiques restent dans `plateGeometry.ts`, les couleurs d’état dans les tokens du thème.

## Contrôles de la feuille de route

| Contrôle | Preuve |
|---|---|
| Clair, sombre, 100 et 200 %, 960 × 540 | Douze écrans parcourus dans chaque configuration : aucun texte sous 4,5:1, aucun texte coupé, aucun débordement horizontal |
| Contraste des repères | Bords de champs et focus à 3:1 au moins, contrôlés sur la bibliothèque et les résultats, et par un test sur les tokens |
| Ordre Tab | Atteint la fin de chaque écran parcouru, sans piège |
| Échap | Dans l’application installée : la palette et « Cadrer l’image » se ferment et rendent le focus au bouton d’origine |
| Flèches | Dans l’application installée, avec de vraies touches : la vue tourne, la description suit, 0 revient de face |
| Annonce de fin | Dans l’application installée : « Projet ouvert. », « Réglages enregistrés. », « Analyse terminée. » |
| Annonce d’erreur | Dans l’application installée : une analyse aux proportions refusées produit une alerte |

## Défauts trouvés pendant la revue

- **Enregistrer ne disait rien.** La zone d’annonce existait mais aucun message n’y arrivait pour l’enregistrement, l’analyse, l’ouverture, l’annulation ou la correction. Corrigé, avec un test.
- **À 200 %, « 3D » montrait le plan.** La vue 3D s’ouvrait sous le plan, hors de l’écran. Elle s’ouvre maintenant sous les yeux ; le contrôle échoue sans la correction.
- **La lecture de la sonde passait sous la vue 3D** en largeur étroite, depuis D2. Corrigé et contrôlé.

## Vérifications

| Vérification | Résultat |
|---|---|
| Tests Python | 2 618 réussis, 1 ignoré ; aucun fichier Python n’est modifié |
| Tests de l’interface | 802 réussis |
| Recette `accessibility` | 17 contrôles, 18 avec le mouvement réduit |
| Autres recettes de navigateur | Réussies, sauf les deux réserves ci-dessous |
| Application installée | Revue sans écran, au clavier, en clair à 100 % et en sombre à 200 % |
| Taille | 2 231,5 Kio ; budget 2 230 → 2 234 (`main` 499 → 500, `Plate3D` 74 → 76) |

## Ce qui n’est pas vérifié

- **Aucun lecteur d’écran n’a été utilisé.** Les annonces et descriptions sont contrôlées dans la page, pas à l’oreille. Une séance humaine reste à planifier.
- Écran réel, macOS, Windows et carte graphique intégrée.
- Couleurs forcées : les règles sont écrites, pas revues sur un système qui les active.

## Réserves antérieures à D7

- La recette `workbenchViews` est périmée : elle attend 12 motifs, la bibliothèque en compte 23.
- La recette `planLayers` échoue en 1300 × 900, aussi sur la version précédente. Elle réussit en 1000 × 800, 1280 × 720 et 1440 × 900.
- **Brouillon, corrigé après D7.** Un brouillon enregistré n’était que masqué. Il revenait comme « Copie d’une autre configuration » dès l’enregistrement suivant, sans arrêt forcé. Enregistrer ferme maintenant la copie appliquée, et celle qu’une version antérieure avait laissée si elle porte encore les valeurs du projet. La copie d’une autre session reste proposée. Rejoué dans l’application installée : cinq enregistrements, puis réouverture, sans copie proposée ; une saisie interrompue reste récupérable.
- **« Enregistrer » pendant la copie, corrigé après D7.** Le bouton se grisait pendant l’écriture du brouillon, environ une seconde sur une machine chargée, et un clic à cet instant était perdu. « Enregistrer » et « Abandonner » restent maintenant actifs. L’enregistrement demandé attend la fin de la copie, puis prend la saisie du moment ; abandonner entre-temps l’annule. Rejoué dans l’application installée, moteur suspendu pendant la copie : clic, clic suivi d’une saisie, clic suivi d’un abandon, deux appuis sur le bouton de l’en-tête.
- `MotifMenu.tsx` et le `TrialDialog` de `PrivacyTrials.tsx` ne sont plus utilisés.
