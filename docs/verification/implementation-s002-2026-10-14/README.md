# S0.02 — CI séparée et exécutée

Le commit `f9654cd7bf3d021a92c62c837f75143a9b9d11f7` est présent sur la branche distante `codex/professional-workbench`. Le [passage GitHub Actions](https://github.com/JLG-WOCFR-DEV/Acier-corten-app/actions/runs/38570683051), terminé le 14 octobre, réussit ses sept jobs : Python 3.12 et 3.14, mesh/démo x86 et ARM, frontend, Rust/Tauri et lint. Le détail des étapes est conservé dans [ci.json](ci.json).

Les étapes de budget du bundle, worker réel Effect, tests Rust et compilation release passent. Cette preuve couvre le commit indiqué et ses ancêtres, dont les huit commits de S0.01. Elle ne couvre pas les changements locaux ultérieurs de S0.03 ou D5.05, ni une recette WebView. S0.02 peut passer à `verified`. Lors de ce contrôle initial, S0.01 conservait sa validation attendue faute d’arbre propre observé. Le [contrôle du 15 octobre](../implementation-s001-2026-10-15/README.md) vérifie désormais le commit suivant poussé, son arbre propre et sa CI.

La durée réelle de mise en œuvre de S0.02 n’a pas été mesurée ici et reste inconnue.
