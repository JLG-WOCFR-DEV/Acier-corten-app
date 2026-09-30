# F03 — Composants partagés

Date : 2026-09-30. Départ : `bd91ee5`. Démonstrateur : `probe.html`, hors de l’atelier. `desktop/src/main.tsx` n’est pas réécrit.

## Ce qui est livré

Composants officiels `base-nova`, CLI `shadcn@4.21.0` déjà verrouillé, lancés depuis `desktop/`. Le bouton et le dialogue de F01 n’ont pas été réécrits. Ajoutés : Input, Field, Select, Tabs, Sheet, DropdownMenu, Tooltip, Badge, Alert, Table. Field apporte Label et Separator, les deux primitives qu’il utilise. Aucune version de `package.json` n’a bougé. `field.tsx` reçoit l’import React manquant : le fichier généré employait `React.ComponentProps` sans l’importer, et TypeScript le refuse.

Une variante par besoin. Le bouton d’action reste la variante par défaut. Désactivé et chargement sont des états de ce bouton (`disabled`, `aria-busy`), pas de nouvelles variantes. L’alerte neutre dit qu’une épaisseur est acceptée ; l’alerte destructive dit qu’elle est refusée. Le badge reste la variante par défaut.

La page sonde montre ces états en clair et en sombre. Le thème s’écrit seulement dans `oxypanel.theme.probe`. `oxypanel.theme` reste absent. Le portail du dialogue et celui du volet sont sous `documentElement`, pas dans `main`. Leur fond suit la classe `dark` ou `light`.

L’épaisseur lit `valueAsNumber`, comme le champ de la bibliothèque, et passe par `motifOptionsValid`. L’unité affichée reste le mm. `7.5` est retenu comme `7,5 mm`. Une valeur vide n’est pas zéro. `-1` reste affiché dans le champ et n’est pas retenu. Changer la famille affichée ne change ni la valeur ni l’unité.

Deux clics sur « Lancer la commande » donnent le compte 2. Le bouton indisponible et « Calcul en cours » restent à 0. Le menu « Noter une action » compte 1. Le select « Géométrique » compte 1.

Échap ferme le dialogue et rend le focus à `#open-probe`, pendant que l’aperçu local reste ouvert. Un second Échap ferme cet aperçu et rend le focus à `#open-preview`. Le volet se ferme de la même façon vers `#open-sheet`. La bibliothèque réelle ignore Échap tant que la cible est dans `[role=dialog]`, puis le ferme et rend le focus à « Voir Ramures ». La décision est la fonction `motifPreviewStaysOpen`, partagée avec `MotifGallery`.

## Preuves

Page Vite de cette construction, Chromium 152, `127.0.0.1:4175`. 21 contrôles, 0 échec : `checks.json`.

Contrastes mesurés, texte composé sur le fond :

| État | Clair | Sombre |
|---|---|---|
| Commande | 17,18 | 14,23 |
| Titre | 19,80 | 18,97 |
| Désactivé et chargement | 5,09 | 3,22 |
| Erreur d’épaisseur | 4,77 | 6,21 |
| Dialogue | fond `oklch(1 0 0)` | 17,18, fond `oklch(0.205 0 0)` |
| Infobulle | 19,80 | — |

Le survol change le fond du bouton. Le focus clavier pose un anneau de 3 px (`oklab(0.708 0 0 / 0.5)` en clair, `oklab(0.556 0 0 / 0.5)` en sombre). À 390 px de large, le défilement horizontal vaut 0.

Tests frontend : 95 réussis, 0 échec. TypeScript réussi. Construction Vite réussie. La feuille `main` n’a ni Geist ni `@layer base`. Ces couches restent sur la sonde.

Captures : `sonde-clair-1280x720.png`, `sonde-sombre-1280x720.png`, `erreur-clair-1280x720.png`, `dialogue-sombre-1280x720.png`, `sonde-clair-390x844.png`.

## Limites

La fenêtre installée `release-58ba79ab89a0432c` n’a pas été rouverte ni remplacée. Le binaire de debug n’a pas été reconstruit : il embarque encore la sonde de F02. Aucun solveur. `main.tsx` n’est pas migré. F04 n’est pas commencé.

Le bouton de fermeture officiel garde le nom accessible « Close ». L’infobulle du registre n’a pas de rôle ; la sonde lui passe `role="tooltip"` et `aria-describedby`. Le contraste du bouton désactivé en sombre est 3,22, au-dessus de 3 et sous 4,5. La capture claire montre encore l’infobulle, le pointeur étant resté sur « Unité ».

La feuille de l’atelier grossit parce que Tailwind voit les classes des nouveaux fichiers. Elle ne reçoit pas le preflight ni la couche `base`. L’aperçu Ramures de la bibliothèque s’est encore ouvert. Texte 200 %, lecteur d’écran et fenêtre native non exécutés. Mac exclu. Effort, jetons et durées non mesurés. `ETAT_LIVRAISON.md` n’est pas mis à jour.
