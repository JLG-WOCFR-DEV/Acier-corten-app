# PRO103 — Ramures, calcul canonique isolé

Le 27 septembre 2026, l’unique calcul prévu par le [protocole](../mechanics/PRO103_RAMURES_CANONICAL_SOLVE.md) a terminé sans erreur solveur en **23,669 s**. Le maillage PRO102 a été réutilisé sans nouvelle génération : 10 421 nœuds, 16 200 triangles. Aucune modification du moteur de production, de l’installation ou du projet utilisateur.

## Résultat et portée

Ramures 900 × 1 800 × 3 mm, matériau expérimental E = 210 000 MPa, ν = 0,3, densité 7 850 kg/m³, pourtour encastré idéal, pression normale +10 Pa sur le métal, gravité nulle. Même cas physique que les références vérifiées ; l’ordre des contours est normalisé.

| Grandeur | Résultat |
|---|---:|
| Masse | 12,042326 kg |
| Déplacement maximal | 0,881712 mm |
| Rapport flèche/épaisseur | 0,293904 |
| Maximum von Mises extrait | 3,508960 MPa |
| Résultante appliquée Z | +5,113514 N |
| Erreur relative de forces | 1,56967 × 10⁻⁷ |
| Erreur relative de moments | 5,24069 × 10⁻⁸ |

Extraction complète, valeurs finies et déplacements imposés contrôlés. Les bilans passent le seuil fixé de 1 %. Contraintes reconstruites depuis EFGE_ELNO, avec moyenne nodale et N/t ± 6M/t² aux deux faces ; leur maximum n’est pas un critère de résistance qualifié.

Code_Aster 18.01.00, image épinglée identique à l’historique, MUMPS avec POSTTRAITEMENTS=FORCE et RESI_RELA=1e-6 inchangés. Limites : 2 CPU, 3 Gio, 360 s ; **une seule exécution**.

Le statut favorable concerne seulement les contrôles élémentaires. Convergence et qualification restent `not_evaluated`. Le rapport flèche/épaisseur dépasse le seuil indicatif de 0,2 : l’hypothèse géométrique linéaire doit être examinée. Limite élastique absente, pli permanent non calculé, fatigue et instabilité non évaluées.

## Validation et reproduction

- 18 tests ciblés réussis : `tests/test_ramures_canonical_runner.py` et `tests/test_aster_refinement.py`. Une première commande mentionnait un fichier de tests inexistant et n’a exécuté aucun test ; journal conservé séparément.
- Relecture sans solveur : 10 empreintes d’entrée, 61 de sources/protocole, 2 de références et 23 de fichiers bruts vérifiées. Résumé et champs extraits à nouveau identiques après sérialisation JSON. La comparaison initiale directe des types Python/JSON a été corrigée, sans modification des données.
- Preuves légères : [verification.json](../verification/pro103-ramures-canonical/verification.json), protocole figé et journaux dans le même dossier.
- Bruts locaux : `artifacts/pro103-ramures-canonical-2026-09-27/`. Préparation : `.venv/bin/python scripts/run_ramures_canonical.py --out DOSSIER_NEUF`. Exécution unique : même commande avec `--run-prepared`. Ces commandes nécessitent les références locales PRO62/102 ; les empreintes seules dans Git ne remplacent pas ces bruts.

## Suite

Ce succès isolé ne prouve pas que l’ordre des contours explique à lui seul l’échec FACTOR_57 historique. Ne pas remplacer le troisième niveau d’une étude échouée par ce résultat. Avant toute adoption dans le produit : définir un contrat versionné de normalisation conservant exactement la géométrie et les empreintes historiques, puis une étude homogène bornée avec ses critères fixés avant calcul. Aucun nouvel essai n’est lancé par ce lot.
