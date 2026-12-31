# D3 · Calques du plan 2D

23 décembre 2026. Tâche D3 de la [feuille de route](../../product/ROADMAP_CLAUSTRAS_2026-12-20.md).

## Ce qui change

- **Le plan zoomé remplit sa zone.** Il n’est plus coupé au cadre de la plaque au repos. Mesure, déplacement et tracé d’un pont fonctionnent sur toute la zone.
- **Un menu « Calques »** à côté d’« Exporter ». Un calque sans contenu reste dans la liste, grisé, avec la raison. Les choix sont conservés d’une session à l’autre, sauf « Ajouts et retraits », affiché à chaque démarrage. Rien ne change dans le DXF ni dans le SVG.
- **Une loupe du constat choisi** : la largeur mesurée par l’analyse, le minimum attendu et sa mention « provisoire ». Sans largeur connue, « À mesurer » et un accès à l’outil de mesure. La loupe passe à gauche quand elle couvrirait l’endroit qu’elle agrandit.
- **Une légende** ne nomme que ce qui est dessiné.

| Calque | Couleur | Sans la couleur | Par défaut |
|---|---|---|---|
| Noir et blanc | Métal noir, vides blancs | | Non |
| Traits de coupe | Noir bordé de blanc | Double trait | Non |
| Réserves pleines du brief (cadre et zones) | Violet | Lignes horizontales, tirets et points, R1, R2… | Non |
| Zones protégées tracées dans l’atelier | Vert | Croisillons, trait plein, P1, P2… | Oui |
| Métal ajouté | Bleu | Hachures montantes, + | Oui |
| Métal retiré | Rouge | Points, tirets, − | Oui |
| Risque local | Rouge brique | Disque plein : à corriger. Disque clair : à vérifier | Oui |

Une proposition montre désormais d’office le métal ajouté et retiré ; il fallait auparavant cocher une case dans les réglages.

## Choix à connaître

- Un constat choisi **dans la liste** est centré dans le plan, agrandi au moins 2,5 fois. Choisi **sur le dessin**, il est déjà visible : le plan ne bouge pas, seule la loupe se centre dessus.
- La loupe ne mesure rien. Elle montre la valeur de l’analyse, avec des flèches seulement si le dessin confirme deux bords à cette distance. Une largeur moyenne n’est pas présentée comme une cote locale.
- Les minimums affichés viennent des seuils du projet. Ils restent provisoires tant qu’Oxymax ne les a pas confirmés.

## Défauts trouvés pendant la revue

| Défaut | État |
|---|---|
| La barre de défilement du plan traversait le menu ouvert | Corrigé : le menu s’ouvre vers la gauche, dans la zone du plan |
| La loupe couvrait un constat choisi en haut à droite | Corrigé |
| Les poignées d’un pont grossissaient avec le zoom et cachaient le pont ; sa cote était illisible | Corrigé : taille constante à l’écran. Présent avant D3 |
| La légende annonçait des risques masqués pendant une correction | Corrigé |
| À 960 points, « Calques » et « Exporter » prenaient une seconde ligne à la tôle | Corrigé : icônes seules |
| Croix de la loupe invisible en thème sombre | Corrigé |

## Vérification

Revu dans l’application installée, sans écran, sur des copies de test :

| Contrôle demandé par D3 | Résultat |
|---|---|
| Un clic sur un constat centre sa région | Constats 10 et 11 d’une photo à 98 constats : centrés à 250 % |
| L’élément reste identifié après zoom | Numéro et halo hachuré conservés |
| Largeur non déterminée | « Métal détaché » affiche « À mesurer » ; « Découpes trop proches » affiche 3,64 mm, minimum 8 mm (provisoire) |
| Monochrome : ajout, retrait, verrouillage | Distincts. Pont ajouté, simplification avec + et −, zone protégée et réserve côte à côte |

Vus aussi : pont tracé hors du cadre de la plaque au repos, thème sombre, 200 %, 960 × 540, vue 3D associée, placement du motif.

Tests : 763 tests de l’interface, parcours de navigateur dont 22 contrôles propres aux calques à deux tailles (Chromium sans fenêtre). Suite Python : 2 610 réussites et un échec au premier passage, un test de durée (`test_worker_trace_c1`) qui réussit seul. Le bundle passe à 2 169 Kio, budget relevé de 2 154 à 2 170 avec sa raison.

Non vu : écran réel, impression en noir et blanc, macOS, Windows, lecteur d’écran.

## Limites

- Pendant une correction, les numéros des constats sont masqués ; le constat choisi garde son halo, sans son numéro.
- La loupe cache les repères placés dessous. Il faut la fermer ou déplacer le plan pour les atteindre.
- Les calques n’existent pas dans la vue 3D, dont les repères ne distinguent pas la gravité (D5).
- À 200 % dans une fenêtre de 960 points, il faut faire défiler pour voir la tôle.
