# Recherche automatique de renforts · bambou, 02-ramures et reprises du comparatif hybride

L’application cherche maintenant elle-même des renforts locaux. Le choix se fait dans **Géométrie → Corrections réversibles → Chercher des renforts (calcul mécanique)**. Côté worker, l’opération s’appelle `search_reinforcements`. Le résultat est une proposition `reinforcement_set` ordinaire, avec aperçu, différences, application et annulation. Rien n’est appliqué sans action de l’utilisateur. Par défaut, la recherche corrige aussi les avertissements de découpe restants. Une case à cocher permet de s’en tenir à la raideur.

## Méthode

1. Un calcul de référence part du cas mécanique du projet, sur une maille de criblage de 6 mm.
2. Les candidats sont générés à partir du champ de déplacement de ce calcul :
   - des ponts de 12 mm, soit 1,5 × le pont minimal, qui partent du métal le plus mobile vers un bord nettement plus rigide de la même ouverture, avec des congés de 5 mm ;
   - des congés locaux de R 6 mm autour des points chauds ;
   - un épaississement local de 2 mm.
3. Chaque candidat passe trois contrôles avant tout calcul :
   - aucun métal retiré ;
   - aucune ouverture comblée ni réduite sous la taille découpable ;
   - aucun nouveau constat de découpe selon les règles du brief du projet, et pas de densité de coupe plus forte quand le seuil est déjà dépassé.
4. À chaque tour, jusqu’à six candidats sont calculés en parallèle. Le meilleur est retenu s’il réduit la flèche d’au moins 2 %. La recherche s’arrête à la flèche visée, faute de gain ou au nombre de tours fixé.
5. Une seconde phase traite ensuite les avertissements de découpe restants, un tour par correction. Chaque constat appelle des retouches ciblées :
   - un col étroit (`THIN_METAL`) est épaissi à sa position, d’après l’écart mesuré au seuil ;
   - une érosion qui sépare le métal (`EROSION_DISCONNECTION`) entraîne un épaississement entre les deux noyaux qu’elle sépare ;
   - une densité de coupe trop forte (`CUT_DENSITY`) entraîne des congés dans la fenêtre la plus dense, ou le comblement d’une petite ouverture de cette fenêtre, limité à 0,5 % du panneau ;
   - un ajour trop élevé (`OPEN_AREA`) entraîne un léger décalage de tous les contours, calculé sur le métal manquant, ou des congés sur tout le panneau.

   Ces retouches sont classées par l’analyse de découpe seule : nombre d’erreurs, nombre d’avertissements, puis dépassement des seuils mesurés. Une retouche qui ajoute un constat est écartée. Les deux meilleures sont calculées, et la première dont la flèche reste dans la limite est retenue. Cette limite est la flèche visée ; sans cible, c’est la flèche obtenue par la recherche de raideur, plus 2 %.
6. La géométrie finale et la référence sont recalculées sur une maille de 3 mm, puis de 2 mm.

Le banc est rejoué par [`scripts/benchmark_reinforcement_search.py`](../../../../scripts/benchmark_reinforcement_search.py). Il crée un projet neuf pour chaque SVG source. Le cas est celui du banc : 400 × 400 × 3 mm, appui simple sur le pourtour, poids propre et CalculiX 2.20. Le brief du projet est le brief provisoire du banc, `conformance.default_spec()`.

## Résultats

| Variante | Flèche visée | Raideur | Corrections de découpe | Ajout | Flèche à 3 mm | Flèche à 2 mm | Durée |
|---|---|---|---|---|---|---|---|
| [Bambou](bambou/) | 0,2791 mm (renfort manuel) | 1 pont | aucune, le dessin n’a pas d’avertissement | 652 mm², 15,4 g | 0,40441 → 0,17336 mm (−57,1 %) | 0,40460 → 0,17342 mm | 4 min 50 s |
| [02-ramures](ramures/) | 0,15128 mm (limite comparative) | 1 pont | 4 : épaississement, 2 congés locaux, décalage de 0,231 mm | 2 065 mm², 48,6 g | 0,18981 → 0,12688 mm (−33,2 %) | 0,18990 → 0,12694 mm | 5 min 26 s |
| [02-ramures, cible manuelle](ramures-cible-manuelle/) | 0,09553 mm (variante à raccords locaux) | 3 ponts | 4 : épaississement, décalage de 0,083 mm, 2 congés locaux | 2 169 mm², 51,1 g | 0,18981 → 0,10070 mm (−46,9 %) | 0,18990 → 0,10074 mm | 7 min 49 s |

