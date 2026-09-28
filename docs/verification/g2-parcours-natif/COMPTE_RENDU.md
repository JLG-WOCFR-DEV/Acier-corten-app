# G2 — parcours natif Linux, 28 septembre 2026

Fenêtre Tauri de l’installation `release-a815ed6fceb140f7` (`current` → ce release), binaire `acier-corten-desktop`, `GDK_BACKEND=x11`. Les actions passent par l’arbre d’accessibilité de cette fenêtre. Aucun appel direct au worker, aucun navigateur.

Projet créé : `~/.local/share/acier-corten-app/projects/plein-20260928-053206-mtq12ubh`.

| Heure UTC | Étape | Constat |
|---|---|---|
| 05:32:06 | Bibliothèque → Tests techniques → Plein → Utiliser ce motif | Pas de sélecteur de fichier. Brouillon local créé. |
| 05:38:31 | Largeur 600 mm, hauteur 400 mm, épaisseur 2 mm | « Enregistrez ou abandonnez les réglages affichés… » affiché. Analyser inactif. `project.json` encore à 900 × 1 800 × 3. |
| 05:38:31 | Enregistrer | Fichier passé à 600 × 400 × 2. |
| 05:38:32 | Analyser | Refus. Fenêtre : « Analyse interrompue ». Worker : rapport largeur/hauteur différent, sans déformation automatique. Aucune révision. |
| 05:41:03 | Correction 450 × 900 mm, épaisseur 2 mm, même rapport que le SVG | Enregistré, puis analysé. Révision `revision-82ec2eaa9b2a`, `dirty` faux. |
| 05:42:39 | Configuration mécanique | Case « Étude de convergence (3 à 4 niveaux) » décochée avant le lancement. |
| 05:42:40 | Lancer, puis Annuler | Le bouton Annuler et le message d’annulation apparaissent. Le journal du processus ne contient pas d’opération `cancel`. |
| 05:42:46 | Second lancement | Terminé. Historique affiché : `aster · t 2 mm · 0,006789 mm · 6,359 kg · Configuration courante · Terminé`. |
| 05:42:52 | Dossier du projet | Deux `run.json`, aucun `study.json`. Les deux : Code_Aster, épaisseur 2 mm, déplacement 0,0067887 mm, masse 6,3585 kg, statut `completed`. |
| 05:42:53 | Exporter la revue | Le sélecteur « Dossier parent de l’export de revue » s’ouvre. Aucun dossier de revue n’est créé. |
| 05:45:01 | Fermer, relancer le même binaire, Reprendre Plein | Champs retrouvés : 450 mm, 900 mm, 2 mm. Historique des deux calculs toujours dans `project.json`. |

Le clic Annuler est arrivé après la fin du premier calcul : les deux résultats stockés sont `completed`. Ce n’est pas une annulation enregistrée.

L’export reste à faire à la main dans le sélecteur de dossier. Le zoom, WebGL et le lecteur d’écran ne font pas partie de ce parcours.
