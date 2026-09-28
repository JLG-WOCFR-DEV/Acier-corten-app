# G6 — export de revue interrompu

Une famille seulement : l’écriture de l’index lève `OSError`. Ce n’est pas le sélecteur de dossier de la fenêtre installée, resté bloqué en G2.

`tests/test_projects.py::test_interrupted_review_export_is_not_published` : le dossier demandé n’est pas créé, `project.json` ne change pas, et la copie `.revue.preparing-*` reste sans `manifest.json`. `review-inspect` la refuse avec le code 2. Un export suivant, vers un autre dossier, publie la revue sans réutiliser cette copie.

1 test réussi en 0,57 s. Aucun solveur.
