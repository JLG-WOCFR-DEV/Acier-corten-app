# F01 — preuve de frontière, 29 septembre 2026

Contrat : `docs/implementation/F01_FRONTIERE.md`. Départ `1da06b4`. Aucun solveur. Le release installé n’est pas remplacé. `main.tsx`, `style.css` et `workbench.css` restent les fichiers de l’atelier.

## Ce qui est figé

Le module `desktop/src/shellContract.ts` décrit la sélection partagée, la copie d’édition, la navigation, l’inspecteur et le contexte de résultat. Un changement de thème garde la copie et la clé de scène, et n’émet aucune opération worker. Le clic d’onglet non plus. Entrer dans la scène sélectionnée peut encore demander une lecture `view_3d`, une fois par clé. La politique exigée après annulation est de garder la dernière vue valide ; le comportement actuel, laissé en place, ouvre la 3D et signale l’interruption.

## Intégration

shadcn 4.21.0, style `base-nova`, Base UI. Versions exactes dans le contrat. La page `probe.html` est seule à charger le CSS officiel, donc le preflight et Geist. L’atelier construit ne charge que `assets/main-DJVxAbg5.css`.

## Navigateur

Chromium sans fenêtre, page Vite construite `http://127.0.0.1:4175`, 1 280×720.

| Page | Observation |
|---|---|
| Atelier | Une feuille, racine 13 px, bouton « Capacités » en `rgb(255, 254, 251)`, classe `html` vide, clés `theme` et `oxypanel.theme` absentes |
| Sonde | Bouton « Ouvrir le dialogue », classe `html` `light` |
| Dialogue | Titre « Dialogue de sonde », portail `dialog-content` → `dialog-portal` → `body`, hors de `#root` |
| Échap | Dialogue invisible, focus rendu à `#open-probe` |
| Touche D sur la sonde | Classe `dark`, écriture de `oxypanel.theme.probe` seulement |
| Retour atelier | Fond crème inchangé, `oxypanel.theme` toujours absent |

Les deux déclarations `:root` sont dans la feuille produit, `81.25%` puis `var(--font-body)`. Porter `--font-body` à 21 px fait passer la racine de 13 px à 21 px. La règle en pixels gagne. Le texte à 200 % n’est pas rejoué.

Couleurs calculées du dialogue, après l’animation d’ouverture : titre `oklch(0.145 0 0)`, description `oklch(0.556 0 0)`.

## Tests et construction

`npm --prefix desktop test` : 92 réussites, 0 échec, dont les 5 cas du contrat et les 5 cas de session déjà présents. `tsc -p desktop/tsconfig.json --noEmit` : succès, après retrait de `baseUrl`, refusé par TypeScript 7.0.2. `npm --prefix desktop run build` : succès, entrées `index.html` et `probe.html` séparées.

`cargo build --locked -j 2 --features custom-protocol` : succès en 2,4 s. Le binaire de debug `desktop/src-tauri/target/debug/acier-corten-desktop` (203 694 312 octets) contient `probe.html`, `probe-BnrviJcX.js`, `probe-WiikQuxt.css` et `main-o4pFKu_m.js`. Les noms d’assets de la construction précédente (`index-BawlSJNU.js`) n’y sont plus. Les chaînes du dialogue sont compressées dans ce binaire ; elles ont été lues sur la page Vite, pas par une fenêtre native.

## Limites

La page exercée est la construction Vite, pas la fenêtre de `release-58ba79ab89a0432c`, et ce release n’est pas remplacé. Le fournisseur de thème officiel n’est pas monté sur l’atelier : sa touche D reste active sur la seule page sonde. Texte 200 %, lecteur d’écran et ouverture native de `probe.html` non exécutés. Mac exclu. `orca` et Impeccable non utilisés. Aucun solveur.
