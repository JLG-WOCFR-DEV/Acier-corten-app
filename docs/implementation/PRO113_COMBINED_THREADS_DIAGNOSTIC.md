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

## État

Préparation enregistrée et poussée dans `ada59e7`. Calcul lancé le 27 septembre à 19:31:52 UTC : session terminal `32439`, conteneur `b186a43912c3` (`acier-corten-b428344449634eb4bdb1630e2f40efbb`). Inspection effective : en cours, empreinte d'entrée identique à PRO111 ; le journal indique quatre CPU pour les contributions de rigidité, SPOOLES et les contraintes. Première observation : incrément 4/40 de charge terminé.

Ces informations décrivent une observation en cours, pas un résultat final. Reprendre la même session et contrôler son état actuel ; ne pas relancer parce que les fichiers complets ne sont pas encore extraits. Journal externe `docs/verification/pro113-combined-threads/run.log` ; statut du lanceur dans `artifacts/pro113-combined-threads-2026-09-27/interior/calculix/run.json`.

PRO111 reste expiré. Les statuts de convergence globale et de qualification restent `not_evaluated`, même si la comparaison prévue passe son seuil de 1 %.
