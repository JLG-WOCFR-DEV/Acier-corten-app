# PRO85 — Identifier et comparer les réglages des projets

26 septembre 2026. Suite de PRO-4.2 et de la duplication indépendante PRO84.

## Livré

La bibliothèque présente l’épaisseur, le matériau, les dimensions et l’origine de chaque variante. Un raccourci « Vos projets » conduit depuis l’en-tête à la liste locale. Deux projets prêts peuvent être sélectionnés pour consulter les réglages côte à côte ; le filtre affiche les différences par défaut. Les unités, la source importée, sa signature, la révision et les données de limite élastique sont conservées. Les valeurs absentes sont indiquées comme non renseignées.

Actualiser relit les projets et retire de la comparaison un projet devenu absent ou incomplet. Les anciens résumés sans métadonnées restent ouvrables, mais ne sont pas comparés. Le worker utilise le projet validé, sans lire les champs de résultats, analyser ou calculer ; une source altérée produit une entrée incomplète sans résumé utilisable.

Cette comparaison concerne les réglages enregistrés. Elle ne conclut pas à l’égalité des géométries corrigées ni à la compatibilité mécanique ; ces limites figurent dans la vue. Les lots d’épaisseurs conservent leur comparateur de résultats. Le comparateur de résultats entre projets arbitraires reste à développer.

## Validation

- 19 tests Python ciblés réussis : bibliothèque et variantes. Le nouveau test contrôle deux configurations différentes, leur origine, l’absence d’écriture/lecture de résultats/calcul, puis une source altérée. Une première exécution avait échoué sur le mauvais nom de fonction dans le test ; corrigé en analyze_project.
- 78 tests frontend réussis ; TypeScript/Vite et construction Tauri réussis. Avertissement existant de taille du module 3D conservé.
- Recette du composant réel avec données simulées dans le navigateur : cases activées au clavier, troisième sélection désactivée, différences 3/1 mm et 210000/180000 MPa, filtre complet, remise à zéro, disparition d’un projet après actualisation, comparaison sans différence et reprise d’un ancien résumé.
- À 320 px : largeur utile et largeur totale 305 px ; seul le tableau défile (560 px dans 257 px). Flèche droite sur la région focalisée : défilement horizontal 40 px. Captures inspectées, aucune assimilation à un zoom texte 200 %.
- Worker installé exécuté hors dépôt avec stockage isolé : création d’un motif, duplication, changement d’épaisseur/module puis liste de deux projets concordante. Huit fichiers inchangés par la lecture, aucun solveur démarré.
- Installation release-063e660bd0e04fc8 ; précédente release-396e4bef7b8443a1. Reçu de construction et 81 fichiers worker vérifiés.

[Preuves et protocole reproductible](../verification/pro85-project-comparison/). Les projets de recette restent dans artifacts/pro85-installed-2026-09-26/. La recette graphique Tauri complète, le lecteur d’écran et le zoom texte 200 % restent ouverts. Partie Mac exclue.