Les durées ont été mesurées sur la machine Linux de développement, avec trois calculs en parallèle.

Le dessin initial de 02-ramures porte quatre avertissements :
- un ajour de 51,2 % ;
- une densité de coupe de 60,85 m/m² ;
- un col de 7,63 mm vers (313, 58) mm ;
- une érosion qui sépare le métal.

Dans les deux variantes, la phase de correction les lève tous. Les SVG relus passent le contrôle du banc sans aucun constat. Ils sont aussi conformes au repère d’ajour provisoire de 50 %, avec 49,88 % et 49,82 %, et au repère de densité de 60 m/m², avec 59,94 m/m² dans les deux cas.

- **Bambou.** La recherche relie la pointe de la feuille la plus mobile, vers (328, 258) mm, au cadre droit. Ce seul pont fait mieux que la nervure manuelle (0,2791 mm). La barre reste visible dans le dessin. Les congés et l’épaississement aggravent la flèche : sous poids propre, ils ajoutent surtout de la masse là où le panneau bouge déjà.
- **02-ramures.** Le premier pont retenu tombe à l’endroit du premier raccord de la [variante manuelle](../reinsertion-vectorielle-2026-12-15/ramures-locales/), vers (245, 118) mm. Il suffit à passer sous la limite comparative. Les quatre corrections ajoutent ensuite 1 814 mm², dont 1 495 mm² pour le décalage de 0,231 mm de tous les contours. Elles abaissent un peu la flèche au criblage, de 0,1277 à 0,1265 mm. L’ajout total de 48,6 g est proche des 47 g de la variante manuelle.
- **02-ramures, cible manuelle.** Après trois ponts, le quatrième tour ne gagne plus 2 %. La recherche de raideur s’arrête à 0,1005 mm au criblage, sans atteindre les 0,0955 mm de la variante manuelle. Sur ces quatre tours, 17 des 41 candidats ont été écartés avant calcul, dont 16 pour la densité de coupe ou un nouveau constat de découpe. Les corrections de découpe gardent ensuite la flèche sous la limite de 0,1027 mm (0,1005 + 2 %).

Les DXF nominaux relus sont conformes. Chaque dossier contient le SVG, le DXF et `resultats.json`, avec les candidats de chaque tour et le motif de chaque refus ; le bloc `recherche.repair` décrit la phase de correction. `apercu.png` montre le métal ajouté en orange et le point le plus mobile de départ, cerclé de bleu. Le décalage global, de 0,08 à 0,23 mm, y est à peine visible.

## Les six dessins en échec du comparatif hybride

Le [comparatif du 25 novembre](../comparatif-hybride/bilan.md) avait laissé six dessins ChatGPT en défaut après la correction automatique. Ils avaient été confiés à ChatGPT Image puis à ComfyUI, deux tours maximum. La recherche de renforts part ici des mêmes SVG, avec la limite de flèche de chaque motif comme cible. 02-ramures est repris du tableau précédent. Les cinq autres dessins sont dans [`reprises/`](reprises/).

| Dessin | Constats au départ | Étapes retenues | Ajout | Flèche à 3 mm / limite (mm) | Constats restants | Recherche | ChatGPT Image | ComfyUI |
|---|---|---|---|---|---|---|---|---|
| [02-bambou](reprises/02-bambou/) | 2 cols d’ouverture, densité | 1 comblement, 3 congés | 1 253 mm², 29,5 g | 0,1272 → 0,1239 / 0,4246 | **2 cols d’ouverture** | refusé | refusé | refusé |
| [02-feuillage](reprises/02-feuillage/) | aucun, flèche trop forte | 1 pont | 266 mm², 6,3 g | 0,4513 → 0,1513 / 0,1573 | aucun | **accepté** | refusé | accepté |
| [02-ramures](ramures/) | 4 constats et flèche trop forte | 1 pont, 4 corrections | 2 065 mm², 48,6 g | 0,1898 → 0,1269 / 0,1513 | aucun | **accepté** | refusé | refusé |
| [03-bambou](reprises/03-bambou/) | 1 col d’ouverture, densité | 3 comblements, 3 congés | 1 582 mm², 37,3 g | 0,3070 → 0,2674 / 0,4246 | **1 col d’ouverture** | refusé | refusé | refusé |
| [03-feuillage](reprises/03-feuillage/) | aucun, flèche trop forte | 1 pont | 778 mm², 18,3 g | 0,1873 → 0,1409 / 0,1573 | aucun | **accepté** | refusé | accepté |
| [03-ramures](reprises/03-ramures/) | aucun, flèche trop forte | 1 pont | 193 mm², 4,6 g | 0,1581 → 0,0877 / 0,1513 | aucun | **accepté** | accepté | accepté |

