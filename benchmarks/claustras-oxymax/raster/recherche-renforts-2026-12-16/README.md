# Recherche automatique de renforts · bambou et 02-ramures

L’application cherche maintenant elle-même des renforts locaux. Le choix se fait dans **Géométrie → Corrections réversibles → Chercher des renforts (calcul mécanique)**. Côté worker, l’opération s’appelle `search_reinforcements`. Le résultat est une proposition `reinforcement_set` ordinaire, avec aperçu, différences, application et annulation. Rien n’est appliqué sans action de l’utilisateur.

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
5. La géométrie finale et la référence sont recalculées sur une maille de 3 mm, puis de 2 mm.

Le banc est rejoué par [`scripts/benchmark_reinforcement_search.py`](../../../../scripts/benchmark_reinforcement_search.py). Il crée un projet neuf pour chaque SVG source. Le cas est celui du banc : 400 × 400 × 3 mm, appui simple sur le pourtour, poids propre et CalculiX 2.20. Le brief du projet est le brief provisoire du banc, `conformance.default_spec()`.

## Résultats

| Variante | Flèche visée | Renforts | Ajout | Flèche à 3 mm | Flèche à 2 mm | Durée |
|---|---|---|---|---|---|---|
| [Bambou](bambou/) | 0,2791 mm (renfort manuel) | 1 pont | 652 mm², 15,4 g | 0,40441 → 0,17336 mm (−57,1 %) | 0,40460 → 0,17342 mm | 4 min 12 s |
| [02-ramures](ramures/) | 0,15128 mm (limite comparative) | 1 pont | 251 mm², 5,9 g | 0,18981 → 0,12803 mm (−32,5 %) | 0,18990 → 0,12809 mm | 3 min |
| [02-ramures, cible manuelle](ramures-cible-manuelle/) | 0,09553 mm (variante à raccords locaux) | 3 ponts | 1 522 mm², 35,8 g | 0,18981 → 0,10087 mm (−46,9 %) | 0,18990 → 0,10092 mm | 5 min 49 s |

Les durées ont été mesurées sur la machine Linux de développement, avec trois calculs en parallèle.

- **Bambou.** La recherche relie la pointe de la feuille la plus mobile, vers (328, 258) mm, au cadre droit. Ce seul pont fait mieux que la nervure manuelle (0,2791 mm). La barre reste visible dans le dessin. Les congés et l’épaississement aggravent la flèche : sous poids propre, ils ajoutent surtout de la masse là où le panneau bouge déjà.
- **02-ramures.** Le premier pont retenu tombe à l’endroit du premier raccord de la [variante manuelle](../reinsertion-vectorielle-2026-12-15/ramures-locales/), vers (245, 118) mm. Il suffit à passer sous la limite comparative.
- **02-ramures, cible manuelle.** Après trois ponts, le quatrième tour ne gagne plus 2 %. La recherche s’arrête à 0,1009 mm, sans atteindre les 0,0955 mm de la variante manuelle. Celle-ci ajoute 47 g en cinq raccords et un comblement. Sur les quatre tours, 17 des 41 candidats ont été écartés avant calcul, dont 16 pour la densité de coupe ou un nouveau constat de découpe. La variante manuelle ramène aussi l’ajour sous 50 % et supprime les quatre avertissements du dessin initial. La recherche automatique s’interdit seulement de les aggraver : les quatre avertissements de la source restent présents.

Les trois SVG relus passent le contrôle sans constat nouveau par rapport à leur source. Les DXF nominaux relus sont conformes. Chaque dossier contient le SVG, le DXF et `resultats.json`, avec les candidats de chaque tour et le motif de chaque refus. `apercu.png` montre le métal ajouté en orange et le point le plus mobile de départ, cerclé de bleu.

## Limites

Ces flèches servent à comparer des variantes sous un même cas : appuis idéaux et poids propre seul. Elles ne couvrent ni le vent en pose, ni les fixations réelles, ni le voile de découpe. Les seuils de découpe du brief sont provisoires tant qu’Oxymax ne les a pas confirmés. Dans ces trois cas, la maille de criblage de 6 mm s’écarte de moins de 0,3 % des flèches à 3 mm, et la maille de 2 mm de moins de 0,06 %. Seule la géométrie finale est vérifiée sur maille fine.

## Rejouer depuis la racine du dépôt

Il faut l’image locale `oxypanel-calculix:2.20` et un dossier de sortie neuf. Le premier appel exécute le bambou et 02-ramures, soit environ 8 minutes. Le second rejoue la variante à cible manuelle en environ 6 minutes.

```sh
OUT="$(mktemp -d "$HOME/.cache/renforts-XXXXXX")"
PYTHONPATH=src .venv/bin/python scripts/benchmark_reinforcement_search.py "$OUT" --confirm
PYTHONPATH=src .venv/bin/python scripts/benchmark_reinforcement_search.py "$OUT" --only ramures \
  --label ramures-cible-manuelle --target 0.09553 --rounds 5 --confirm
```
