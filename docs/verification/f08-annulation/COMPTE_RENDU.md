# F08 — Fin de calcul et annulation

Date : 2026-09-30. Départ : `57ecd97`. Après une annulation, la fenêtre garde la dernière vue qui a encore une carte. La tentative interrompue reste dans l’historique, sans déplacement. Le worker d’annulation n’est pas modifié.

## Ce qui est livré

`calculate()` n’ouvre plus la vue 3D avant le retour du calcul. Une nouvelle exécution terminée, avec une carte, s’affiche. Une tentative annulée, échouée ou incomplète laisse le mode Résultats sur la vue et le choix précédents. Au chargement, un choix vide retient le calcul terminé le plus récent. La tentative sans carte n’est pas ouverte toute seule.

L’historique montre cette tentative. Son déplacement reste absent, même si un nombre traîne dans le fichier. Le résumé projet et le détail affichent une seule phrase, « Annulé par l’utilisateur ». Le fichier peut encore contenir « Annulation utilisateur » ou une raison vide : l’affichage les réunit, et les JSON déjà écrits ne sont pas réécrits.

Le journal de l’atelier enregistre « Calcul interrompu : Annulé par l’utilisateur. La vue précédente est conservée. » L’en-tête propose « Relancer » quand la tentative la plus récente est annulée. Le bouton part avec le calcul enregistré, hors occupation, hors aperçu, solveur disponible. Il demande un nouveau calcul. Pendant l’opération, il reste désactivé et le pied de page garde Annuler.

Une relecture simulée laisse l’exécution annulée. Une seconde interruption crée un autre identifiant. Le fichier d’un calcul terminé planté pour l’essai reste identique.

## Preuves

Page Vite de cette construction, Chromium 152.0.7977.82, `127.0.0.1:4180`. Le projet de démonstration est servi avec une tentative annulée ajoutée à la réponse, sans modifier `preview-project.json`. 17 contrôles, 0 échec : `checks.json`.

Au chargement, la carte affichée reste `calculation-f622eb0a8ec3` (1 mm, 0,658747 mm). La ligne annulée indique « — mm » et « Annulé par l’utilisateur », et elle n’est pas sélectionnée. L’en-tête dit Relancer, désactivé, avec « Aperçu en lecture seule. » Choisir la tentative ouvre l’explication, sans le déplacement résiduel 12. Revenir au calcul terminé retrouve 0,658747 mm et sa carte. Le passage par `calculation-9b2393f02841` (3 mm, 0,024398 mm) garde les chiffres de ce calcul.

Tests frontend : 119 réussis, 0 échec, dont les 4 contrôles de `cancellationDisplay.test.mjs`. TypeScript réussi. Construction Vite réussie. La feuille `main-EDfbmdeA.css` (103 565 octets) compte une fois `81.25%`. Elle n’a ni Geist, ni preflight, ni `@layer base`. Elle contient `@layer properties` et 18 occurrences de `--primary`. La feuille sonde reste `probe-Dd5wU4aY.css`.

Pytest ciblé : `test_cancelled_attempt_survives_reopen_and_relaunch_is_new` et `test_simulated_cancel_keeps_the_previous_result`, 2 réussis. Ce sont des interruptions simulées dans `run_case`, pas une annulation de la fenêtre.

Captures : `vue-valide-clair-1280x720.png`, `vue-valide-retour-clair-1280x720.png`, `tentative-annulee-clair-1280x720.png`, `tentative-annulee-sombre-1280x720.png`, `tentative-annulee-court-1280x560.png`, `tentative-annulee-etroite-390x844.png`.

## Limites

Effort, jetons et durées non mesurés. La fenêtre installée n’a pas été ouverte, le binaire debug n’a pas été reconstruit, et `release-58ba79ab89a0432c` n’a pas été remplacée. Aucun solveur. La recette native Plein de R3 n’a pas été rejouée : le chemin d’interruption du worker est inchangé. R3 reste la trace native, avec `calculation-ae6c9d85c4aa`, `calculation-0db93ee6ff56` puis la relance `calculation-c02d458484d4`. La ligne d’hôte « Worker calculate: completed » accompagne encore le retour de l’instantané. La raison stockée dans `project.json` sur une interruption qui sort de `run_case` reste « Annulation utilisateur ». F09 non commencé. Mac exclu. `ETAT_LIVRAISON.md` non mis à jour.
