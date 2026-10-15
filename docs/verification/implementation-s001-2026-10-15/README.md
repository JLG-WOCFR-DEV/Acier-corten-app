# S0.01 — Commits et branche distante vérifiés

Le 15 octobre, avant cette mise à jour documentaire, l’arbre est propre et HEAD comme la branche distante `codex/professional-workbench` désignent `32a4e076006da63ff36b1b85a5af40ac8e442f7c`. Les huit commits prévus par S0.01 sont ses ancêtres ; le dernier commit conserve aussi S0.03 et D5.05. Aucun commit ni push n’a été réalisé pendant cette vérification.

La [CI de ce HEAD](https://github.com/JLG-WOCFR-DEV/Acier-corten-app/actions/runs/38745065931) réussit ses sept jobs, dont tests frontend, budget du bundle, worker Effect, Rust et compilation release. Le [relevé](../implementation-s003-2026-10-14/ci-2026-10-15.json) fixe le commit et les jobs observés.

Contrôle du contenu ajouté ou modifié depuis `61b8fd237b3b61475a5287f9bbe1f371831e990e` : 1 822 fichiers, aucun au-delà de 1 Mio ; aucun chemin de cache/build (`.venv`, `node_modules`, `target`, `dist`, `__pycache__`, objets/bibliothèques compilés), fichier de clé privée ou `.env` effectif. Une recherche bornée des formes courantes de clés privées et jetons GitHub, AWS, Slack et OpenAI ne retourne aucun chemin. Ce contrôle ne constitue pas une garantie exhaustive d’absence de secrets.

S0.01 passe à `verified` pour ce périmètre commité et poussé. La modification du registre et de ces preuves constitue ensuite un nouveau changement documentaire local ; elle ne change pas les sources de l’application. La recette native et la session humaine restent distinctes.
