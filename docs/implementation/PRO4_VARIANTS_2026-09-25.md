# PRO-4.2 — Variantes nommées et duplication indépendante

25 septembre 2026. Worker et lecture navigateur vérifiés ; mutations depuis Tauri installée restantes.

## Comportement

Chaque lot et chaque épaisseur peuvent recevoir un nom de 1 à 120 caractères. Les noms ont un historique séparé, un contrôle de version contre les écritures périmées et des commandes explicites annuler/rétablir. Ils ne modifient ni les cas figés ni les signatures des résultats. Les fichiers historiques sans identité reçoivent des noms par défaut. Une identité illisible reste conservée, empêche son édition et laisse les preuves mécaniques suivre leurs contrôles habituels.

La duplication crée un identifiant et des fichiers indépendants depuis les entrées figées vérifiées : géométrie, cas de base et cas d’épaisseurs. Elle vérifie empreintes, chemins, contexte, épaisseurs et cohérence des charges/matériaux. La copie est publiée après préparation dans un dossier temporaire. Une copie interrompue reste hors de la liste des lots publiés. Aucun résultat, tentative, journal de calcul, demande d’annulation ou fichier supplémentaire n’est copié. Les nouveaux calculs nécessitent un lancement explicite. Une duplication pendant l’exécution du lot est refusée.

La révision, la matière, les charges et les épaisseurs restent celles du lot source, même si le projet courant a changé. Les nouveaux lots conservent la source du projet à leur création ; les anciens lots sans cette information restent marqués d’origine historique non renseignée. Une copie conserve l’identifiant de son parent. Les noms apparaissent dans le sélecteur de lots, le tableau, les vues A/B, le JSON, le CSV et le rapport exporté. Le CSV conserve ses colonnes existantes et ajoute `name` à la fin.

## Preuves

- 34 tests Python réussis ; 1 campagne Docker exclue. Six nouveaux tests couvrent renommage, réouverture, annuler/rétablir, écriture périmée, erreurs d’écriture, compatibilité historique, copie après changement de charges, indépendance des tentatives, entrées modifiées et export HTML échappé.
- 66 tests frontend réussis ; TypeScript et compilation Vite réussis. Avertissement existant de taille du module 3D conservé.
- Copie locale du projet réel ajouré : renommage du lot `variant-study-4529ffc5702b`, quatre variantes vérifiées, `study.json` scientifique inchangé.
- Duplication réelle `variant-study-b51378637a9f` : état `created`, quatre variantes sans tentative et sans résultat, source inchangée.
- Navigateur : tableau nommé, sélection A = 1 mm et B = 3 mm, deux vues 3D chargées et titrées selon les noms. Capture : `docs/product/variants-2026-09-25/01-named-variants.png`.
- Journaux, copie de projet et export : `artifacts/pro42-variants-2026-09-25/`. Aucun nouveau calcul solveur ; les tests de lancement utilisent un runner synthétique explicitement identifié.

## Limites restantes

Mise à jour du 27 septembre : la récupération de saisie a été livrée par [PRO70](PRO70_NAME_RECOVERY_2026-09-25.md), et les variantes générales par [PRO84–86](PRO84_PROJECT_VARIANTS.md). Le paragraphe suivant décrit les limites au 25 septembre, avant ces compléments. La recette native reste ouverte.

La saisie des noms doit être appliquée avant de changer d’onglet ou de lot ; elle n’est pas encore couverte par la récupération des réglages mécaniques. Annuler/rétablir concerne les noms, pas la suppression d’une copie ou les résultats scientifiques. L’historique est borné à 256 états. Recette native d’édition, de duplication et d’ouverture de l’export restante ; réinstallation du paquet requise après les nouvelles sources. Ce travail concerne les lots d’épaisseurs : une comparaison générale de variantes de motifs et de matières constitue une évolution distincte.

## Affectation IA

Sol medium prévu pour cette tâche, avec revue ciblée de la conservation des entrées et résultats. Aucune escalade Astra demandée. Modèle, effort, tokens et durée réellement consommés non exposés : aucune attribution fictive ni économie chiffrée.
