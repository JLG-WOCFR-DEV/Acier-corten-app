# PRO86 — Résultats comparés entre projets

Livraison vérifiée le 27 septembre 2026, après développement et recette navigateur le 26. Suite de PRO-4.2 / PRO-3.5 ; Mac exclu.

## Parcours

Dans « Vos projets et variantes », sélectionner deux projets prêts. « Charger les résultats enregistrés » présente leurs historiques. Choisir explicitement un calcul de chaque côté, puis « Comparer les calculs sélectionnés ». L’interface affiche les identifiants, révisions, épaisseurs calculées, matériaux, appuis, charges, masse, poids, déplacements et contrainte maximale. Les anciens calculs restent désignés comme historiques, indépendamment des réglages actuels.

Pour les contextes compatibles, le tableau ajoute B − A et permet deux vues 3D avec échelle de contraintes, caméra et amplification communes. La valeur initiale de l’amplification est ×1. L’épaisseur peut différer ; une différence de géométrie calculée, dimensions, matière, charges, appuis, repère, unités, solveur, mode ou méthode de contraintes bloque les écarts automatiques et les vues communes. Les résultats individuels vérifiés restent dans le tableau. La comparaison inter-solveurs relève de son protocole dédié.

La signature de sélection couvre le calcul, ses preuves, son cas d’entrée et l’état du projet. Une modification avant ou pendant le chargement invalide la comparaison entière. Une preuve altérée ou une valeur absente/non finie empêche la sélection. Des champs 3D absents ne produisent jamais de carte fabriquée ; le tableau peut rester consultable avec la cause du refus de vue. Un échec de lecture efface le précédent affichage, puis permet une nouvelle lecture explicite.

Aucun solveur, analyse ou écriture de projet n’est lancé par ces deux commandes : project_result_choices et compare_project_results. Les états numériques restent propres à chaque calcul. Aucune moyenne de statuts, aucun seuil de résistance ou verdict de convergence n’est déduit d’un écart scalaire.

## Preuves

- 20 tests Python ciblés réussis (3 intégrations Docker exclues) : variations d’épaisseur, charges, matière, géométrie, méthode de contraintes, résultats altérés, signature périmée, modification pendant lecture, amplitudes invalides, études non convergées et lecture sans écriture. Données numériques synthétiques dans les tests unitaires.
- 78 tests frontend réussis ; TypeScript/Vite et construction Tauri réussis. Avertissement existant sur la taille du module 3D conservé.
- Recette navigateur du composant réel : choix explicite, succès, refus simulé de contexte, absence de colonne d’écart dans ce cas, échec après succès et reprise. Le transport est simulé ; les vues utilisent un calcul réel préexistant, copié dans deux projets. Deux canvas rendus, amplification ×1 commune, légendes cohérentes et poids visibles. À 320 px, largeur utile et largeur totale de page 305 px, canvas 255 px chacun, disposés verticalement.
- Sur l’ancien serveur de développement, import dynamique 3D refusé : les deux frontières d’erreur conservent le tableau et permettent d’y revenir. Un serveur frais rend correctement les deux vues. La réinstallation des dépendances par le build est une explication plausible du serveur devenu obsolète, pas une cause démontrée par la seule erreur navigateur.
- La première préparation de tests avait conservé le mode study implicite et échoué au précontrôle docker info ; le mode isolé explicitement simulé a corrigé la fixture. Aucun solveur n’a été exécuté pour cette recette.
- Protocole avec le worker installé en mode isolé, depuis un dossier hors dépôt : deux lectures du même calcul historique, écarts nuls attendus, deux champs de 15 702 triangles. 163 fichiers de projet inchangés. Cette vérification prouve la conservation des résultats ; elle ne constitue pas une seconde résolution indépendante.
- Version installée release-6a61b4a15f1146de, précédente release-063e660bd0e04fc8. Reçu de construction et 82 fichiers worker vérifiés.

[Preuves, captures et scripts](../verification/pro86-project-results/). Les captures 02 et 04 montrent la disposition finale ; la capture 01 précède la correction de hauteur et de styles de fixture. Les gros JSON restent locaux dans artifacts/pro86-project-results/. Le script prepare_fixture.py régénère desktop/tests/projectResults.data.json (ignoré par Git) depuis deux projets ; démarrer ensuite Vite et ouvrir /tests/projectResults.fixture.html. Le script verify_installed.py accepte le Python installé, les deux projets et un dossier de sortie inexistant.

## Limites restantes

Ce parcours compare les calculs ordinaires présents dans l’historique des deux projets de la bibliothèque. Les lots d’épaisseurs conservent leur comparateur dédié. Il n’exporte pas encore un dossier autonome de cette comparaison inter-projets et ne calcule pas d’écart point par point entre champs. La comparaison des géométries corrigées, la recette graphique Tauri complète et le zoom texte 200 % restent ouverts. Les contraintes ne sont pas réputées convergées par le seul statut de déplacement ; pli permanent et qualification réelle restent des chantiers distincts.
