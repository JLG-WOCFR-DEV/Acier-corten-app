# F06 — Formulaires de configuration

Date : 2026-09-30. Départ : `1f3a779`. La colonne de réglages groupe Dimensions, Matière, Appuis, Charges et Calcul. Le contrat mécanique et le worker restent inchangés.

## Ce qui est livré

En géométrie, le groupe Dimensions montre la largeur, la hauteur, le nombre de panneaux, l’intervalle et l’épaisseur, avec l’unité mm à côté de chaque longueur. L’en-tête de la colonne indique mm, MPa, m/s² et kg/m³. Une case numérique vide affiche « Saisie incomplète. Cette valeur n’est pas envoyée et aucune conversion n’est appliquée. » La lecture reste `valueAsNumber` : une valeur refusée n’est pas remplacée par zéro, et aucune conversion mm/m n’est ajoutée.

En mécanique, l’ordre est Appuis, Charges, Matière, puis Calcul. Le résumé de lancement cite le projet enregistré : panneau, dimensions, épaisseur, matière, appui, pression, gravité, solveur et étude de convergence ou calcul isolé. Il rappelle que le poids de référence n’est pas une charge. Quand la saisie diffère du projet, le résumé commence par « Valeurs affichées non enregistrées. Elles ne sont pas envoyées. » Une largeur affichée de 150 mm laisse donc le calcul décrit sur le panneau enregistré, ici 100 × 100 mm. Le solveur et la case d’étude de convergence restent visibles. La maille, l’ordre des contours et le raffinement Code_Aster sont dans « Réglages avancés », fermé. La ligne de ressources reste affichée : 2 CPU, 3 072 Mio, 360 s, sans changement automatique de solveur.

Un écart de rapport supérieur à 0,5 %, le seuil déjà utilisé par le lecteur SVG, place l’avis à côté de la largeur et de la hauteur. Pour 150 mm × 100 mm face à la dernière analyse acceptée 100 mm × 100 mm, le texte cite les deux dimensions et propose « Rétablir les proportions ». Rétablir reprend cette largeur et cette hauteur acceptées, laisse l’épaisseur inchangée et marque la saisie comme non enregistrée. Le message du worker « Rapport largeur/hauteur différent : recadrer explicitement l'image, sans déformation automatique. » reçoit le titre « Proportions refusées » et sa cause est jointe à l’avis. Les autres refus d’analyse gardent « Analyse interrompue ». Aucune commande de recadrage n’est ajoutée.

Les erreurs d’analyse, de configuration et de calcul s’affichent dans la colonne des paramètres lorsqu’un projet est ouvert et que la bibliothèque est fermée. Enregistrer reste désactivé dans l’aperçu navigateur. Abandonner y est utilisable : il revient au projet enregistré sans appeler le worker. Sous 600 px de haut, les mêmes groupes s’ouvrent dans le volet Paramètres. Le thème sombre laisse l’épaisseur à 1 mm et la clé de scène inchangée. Le fond mesuré de la colonne est rgb(34, 35, 32).

## Preuves

Page Vite de cette construction, Chromium 152, `127.0.0.1:4178`. 12 contrôles, 0 échec : `checks.json`. Aucune requête `calculate`, `analyze`, `configure` ou `view_3d`.

Tests frontend : 108 réussis, 0 échec, dont les 5 contrôles de `configurationForm.test.mjs`. TypeScript réussi. Construction Vite réussie. La feuille `main-BkyjQfRH.css` (103 410 octets) compte une fois `81.25%`. Elle n’a ni Geist, ni preflight, ni `@layer base`. Elle contient `@layer properties` et 18 occurrences de `--primary`. La feuille sonde reste `probe-Dd5wU4aY.css`.

La saisie `1.5` reste 1,5. Dans ce Chromium, le champ `type=number` transforme la frappe `1,5` en valeur « 15 » : aucun analyseur de virgule n’a été ajouté.

Captures : `formulaires-geometrie-clair-1280x720.png`, `formulaires-geometrie-sombre-1280x720.png`, `formulaires-proportions-clair-1280x720.png`, `formulaires-mecanique-clair-1280x720.png`, `formulaires-mecanique-sombre-1280x720.png`, `formulaires-fenetre-basse-1280x560.png`.

## Limites

Effort, jetons et durées non mesurés. La fenêtre installée n’a pas été ouverte, le binaire debug n’a pas été reconstruit, et `release-58ba79ab89a0432c` n’a pas été remplacée. Aucun solveur. Le refus d’analyse du worker n’a pas été provoqué dans la fenêtre : l’avis visible compare le rapport saisi à la dernière révision acceptée du projet de démonstration, et la phrase du worker est couverte par le test unitaire. Après Abandonner, une copie locale antérieure peut encore proposer « Réglages à récupérer » ; ce filet existait déjà. Le bandeau « Un dossier de revue » reste beige en thème sombre. Le zoom 200 % n’a pas été rejoué. F07 non commencé. Mac exclu. `ETAT_LIVRAISON.md` non mis à jour.
