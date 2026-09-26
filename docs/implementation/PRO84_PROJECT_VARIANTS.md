# PRO84 — Variantes indépendantes de projet

26 septembre 2026. Fonction implémentée et installée sur Linux ; recette graphique native restante.

## Comportement

Depuis « Outils & commandes », « Créer une variante indépendante du projet » ouvre un dialogue de nommage. Le projet doit être enregistré. La copie apparaît dans la bibliothèque locale sans sélection de dossier ; motif, réglages, corrections, notes et historique sont conservés. Aucun solveur ne démarre. L’ouverture de la copie permet de modifier les paramètres sans toucher à l’original.

Le worker contrôle la version du projet sous verrou et utilise le contrat de sauvegarde complète vérifiée. La provenance conserve les empreintes du projet source et de l’archive. Chaque destination est réservée séparément ; project.json est publié en dernier. En cas d’interruption, la préparation est conservée et ses chemins figurent dans l’erreur. Limites héritées de la sauvegarde : 20 000 fichiers, 1 Gio par fichier et 4 Gio cumulés.

Les calculs restent associés à leurs entrées historiques. Modifier épaisseur ou matériau invalide leur correspondance avec la configuration active. Cette fonction ne constitue pas un comparateur entre deux projets arbitraires et ne remplace pas leur géométrie source.

## Validation

- 30 tests Python ciblés réussis : variantes, sauvegardes et bibliothèque. Les tests de variantes utilisent des résultats simulés ; conflit de version, noms invalides, destinations uniques, interruption et original inchangé sont couverts.
- 78 tests frontend réussis ; TypeScript/Vite et construction Tauri réussis.
- Dialogue réel en fixture navigateur : focus initial, Échap et retour du focus, nom blanc refusé, nom transmis sans espaces périphériques, commandes désactivées pendant la copie. Le worker de cette fixture est simulé.
- Protocole avec le worker installé et un projet contenant de vrais résultats préexistants : 80 fichiers originaux inchangés, deux calculs lisibles dans la copie, tous deux anciens après changement d’épaisseur et de module d’Young. Aucun recalcul. Le premier essai du script avait résolu le lien symbolique de Python et perdu le contexte du venv ; script corrigé puis essai réussi dans un nouveau dossier.
- Version installée : release-396e4bef7b8443a1 ; précédente : release-1add86a3f0e84853. Reçu de construction et 81 fichiers worker vérifiés.

Preuves : [dossier PRO84](../verification/pro84-project-variants/), dont le script reproductible, les journaux, la capture et les résumés JSON. Les projets volumineux restent dans artifacts/pro84-variants-installed-2026-09-26-r2/. Le build conserve l’avertissement existant sur la taille du module 3D.

## Limites et suite

La recette graphique Tauri complète reste à effectuer ; la recette navigateur et le protocole installé ne la remplacent pas. Comparaison de projets arbitraires, zoom texte 200 % et lecteur d’écran restent ouverts. Aucun changement de formulation mécanique ni revendication de convergence plastique.
