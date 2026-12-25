# Registre des opérations du worker · 25 décembre 2026

Deux premiers domaines de la ligne L1 de la [feuille de route](../../product/ROADMAP_CLAUSTRAS_2026-12-20.md#suite) : l’atelier, puis le dessin.

## Ce qui est fait

Le worker connaît 132 opérations. 51 quittent les branches de [desktop_worker.py](../../../src/oxypanel/desktop_worker.py), il en reste 81 :

- 29 pour l’atelier, dans [workshop_operations.py](../../../src/oxypanel/workshop_operations.py) : pièces gelées, exports, coupons, fournisseur, profil et seuils ;
- 22 pour le dessin, dans [drawing_operations.py](../../../src/oxypanel/drawing_operations.py) : corrections, propositions, renforts, retouche IA et recette.

Chaque opération déclarée dit ce qu’elle peut écrire :

| Règle | Sens | Atelier | Dessin |
|---|---|---:|---:|
| `READS` | n’écrit rien | 12 | 3 |
| `DERIVES` | écrit des propositions, des aperçus ou des recherches dans leurs dossiers, sans changer l’état du projet | 0 | 8 |
| `EXPORTS` | écrit un fichier à l’endroit demandé, sans toucher au projet | 2 | 0 |
| `CHANGES` | change le projet : l’état vu par la personne est exigé et le journal est tenu | 15 | 11 |

La liste des opérations qui exigent un projet à jour est maintenant tirée de ces déclarations, pour ces deux domaines. Avant, elle était tenue à part.

## Une opération oubliée fait échouer un test

- Sans règle d’écriture, ou avec une règle inconnue, l’opération est refusée au chargement et par l’inventaire.
- Sans contrat dans l’interface ou en Rust, les tests de contrat échouent, comme avant.
- Ajoutée comme branche, elle dépasse le nombre de branches permis (81), qui ne peut que baisser.
- Le corpus appelle réellement chaque opération déclarée. Un test compare les fichiers avant et après : une opération `READS`, `DERIVES` ou `EXPORTS` qui écrit ailleurs que prévu le fait échouer.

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

## Un refus corrigé

Ces demandes fausses ont montré que `preview_recipe_step` finissait en erreur interne sur un projet sans recette. Elle répond maintenant « Aucune recette adoptée ». L’interface ne propose pas ce bouton sans recette : personne n’a pu rencontrer l’erreur dans la fenêtre.

## Suite

Restent la création et l’ouverture des projets, l’image et l’import, les compositions, la mécanique et les études d’épaisseur. Celles qui créent un projet demanderont une règle de plus. Les domaines gelés (relectures, reprise du journal) passeront en dernier.
