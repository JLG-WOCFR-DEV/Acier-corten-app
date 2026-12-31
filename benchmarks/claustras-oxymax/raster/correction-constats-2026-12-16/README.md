# Correction d’un constat en un clic · 16 décembre 2026

Tâche 2.1 de la [roadmap motifs et Oxymax](../../../../docs/product/ROADMAP_MOTIFS_OXYMAX_2026-12-14.md#lot-2--aller-du-défaut-à-la-décision).

Le bouton **Corriger ce constat** essaie les corrections de la recherche de renforts sur un seul constat : pont en travers d’un col, congés, épaississement local, décalage du contour, comblement d’une petite ouverture. Chaque essai est jugé par l’analyse de découpe seule, sans calcul mécanique ni Docker. Une correction est retenue si elle ne retire aucun métal, n’ajoute aucun constat, puis lève le constat ou à défaut réduit son dépassement. Le résultat est une proposition ordinaire, appliquée seulement par l’utilisateur. La flèche du panneau n’est pas recalculée.

## Banc

Les quinze tirages ChatGPT du [comparatif hybride](../comparatif-hybride/bilan.md) (`chatgpt-01` à `chatgpt-03`, cinq motifs), chacun dans un projet de 400 × 400 × 3 mm avec le brief provisoire du banc (règles non confirmées par Oxymax). Chaque constat de l’analyse est corrigé séparément sur le dessin d’origine.

```sh
PYTHONPATH=src .venv/bin/python scripts/benchmark_finding_repair.py --work ~/.cache/constats-work \
  --out benchmarks/claustras-oxymax/raster/correction-constats-2026-12-16
```

## Résultats

Douze tirages n’ont aucun avertissement de découpe sous ces règles. Les trois autres en ont neuf. Détail par constat dans [`resultats.json`](resultats.json).

| Constat | Nombre | Résultat |
|---|---|---|
| Col d’ouverture étroit | 3 | levé par un pont de 10 mm en travers du col |
| Pont à vérifier (érosion) | 1 | levé par un épaississement de 1 mm |
| Métal fin | 1 | levé par un épaississement de 0,77 mm |
| Découpes très denses | 3 | réduit, pas levé : comblement d’une petite ouverture ou congés |
| Panneau très ajouré | 1 | aucune correction : les cinq essais créent des découpes trop proches ou un col étroit, et le message le dit |

Aucune correction retenue n’ajoute de constat. Durée médiane : 4,0 s par constat sur ce poste, analyse comprise.

## Limites

- Une seule correction par clic. Un constat seulement réduit demande un second clic ou la recherche de renforts.
- Les ouvertures comblées et les ponts ajoutés changent le dessin : la proposition montre le métal ajouté avant application.
- Les règles du banc sont provisoires. Aucune de ces corrections n’a été vérifiée par Oxymax ni par un calcul de flèche.
