# Registre des opérations du worker · 25 décembre 2026

Ligne L1 de la [feuille de route](../../product/ROADMAP_CLAUSTRAS_2026-12-20.md#suite), un domaine à la fois : l’atelier, le dessin, les projets et l’import, les compositions et la comparaison de projets, les calculs et les études d’épaisseur, le dossier, puis les revues et les reprises.

## Ce qui est fait

Le worker connaît 132 opérations. Toutes ont quitté les branches de [desktop_worker.py](../../../src/oxypanel/desktop_worker.py) :

- 29 pour l’atelier, dans [workshop_operations.py](../../../src/oxypanel/workshop_operations.py) : pièces gelées, exports, coupons, fournisseur, profil et seuils ;
- 22 pour le dessin, dans [drawing_operations.py](../../../src/oxypanel/drawing_operations.py) : corrections, propositions, renforts, retouche IA et recette ;
- 32 pour les projets et l’import, dans [project_operations.py](../../../src/oxypanel/project_operations.py) (21) et [source_operations.py](../../../src/oxypanel/source_operations.py) (11) : créer, ouvrir, régler, analyser, dupliquer, sauvegarder, exporter, importer et cadrer ;
- 8 pour les compositions et l’intimité, dans [composition_operations.py](../../../src/oxypanel/composition_operations.py) : proposer, garder dans la bibliothèque, en créer un projet, mesurer ce que le panneau cache ;
- 4 pour la comparaison de projets, dans [comparison_operations.py](../../../src/oxypanel/comparison_operations.py) ;
- 6 pour les calculs, dans [calculation_operations.py](../../../src/oxypanel/calculation_operations.py) : vérifier la machine, calculer, voir en 3D, flambement, charge-décharge, comparer des solutions ;
- 9 pour les études d’épaisseur, dans [thickness_operations.py](../../../src/oxypanel/thickness_operations.py) ;
- 3 pour les entrées et les choix du dossier, dans [dossier_operations.py](../../../src/oxypanel/dossier_operations.py) ;
- 10 pour les revues, dans [review_operations.py](../../../src/oxypanel/review_operations.py) : découpe, dossier, seconde relecture, retrait et noms ;
- 9 pour les reprises, dans [recovery_operations.py](../../../src/oxypanel/recovery_operations.py) : créations, journal et projets interrompus ou abîmés.

Chaque opération déclarée dit ce qu’elle peut écrire :

| Règle | Sens | Atelier | Dessin | Projets et import | Compositions et comparaison | Calculs et épaisseurs | Dossier | Revues et reprises |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| `READS` | n’écrit rien | 12 | 3 | 11 | 7 | 7 | 1 | 6 |
| `DERIVES` | écrit des propositions, des aperçus ou des recherches dans leurs dossiers, sans changer l’état du projet | 0 | 8 | 1 | 0 | 0 | 0 | 0 |
| `EXPORTS` | écrit à l’endroit demandé, sans toucher au projet | 2 | 0 | 5 | 1 | 1 | 0 | 0 |
| `KEEPS` | ajoute une composition à la bibliothèque locale, sans toucher à un projet | 0 | 0 | 0 | 1 | 0 | 0 | 0 |
| `CREATES` | crée un projet, avec un reçu qui permet de reprendre une création interrompue | 0 | 0 | 7 | 1 | 0 | 0 | 0 |
| `COPIES` | de même, à partir d’un projet dont l’état vu par la personne est exigé | 0 | 0 | 1 | 0 | 0 | 0 | 0 |
| `CHANGES` | change le projet : l’état vu par la personne est exigé et le journal est tenu | 15 | 11 | 7 | 2 | 7 | 2 | 7 |
| `RECOVERS` | remet en ordre un projet interrompu ou abîmé, selon ses propres conditions, sans toucher aux autres projets | 0 | 0 | 0 | 0 | 0 | 0 | 6 |

La liste des opérations qui exigent un projet à jour et celle des créations de projet sont maintenant tirées de ces déclarations. Avant, elles étaient tenues à part. Les 52 opérations de la première sont les mêmes qu’avant.

Sept opérations de reprise ne s’annoncent pas au journal de progression, comme avant : leur déclaration le dit (`announced=False`).

## Une opération oubliée fait échouer un test

- Sans règle d’écriture, ou avec une règle inconnue, l’opération est refusée au chargement et par l’inventaire.
- Sans contrat dans l’interface ou en Rust, les tests de contrat échouent, comme avant.
- Ajoutée comme branche, elle est refusée : il ne doit en rester aucune.
- Le corpus appelle réellement chaque opération déclarée. Un test compare les fichiers avant et après : une opération qui écrit ailleurs que sa règle ne le permet le fait échouer. `CHANGES` n’est pas contrôlée ainsi : elle a le droit d’écrire dans le projet.

## Mêmes réponses, mêmes refus

Pour l’atelier :

- **Réponses.** 176 appels du corpus, dont 41 de l’atelier, avant et après. 117 718 valeurs stables comparées, aucune différence. Les identifiants, dates et durées changent à chaque passage : seul leur type est comparé.
- **Refus.** 861 demandes, presque toutes incomplètes ou fausses, envoyées à l’ancien et au nouveau code dans le même processus. Type, message, code et progression identiques.
- **Temps.** Une commande courte prend environ 0,2 s avant comme après (12 lancements de chaque).

- **Application installée.** Sur un affichage caché, avec un projet **fictif** : origine des seuils, questions, coupon, nombre de tôles, ouverture et enregistrement du profil. Le profil enregistré figure dans le projet et dans son journal. Les 23 autres opérations n’ont pas été essayées dans la fenêtre, seulement par le corpus.

Pour le dessin :

- **Réponses.** Les mêmes 176 appels, dont 27 de ce domaine. Seules trois durées de calcul diffèrent.
- **Application installée.** Sur un affichage caché, avec un projet **fictif** : relier un îlot, appliquer, annuler, rétablir, créer une recette, y ajouter une étape et l’afficher. Les 15 autres opérations n’ont pas été essayées dans la fenêtre.

Pour les projets et l’import :

- **Corpus élargi.** `motif_gaps`, `suggest_readings`, `straighten_photo` et `project_drawing` n’y avaient aucun appel réel. Il en couvre maintenant 126 sur 132. Les six autres lancent un solveur ou lisent ses résultats.
- **Réponses.** 180 appels avant et après, dont 55 de ce domaine. Les seuls écarts sont des dates, des durées et la mémoire libre, dans les autres domaines.
- **Application installée.** Sur un affichage caché, avec un motif de la bibliothèque : créer un projet, changer l’épaisseur, enregistrer, analyser, mesurer les écarts du placement, adapter à un autre format, créer la copie, rouvrir l’original. Dix opérations sur 32. L’import d’une image, la sauvegarde et les exports passent par le sélecteur de fichiers du système et n’ont pas été rejoués dans la fenêtre.

Pour les compositions et la comparaison de projets :

- **Corpus élargi.** `calculate`, `project_result_choices`, `compare_project_results` et `export_project_comparison` n’y avaient aucun appel réel. Le corpus fabrique maintenant deux résultats de calcul, **fictifs** et sans solveur, pour les comparer. Il couvre 129 opérations sur 132.
- **Réponses.** 190 appels avant et après, 121 922 valeurs stables. Cinq écarts : deux dates, deux durées et le dossier d’où l’ancien worker était lancé.
- **Application installée.** Sur un affichage caché, avec deux projets et des calculs **fictifs** : proposer des bambous, varier un rythme, garder une composition et la relire dans la bibliothèque ; mesurer un vis-à-vis, chercher où densifier, appliquer ; charger deux projets, comparer leurs découpes et leurs calculs. Dix opérations sur 12. L’export de la comparaison passe par le sélecteur de fichiers et n’a pas été rejoué dans la fenêtre.

Pour les calculs et les études d’épaisseur :

- **Corpus complet.** Les trois dernières opérations sans appel réel, `launch_variant_study`, `resume_variant_study` et `variant_view`, en ont un : une étude **fictive**, sans solveur, dont le second calcul tombe en panne puis est repris. Le corpus appelle maintenant les 132 opérations.
- **Réponses.** 196 appels avant et après, 125 928 valeurs stables. Sept écarts : des dates, une durée et la mémoire libre.
- **Application installée.** Sur un affichage caché, avec une plaque **fictive** et de vrais calculs Code_Aster et CalculiX : calculer avec puis sans étude de convergence, voir le résultat en 3D, modes de flambement, préparer et lancer deux épaisseurs, les comparer, comparer des montages. Sept opérations sur 14. Le flambement n’a rien écrit dans le projet. La charge-décharge, la reprise, les noms, la copie et l’export d’une étude n’ont pas été essayés dans la fenêtre.

Pour la vérification de la machine et le dossier :

- **Réponses.** Les mêmes 196 appels. Six écarts : des dates et une durée.
- **Application installée.** Sur un affichage caché, avec un projet **fictif** : vérification de la machine à l’ouverture, quantité et pli enregistrés, relus dans le projet. `load_dossier_inputs` n’est appelée par aucun écran : seulement par le corpus.

Pour les revues et les reprises, domaines gelés dont seul l’aiguillage a changé (exception accordée le 25 décembre) :

- **Réponses.** Les mêmes 196 appels. Sept écarts : des dates, des durées et la mémoire libre.
- **Temps.** Une commande courte prend toujours 0,2 s (12 lancements de chaque).
- **Revu dans l’application installée**, avec des projets et des noms fictifs. Revue de la découpe : nom, trois points examinés, validation, retrait, historique. Revue du dossier : cinq points examinés, validation, seconde relecture par une autre personne. Reprises : écriture en attente, action interrompue, historique abîmé, `project.json` tronqué, création à terminer, création au reçu abîmé. Ensuite, plus aucune alerte ; le fichier tronqué est redevenu lisible et les deux dossiers créés existent.
- **Non essayé dans la fenêtre** : `recover_project`. Pour le fichier tronqué, l’écran a proposé `repair_journal`. `recover_project` est appelée pour de vrai par le corpus.
- **Vu au passage, corrigé ensuite** : dans « Mes projets », un projet au fichier abîmé avait son bouton « Reprendre » grisé et un message technique. Voir [la suite](#un-projet-abîmé-se-récupère-depuis--mes-projets-).

## Même aiguillage : une comparaison refaite

Chaque demande doit atteindre la même fonction, avec les mêmes arguments, et subir les mêmes refus. Les fonctions sont remplacées par des témoins : aucun calcul n’est lancé.

**Une première version de cette comparaison ne prouvait rien.** Du dessin aux études d’épaisseur, l’ancien aiguillage chargé à côté du nouveau consultait le même registre. Il y trouvait les opérations déjà déplacées : le nouveau code était comparé à lui-même. Les chiffres annoncés alors ici et dans les comptes rendus (26 994, 651, 31 488, 7 596 et 11 830 demandes) sont retirés. La comparaison des réponses, faite avec l’ancien code dans un processus séparé, n’était pas touchée.

Refaite le même jour contre le code qui précède chaque déplacement, sans accès au registre :

| Domaine | Opérations | Demandes | Différences |
|---|---:|---:|---:|
| Atelier | 29 | 145 023 | 0 |
| Dessin | 22 | 93 544 | 0 |
| Projets et import | 32 | 109 280 | 0 |
| Compositions et comparaison | 12 | 26 100 | 0 |
| Calculs, épaisseurs et machine | 15 | 19 605 | 0 |
| Dossier | 3 | 1 968 | 0 |
| Revues et reprises | 19 | 9 519 | 0 |

Toutes les opérations sont atteintes. Un argument perdu volontairement en route est détecté pour chacune, sauf `motif_catalog` et `doctor`, qui n’en ont pas.

## Un reçu pour le projet créé depuis une composition

`create_project_from_composition` créait un projet sans reçu. Une création interrompue pouvait laisser un dossier incomplet, et une demande répétée était refusée. Elle passe maintenant par la même préparation que les autres créations :

- le dossier demandé n’apparaît qu’une fois le projet complet ;
- la même demande répétée rend le même projet, sans en créer un second ;
- arrêtée de force avant la préparation, elle peut être abandonnée ; après, elle peut être terminée. Les deux cas ont été essayés avec un vrai arrêt du processus.

La fenêtre ne proposait pas cette création. La bibliothèque des compositions a maintenant un bouton « Créer un projet » à côté de « Reprendre ». Le projet est rangé dans le dossier des projets, puis analysé et ouvert ; le précédent est inchangé. Essayé dans l’application installée avec un bambou proposé par l’application.

## Deux refus corrigés

**Format trop petit pour un ajour.** L’essai dans l’application a montré un défaut antérieur. Quand un ajour ne tient pas dans le nouveau format, la fenêtre annonçait « Opération interrompue, la réussite n’est pas confirmée » et cachait la raison dans Détails. Elle dit maintenant « Un ajour ne tient pas dans ce format » et quoi choisir. Deux refus voisins (ajours qui se toucheraient, format sans place pour le dessin) sont traités de même.

**Projet sans recette.** Les demandes fausses du dessin ont montré que `preview_recipe_step` finissait en erreur interne sur un projet sans recette. Elle répond maintenant « Aucune recette adoptée ». L’interface ne propose pas ce bouton sans recette : personne n’a pu rencontrer l’erreur dans la fenêtre.

## Un projet abîmé se récupère depuis « Mes projets »

- La ligne du projet dit « Fichier du projet abîmé · fichiers conservés », avec un bouton « Récupérer ». La cause technique est rangée dans « Source et emplacement ».
- Le bouton n’écrit rien : il montre les copies valides, et la personne choisit. Sans copie valide, l’écran le dit et renvoie à « Restaurer une sauvegarde complète ».
- Un projet plus récent que l’application, ou refusé pour une autre raison, a un bouton « Examiner ». Aucune récupération ne lui est promise.
- L’alerte s’ouvrait en haut de page, hors de l’écran quand la liste était défilée. Elle est maintenant ramenée à l’écran, pour toutes les erreurs de cette zone.

Revu dans l’application installée avec trois projets **fictifs** : fichier tronqué puis récupéré, fichier tronqué sans copie valide, version future. Le `project.json` des deux derniers n’a pas été remplacé.

## Suite

Le registre est complet. Une nouvelle opération se déclare dans le module de son domaine, avec sa règle d’écriture, un contrat et un appel réel dans le corpus.
