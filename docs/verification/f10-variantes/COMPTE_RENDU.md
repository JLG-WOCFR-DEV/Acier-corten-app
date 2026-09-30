# F10 — Variantes et comparaison

Date : 2026-09-30. Départ : `a338b0a`. Le tableau des épaisseurs se lit, se trie sur les valeurs calculées, et l’export garde la sélection du clic.

## Ce qui est livré

Une bande identifie les épaisseurs, la matière, les charges, les appuis et la révision du lot figé. Les en-têtes séparent la grandeur et l’unité. Le tri suit les nombres réellement affichés : une masse nulle reste un zéro, une tentative annulée, échouée ou refusée reste absente et passe en dernier. L’ordre enregistré du lot et la liste préparée ne bougent pas.

La courbe ne relie que les points calculés. La légende nomme ces points et signale les absents. Le segment reste visuel, sans optimum. Les noms enregistrés s’affichent en entier et peuvent passer à la ligne. Le contrat de saisie, 120 caractères, copie locale, annuler et rétablir, n’est pas modifié.

Changer A ou B retire la comparaison affichée. L’export du lot et celui de deux projets recopient la sélection au moment du clic, avant le choix du dossier. Une superposition refusée ou une comparaison incompatible continue d’afficher les écarts déjà produits. Le fond du tableau, des courbes et des champs du lot suit le thème. Le papier du contour 2D reste clair.

## Preuves

Page Vite de cette construction, Chromium 152, `127.0.0.1:4182`. 33 contrôles, 0 échec : `checks.json`. Aucune requête calculate, analyze ou view_3d.

Le lot `variant-study-4529ffc5702b` affiche 1 / 1,5 / 2 / 3 mm, l’acier élastique générique expérimental, le pourtour encastré, la pression 1E-5 MPa, la gravité 0 ; 0 ; 0 m/s² et `revision-fbba2e46a339`. Le tri croissant du déplacement place 3 mm, puis 2 mm, 1,5 mm et 1 mm. Le rapport σ/fy reste « — » : la limite élastique est absente. Après comparaison de A (1 mm) et B (1,5 mm), choisir B sur 3 mm retire les vues et indique que la sélection a changé. Le contraste de la révision dépasse 4,5:1 en clair et en sombre.

Les essais unitaires couvrent l’annulation, l’échec, une preuve refusée, le zéro, un nom de 120 caractères, et une sélection figée alors que les index changent ensuite. L’aperçu ne contient pas de ligne annulée ni échouée. Le bouton d’export est désactivé hors de l’application installée : le gel de la sélection est celui de l’essai, pas un dossier écrit.

Tests frontend : 130 réussis, 0 échec, dont les 7 contrôles de `comparisonDisplay.test.mjs` et les 6 de `variantForm.test.mjs`. TypeScript réussi. Construction Vite réussie. La feuille `main-CFtLSmfb.css` (106 619 octets) compte une fois `81.25%`. Elle n’a ni Geist, ni preflight, ni `@layer base`. Elle contient `@layer properties` et 18 occurrences de `--primary`. La feuille sonde reste `probe-BTxrR1Ur.css`.

Captures : `lot-clair-1280x720.png`, `courbes-clair-1280x720.png`, `selection-changee-1280x720.png`, `lot-sombre-1280x720.png`, `fenetre-basse-1280x560.png`, `fenetre-etroite-390x844.png`.

## Limites

Effort, jetons et durées non mesurés. La fenêtre installée n’a pas été ouverte, le binaire debug n’a pas été reconstruit, et `release-58ba79ab89a0432c` n’a pas été remplacée. Aucun solveur. La comparaison numérique est celle de la page Vite, pas une capture de la fenêtre installée. Le dialogue de dossier n’a pas été ouvert. Les règles de compatibilité n’ont pas été modifiées. Le papier du dessin 2D reste clair. F11 non commencé. Mac exclu. `ETAT_LIVRAISON.md` non mis à jour.
