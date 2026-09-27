# PRO106 — réglage accessible et récupération corrigée

L’application propose **Configuration mécanique → Maillage & solveur → Préparation des contours → Reproductible · essai**. Le défaut reste « Ordre du dessin ». Le texte précise la conservation de la forme, le recalcul nécessaire et la conservation des résultats précédents, sans promettre leur convergence.

La vérification dans le navigateur a reproduit un défaut : après ajout d’une option mécanique absente du projet historique, la copie locale était considérée illisible à la réouverture. Les validateurs de récupération frontend et worker acceptent désormais les options connues `contour_order`, `size_source_policy` et `aster_postprocessing`, avec leurs valeurs explicites. Les champs inconnus, options invalides et suppressions de champs requis restent refusés. L’application explicite reste distincte de la sauvegarde d’une saisie.

## Vérifications

- **53 tests Python ciblés réussis, 3 exclus**, dont enregistrement/réouverture des réglages et refus des structures invalides ; **87 tests frontend réussis**.
- TypeScript, Vite et compilation Tauri réussis. Le premier libellé dépassait la largeur de la colonne ; raccourci puis revérifié visuellement à 1280 × 720.
- Dans l’aperçu navigateur réel : choix du mode, état « Réglages non enregistrés », copie locale, réouverture, restauration, valeur « Reproductible · essai » conservée. L’enregistrement natif reste indisponible dans cet aperçu. Une recherche de contrôle par label a échoué ; le parcours a été réalisé au clavier depuis l’arbre d’accessibilité.
- Version installée **`release-6849c8791e4748ce`**, précédente **`release-6a59cb4ef75c45d7`** conservée ; intégrité des 88 fichiers worker vérifiée.
- [Recette installée](../verification/pro106-contour-ui/installed-project.json) selon le [protocole](../mechanics/PRO106_PROJECT_RECIPE.md) : sauvegarde/restauration de Ramures, saisie récupérable, application explicite, une étude complète via le worker, réouverture, données 3D et export. Chaque requête utilisait un nouveau processus Python isolé `-I` de l’installation.
- Trois niveaux réussis : 2 633 / 4 330 / 10 421 nœuds, 3 351 / 5 875 / 16 200 triangles. Flèche finale **0,881712 mm**, masse **12,042326 kg**, poids de référence **118,094879 N**. Écarts finaux **0,320399 % / 0,348959 %**, identiques à PRO105. Champs et échantillons relus, écarts recalculés sans solveur. Le quatrième niveau n’a pas été lancé.
- Le résultat 3D renvoyé porte le bon identifiant de calcul, le niveau 3 et l’état courant. [Export vérifié](../verification/pro106-contour-ui/review.json) : un panneau et un calcul mécanique, dossier de revue uniquement.
- **116 fichiers du projet source inchangés** ; l’ancien échec reste dans l’historique de la copie. Le nouveau calcul n’a pas remplacé ses résultats.

Journaux : `docs/verification/pro106-contour-ui/`. Bruts : `artifacts/pro106-installed-2026-09-27/`. Exécuteur : `scripts/check_pro106_installed.py` ; un dossier déjà créé est refusé, aucune relance automatique.

## Limites restantes

La recette du worker installé ne constitue pas un clic de bout en bout dans Tauri. Le navigateur de contrôle ne fournit pas WebGL ; le rendu GPU demeure non vérifié. Qualification physique, pli permanent et fatigue restent non évalués. Le défaut distinct des identités JSON `7850` / `7850.0` identifié dans PRO105 n’est pas corrigé par ce lot.
