# F02 — Tokens et thèmes

Date : 2026-09-29. Départ : `20b85f2`. Écran pilote : la bibliothèque, ouverte au démarrage, avec la barre haute et les portails qu’elle ouvre (palette de commandes, aperçu, profil atelier, variante).

## Ce qui est livré

Tokens neutres sur `:root` et `html.dark`. Le choix Clair, Sombre ou Système est dans la barre, clé `oxypanel.theme`. Un script de même origine, `theme-init.js`, pose la classe `light` ou `dark` sur `documentElement` avant le module. Le mode système suit `prefers-color-scheme`. Clair et sombre ne le suivent pas. Une valeur autre que `light`, `dark` ou `system` est réécrite `system`. Une erreur de stockage laisse `system` et n’arrête pas la page.

Une seule `font-size` reste sur `:root` : `81.25%` dans `style.css`. La règle `font-size: var(--font-body)` a été retirée. `--font-body` vaut `1rem`, `--font-small` `0.9231rem`, `--font-title` `1.3846rem`. L’en-tête et le dialogue de commandes utilisent ces rem. À la police par défaut, la racine mesure 13 px et le titre de bibliothèque 31,9995 px. Une surcharge `html { font-size: 162.5% !important }` porte la racine à 26 px et le titre à 63,999 px. Ce n’est pas un réglage système à 200 %.

L’atelier importe `tailwindcss/theme.css` et `tailwindcss/utilities.css`. La feuille construite `main-CvpuqW6h.css` ne contient ni Geist, ni `@layer base`, ni le reset `border: 0 solid`. Ces couches restent sur la page sonde. `vite.config.ts` n’a pas été retouché : le plugin et les deux entrées viennent de F01. `components.json` pointe toujours vers la sonde. Le `ThemeProvider` officiel n’est pas monté. Alt+D reste le journal.

## Preuves

Page Vite de cette construction, Chromium, `127.0.0.1:4175`. 21 contrôles, 0 échec : `checks.json`.

- Rechargement : `dark` reste `dark`.
- `clair` stocké devient `system`.
- Démarrage sombre : au `domcontentloaded`, classe `dark`, fond `rgb(22, 23, 22)`.
- Système : le média sombre puis clair change la classe ; un choix explicite ne suit plus le média.
- Stockage qui lève : bibliothèque affichée, `data-theme=system`, aucune erreur de page.
- Édition : épaisseur 1 → 7,5, message non enregistré visible, `sceneKey` inchangée, aucune requête pendant la bascule. La copie `oxypanel.editing:` garde 7,5 et n’a pas de champ thème. Pas de clé `project.json`.
- Étude Ramures : le canevas 3D marqué reste le même nœud, l’axe de coupe reste X, la position 0,4, la phrase de sonde reste la phrase d’aide. Face +Z avait été demandée avant la bascule.
- Palette sombre : fond `rgb(34, 35, 32)`, texte `rgb(236, 234, 228)`.
- 1280×720 sans défilement horizontal. À 760×700 le sélecteur reste dans la barre, qui passe à 139 px de haut.

Captures : `bibliotheque-clair-1280x720.png`, `bibliotheque-sombre-1280x720.png`, `palette-sombre-1280x720.png`, `edition-sombre-1280x720.png`, `ramures-clair-1280x720.png`, `bibliotheque-sombre-760x700.png`.

Tests frontend : 93 réussis, 0 échec. TypeScript réussi. Construction Vite réussie.

## Limites

La fenêtre installée `release-58ba79ab89a0432c` n’a pas été rouverte ni remplacée. Le script n’a pas été observé dans la webview Tauri. La CSP laisse les scripts de même origine et n’autorise pas un script en ligne ; le script est donc un fichier. L’aperçu Vite n’applique pas cette CSP.

La bascule ne lance pas le worker dans cet aperçu : `isTauri()` est faux. Les coordonnées de caméra et une valeur numérique de sonde n’ont pas été lues. La preuve 3D est l’identité du canevas et les contrôles de coupe, pas une fenêtre native.

En sombre, les colonnes de l’atelier gardent des fonds crème codés en dur. Le dessin central suit le fond de page. Cette mixture reste pour F04. Les couleurs de contrainte, le métal 3D et le dégradé « en situation » ne sont pas des tokens d’interface.

Le doublement de police est une surcharge CSS, pas le réglage utilisateur à 200 % déjà mesuré en R5. Effort, jetons et durées non mesurés. Aucun solveur. F03 non commencé.
