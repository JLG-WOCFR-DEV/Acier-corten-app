# S0.02 — CI séparée et exécutée

Le commit `f9654cd7bf3d021a92c62c837f75143a9b9d11f7` est présent sur la branche distante `codex/professional-workbench`. Le [passage GitHub Actions](https://github.com/JLG-WOCFR-DEV/Acier-corten-app/actions/runs/38570683051), terminé le 14 octobre, réussit ses sept jobs : Python 3.12 et 3.14, mesh/démo x86 et ARM, frontend, Rust/Tauri et lint. Le détail des étapes est conservé dans [ci.json](ci.json).

Les étapes de budget du bundle, worker réel Effect, tests Rust et compilation release passent. Cette preuve couvre le commit indiqué et ses ancêtres, dont les huit commits de S0.01. Elle ne couvre pas les changements locaux ultérieurs de S0.03 ou D5.05, ni une recette WebView. S0.02 peut passer à `verified`. S0.01 conserve sa validation attendue : l’arbre courant contient du travail non commité ; aucun état propre historique n’a été observé lors de cette vérification.

La durée réelle de mise en œuvre de S0.02 n’a pas été mesurée ici et reste inconnue.
