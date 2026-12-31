# Recette des ajouts du 23 décembre dans l’application installée

**Lecture par la couleur, redressement et P4 fonctionnent de bout en bout dans l’application installée. Quatre défauts d’affichage trouvés et corrigés le même jour.** Base : `9a1db7c`, plus les corrections ci-dessous.

## Méthode

Installation par `scripts/install-pilot.sh` dans un préfixe séparé, lancée par son propre lanceur (WebKitGTK), avec un profil vide. Écran invisible, rendu logiciel, vrai pointeur et vrai clavier, dialogue de fichiers GTK. Fenêtre de 1440 × 940 en clair, 1024 × 747 et 1440 × 940 en sombre. Images du [pilote](../pilote-brise-vues-2026-12-22/README.md) ; leurs captures restent hors du dépôt, car ce sont des photos de vendeurs.

## Parcours

| Ajout | Image | Résultat |
|---|---|---|
| Lecture par la couleur | `a8746`, panneau devant un mur de briques | Avertissement affiché à 15 %, trois lectures proposées. La première, avec 100 mm² d’îlots retirés, passe de 822 observations à 1 et de « Non découpable » à « À faire valider » |
| Redressement | `6682f`, largeur corrigée à 1200 mm | Coins glissés puis ajustés aux flèches, loupe et aperçu justes, dessin fidèle. « Annuler » rend la photo et 900 mm, « Rétablir » rend le panneau droit, y compris après redémarrage. « Reprendre le redressement » retrouve les coins |
| P4, liseré au bord | `5118f` | « Métal absent au bord d’appui », repère sur le bord, Rigidité « À faire valider » |
| P4, panneau non porté | Panneau dessiné, 40 mm vides à gauche | « Panneau non porté », Rigidité bloquée ([capture](panneau-non-porte.jpg)) |

Échap ferme d’abord l’infobulle, puis le redressement seul, puis le placement.

## Défauts corrigés

| Défaut | Correction |
|---|---|
| **Le plan 2D du placement restait vide pour toute image importée**, jusqu’au premier geste. WebKit ne redessine pas un masque quand son image finit de charger. Antérieur aux ajouts, invisible dans Chromium | Le plan est peint une fois l’image décodée. Revu sur 9 premiers démarrages, puis avec un SVG ([capture](placement-sombre.jpg)) |
| Après l’annulation d’un redressement, un message comparait la photo au panneau redressé et proposait de « rétablir » ses proportions | Une analyse faite de l’autre côté d’un redressement ne sert plus de référence |
| Un repère au bord du panneau était coupé : « 66 » se lisait « 6 » | Le repère reste entier et couvre toujours le point |
| À l’ouverture, l’infobulle « Fermer le placement » cachait « Photo de biais : redresser » | L’infobulle des boutons de fermeture s’affiche à côté |

## Ce que la recette montre aussi

- **Sur une petite photo, le chiffre de rigidité dépend du placement des coins.** Pour `5118f` (3,7 mm par pixel), 0,1 % de décalage, soit un pas de flèche, fait passer la contrainte de 79 % à 66–71 % de la limite élastique. Le constat ne change pas ici ; près de 100 %, il le pourrait. [Mesuré et signalé depuis](../coins-et-rigidite-2026-12-23/README.md).
- La première lecture proposée peut changer pour la même raison : `16a0f` reçoit ici « Luminosité », meilleure que la proposition du pilote.
- Une valeur hors limites (plus de 100 mm² d’îlots) est signalée sous le champ, mais « Contrôler tous les panneaux » restait actif et ajoutait un message « Format refusé » sans rapport. **Corrigé** : le bouton est inactif tant que la valeur est refusée, et le message dit « Réglages à compléter · Corrigez les champs signalés ».
- Avec des centaines d’observations, les repères cachaient le dessin. **Corrigé** en 2D, en 3D et dans « Comparer le motif » : seuls les repères qui ont la place portent leur numéro, les erreurs d’abord ; les autres sont de petits points, qui s’ouvrent au clic. Zoomer fait apparaître d’autres numéros. `5118f` : 21 numéros et 76 points, 32 numéros à 244 %. `6682f` : 42 numéros et 397 points.
- Après l’ouverture de « Comparer le motif », les repères du dessin principal changeaient de couleur et, d’après leur style, prenaient les clics des outils Mesurer et Déplacer. **Corrigé** : leur style ne dépend plus de cette fenêtre, et Mesurer part bien d’un repère.
- Un trait gris vertical traversait parfois la fenêtre de placement. **Corrigé.** Cause : WebKitGTK peint par-dessus la fenêtre les barres de défilement des panneaux situés derrière, le temps qu’elles s’effacent. « Comparer le motif » était touchée aussi. Tant qu’une fenêtre est ouverte, seule celle de devant garde sa barre ; les autres reviennent à la fermeture. La règle ne vise que WebKit : Chromium, donc Windows, garde ses barres et sa mise en page.

## Niveau de vérification

Les quatre corrections ci-dessus ont été revues dans l’application installée le 23 décembre, sans écran, avec `5118f` et `6682f`, en clair ; le dessin 2D aussi en sombre. Trait gris : reproduit avant correction, puis absent dans le placement, la comparaison et le redressement, y compris en redimensionnant ce dernier (version finale vue en sombre).

Revu dans l’application installée. Les 743 essais de l’interface réussissent. Non vu : écran réel avec la carte graphique, macOS, Windows.
