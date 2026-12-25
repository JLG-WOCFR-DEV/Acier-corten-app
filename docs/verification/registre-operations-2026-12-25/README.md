# Registre des opérations du worker · 25 décembre 2026

Trois premiers domaines de la ligne L1 de la [feuille de route](../../product/ROADMAP_CLAUSTRAS_2026-12-20.md#suite) : l’atelier, le dessin, puis les projets et l’import.

## Ce qui est fait

Le worker connaît 132 opérations. 83 quittent les branches de [desktop_worker.py](../../../src/oxypanel/desktop_worker.py), il en reste 49 :

- 29 pour l’atelier, dans [workshop_operations.py](../../../src/oxypanel/workshop_operations.py) : pièces gelées, exports, coupons, fournisseur, profil et seuils ;
- 22 pour le dessin, dans [drawing_operations.py](../../../src/oxypanel/drawing_operations.py) : corrections, propositions, renforts, retouche IA et recette ;
- 32 pour les projets et l’import, dans [project_operations.py](../../../src/oxypanel/project_operations.py) (21) et [source_operations.py](../../../src/oxypanel/source_operations.py) (11) : créer, ouvrir, régler, analyser, dupliquer, sauvegarder, exporter, importer et cadrer.

Chaque opération déclarée dit ce qu’elle peut écrire :

| Règle | Sens | Atelier | Dessin | Projets et import |
|---|---|---:|---:|---:|
| `READS` | n’écrit rien | 12 | 3 | 11 |
| `DERIVES` | écrit des propositions, des aperçus ou des recherches dans leurs dossiers, sans changer l’état du projet | 0 | 8 | 1 |
| `EXPORTS` | écrit à l’endroit demandé, sans toucher au projet | 2 | 0 | 5 |
| `CREATES` | crée un projet, avec un reçu qui permet de reprendre une création interrompue | 0 | 0 | 7 |
| `COPIES` | de même, à partir d’un projet dont l’état vu par la personne est exigé | 0 | 0 | 1 |
| `CHANGES` | change le projet : l’état vu par la personne est exigé et le journal est tenu | 15 | 11 | 7 |

La liste des opérations qui exigent un projet à jour est maintenant tirée de ces déclarations, pour ces trois domaines. La liste des créations de projet l’est entièrement. Avant, elles étaient tenues à part.

## Une opération oubliée fait échouer un test

- Sans règle d’écriture, ou avec une règle inconnue, l’opération est refusée au chargement et par l’inventaire.
- Sans contrat dans l’interface ou en Rust, les tests de contrat échouent, comme avant.
- Ajoutée comme branche, elle dépasse le nombre de branches permis (49), qui ne peut que baisser.
- Le corpus appelle réellement chaque opération déclarée. Un test compare les fichiers avant et après : une opération qui écrit ailleurs que sa règle ne le permet le fait échouer. `CHANGES` n’est pas contrôlée ainsi : elle a le droit d’écrire dans le projet.

## Mêmes réponses, mêmes refus

Pour l’atelier :

- **Réponses.** 176 appels du corpus, dont 41 de l’atelier, avant et après. 117 718 valeurs stables comparées, aucune différence. Les identifiants, dates et durées changent à chaque passage : seul leur type est comparé.
- **Refus.** 861 demandes, presque toutes incomplètes ou fausses, envoyées à l’ancien et au nouveau code dans le même processus. Type, message, code et progression identiques.
- **Temps.** Une commande courte prend environ 0,2 s avant comme après (12 lancements de chaque).

- **Application installée.** Sur un affichage caché, avec un projet **fictif** : origine des seuils, questions, coupon, nombre de tôles, ouverture et enregistrement du profil. Le profil enregistré figure dans le projet et dans son journal. Les 23 autres opérations n’ont pas été essayées dans la fenêtre, seulement par le corpus.

Pour le dessin :

- **Réponses.** Les mêmes 176 appels, dont 27 de ce domaine. Seules trois durées de calcul diffèrent.
- **Aiguillage.** Chaque demande atteint la même fonction avec les mêmes arguments : 26 994 demandes envoyées à l’ancien et au nouveau code, fonctions remplacées par des témoins, sans calcul lancé.
- **Refus.** 651 demandes fausses sur un projet non analysé, avec les vraies fonctions : aucune différence.
- **Application installée.** Sur un affichage caché, avec un projet **fictif** : relier un îlot, appliquer, annuler, rétablir, créer une recette, y ajouter une étape et l’afficher. Les 15 autres opérations n’ont pas été essayées dans la fenêtre.

Pour les projets et l’import :

- **Corpus élargi.** `motif_gaps`, `suggest_readings`, `straighten_photo` et `project_drawing` n’y avaient aucun appel réel. Il en couvre maintenant 126 sur 132. Les six autres lancent un solveur ou lisent ses résultats.
- **Réponses.** 180 appels avant et après, dont 55 de ce domaine. Les seuls écarts sont des dates, des durées et la mémoire libre, dans les autres domaines.
- **Aiguillage.** 31 488 demandes, 32 opérations : mêmes fonctions, mêmes arguments.
- **Application installée.** Sur un affichage caché, avec un motif de la bibliothèque : créer un projet, changer l’épaisseur, enregistrer, analyser, mesurer les écarts du placement, adapter à un autre format, créer la copie, rouvrir l’original. Dix opérations sur 32. L’import d’une image, la sauvegarde et les exports passent par le sélecteur de fichiers du système et n’ont pas été rejoués dans la fenêtre.

## Deux refus corrigés

**Format trop petit pour un ajour.** L’essai dans l’application a montré un défaut antérieur. Quand un ajour ne tient pas dans le nouveau format, la fenêtre annonçait « Opération interrompue, la réussite n’est pas confirmée » et cachait la raison dans Détails. Elle dit maintenant « Un ajour ne tient pas dans ce format » et quoi choisir. Deux refus voisins (ajours qui se toucheraient, format sans place pour le dessin) sont traités de même.

**Projet sans recette.** Les demandes fausses du dessin ont montré que `preview_recipe_step` finissait en erreur interne sur un projet sans recette. Elle répond maintenant « Aucune recette adoptée ». L’interface ne propose pas ce bouton sans recette : personne n’a pu rencontrer l’erreur dans la fenêtre.

## Suite

Restent les compositions, la comparaison de projets, la mécanique et les études d’épaisseur, puis les choix du dossier. Les domaines gelés (relectures, reprise du journal) passeront en dernier.

`create_project_from_composition` crée un projet sans reçu : une création interrompue ne peut pas être reprise comme les autres. À trancher avec le domaine des compositions.
