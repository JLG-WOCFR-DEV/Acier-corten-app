# E1.03 — transport et annulation, 10 octobre 2026

Le transport de production `useWorker` utilise un pilote partagé avec identifiant de requête et propriétaire de montage. Tauri encadre réponses, erreurs et progression avec `protocol_version: 1`, `request_id` et l’opération attendue. Ces métadonnées restent dans le transport : les requêtes Python et les fichiers des projets gardent leur format.

Le pilote conserve son verrou jusqu’à la résolution réelle de la promesse native, indépendamment de l’interruption du traitement frontend. Un remontage ne peut pas consommer la progression ni annuler le travail de son prédécesseur. Un événement, une réponse ou une erreur avec un autre identifiant/opération est ignoré ou refusé selon sa nature ; aucune mutation n’est réessayée automatiquement.

L’annulation native vérifie l’identifiant sous le même mutex que le processus courant. Un refus ne libère pas le verrou. Une annulation arrivée avant la planification du processus est enregistrée, puis empêche son démarrage ; elle n’est pas présentée comme un signal déjà envoyé ou une opération terminée. Les intentions et identifiants terminés sont bornés. Fermer la fenêtre bloque aussi les commandes en attente de démarrage. Le processus est attendu et récupéré avant libération de son emplacement natif, y compris lors d’un déroulement exceptionnel de la pile.

L’interface distingue demande d’annulation, opération déjà terminée et refus. Une réponse d’annulation tardive ne modifie pas une nouvelle sélection. Une erreur de fermeture est signalée au journal ; elle n’est pas absorbée par un `catch` vide. **Interrompre le frontend ne garantit aucun rollback d’une écriture Python déjà engagée.**

## Preuves

- [276 tests frontend](node-tests.log), dont neuf tests de corrélation : vieux événements, mauvais identifiant/opération/version, remontage, erreur métier ou de transport, annulation refusée/reprise explicite, fermeture, sélection changée et intention avant démarrage.
- [19 tests Rust](rust-tests.log) : refus et mauvais identifiant n’interrompent pas un autre processus ; fermeture et annulation avant planification empêchent le démarrage ; état borné ; récupération du processus avant libération du verrou. Un SIGINT réel est envoyé à un processus Python isolé qui rapporte son annulation. Aucun solveur.
- [23 contrôles React StrictMode](browser-checks.json) : vrais hooks, runtime Effect et enveloppes natives injectées ; double lancement, abonnement tardif, réponse/progression A après B, refus d’annulation, reprise explicite, fermeture, remontage et saisie conservée. Aucune erreur de page.
- [Construction native](native-build.log) avec `npm ci`, TypeScript/Vite et Tauri custom-protocol. [Reçu](native-receipt.json) associé aux sources de cette livraison.
- [Sept contrôles natifs](native-checks.json), [journal](native.log), [résultat de recette](native-run.log) et [capture directe de la fenêtre](native-cancel-refused.png). Le vrai dispatcher Python lit et analyse un projet temporaire. Le test retarde l’analyse de quatre secondes et remplace uniquement la commande `kill` dans le PATH de ce processus pour provoquer un refus. Le message « L’opération peut continuer » est affiché ; l’interface reste occupée et ne crée une nouvelle révision qu’après la fin réelle de l’analyse. La fenêtre est ensuite fermée et le dossier temporaire supprimé.
- [Poids de l’asset principal](bundle-metrics.json), mesuré sans revendiquer de gain de taille ou de latence.

La recette native vérifie le refus dans le vrai transport Tauri ; elle ne prétend pas avoir reproduit une panne réelle du système. Le chemin d’annulation avant démarrage est vérifié de manière déterministe dans Rust et Effect, sans campagne de solveur ni benchmark de probabilité de course. Le moteur Python et les solveurs ne sont pas modifiés ; leurs suites historiques ne sont pas présentées comme relancées.

## Suite et limites

`CorrectionOverlay` conserve temporairement le chemin `request` sans identifiant, compatible avec le nouveau parent Tauri. Sa migration et sa file d’aperçus sont E1.04. Les autres commandes, dialogues, fichiers et stockage restent E1.05–E1.06. Le runtime et les acquisitions Effect de la livraison E1.01 sont conservés, avec leurs contrôles de libération après acquisition tardive.

La [roadmap](../../product/ROADMAP_IA_EFFORT_2026-10-10.md) compte 11 tâches vérifiées sur 51 ; la simplification du parcours reste à livrer. Aucune revue indépendante par agent n’a été effectuée. Le périmètre natif recetté est Linux x86_64/XWayland.

## Reproduire

```sh
npm --prefix desktop test
cargo test --locked -j 2 --manifest-path desktop/src-tauri/Cargo.toml
bash scripts/build-desktop.sh
ACIER_PLAYWRIGHT_MODULE=/chemin/vers/playwright node docs/verification/implementation-e103-2026-10-10/run-browser.cjs
python docs/verification/implementation-e103-2026-10-10/run-native.py
```

Le contrôle navigateur nécessite Vite sur `127.0.0.1:5173`. La recette native utilise le Python système avec GI/AT-SPI, le `.venv` du dépôt, XWayland, `xdotool` et ImageMagick. Elle refuse de démarrer si une autre instance de l’application est déjà ouverte et ne ferme que le processus qu’elle a lancé.
