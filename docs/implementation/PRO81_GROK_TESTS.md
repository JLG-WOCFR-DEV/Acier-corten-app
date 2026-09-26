# PRO81 — recette navigateur vérifiée le 26 septembre 2026

**État actuel : recette navigateur réussie, Linux installé et vérifié, recette graphique native non effectuée.**
Grok a livré le test supplémentaire (78 tests frontend au total), puis une
recette Chromium inachevée : limite de 12 tours atteinte. Son pilotage clavier
n'a pas activé les boutons et ses captures ne prouvent pas les états annoncés.
Ces essais sont conservés dans `interrupted-grok-recipe/` et ne valent pas
échec de l'application ni recette acceptée.

Codex a repris les interactions via cua_repl à 1280 × 720 : Entrée ouvre et
ferme le diagnostic, conserve le focus ; la palette recherche puis ouvre le
même panneau. Les valeurs 4 mm et 7800 kg/m³ restent présentes après bascule.
Le navigateur explique sa limite sans inventer d'absence locale.

La fixture réelle à worker simulé vérifie chargement, bouton désactivé, succès,
nouvelle requête effaçant l'ancien diagnostic, échec, reprise, réponse partielle,
et causes distinctes architecture/image absente. Les détails sont accessibles
au clavier. Captures `10-reviewed-…` à `16-reviewed-…`, arbres accessibles et
empreintes : `docs/verification/pro81-grok-tests/reviewed-verification.json`.

Aucun code de production n'a été modifié pour obtenir ce résultat. Aucune
nouvelle campagne mécanique. Ce contrôle ne valide ni le worker natif, ni
Docker, ni un Mac. Le Mac est désormais exclu du périmètre demandé.
Le zoom 200 % et la recette graphique native restent ouverts.

## Livraison Linux

Version installée : `release-489a1093975745d7` ; version précédente conservée :
`release-7af5fcf0aa154df6`. Construction TypeScript/Vite/Tauri réussie, reçu de
construction vérifié, 80 fichiers worker vérifiés. La commande `doctor` lancée
via le préfixe installé identifie Linux x86_64, Gmsh 4.15.2, Docker et les deux
images solveur disponibles. Aucun calcul solveur exécuté pour cette recette.
Preuves : `installed-verification.json`, `installed-doctor.json`, journaux
`native-build.log` et `native-install.log` dans le dossier PRO81.

Le pilotage graphique natif n'est pas accessible via les outils de cette
session (`cua.listApps` non disponible). La recette navigateur ne le remplace
pas. Aucun changement sur Mac.

## Historique avant reprise (états datés, remplacés par le bilan ci-dessus)

# PRO81 — retour partiel de Grok, 25 septembre 2026

## État intermédiaire — recette visuelle en cours

Écrit avant la fin de la recette, pour conserver les acquis si la session s’arrête.

- Point de départ : commit `cbaa29d`. Les 78 tests frontend et le build déjà consignés ci-dessous ne sont pas relancés.
- Pilotage : `/usr/bin/chromium` en mode headless répond (`--dump-dom about:blank` a renvoyé un document). `google-chrome-stable` est aussi présent. Aucune dépendance ajoutée.
- Serveur réutilisé : Vite déjà lancé, répertoire `desktop`, `http://127.0.0.1:5191/` et `/tests/machineCapabilities.fixture.html` répondaient HTTP 200. Aucun serveur bloquant démarré au premier plan pour ce constat.
- La recette visuelle (accueil, palette, clavier, fixture) n’est pas encore consignée comme réussie dans ce paragraphe. Les captures ne sont pas encore déposées au moment de cet état.

Ce bilan est rédigé par Codex à partir des modifications et journaux réels de
Grok. Grok n'a pas fourni de bilan final. Le lot reste partiellement terminé.

- Modèle demandé au CLI : `grok-4.7`. La première réponse identifie le modèle
  servi comme `grok-4.7-build`. Aucun effort spécifique imposé, aucun sous-agent.
- Session : `01a0d9d5-1162-7e72-bb62-71fa079b8047` ; maximum 18 tours.
- Transmission des fichiers nécessaires à xAI explicitement autorisée par
  l'utilisateur ; secrets et projets utilisateur exclus de la mission.
- Première tentative annulée après son introduction. Reprise ayant ajouté un
  test et exécuté les vérifications ; processus finalement arrêté avec le
  code 143. Cause de cet arrêt non établie. Aucune troisième tentative lancée.

## Modification et validation

Grok a ajouté dans `desktop/tests/machineCapabilities.test.mjs` un test des
réponses nulles, tableau, chaîne, nombre, exception synchrone et rejet de
promesse après un premier résultat disponible. Ces réponses donnent un état
d'erreur sans restaurer les données précédentes.

La suite frontend exécutée par Grok compte **78 tests réussis**, aucun échec.
Le journal est extrait de la sortie du terminal enregistrée dans sa session,
sans recopier son raisonnement. La compilation TypeScript/Vite s'est terminée
avec `BUILD_EXIT:0` ; l'avertissement existant sur le module 3D > 500 kB subsiste.
Codex a relu le diff et relancé les six tests du diagnostic : six réussites.

Preuves : `docs/verification/pro81-grok-tests/frontend-tests.log` et
`frontend-build.log`. Les séquences ANSI ont été retirées des journaux ; les espaces en fin de ligne du journal de compilation ont été normalisés.

## Suite réservée à la recette

Pas de captures ou de recette navigateur livrées par cette session. Restent
à vérifier visuellement : ouverture depuis l'accueil et la palette, clavier
et focus, chargement de la fixture, succès puis échec, réponse partielle,
messages ARM et image absente. Les tests unitaires ne remplacent pas cela.

Aucun changement de production, calcul mécanique, installation native ou
qualification ARM effectué. L'application installée reste PRO80. Les coûts
et tokens de l'ensemble des deux tentatives ne sont pas établis ; la mesure
partielle de la première réponse ne constitue pas un coût total du lot.
