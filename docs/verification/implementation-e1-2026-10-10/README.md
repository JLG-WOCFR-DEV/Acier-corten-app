# E1.01 — socle et prototype Effect, 10 octobre 2026

Effect 4.0.2 est verrouillé et utilisé dans le transport de production `useWorker`. La [décision d’architecture](../../implementation/EFFECT_SERVICES_2026-10-10.md) définit version, runtime, services, frontière React et ordre de migration. Les autres tâches E1 ne sont pas déclarées achevées par ce prototype.

Ce dossier conserve les preuves de la livraison E1.01. La [livraison suivante E1.02](../implementation-e102-2026-10-10/README.md) étend les contrats et possède son propre reçu de construction ; le reçu ci-dessous correspond aux sources E1.01.

## Preuves

- [Version stable du registre](effect-registry.json) et dépendance exacte dans `desktop/package.json` / `package-lock.json`.
- [Sept tests Effect](prototype-tests.log) : contrats du projet, ressource libérée une fois, abonnement tardif, remontage, verrou physique après interruption, annulation envoyée à la fermeture, erreurs métier et réponse malformed refusée sans retry. [Échec avant correction](cancel-close-before.log) de la course fermeture/annulation.
- [Quatorze contrôles React StrictMode](browser-checks.json) : vrais hooks et runtime, pilote retardé injecté ; une seule commande au double clic, réponse A après B ignorée, saisie conservée, annulation unique et abonnements libérés. Aucune erreur de page.
- [Worker Python réel](real-worker.json) : six lectures du même projet synthétique, trois via Effect ; égalité des snapshots, trois événements et une libération d’abonnement. Aucun solveur lancé.
- [Tests frontend finaux](node-tests-final.log) : **261 réussis**. Les neuf tests historiques de session restent inclus. [Prettier](format.log) sur son périmètre explicite.
- [Construction native](native-build.log), avec `npm ci`, TypeScript/Vite et Tauri custom-protocol. [Reçu](native-receipt.json) vérifié contre les sources de la livraison E1.01.
- [Ouverture native](native-checks.json), [journal](native-start.log) et [capture](native-project.png) : vrai Tauri, projet synthétique temporaire, dimensions 200 × 300 × 3 mm relues dans l’arbre AT-SPI. Le code chargé passe par le nouvel adaptateur de `useWorker` pour `open_project`.
- [Audit npm](npm-audit.json) : aucun avis sur le verrou contrôlé. [Poids du bundle](bundle-metrics.json) et [échantillon de latence](real-worker.json) conservés comme baseline.

La suite Python et les tests Rust datés R0 restent leurs preuves propres ; cette étape ne modifie ni Python ni Rust et ne prétend pas avoir relancé leurs suites. Une exécution frontend pendant `npm ci` a rencontré un module temporairement absent ; la relance finale après installation a réussi.

## Limites

Le contrat strict d’ouverture est initial : les autres opérations/progressions restent des objets JSON, et les champs historiques supplémentaires sont conservés comme JSON. Il reste des chemins `invoke`, dialogues, fichiers et stockage hors adaptateurs ; les aperçus de correction ne sont pas encore coordonnés par ce service. Ces travaux sont E1.02–E1.06, pas des exceptions définitives au plan.

Les tests StrictMode utilisent un pilote injecté ; ils ne sont pas présentés comme des appels Tauri. Le worker réel est testé avec son protocole stdio, et l’ouverture Tauri est vérifiée séparément dans la WebView. Linux x86_64/XWayland seulement, avec le lanceur du dépôt ; pas de campagne mécanique ni de recette Windows/macOS. La limite du clavier natif signalée dans R0 reste ouverte pour la recette finale.

Le modèle et l’effort du registre sont des affectations planifiées. Aucune commutation ni revue par agent indépendant n’est revendiquée.

## Reproduire

```sh
npm --prefix desktop test
node desktop/scripts/verify-effect-worker.mjs /tmp/acier-effect-worker-checks.json
bash scripts/build-desktop.sh
```

Le script worker accepte `ACIER_CORTEN_BASE_PYTHON` pour désigner l’interpréteur équipé des dépendances du projet. Il crée et retire uniquement son dossier temporaire.

Pour la recette React, démarrer Vite avec `npm --prefix desktop run dev`, puis utiliser Playwright installé séparément :

```sh
ACIER_PLAYWRIGHT_MODULE=/chemin/vers/playwright node docs/verification/implementation-e1-2026-10-10/run-browser.cjs
```

Prochaine tâche : **E1.02**, contrats métier complets, discriminés par opération, avec corpus de réponses réel.