La recherche fait accepter **4 dessins sur 6**, contre 1 sur 6 pour ChatGPT Image et 3 sur 6 pour ComfyUI dans la campagne d’origine. Les flèches à 2 mm confirment celles à 3 mm à moins de 0,1 % près, et les cinq DXF relus sont conformes.

- **Flèche seule.** Un pont suffit dans les trois cas, pour 0,12 à 0,49 % du panneau. Sur 03-feuillage, ce pont est une barre droite de 54 mm jusqu’au cadre, bien visible dans le dessin. L’auteur doit juger s’il l’accepte.
- **Cols d’ouverture (`CUTOUT_NECK`).** La recherche ne sait pas encore les corriger. Elle essaie un congé ou un épaississement au col, qui créent des coupes trop proches (`CLOSE_CUTS`) ou ne changent rien. Elle ne propose pas de fermer le col par un pont. Les deux bambous restent donc refusés, alors que leur densité de coupe passe sous 60 m/m². Un essai séparé, sur l’analyse de découpe seule et sans recalcul de flèche, montre qu’un pont de 10 mm en travers du col, congés de 1,8 ou 3 mm, lève chacun des trois avertissements sans nouveau constat, pour 44 à 65 mm² par col.
- **Comparaison des critères.** Les reprises IA étaient aussi limitées à 1 % du panneau modifié hors masque. La recherche n’a pas de masque : l’ajout total va de 0,12 à 1,29 % du panneau, sans retrait de métal.
- **Durées.** Entre 4 min 11 s et 11 min par dessin, vérifications à 3 et 2 mm comprises. Elles ne se comparent pas aux durées des reprises IA, qui n’incluaient qu’un calcul à 3 mm.

## Limites

Ces flèches servent à comparer des variantes sous un même cas : appuis idéaux et poids propre seul. Elles ne couvrent ni le vent en pose, ni les fixations réelles, ni le voile de découpe. Les seuils de découpe du brief sont provisoires tant qu’Oxymax ne les a pas confirmés. Dans les trois cas du premier tableau, la maille de criblage de 6 mm s’écarte de moins de 0,3 % des flèches à 3 mm, et la maille de 2 mm de moins de 0,06 %. Seule la géométrie finale est vérifiée sur maille fine. Le décalage global modifie légèrement chaque contour du motif : il est noté dans la proposition et visible dans la couche des différences.

## Rejouer depuis la racine du dépôt

Il faut l’image locale `oxypanel-calculix:2.20` et un dossier de sortie neuf. Le premier appel exécute le bambou et 02-ramures, soit environ 10 minutes. Le second rejoue la variante à cible manuelle en environ 8 minutes. Les calculs de vérification occupent environ 1 Go par variante : n’utilisez pas `/tmp` s’il a un quota.

```sh
OUT="$(mktemp -d "$HOME/.cache/renforts-XXXXXX")"
PYTHONPATH=src .venv/bin/python scripts/benchmark_reinforcement_search.py "$OUT" --confirm
PYTHONPATH=src .venv/bin/python scripts/benchmark_reinforcement_search.py "$OUT" --only ramures \
  --label ramures-cible-manuelle --target 0.09553 --rounds 5 --confirm
```

Les cinq autres dessins en échec du comparatif hybride se rejouent en environ 35 minutes :

```sh
OUT="$(mktemp -d "$HOME/.cache/renforts-reprises-XXXXXX")"
PYTHONPATH=src .venv/bin/python scripts/benchmark_reinforcement_search.py "$OUT" --group reprises --rounds 6 --confirm
```
