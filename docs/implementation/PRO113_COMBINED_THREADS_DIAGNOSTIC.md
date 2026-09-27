# PRO113 — maillage combiné, quatre threads

## Préparation

Le [protocole](../mechanics/PRO113_COMBINED_THREADS_PROTOCOL.md) est gelé avant lancement. Les entrées PRO111 sont copiées à l'identique après vérification des preuves PRO111/112. Nouveau dossier : `artifacts/pro113-combined-threads-2026-09-27/`. Une seule exécution à quatre threads, 4 CPU, 6 Gio et 1 800 s ; aucun changement des critères ou du calcul historique expiré.

42 tests ciblés réussis avant lancement : refus d'entrée/provenance/budget altérés, résultat tronqué, absence de relance, archives, maillage physique, comparaison nodale et threads. Les tests du vérificateur CSV sont conservés séparément dans `docs/verification/pro113-combined-threads/verifier-tests.log`. Il s'agit d'un diagnostic scientifique ; aucun changement du moteur installé ou de l'interface.

## Reproduction

```sh
.venv/bin/python scripts/run_combined_threads_diagnostic.py --out artifacts/pro113-combined-threads-2026-09-27
.venv/bin/python scripts/run_combined_threads_diagnostic.py --out artifacts/pro113-combined-threads-2026-09-27 --run-prepared
.venv/bin/python scripts/verify_combined_threads_diagnostic.py --study artifacts/pro113-combined-threads-2026-09-27/study.json --out docs/verification/pro113-combined-threads/verification.json
```

Les deux premières commandes refusent de remplacer une préparation ou de relancer un essai existant. Pour une reproduction future explicitement décidée, choisir un autre dossier et conserver les sources gelées. La troisième commande ne lance aucun solveur.

## État

Préparation terminée ; aucun résultat numérique PRO113 déclaré à cette étape. PRO111 reste expiré. Les statuts de convergence globale et de qualification restent `not_evaluated`, même si la comparaison prévue passe son seuil de 1 %.
