# F01 — Frontière de migration

Date : 29 septembre 2026. Départ : `1da06b4`. Mission écrite dans cette session par Grok 4.7 (effort du lanceur non lu). La fiche roadmap nomme Sol ; le contrat ci-dessous est celui que F02 et F03 doivent suivre. `desktop/src/main.tsx` n’est pas réécrit.

Module testé : `desktop/src/shellContract.ts`. Preuve d’intégration : `docs/verification/f01-frontiere/`.

## Propriété des états

| État | Où il vit | Qui le lit |
|---|---|---|
| Projet ouvert, panneau, révision active | `data` dans `App` | vue, chiffres, historique, export |
| Calcul affiché | `runChoice`, puis le run du panneau (`sceneRun` / `latest`) | `summarizeRun`, `numericalVerdict`, dessin, 3D, export de revue |
| Copie en cours d’édition | `config`, drapeau `unsaved` | formulaire. `configure` part seulement à l’enregistrement explicite |
| Mode et vue métal | `mode`, `view` | onglets, Alt+1–4, effet `view_3d` |
| Scène 3D affichée | `scene` retenu seulement si sa clé égale `sceneKey` | `displayedScene`, `Plate3D` monté avec `key={sceneKey}` |
| Largeurs de colonnes | `localStorage` `oxypanel.panels` | coquille. Jamais `project.json` |
| Thème | préférence d’affichage, absente aujourd’hui | futur `oxypanel.theme`. Jamais le projet, la copie d’édition, ni un résultat |

Une seule sélection de projet, de panneau, de révision et de calcul alimente la vue, les chiffres, l’historique et l’export. `summarizeRun` lit uniquement le run sélectionné et vérifié. Le poids de référence est la masse × 9,80665 et n’est pas une charge appliquée. `numericalVerdict` laisse la qualification à « Non évaluée ».

`showLibrary` ouvre la bibliothèque sans effacer `config`. En fenêtre native, cette ouverture appelle `list_drafts`. Ce n’est pas un onglet d’atelier. Un changement de thème n’appelle pas `list_drafts`.

## Interfaces

Définies dans `shellContract.ts`, non montées dans l’atelier :

- `AppShellState` : sélection partagée, copie d’édition, vue (`mode`, `view`, `sceneKey`), thème.
- `NavigationTarget` : `geometry`, `mechanics`, `results`, `variants`, ou `library`.
- `InspectorContext` : panneau déjà sélectionné, mode, drapeau non enregistré.
- `ResultContext` : identité du calcul, statut d’exécution, libellé numérique, qualification fixe « Non évaluée ». `presentResult` pose cette qualification.

`themeChangeKeepsState` renvoie une liste d’opérations vide, la même copie et la même `sceneKey`. `navigationKeepsEditing` garde la copie. `tabChangeOperations` est vide : le clic d’onglet et Alt+1–4 ne font que `setMode` / `setView`.

`sceneReadOperation` reprend la garde actuelle de l’effet `view_3d`. Entrer dans Résultats peut demander une lecture `view_3d` de la scène sélectionnée, y compris quand le dessin affiché est encore 2D et qu’un calcul est choisi. Géométrie en 3D demande la même lecture, une fois par clé, hors occupé. Mécanique et Variantes n’en demandent pas. Cette lecture n’est ni `calculate`, ni `analyze`, ni `configure`. Le thème n’est pas une entrée de cette fonction : une bascule de thème ne change pas la clé, donc elle ne relance pas la lecture.

## Affichage après annulation

Politique exigée à partir de F08, enregistrée par `cancellationDisplay` :

- garder la dernière vue valide ;
- montrer la tentative annulée dans l’historique et le journal ;
- ne pas présenter de déplacement fictif ;
- une relance crée un nouvel identifiant d’exécution.

Comportement actuel, laissé en place : `calculate()` passe en Résultats / 3D et vide `runChoice` avant le retour du worker. Une annulation n’est pas un calcul terminé (`summarizeRun` exige `execution_status === 'completed'` et des résultats). L’historique affiche « Annulé ». `IssueNotice` titre « Calcul annulé ». La recette R3, sur la fenêtre installée, a vu la vue 3D automatique afficher « Opération interrompue » faute de carte de contraintes. La raison du run est « Annulé par l’utilisateur » dans `result/run.json` (`mechanical.py`) ; le champ `reason` de `project.json` reste vide. La ligne de journal « Worker calculate: completed » accompagne le retour de l’instantané interrompu. F08 harmonise l’affichage sans réécrire la commande d’annulation et sans migration destructive.

## Intégration retenue

shadcn 4.21.0, style `base-nova` (preset CLI `nova`, bibliothèque Base UI). Composants copiés depuis le scaffold officiel, pas générés dans l’atelier. React 19.3.0, Vite 8.3.0 et TypeScript 7.0.2 restent aux versions déjà installées.

| Paquet | Version |
|---|---|
| `@base-ui/react` | 1.8.0 |
| `class-variance-authority` | 0.7.1 |
| `cn` | 0.4.0 |
| `lucide-react` | 1.48.0 |
| `tailwindcss` | 4.3.3 |
| `@tailwindcss/vite` | 4.3.3 |
| `shadcn` | 4.21.0 |
| `tw-animate-css` | 1.4.0 |
| `@fontsource-variable/geist` | 5.3.0 |

`desktop/components.json` pointe le CSS vers `src/probe/shadcn.css`. Un futur `shadcn add` lancé dans `desktop/` ne réécrit donc pas `style.css`. TypeScript 7.0.2 refuse `baseUrl` ; l’alias `@/*` est déclaré par `paths` vers `./src/*`. Vite résout le même alias. React reste en 19.3.0, Vite en 8.3.0, TypeScript en 7.0.2.

