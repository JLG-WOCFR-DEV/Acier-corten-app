# G8 — huit motifs du catalogue, 28 septembre 2026

Ce ne sont pas des ventes ni des best-sellers. Sept dessins viennent de `decorative_motifs.py` (`original_deterministic_design`). Plein vient de `examples/01-solid.svg` (`project_example`). Les SVG sont ceux du dépôt. Aucun fournisseur d’images n’a été appelé : l’import local n’a pas besoin de clé.

Chaque cas a suivi le même parcours, dans `/tmp/g8-corpus`, hors de la bibliothèque personnelle : copie du motif, puis analyse géométrique. Aucun solveur. Le temps est le chronomètre du script, pas celui d’un opérateur à l’atelier. Aucun nettoyage n’a été nécessaire. Aucun motif n’a été rejeté.

| Motif | Évidements | Ouverture | Masse à 3 mm | Import | Analyse | Statut |
|---|---:|---:|---:|---:|---:|---|
| Ramures | 14 | 68,4 % | 12,04 kg | 0,013 s | 0,102 s | périmètre supporté |
| Feuilles larges | 21 | 18,1 % | 31,23 kg | 0,010 s | 0,088 s | périmètre supporté |
| Frondes jumelles | 52 | 12,6 % | 33,36 kg | 0,011 s | 0,307 s | périmètre supporté |
| Bambou | 10 | 66,1 % | 12,94 kg | 0,013 s | 0,126 s | périmètre supporté |
| Chevrons | 9 | 17,9 % | 31,31 kg | 0,010 s | 0,033 s | périmètre supporté |
| Treillis | 28 | 24,6 % | 28,75 kg | 0,010 s | 0,051 s | périmètre supporté |
| Cellules | 45 | 60,6 % | 15,04 kg | 0,011 s | 0,362 s | périmètre supporté |
| Plein | 0 | 0 % | 38,15 kg | 0,011 s | 0,015 s | périmètre supporté |

La masse utilise 7 850 kg/m³ et 3 mm, qui sont les références du catalogue, pas un stock.

## Profil et revue

Sur le projet Plein, les dix rubriques du profil atelier sont remplies par « non fourni », statut provisoire, aucune confirmation. L’export `revue/` a été inspecté : `verified`, but `review_only_not_approved_for_manufacturing`. Cela ne qualifie pas la tôle.

## Données absentes

Nuance et fiche matière, stock d’épaisseurs, quantités, convention DXF, largeur minimale des ponts, évidements minimaux, bordures, tolérance, finition, manutention. Charges, cadres, fixations, seuils de résistance et essais : il faut les données de l’atelier et un ingénieur. Aucune de ces valeurs n’a été inventée ni confirmée.
