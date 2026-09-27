# PRO107 — comparer des nombres JSON équivalents

La commande `mechanical-compare` refusait les études Ramures PRO105 et PRO106 parce que la densité `7850.0` et `7850` produisait deux empreintes historiques différentes. Refus reproduit avant correction, code de sortie 2 : [journal](../verification/pro107-numeric-comparison/before.log).

La comparaison accepte désormais cette équivalence **après vérification des preuves archivées**. Elle conserve toutes les empreintes historiques et ajoute au rapport `physical_compatibility`, avec le contrat `normalized_numbers_v1` lorsque nécessaire. Aucune migration ni réécriture des cas, manifestes ou résultats.

## Contrat de comparaison

Si les empreintes historiques sont égales, le parcours antérieur est conservé. Sinon, chaque étude doit fournir un cas typé valide, sa source préservée et leur manifeste au premier niveau. Les chemins restent internes au niveau ; la source doit figurer dans l’inventaire et correspondre à son empreinte. Le cas racine, le cas du niveau, le cas sauvegardé et la géométrie reconstruite doivent tous reproduire les empreintes historiques avant de considérer une équivalence.

Les flottants exactement entiers sont représentés comme entiers pour cette comparaison seulement. Aucune tolérance ni arrondi n’est introduit ; textes et booléens ne sont pas convertis. La géométrie reste comparée par son WKB normalisé, sans simplification ni réparation. Une vraie différence physique, une source manquante, un chemin sortant du dossier ou une identité incohérente reste refusé. Une ancienne source qu’une version courante ne peut reconstruire à l’identique reste refusée, sans réattribuer le résultat.

`physical_sha256` reste l’identité historique du premier cas pour compatibilité des lecteurs. Le nouveau champ décrit explicitement la preuve d’équivalence et les deux identités historiques. Les empreintes d’entrées exactes et les identités de sélection ne sont pas modifiées : ce correctif concerne la comparaison physique des études, pas la réutilisation automatique d’anciens calculs.

## Validation

- **68 tests ciblés réussis, 1 exclu** : contrats mécaniques, transport, contours, comparaison et altérations des preuves. Cas négatifs : vraie différence de densité, pression, épaisseur, appui ou géométrie ; changement minuscule conservé ; source non inventoriée ou modifiée ; chemin externe ; cas racine ou niveau incohérent ; densité booléenne ; étude non convergée restant insuffisante.
- Comparaison réelle PRO105/PRO106 : **zéro écart** sur le déplacement caractéristique et les 69 positions communes ; qualification `not_evaluated`. Les manifestes historiques sont inchangés et les **104 fichiers de chaque étude** restent conformes à leurs empreintes enregistrées. [Preuves](../verification/pro107-numeric-comparison/verification.json).
- Version installée **`release-d159e7583b1f481e`**, précédente `release-6849c8791e4748ce` conservée. Intégrité des **89 fichiers worker** vérifiée, comparaison reproduite avec `python -I` depuis l’installation, résultat identique. Aucun changement frontend ni nouvelle compilation nécessaire.
- **Zéro exécution solveur** dans ce lot. Les preuves légères sont dans `docs/verification/pro107-numeric-comparison/` ; rapports complets dans `artifacts/pro107-numeric-comparison/` et `artifacts/pro107-installed-comparison/`.

Commande ciblée :

```sh
.venv/bin/python -m pytest tests/test_physical_compatibility.py tests/test_mechanics.py tests/test_transport.py tests/test_contour_order.py -q -m 'not docker and not campaign'
```

La correction n’étend pas le domaine physique validé. Recette gestuelle Tauri/GPU, pli permanent, fatigue et qualification métier restent ouverts.