Fichiers officiels copiés : `src/components/ui/button.tsx`, `src/components/ui/dialog.tsx`, `src/lib/utils.ts`, `src/components/theme-provider.tsx`. La page `probe.html` est la seule à importer `src/probe/shadcn.css`. L’atelier continue d’importer `style.css`, `view3d.css`, `workbench.css`.

## Reset CSS, dialogues, portails

Deux règles `:root` de taille existent déjà, dans la feuille produit, dans cet ordre : `style.css` pose `font-size: 81.25%`, puis `workbench.css` pose `--font-body: 13px` et `font-size: var(--font-body)`. La seconde gagne. Sur la page construite, la racine mesure 13 px ; porter `--font-body` à 21 px dans la page (sans modifier les sources) fait passer la racine à 21 px, puis le retrait de cette surcharge la ramène à 13 px. À la police par défaut, 81,25 % de 16 px vaut aussi 13 px, donc cette coïncidence ne se voit pas sans l’essai. F02 n’ajoute pas une troisième `font-size` sur `:root` et réconcilie le pourcentage R5 avec cette règle en px avant de changer les tokens. Le texte à 200 % n’a pas été rejoué dans F01.

`@import "tailwindcss"` (Tailwind 4.3.3) inclut une couche `base` qui annule marges, paddings et bordures. Le CSS officiel shadcn ajoute une couche `base` sur `*`, `body` et `html`, et importe Geist. Ces deux couches restent sur la page sonde. Pour l’atelier, F02 importe `tailwindcss/theme.css` et `tailwindcss/utilities.css`, exports présents dans 4.3.3, et laisse de côté `tailwindcss`, `tailwindcss/preflight.css`, la couche `base` de `shadcn/tailwind.css` et `@fontsource-variable/geist`.

Dialogues actuels, tous dans l’arbre React, aucun `createPortal` dans `desktop/src` :

| Surface | Mécanisme | Échap |
|---|---|---|
| `CommandPalette` | `<dialog>` + `showModal` | `onCancel` ferme et rend le focus |
| `WorkshopProfile` | `<dialog>` + `showModal` | ferme hors occupation |
| `ProjectVariantDialog` | `<dialog>` + `showModal` | ferme hors occupation |
| `MotifMenu`, `PrivacyTrials` | `role="dialog"` dans un fond | fermeture par le fond |
| Aperçu de motif | `<aside>` | Échap en capture, ignoré si la cible est dans `dialog` ou `[role=dialog]` |

Le dialogue shadcn (Base UI) passe par un portail vers `body`. La classe de thème se pose sur `documentElement`. Une classe posée seulement sur `.app` manquerait ce portail. L’aperçu de motif continuera d’ignorer Échap lorsqu’un `[role=dialog]` est la cible.

Le `ThemeProvider` officiel pose `light` ou `dark` dans un `useEffect` (un flash clair reste possible) et bascule le thème sur la touche D nue, sans Ctrl, Alt ni Meta, hors champ de saisie. Alt+D ouvre déjà le journal de débogage. Ce fournisseur n’est pas monté sur l’atelier. La page sonde le monte avec la clé `oxypanel.theme.probe` pour prouver le portail ; F02 n’en copie pas l’écouteur D. F02 écrit `oxypanel.theme`, récupère une valeur invalide vers `system` via `readThemePreference`, et applique la classe dans un script bloquant avant le premier rendu. Le mode système suit le changement système. Les modes clair et sombre ne le suivent pas.

## Périmètre laissé en place

Inchangés : `perform`, `summarizeRun`, `numericalVerdict`, `plateGeometry`, `panelCoordinates`, `settingsRecovery`, les commandes worker, `style.css`, `workbench.css`, `main.tsx`. Le thème n’importe pas le moteur Python et ne recalcule ni contrainte ni déplacement. Les tests de session existants restent la régression de la copie non enregistrée et de la réponse 3D tardive.

## Transmission F02

Écran : tokens seulement. Fichiers concernés : `style.css`, `workbench.css`, feuilles de composants, `index.html`, `vite.config.ts`, et les fichiers de thème nouveaux. Critères : fonds, textes et portails de l’écran pilote sur les tokens neutres ; clair, sombre et système ; préférence `oxypanel.theme` relue au rechargement ; valeur invalide ramenée à `system` ; script avant peinture, sans flash clair au démarrage sombre ; bascule pendant une édition qui garde la copie, le drapeau non enregistré, la `sceneKey`, la caméra, la coupe et la sonde ; aucune opération worker ; la préférence ne s’écrit pas dans `project.json` ni dans un résultat ; interaction mesurée entre `81.25%` et `--font-body: 13px` ; pas de troisième `font-size` sur `:root` ; pas de preflight Tailwind ni de couche `base` shadcn dans les CSS de l’atelier ; Geist reste hors de l’atelier.

## Transmission F03

Composants, une variante par besoin réel : Button, Input/Field, Select, Tabs, Dialog/Sheet, DropdownMenu, Tooltip, Badge, Alert, Table, primitives de disposition nécessaires. Source : registre `base-nova`, versions déjà verrouillées. Critères : états normal, survol, focus, désactivé, chargement et erreur lisibles dans les deux thèmes ; nom accessible ; un clic n’émet pas deux commandes ; les champs numériques gardent unités et comportement ; Échap et retour du focus pour les dialogues, y compris face à l’aperçu de motif ; le portail reçoit le thème depuis `documentElement` ; construction TypeScript et Vite. Le démonstrateur reste local. `main.tsx` n’est réécrit qu’avec le premier écran qui consomme ces composants.
