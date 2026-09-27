# PRO87 — Export autonome de comparaisons historiques

27 septembre 2026. Implémentation et vérification locales Codex. Grok non exécuté pour ce lot : transmission à xAI refusée par le contrôle automatique, autorisation explicite en attente. Mission bornée dans `GROK_TESTS_PRO87.md`.

## Comportement

Après sélection et comparaison de deux calculs enregistrés, « Exporter cette comparaison » propose un dossier parent dans l’application installée. Un nouveau sous-dossier contient un rapport HTML autonome, les valeurs CSV/JSON, les cas transportables, les géométries exactes et les fichiers des deux résultats avec leurs manifestes. L’épaisseur affichée est celle du calcul historique, même si le projet a ensuite été modifié.

Les contextes incompatibles restent exportables pour lecture séparée, sans écarts calculés. L’export ne lance aucun solveur et ne modifie pas les projets. Les sélections devenues obsolètes sont refusées. Un dossier existant ou situé dans un projet source est refusé. Les limites de volume de sauvegarde sont réutilisées ; une interruption conserve un marqueur `INCOMPLETE` et ne publie pas un dossier vérifié.

`acier-corten comparison-inspect --package DOSSIER` vérifie les fichiers, leur confinement, les empreintes de géométrie, les cas, les résultats, le dernier niveau des études, les états numériques et la cohérence des écarts. Les cas portables utilisent une source locale au paquet. Les manifestes ne constituent pas une signature de qualification.

## Vérification

- 31 tests Python ciblés réussis, 1 ignoré dans la suite 3D ; aucune campagne Docker ou solveur demandée par ce lot.
- 78 tests frontend réussis ; construction TypeScript/Vite et Tauri réussie. Avertissement connu : module 3D supérieur à 500 kB.
- Linux installé : `release-9a4fce46a9f64851`, 83 fichiers worker vérifiés et reçu de construction conforme. Version précédente immédiate : `release-460d18a817f44588`, première construction PRO87 avant traduction des libellés.
- Worker installé lancé avec `-I` hors du dépôt : export de deux copies d’un même calcul Code_Aster réel, 75 fichiers inventoriés, 42,7 Mo environ. Relecture réussie après déplacement du paquet. Les 163 fichiers des projets sources restent identiques. Les tests synthétiques vérifient aussi la lecture après disparition des projets sources.
- Rapport final observé dans le navigateur à 1280 px et 320 px. Deux silhouettes chargées ; liens relatifs ; épaisseurs historiques 3 mm visibles malgré le nom de variante « essai 2 mm ». À 320 px, page 305/305 px et tableau 550 px dans une zone de 257 px ; déplacement clavier observé de 40 px.

Preuves : [dossier de vérification](../verification/pro87-comparison-export/manifest.json), [résumé installé](../verification/pro87-comparison-export/installed-verification.json), [recette navigateur](../verification/pro87-comparison-export/browser-verification.json). Le script de reproduction est conservé dans ce dossier ; il exige deux projets existants contenant un résultat Aster utilisable et un dossier de sortie neuf.

## Limites et suite

Le rapport conserve les champs numériques originaux et affiche des silhouettes non déformées. Il ne propose pas de visualiseur 3D autonome. Le contrôle de transport utilise deux copies du même calcul : les écarts nuls ne constituent pas une comparaison indépendante des solveurs. Aucun nouveau résultat de convergence, plasticité ou fatigue n’est revendiqué.

L’interface a été construite ; le choix du dossier et le clic d’export dans la fenêtre Tauri installée restent à recetter. Le navigateur a lu le rapport via localhost ; l’ouverture directe en `file://` n’a pas été observée. Aucun lecteur d’écran ni zoom texte 200 % vérifié dans ce lot.

Prochaine étape produit : recette native du parcours complet et de ses annulations, puis livraison pilote Linux. Les non-convergences mécaniques et la qualification atelier restent des chantiers distincts. Mac exclu de la tranche demandée.
