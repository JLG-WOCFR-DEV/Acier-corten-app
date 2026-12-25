# Registre des opérations du worker · 25 décembre 2026

Premier domaine de la ligne L1 de la [feuille de route](../../product/ROADMAP_CLAUSTRAS_2026-12-20.md#suite) : l’atelier.

## Ce qui est fait

Le worker connaît 132 opérations. Les 29 de l’atelier (pièces gelées, exports, coupons, fournisseur, profil et seuils) quittent les branches de [desktop_worker.py](../../../src/oxypanel/desktop_worker.py) pour [workshop_operations.py](../../../src/oxypanel/workshop_operations.py). Il reste 103 branches.

Chaque opération déclarée dit ce qu’elle peut écrire :

| Règle | Sens | Opérations |
|---|---|---:|
| `READS` | n’écrit rien | 12 |
| `EXPORTS` | écrit un fichier à l’endroit demandé, sans toucher au projet | 2 |
| `CHANGES` | change le projet : l’état vu par la personne est exigé et le journal est tenu | 15 |

La liste des opérations qui exigent un projet à jour est maintenant tirée de ces déclarations, pour ce domaine. Avant, elle était tenue à part.

## Une opération oubliée fait échouer un test

- Sans règle d’écriture, ou avec une règle inconnue, l’opération est refusée au chargement et par l’inventaire.
- Sans contrat dans l’interface ou en Rust, les tests de contrat échouent, comme avant.
- Ajoutée comme branche, elle dépasse le nombre de branches permis (103), qui ne peut que baisser.
- Le corpus appelle réellement chaque opération déclarée. Un test compare les fichiers avant et après : une opération `READS` ou `EXPORTS` qui écrit ailleurs que prévu le fait échouer.

## Mêmes réponses, mêmes refus

- **Réponses.** 176 appels du corpus, dont 41 de l’atelier, avant et après. 117 718 valeurs stables comparées, aucune différence. Les identifiants, dates et durées changent à chaque passage : seul leur type est comparé.
- **Refus.** 861 demandes, presque toutes incomplètes ou fausses, envoyées à l’ancien et au nouveau code dans le même processus. Type, message, code et progression identiques.
- **Temps.** Une commande courte prend environ 0,2 s avant comme après (12 lancements de chaque).

- **Application installée.** Sur un affichage caché, avec un projet **fictif** : origine des seuils, questions, coupon, nombre de tôles, ouverture et enregistrement du profil. Le profil enregistré figure dans le projet et dans son journal. Les 23 autres opérations n’ont pas été essayées dans la fenêtre, seulement par le corpus.

## Suite

Les domaines suivants auront besoin d’une ou deux règles de plus. Le relevé des écritures montre des opérations qui ajoutent une proposition dans le projet sans en changer l’état (`suggest_bridge`, `search_reinforcements`), et d’autres qui créent un projet. Les domaines gelés (relectures, reprise du journal) passeront en dernier.
