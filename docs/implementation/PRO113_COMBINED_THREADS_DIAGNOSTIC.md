# PRO113 — maillage combiné, quatre threads

## Préparation

Le [protocole](../mechanics/PRO113_COMBINED_THREADS_PROTOCOL.md) est gelé avant lancement. Les entrées PRO111 sont copiées à l'identique après vérification des preuves PRO111/112. Nouveau dossier : `artifacts/pro113-combined-threads-2026-09-27/`. Une seule exécution à quatre threads, 4 CPU, 6 Gio et 1 800 s ; aucun changement des critères ou du calcul historique expiré.

42 tests ciblés réussis avant lancement : refus d'entrée/provenance/budget altérés, résultat tronqué, absence de relance, archives, maillage physique, comparaison nodale et threads. Les 7 tests du vérificateur CSV passent également, soit 49 tests au total ; journal séparé dans `docs/verification/pro113-combined-threads/verifier-tests.log`. Il s'agit d'un diagnostic scientifique ; aucun changement du moteur installé ou de l'interface.

## Reproduction

```sh
.venv/bin/python scripts/run_combined_threads_diagnostic.py --out artifacts/pro113-combined-threads-2026-09-27
.venv/bin/python scripts/run_combined_threads_diagnostic.py --out artifacts/pro113-combined-threads-2026-09-27 --run-prepared
.venv/bin/python scripts/verify_combined_threads_diagnostic.py --study artifacts/pro113-combined-threads-2026-09-27/study.json --out docs/verification/pro113-combined-threads/verification.json
```

Les deux premières commandes refusent de remplacer une préparation ou de relancer un essai existant. Pour une reproduction future explicitement décidée, choisir un autre dossier et conserver les sources gelées. La troisième commande ne lance aucun solveur.

## Résultat vérifié

**Calcul terminé, critère de sensibilité résiduelle non satisfait.** Une exécution en **1 140,051 s (19 min)**, sans avertissement solveur, 80 incréments acceptés au pas maximal 0,025. Session `32439` terminée avec code 0 ; conteneur `b186a43912c3` absent après nettoyage. Le code de sortie indique l’extraction complète, pas la réussite du critère mécanique.

| Grandeur | Résultat |
|---|---:|
| Nœuds du candidat | 25 029 |
| Éléments C3D20 | 5 408 |
| Points d’intégration par fin de phase | 146 016 |
| Positions nodales communes avec PRO92 | 12 293, toute la référence |
| Écart vectoriel normalisé sous charge | **0,679304 %** |
| Écart vectoriel normalisé après décharge | **1,241866 %**, seuil 1 % dépassé |
| Écart Z normalisé après décharge | **1,113882 %** |
| Écart Z sur les seules 17 sondes historiques après décharge | 0,638728 % |
| Déplacement Z central sous charge | −0,05147181 mm |
| Déplacement Z central après décharge | −0,003641454 mm |
| Erreur normalisée maximale des forces | 3,0495 × 10⁻⁸ |
| Erreur normalisée maximale des moments | 1,2147 × 10⁻¹⁰ |

Le maximum de différence résiduelle se situe en `(−9,96875 ; 0 ; 0,5)` mm, à 0,03125 mm du bord encastré. Sa norme est 0,000045222 mm, rapportée à une amplitude commune de 0,003641454 mm. Le contrôle limité aux 17 anciennes sondes aurait manqué ce dépassement. Ce constat justifie le contrôle de tous les nœuds communs ; il ne prouve pas la précision du champ entre eux.

Le calcul conserve `displacement_sensitivity = above_1_percent`. Convergence globale et qualification restent `not_evaluated`, sans changement des seuils. Les refus historiques PRO88/111 sont conservés. Aucune durée comparative n’est calculée contre PRO111, qui n’avait pas terminé.

## Relecture et figure

Le [vérificateur](../verification/pro113-combined-threads/verification.json) confirme les empreintes, la provenance et les statuts, puis recalcule indépendamment les différences, normes, maxima et normalisations des **24 586 lignes CSV**. La [réextraction](../verification/pro113-combined-threads/reextraction.json), avec les mêmes parseurs de champs que le calcul, retrouve exactement le résumé et la surface conservés ; elle n’est pas une seconde implémentation du solveur. Aucun nouveau calcul lancé pour ces vérifications.

Étude : `artifacts/pro113-combined-threads-2026-09-27/study.json`, SHA-256 `bd9bed0fccf42eb3c1b2fda95a7a39f58127f790d564dfd3676ea73995be85d4`. Une copie légère est conservée dans les preuves versionnées ; tableaux bruts et surface restent dans le dossier d’artefacts.

![Surface calculée sous charge et après décharge, amplifications explicites](../verification/pro113-combined-threads/loaded-unloaded-surface.png)

Figure inspectée : déplacements réels aux nœuds de surface, **×20 sous charge et ×200 après décharge** pour voir les deux formes. Les couleurs montrent UZ et non des contraintes. Plaque et matière fictives ; aucune qualification d’un panneau réel. Script historique `plot_plate_surface.py`, environnement existant `artifacts/pro88-plot-runtime/bin/python` ; le runtime bureautique initial ne contenait pas matplotlib, échec conservé. Aucune dépendance installée. Empreintes du script, de la surface et de la figure dans `figure.json`.

## Décision pour la suite

Ne pas livrer le pli permanent comme résultat vérifié dans l’application. Analyser d’abord le champ de différence près des appuis et la distribution des points plastifiés, à partir des fichiers existants. Un nouvel essai spatial ou temporel nécessitera une question précise, un protocole et un budget borné ; aucune relance ou augmentation automatique du maillage après ce dépassement.

Les contrôles en épaisseur sur le maillage combiné, la sensibilité temporelle finale, les grandes rotations couplées à la plasticité et les données physiques réelles restent ouverts. L’installation `release-a815ed6fceb140f7` est inchangée.
