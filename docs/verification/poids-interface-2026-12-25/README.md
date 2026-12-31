# Poids de l’interface et liste Ruff · 25 décembre 2026

Premier passage de la ligne L3 de la [feuille de route](../../product/ROADMAP_CLAUSTRAS_2026-12-20.md#suite).

## Interface

Deux écrans quittent le code lu au démarrage : le dossier atelier (31,6 Kio) et la recette de « Corrections réversibles » (18,4 Kio). Ils sont chargés dès qu’un projet est affiché, avant d’être demandés.

| Kio | Avant | Après | Budget |
|---|---:|---:|---:|
| JS principal | 521,1 | 472,9 | 480 |
| `vendor` | 487,1 | 487,1 | 500 |
| Tout le JS | 2 362,5 | 2 364,8 | 2 366 |
| JS lu jusqu’à la première carte de la bibliothèque | 1 036 | 988 | sans budget |

Le total augmente de 2,3 Kio, le prix de deux fichiers de plus. La cible de C6 pour le total, 2 125 Kio, reste dépassée.

**Temps.** Aucun gain mesuré. La première carte s’affiche en 300 ms environ avant comme après (médianes de 9 ouvertures, Chromium sans fenêtre, machine chargée par d’autres travaux). Le dossier s’ouvre en 40 ms environ dans les deux versions, 0,3 s après l’ouverture du projet ou plus tard.

**Texte d’attente.** Un chargement ordinaire à la demande montre son texte d’attente, puis React retient l’écran environ 0,3 s. C’était le cas d’un premier essai qui attendait une demi-seconde avant de charger le dossier. [onDemand.tsx](../../../desktop/src/onDemand.tsx) affiche directement un écran déjà chargé.

## Dans l’application installée

Essai sur un affichage caché, avec deux projets **fictifs**. Le dossier et la recette s’ouvrent sans texte d’attente, une recette se crée, et une valeur saisie dans la recette reste après un passage par le dossier puis par la bibliothèque.

## Liste Ruff

Les cinq fichiers de tests sur les projets en sortent : la liste passe de 112 à 107. Leur arbre syntaxique est identique avant et après, sauf deux importations inutilisées, retirées. Les domaines gelés ne sont pas touchés.

## Limites

- Les contrats des opérations restent dans le JS principal et grossissent à chaque nouvelle opération. Il reste 7 Kio sous le budget.
- Une construction dont un fichier manque affiche le message d’erreur habituel de l’écran. Ce cas n’a pas été essayé.
- Non essayé : écran réel, lecteur d’écran, macOS et Windows.
