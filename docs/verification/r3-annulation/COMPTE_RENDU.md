# R3 — annulation pendant un calcul, 29 septembre 2026

Fenêtre de `release-58ba79ab89a0432c`, `GDK_BACKEND=x11`. Projet `plein-20260928-053206-mtq12ubh`. La case « Étude de convergence (3 à 4 niveaux) » est décochée : un seul calcul Code_Aster, le cas déjà connu d’environ 3,5 s. Aucun maillage plus fin n’est demandé.

Les deux calculs du 28 septembre restent `completed`. Leurs `result/run.json` gardent les mêmes octets.

| Heure UTC | Événement |
|---|---|
| 23:53:46.403 | Clic « Lancer sur le panneau 1 ». |
| 23:53:46.966 | `calculation-ae6c9d85c4aa` est `running`. Pas encore de conteneur. |
| 23:53:47.190 | Clic « Annuler ». |
| 23:53:47.292 | L’historique passe à `cancelled`. Durée totale 0,237 s, maillage écrit, aucun `results`, aucun Docker. `run.json` : « Annulé par l’utilisateur ». |
| 23:54:36.486 | Second lancement, même réglage. |
| 23:54:37.005 | `calculation-0db93ee6ff56` est `running`. |
| 23:54:37.588 | Conteneur `acier-corten-759b1fbd18b24eb4af35cc98f042a18f` visible, « Up ». |
| 23:54:37.625 | Clic « Annuler » pendant que ce conteneur est encore là. |
| 23:54:37.728 | Historique encore `running`, conteneur encore là. |
| 23:54:38.023 | Conteneur absent, historique `cancelled`. Solveur 0,764 s. `decks/aster/run.json` est `cancelled`, `container_return_code` nul, aucun résultat. |
| 23:55:03.318 | Troisième lancement, sans annulation. |
| 23:55:03.795 | `calculation-c02d458484d4`. |
| 23:55:07.935 | `completed`. Solveur 3,699 s. Déplacement 0,0067887 mm, dossier distinct. La vue 3D de ce calcul aboutit. |

L’historique affiché après réouverture : le nouveau calcul `Terminé` avec 0,006789 mm et 6,359 kg ; deux lignes `Annulé` sans millimètre ni kilogramme ; les deux calculs du 28 septembre toujours `Terminé` avec les mêmes valeurs. Le bouton « Lancer sur le panneau 1 » est de nouveau actif.

Le journal worker écrit `Worker calculate: completed` pour les deux annulations : l’interruption est rattrapée et le projet est renvoyé. Il n’y a pas de ligne d’opération `cancel`. Le statut enregistré, la raison du `run.json` et la disparition du conteneur portent la preuve.

Le clic de G2, arrivé après la fin, n’est pas repris comme une annulation.

## Limites

La première annulation s’arrête au maillage, avant Docker. La seconde est celle qui voit le conteneur. La raison « Annulation utilisateur » est dans `result/run.json` ; le champ `reason` de `project.json` reste vide. Après une annulation, le passage automatique à la vue 3D affiche « Opération interrompue », parce que la carte de contraintes n’existe pas. Le calcul terminé ensuite a la même empreinte d’entrée que le cas du 28 septembre : c’est le même cas recalculé, pas une copie de l’ancien dossier. Mac exclu. `ETAT_LIVRAISON.md` n’est pas modifié.
