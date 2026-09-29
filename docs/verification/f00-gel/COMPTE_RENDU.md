# F00 — gel de la livraison R5, 29 septembre 2026

Revérification avant commit, sur l’arbre local encore basé sur `4882e8b`. Aucun solveur. Le release installé n’est pas reconstruit.

## Installation et sources

| Objet | Identité |
|---|---|
| `current` | `release-58ba79ab89a0432c` |
| `previous` | `release-a815ed6fceb140f7` |
| Version annoncée | 0.1.0, créée `2026-09-28T19:05:17Z` |
| Binaire | `bin/acier-corten-desktop.bin`, SHA-256 `8bf10dfc0bb740e697fa8ce1dc1f7458bba9444369e10c86768e23093b6dff79`, 203 572 280 octets |
| Worker | 89 fichiers, empreintes du `release.json` concordantes, octets identiques à `4882e8b` |

Le reçu de construction de ce release reprend les empreintes de `desktop/src/MotifGallery.tsx`, `motifGallery.css`, `localProjects.css` et `style.css` telles qu’elles sont dans `4882e8b`. Les quatre fichiers modifiés par R5 ont d’autres empreintes. Cette installation ne contient donc pas la livraison R5.

## Preuves déjà écrites, non rejouées

| Dossier | Nature | Rejeu F00 |
|---|---|---|
| `r1-installation` | Préfixe, diagnostic hors dépôt, export sur copie. Fenêtre non ouverte. | Non |
| `r2-parcours-natif` | Fenêtre de `release-58ba79ab89a0432c` | Non |
| `r3-annulation` | Fenêtre installée, deux annulations puis une relance | Non |
| `r4-sonde-coupe` | Fenêtre installée, sonde et coupe, sans nouveau solveur | Non |
| `r5-bibliotheque` | Chromium sur Vite : 1 280×720, 1 280×560, texte 200 %, Échap | Non pour 560 et 200 % |

## Revérification exécutée

`npm --prefix desktop test` : 87 réussites, 0 échec. `./desktop/node_modules/.bin/tsc -p desktop/tsconfig.json --noEmit` : succès. Une première invocation de `tsc` visait un `tsconfig.json` à la racine, qui n’existe pas ; elle ne constitue pas un échec du projet.

Page Vite `http://127.0.0.1:5173`, Chromium sans fenêtre, 1 280×720, police par défaut. Racine 13 px, titre 32,0 px, action 12,0 px, débordement horizontal 0. L’aperçu Ramures garde l’image, « 7 850 kg/m³ » et la mention du bas dans la fenêtre. Échap sur le dialogue Commandes ferme ce dialogue et laisse l’aperçu ouvert. L’Échap suivant ferme l’aperçu et rend le focus à « Voir Ramures ».

## Limites

Aperçu navigateur, pas la fenêtre de `release-58ba79ab89a0432c`. Texte 200 %, 1 280×560, lecteur d’écran et création native d’un projet ne sont pas rejoués ici. `orca` et Impeccable ne sont pas utilisés. Mac exclu. Aucun solveur.
