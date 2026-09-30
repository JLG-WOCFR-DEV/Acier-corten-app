# F05 — Bibliothèque orientée choix de motif

Date : 2026-09-30. Départ : `07f75b1`. La bibliothèque montre d’abord les motifs de l’atelier. Les formulaires ne sont pas refaits.

## Ce qui est livré

En 1280 × 720, Ramures et la première rangée sont visibles sans ouvrir un long préambule. Le titre, une phrase, la recherche par nom, la famille, le nombre de panneaux et la collection tiennent au-dessus de la grille. L’épaisseur, la masse et les démonstrations sont repliées. Les tests techniques sont dans ce second volet, pas dans la collection affichée par défaut.

La recherche « ramures » après la famille Végétal ne laisse que Ramures. Une recherche sans correspondance, ou le filtre 2 panneaux, dit « Aucun motif pour cette recherche » et propose Remettre à zéro. Remettre à zéro retrouve la collection atelier. Canopée et Horizon restent les motifs triptyques, à 3 panneaux.

La fiche reste dans la fenêtre. Elle affiche les dimensions, et l’ajourage, la masse, l’épaisseur et la densité seulement quand la géométrie de référence existe. Plein n’a pas cette référence : ses dimensions restent, sans masse inventée. Aucun qualificatif best-seller n’est affiché. Silhouettes et En situation restent deux présentations ; l’ambiance est une silhouette du SVG, pas un montage calculé.

« Importer mon fichier… » est un autre bouton. En aperçu navigateur il est désactivé, et l’action du motif est « Voir le motif ». Dans l’application, « Utiliser ce motif » envoie `create_motif_draft` avec l’identifiant et les options, sans chemin de fichier. L’import reste `new_project`, qui ouvre la boîte de fichiers. Ouvrir la bibliothèque demande la liste des copies. Reprendre un projet reste `open_project`. Aucune de ces décisions n’est un calcul.

Échap ferme l’aperçu de Ramures et rend le focus à « Voir Ramures ». La bibliothèque reste ouverte. Le texte à 200 % double la racine de 13 px à 26 px, sans défilement horizontal. La densité « 7 850 kg/m³ » reste entière. La même bibliothèque et le même atelier de démonstration sont montrés en clair et en sombre. Le thème ne change ni l’épaisseur ni la clé de scène.

## Preuves

Page Vite de cette construction, Chromium 152, `127.0.0.1:4177`. 23 contrôles, 0 échec : `checks.json`. Le premier motif commence à 265 px de haut dans une fenêtre de 720 px.

Tests frontend : 103 réussis, 0 échec. TypeScript réussi. Construction Vite réussie. La feuille `main` compte une fois `81.25%`. Elle n’a ni Geist, ni preflight, ni `@layer base`. Elle contient `@layer properties` et le nom `--primary` comme alias du jeton d’action. La feuille sonde est inchangée (`probe-Dd5wU4aY.css`).

Captures : `bibliotheque-clair-1280x720.png`, `bibliotheque-sombre-1280x720.png`, `atelier-clair-1280x720.png`, `atelier-sombre-1280x720.png`, `apercu-ramures-1280x720.png`, `bibliotheque-texte-200-1280x720.png`.

## Limites

Effort, jetons et durées non mesurés. La création native de Ramures et sa réouverture n’ont pas été jouées dans la fenêtre installée : l’aperçu navigateur ne crée pas de copie, le binaire debug n’a pas été reconstruit, et `release-58ba79ab89a0432c` n’a pas été remplacé. Le test de décision couvre l’opération, pas le dialogue du système. Le zoom 200 % est un `font-size` de page à 162,5 %, pas un réglage du système. Aucun solveur. Les formulaires ne sont pas réorganisés. F06 non commencé. Mac exclu. `ETAT_LIVRAISON.md` non mis à jour.
