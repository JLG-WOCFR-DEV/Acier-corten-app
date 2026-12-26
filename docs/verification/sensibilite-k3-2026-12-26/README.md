# K3 · Renfort guidé par la sensibilité — Banc comparatif CalculiX

**Date :** 26 décembre 2026 · **Base :** `97ffc6c` · **Machine :** Linux · **Solveur réel :** `oxypanel-calculix:2.20` · **CI locale uniquement**

## Principe retenu

Sans modifier aucun deck ni module FEM gelé, [`reinforcement_sensitivity.py`](../../../src/oxypanel/reinforcement_sensitivity.py) dérive la densité d’énergie de déformation élastique $W$ (en $\text{mJ/mm}^3$) directement à partir des contraintes déjà extraites dans `fields.json` et `mesh.json` (`record["artifacts"]["mesh"]`) :

- **CalculiX S6 :** moyenne sur les 9 points de Gauss de chaque triangle (`sxx, syy, szz, sxy, sxz, syz`), projetée aux centroïdes en coordonnées SVG (`y` vers le bas).
- **Code_Aster DKT :** somme des densités membranaires et de flexion (`NXX, NYY, NXY, MXX, MYY, MXY`) aux nœuds.

Avant de générer les candidats locaux (`fillet`, `thicken`), les régions sont classées par $W$ décroissant (suppression des non-maxima à 35 mm) : les renforts locaux visent ainsi les racines fléchies et cols fortement contraints plutôt que les extrémités libres non sollicitées. En l’absence de champ de contraintes (doubles de test), le code retombe sur `_hot_centers`.

## Commande exécutée

```bash
PYTHONPATH=.:src .venv/bin/python scripts/benchmark_k3_sensitivity.py \
  --screen 8.0 --verify 4.0 --parallel 3 \
  --out docs/verification/sensibilite-k3-2026-12-26/results.json
```

Données brutes : [`results.json`](results.json). Chaque scénario compare `sensitivity_guided=False` (recherche actuelle) et `sensitivity_guided=True` (K3) sur le même panneau 400 × 400 × 3 mm (cas mécanique `maille-3.json`, poids propre, pourtour appuyé), mêmes mailles (criblage 8 mm, vérification 4 mm), même budget (`max_rounds=1`, `candidates_per_round=6`, `repair=False`, `alternatives=False`).

## Résultats CalculiX 2.20

| Scénario | Flèche de référence (4 mm) | Actuel · flèche vérifiée | K3 · flèche vérifiée | Calculs criblage (actuel / K3) | Étape retenue par K3 |
|---|---:|---:|---:|---:|---|
| `feuille-fin-local` (`max_bridge_length = 20 mm`) | 4,4898 mm | *échec* (`no_gain`, < 2 %) | **2,2201 mm (−50,55 %, +6,75 g)** | 4 / **2** | Épaississement 2 mm autour de (25, 200) |
| `03-feuillage-local` (`max_bridge_length = 25 mm`) | 0,1872 mm | 0,1418 mm (−24,25 %) | 0,1418 mm (−24,25 %) | 7 / 7 | Pont 12 mm (203, 119) → (189, 113) |
| `03-feuillage-libre` | 0,1872 mm | 0,1407 mm (−24,84 %) | 0,1407 mm (−24,84 %) | 7 / 7 | Pont 12 mm (241, 74) → (242, 20) |
| `bambou-libre` | 0,4042 mm | 0,1733 mm (−57,13 %) | 0,1733 mm (−57,13 %) | 7 / 7 | Pont 12 mm (328, 259) → (380, 256) |
| `ramures-libre` | 0,1897 mm | 0,1280 mm (−32,50 %) | 0,1280 mm (−32,50 %) | 7 / 7 | Pont 12 mm (243, 123) → (245, 104) |

## Décision et limites

- **Décision :** `sensitivity_guided=True` est activé par défaut dans `reinforcement_search.py` et `reinforcement_candidates.py` : sur les 5 scénarios CalculiX à budget égal, aucune régression n’est observée et `feuille-fin-local` passe d’un échec complet à **−50,55 % de flèche** pour **6,75 g** de métal en moitié moins de calculs de criblage.
- **Limites :** chaque proposition reste vérifiée par CalculiX sous les hypothèses simplifiées du cas (poids propre, appuis idéaux, flèche comparative sans qualification mécanique ni validation atelier). Aucune campagne multi-tours sous Code_Aster réel n’a été lancée ; le chemin DKT Code_Aster est vérifié par test unitaire analytique ([`test_reinforcement_sensitivity_k3.py`](../../../tests/test_reinforcement_sensitivity_k3.py)).
