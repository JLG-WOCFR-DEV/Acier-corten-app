# Bilan de la 3D et scène jardin — 26 octobre 2026

Revue de la vue 3D de l'établi (`Plate3D`), de l'aperçu des plaques (`PlatesPreview3D`) et des constats en 3D. Chromium sans interface, WebGL 2 par SwiftShader, piloté par le protocole DevTools : clics réels sur le canevas, pas d'événements simulés dans la page.

## Recettes exécutées

| Recette | Résultat |
|---|---|
| `platesPreview` (attendait un navigateur WebGL 2) | 13/13 après correction de la fixture |
| `pairedViews` | 20/20 |
| `journey` (bibliothèque → motif → 3D → planche → découpe → dossier) | 11/11, aucune erreur console |
| Sonde 3D (`probe3d`) : Face, Dos, coupe Z à 50 %, changement de résultat, rotation | +Z 80 MPa, −Z 20 MPa, coupe → −Z 20 MPa, puis 10 MPa ; la sonde s'efface au changement et survit à une rotation |
| Constats (`findings3d`) : clic au centre | sélectionne le constat central |

## Défauts trouvés et corrigés

- **Face avant mouchetée à la coupe 100 %.** Le plan de coupe par défaut tombait exactement sur la face +Z : des fragments coplanaires étaient coupés au hasard et laissaient voir la face −Z ([avant / après](clip-before-after.jpg), carte de von Mises). À 100 %, le plan passe maintenant juste au-delà de la tôle ; la position affichée ne change pas. Les teintes Corten mesurées bougent d'au plus une unité (3 mois `#9D5835`, 1 an `#6D4032`).
- **Constats immobiles sur la déformée amplifiée.** Les disques suivent maintenant le déplacement amplifié du nœud de maillage le plus proche.
- **Recette `platesPreview` muette.** La fixture remplaçait `WebGLRenderer.prototype.render`, que three.js définit par instance : elle n'observait jamais la scène. Elle passe par `Scene.onBeforeRender`.
- **`PCFSoftShadowMap` retiré de three.js 0.186** (avertissement à chaque ouverture de l'aperçu des plaques) : remplacé par `PCFShadowMap`, déjà le repli effectif.
- **Bord du fond studio visible** en vue 3/4 : la couleur de fond reprend celle du fond éclairé (`#efefef`).

## Scène jardin (V7)

À partir de 400 mm de côté, l'ambiance Jardin ajoute deux poteaux de 60 mm contre les chants et une silhouette de 1,75 m, pieds au sol, à gauche et en retrait ([3/4](garden-iso.jpg), [Face, Côté, 3/4, Dos](garden-presets.jpg)). Le cadrage et l'ombre couvrent la scène entière. Ce sont des repères d'échelle illustratifs : ni fixation, ni entraxe, ni hauteur de pose ; les calculs, le DXF et la masse n'en tiennent pas compte. L'export PNG le dit. Sous 400 mm (chute, détail), rien n'est ajouté.

## Ce qui reste hors de portée de cette revue

- Rendu natif (WebKitGTK, WebView2) et vrai GPU : recette native R1–R30.
- Perte du contexte WebGL : message et retour au dessin 2D, pas de relance sur place.
- Trame de la tuile Corten aux stades 2 semaines et 1 mois sur une grande tôle (M5).
