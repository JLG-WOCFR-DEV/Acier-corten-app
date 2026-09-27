# PRO106 — recette du réglage depuis le worker installé

Préparation avant exécution. Sauvegarder puis restaurer le projet de référence Ramures PRO63 dans un nouveau dossier de recette. Conserver les empreintes de tous les fichiers de la source ; aucun réglage ou résultat historique ne doit être modifié.

Utiliser exclusivement le worker de la version installée `release-6849c8791e4748ce`, Python isolé `-I`, hors répertoire du dépôt pour ses requêtes. Vérifier l’intégrité de cette version avant de commencer. Vérifier successivement : copie de saisie avec `contour_order=canonical_v1`, redémarrage du worker, récupération lisible sans modification du projet enregistré, application explicite, construction du cas et identité des paramètres avec PRO105.

Sur cette copie uniquement, autoriser **un appel** à `calculate`, solveur `aster`, `study=true`. Le cas doit conserver les niveaux 80/20, 40/10, 20/5 mm et le quatrième 10/2,5 mm conditionnel, la politique de taille, le matériau, les charges, l’encastrement et le raffinement MUMPS renforcé de PRO105. Limites inchangées : 200 000 triangles, 120 s par tentative Gmsh, 2 CPU, 3 Gio, 360 s par niveau solveur ; au plus quatre solveurs et arrêt au premier échec. Vérifier l’image épinglée identique à PRO105 avant lancement. Aucune relance d’un dossier déjà tenté.

Après exécution : vérifier le nouveau résultat dans l’historique, ses critères de convergence, la conservation de l’ancien échec, la réouverture et la fourniture des données 3D par le worker. Recalculer les écarts et vérifier les fichiers de résultat. Exporter une revue seulement si le nouveau calcul est exploitable. Cette recette ne remplace pas le clic natif dans Tauri ni un rendu 3D sur GPU. Elle ne qualifie pas la matière ou le montage et ne prédit pas un pli permanent.
