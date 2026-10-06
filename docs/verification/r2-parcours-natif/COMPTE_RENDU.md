# R2 — parcours natif jusqu’à l’export relu, 29 septembre 2026

Fenêtre Tauri de l’installation `release-58ba79ab89a0432c` (`current`), binaire `acier-corten-desktop`, `GDK_BACKEND=x11`. Les actions passent par l’arbre d’accessibilité de cette fenêtre. Aucun appel direct au worker pour créer le dossier. Aucun solveur.

## Plein, calcul déjà terminé

Projet repris : `~/.local/share/acier-corten-app/projects/plein-20260928-053206-mtq12ubh`. Pas de sélecteur de fichier. Réglages affichés : 450 × 900 mm, 1 panneau, intervalle 30 mm, épaisseur 2 mm. Les deux calculs restent `Terminé`, 0,006789 mm, 6,359 kg, configuration courante.

| Heure UTC | Étape | Constat |
|---|---|---|
| 22:43:09 | Exporter la revue | Le sélecteur s’intitule « Dossier parent de l’export de revue ». Le champ d’emplacement est ouvert par l’action du sélecteur, le dossier `/tmp/r2-revue-parent` est indiqué, puis Ouvrir. |
| 22:43:09 | Dossier créé | Barre d’état : « Dossier de revue créé : /tmp/r2-revue-parent/Revue-Acier-1790635389174 ». |
| 22:43 | Inspection | `acier-corten review-inspect` : `verified`, projet Plein, révision `revision-82ec2eaa9b2a`, 1 pièce, 2 calculs Code_Aster `completed`, `purpose` `review_only_not_approved_for_manufacturing`, 78 fichiers. |
| après fermeture | Relance, Reprendre Plein | Mêmes dimensions. Historique des deux calculs toujours affiché. `project.json` inchangé : SHA-256 `c99ed3021864fc5b58e75781e0375792570348566751161dd53932e1bb7060a3`. |

Le choix du motif intégré et le sélecteur de destination sont distincts. « Utiliser ce motif » ne demande pas de fichier. « Exporter la revue » ouvre uniquement le dossier parent.

## Fentes décalées

Bibliothèque, collection atelier, bouton « Utiliser ce motif » de la carte Fentes décalées. Aucun sélecteur de fichier. Projet `fentes-decalees-20260928-224722-mtc1yr0i`, réglages d’origine 900 × 1800 mm, épaisseur 3 mm.

Analyse géométrique terminée, révision `revision-977200baefcb`. Export du même sélecteur vers le même dossier parent : `Revue-Acier-1790635666876`, 22:47:46 UTC. Inspection `verified`, 12 fichiers, aucun calcul mécanique joint. Le paquet Plein voisin reste `verified`.

Fermeture puis réouverture : 900 × 1800 × 3 mm, Enregistrer inactif.

## Proportions du SVG

Sur Fentes décalées, largeur portée à 600 mm puis enregistrée. Hauteur laissée à 1 800 mm. L’analyse refuse. Aucune nouvelle révision à cet instant : la révision active reste `revision-977200baefcb`, `dirty` vrai. Les 600 × 1 800 mm sont conservés tels quels.

La fenêtre affiche « Analyse interrompue », puis « Cette opération ne fournit pas de nouvelle géométrie contrôlée. » La phrase d’action visible ensuite parle des contours, des unités et de la vectorisation. La cause exacte est dans « Cause et détail technique » : « Rapport largeur/hauteur différent : recadrer explicitement l'image, sans déformation automatique. »

Le retour à 900 mm, enregistré, laisse `dirty` vrai : un enregistrement qui a déjà rendu le projet à réanalyser ne se réinitialise pas tout seul. Une nouvelle analyse au rapport d’origine réussit et crée `revision-1a48fda7f3ae`. `dirty` redevient faux. Le paquet déjà exporté continue de désigner `revision-977200baefcb`.

## Limites

Les deux côtés de l’export Plein sont les calculs déjà présents, pas une comparaison d’épaisseurs. Fentes décalées n’a pas de résultat mécanique : le dossier est une revue de géométrie. La barre d’état n’est pas exposée dans l’arbre d’accessibilité ; elle a été lue sur la capture en plein écran. Mac exclu. `ETAT_LIVRAISON.md` n’est pas modifié. Aucun solveur.
