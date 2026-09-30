# F07 — Résultat sélectionné et états scientifiques

Date : 2026-09-30. Départ : `dea3f7f`. Chaque chiffre affiché appartient au calcul sélectionné. L’exécution, la vérification numérique et la qualification restent trois états distincts. Le worker n’est pas modifié.

## Ce qui est livré

`presentCalculation` lit un seul calcul. Il publie son identifiant, sa révision, son panneau, son épaisseur, son déplacement, sa contrainte, sa masse, son poids de référence et la force de gravité appliquée. Une géométrie n’est associée que si elle porte le même identifiant. Un identifiant demandé et absent ne reprend pas les chiffres d’un autre calcul.

Une exécution annulée, échouée, dépassée, en cours ou incomplète ne publie pas de déplacement, même si un nombre reste dans le fichier. L’historique utilise cette même lecture. Une configuration non courante, ou une saisie non enregistrée, est marquée ancienne et conserve les chiffres de son calcul.

Un calcul isolé reste « Non étudiée · calcul isolé ». Une étude dont les preuves ne satisfont pas le critère reste « non convergée ». La qualification physique reste « Non évaluée », y compris lorsqu’aucune limite matière n’est renseignée. Le poids de référence, à 9,80665 m/s², reste séparé du poids propre appliqué. Le thème ne fait pas partie du modèle.

Dans la fenêtre, le bandeau cite le calcul et la révision. Le passage de `calculation-f622eb0a8ec3` (1 mm, 0,65875 mm) à `calculation-9b2393f02841` (3 mm, 0,024398 mm) change l’épaisseur, la masse, le poids de référence et le déplacement ensemble. L’historique sélectionné suit cette ligne. En thème sombre, le bandeau d’ancienne configuration utilise le fond d’avertissement rgb(34, 35, 32) pour le menu et rgb(58, 50, 32) pour le bandeau, et les chiffres ne changent pas.

## Preuves

Page Vite de cette construction, Chromium 152, `127.0.0.1:4179`. 13 contrôles, 0 échec : `checks.json`. Aucune requête `calculate`, `analyze`, `configure` ou `view_3d`.

Tests frontend : 115 réussis, 0 échec, dont les 7 contrôles de `resultPresentation.test.mjs`. TypeScript réussi. Construction Vite réussie. La feuille `main-EDfbmdeA.css` (103 565 octets) compte une fois `81.25%`. Elle n’a ni Geist, ni preflight, ni `@layer base`. Elle contient `@layer properties` et 18 occurrences de `--primary`. La feuille sonde reste `probe-Dd5wU4aY.css`.

Captures : `resultats-courant-clair-1280x720.png`, `resultats-ancien-clair-1280x720.png`, `resultats-ancien-sombre-1280x720.png`.

## Limites

Effort, jetons et durées non mesurés. La fenêtre installée n’a pas été ouverte, le binaire debug n’a pas été reconstruit, et `release-58ba79ab89a0432c` n’a pas été remplacée. Aucun solveur. Le projet de démonstration ne contient que des calculs terminés : l’annulation, l’échec, l’étude non convergée et l’absence de limite matière sont couverts par les tests du modèle. Si l’identifiant retenu appartient à un autre panneau, l’atelier affiche encore le premier calcul du panneau courant. Le fond papier du contour 2D et la feuille de la vue 3D ne sont pas repris. F08 non commencé. Mac exclu. `ETAT_LIVRAISON.md` non mis à jour.
