# G6 — annulation simulée d’un second calcul

Une famille seulement : un calcul annulé alors qu’un résultat précédent existe. Ce n’est pas l’essai natif de G2, où le bouton Annuler est arrivé après la fin du calcul.

`tests/test_projects.py::test_simulated_cancel_keeps_the_previous_result` interrompt `run_case` par `KeyboardInterrupt`, sans Docker. Le dossier `calculation-kept` et son `run.json` restent octet pour octet. L’historique enregistré reste `completed`. L’affichage dit `unreadable`, parce que ce fichier planté n’est pas un résultat lié : il n’est pas présenté comme le calcul annulé. Le second calcul a son propre identifiant, le statut `cancelled`, et l’export de revue le refuse. Aucun `partial.txt` n’est écrit dans le dossier conservé.

1 test réussi en 0,52 s. Aucun solveur.
