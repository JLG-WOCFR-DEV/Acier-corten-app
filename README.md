# Acier Corten

Application locale pour concevoir des panneaux ajourés : import SVG/DXF/image, contrôle géométrique, ponts, exports relus, aperçu des matériaux et préparation du dossier atelier. La mécanique et le pliage restent expérimentaux ; l’application ne prononce pas une qualification de fabrication.

## Installer et lancer sur Linux

Python 3.12–3.14, Node 26, Rust et les [prérequis système Tauri](https://v2.tauri.app/start/prerequisites/). Les dépendances sont verrouillées. Les bibliothèques Gmsh sont décrites dans le [guide Linux](docs/LINUX_ARM.md).

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -c requirements.lock -e '.[mesh,test]'
.venv/bin/acier-corten doctor
bash scripts/build-desktop.sh
bash scripts/start-desktop.sh
```

Pour ouvrir un projet directement :

```sh
bash scripts/start-desktop.sh --project /chemin/absolu/du/projet
```

Le lanceur désigne le Python du projet ; `ACIER_CORTEN_PYTHON` permet d’utiliser un autre environnement installé. Reconstruire après un changement des sources : le reçu de construction contrôle la concordance du binaire et de l’interface. Le [préfixe pilote versionné](docs/guide/UTILISATION.md#installation-pilote) sépare l’installation de l’environnement de développement.

L’aperçu navigateur se lance avec `npm --prefix desktop ci`, puis `npm --prefix desktop run dev`. Il permet d’explorer les démonstrations ; les fichiers et calculs nécessitent Tauri. Le serveur utilise `127.0.0.1:5173` et refuse un port déjà occupé.

Les calculs utilisent des images Docker à installer explicitement, sans téléchargement automatique. Voir les [commandes et limites](docs/guide/UTILISATION.md). Mac ARM/SSH : [recette sur les machines réelles encore nécessaire](docs/MAC_ARM_SSH.md).

## Utiliser l’application

**Motif → Découpe → Dossier atelier.** Choisir un motif ou importer une image ; inspecter et cadrer dans Découpe, puis contrôler avant de préparer le dossier. Pour ChatGPT, copier le prompt laser, coller un SVG, le vérifier dans l’app, puis créer le projet. Il n’y a pas encore de fournisseur d’images connecté.

- [Guide d’utilisation : matériaux, pliage, sauvegardes, mécanique et CLI](docs/guide/UTILISATION.md)
- [Prompts SVG, découpe laser et portée des contrôles](docs/workflows/PROMPTS_DECOUPE_LASER.md)
- [Index des documents, preuves et archives](docs/README.md)

**Outils → Journal de débogage** affiche les opérations, erreurs et mesures du viewport CSS. Le zoom natif propose Ctrl/⌘ + `=` / `−` ; le journal offre aussi 100 % et 200 %. Sous 800 px de hauteur CSS, les paramètres passent dans un volet. Le thème propose clair, sombre et système. Le réglage **Taille de l’interface**, de 100 à 200 %, agrandit texte et contrôles sur écran 4K et conserve le choix. L’[inspecteur de découpe et ses mesures](docs/verification/implementation-i307-2026-10-11/README.md) utilisent les services Effect ; la [roadmap courante](docs/product/ROADMAP_2026-10-14.md) fixe l’ordre des tâches restantes.

## Vérifier les changements

```sh
.venv/bin/python -m pytest -q -m 'not mesh and not docker and not campaign'
bash scripts/lint-python.sh
npm --prefix desktop test
npm --prefix desktop run format:check
npm --prefix desktop run build
```

La découverte Node exécute tous les `*.test.mjs`, même après un échec. Les recettes `*.browser.mjs` se lancent séparément dans le navigateur. Ruff bloque sur un périmètre explicite du worker ; l’inventaire des autres constats est conservé dans la baseline.

## Plan et état de livraison

- **[Roadmap du 14 octobre](docs/product/ROADMAP_2026-10-14.md)** : ordre et règles de conduite courants, issus du [bilan du 14 octobre](docs/product/BILAN_APP_2026-10-14.md)
- [Roadmap IA et effort du 10 octobre](docs/product/ROADMAP_IA_EFFORT_2026-10-10.md) et [registre des tâches](docs/product/ROADMAP_IA_EFFORT_2026-10-10.tasks.json)
- [Bilan de l’app et concurrence laser](docs/product/BILAN_APP_2026-10-09.md)
- [Contrats produit et historique du 6 octobre](docs/product/PLAN_CODEX_2026-10-06.md)
- [Preuves du lot 0](docs/verification/baseline-2026-10-06/README.md) et [recette native responsive](docs/verification/native-audit-2026-10/README.md)

Le [lot de fiabilisation R0](docs/verification/implementation-r0-2026-10-10/README.md) est vérifié : dépendances, aperçu raster, clavier des corrections, cache 3D, repère et gestes interrompus. Le [socle Effect 4.0.2](docs/implementation/EFFECT_SERVICES_2026-10-10.md) porte le transport worker, avec contrats des 60 opérations courantes, corrélation et annulation natives [recettées](docs/verification/implementation-e103-2026-10-10/README.md). Les [aperçus de correction](docs/verification/implementation-e104-2026-10-10/README.md) utilisent aussi Effect, avec une file bornée et des réponses périmées écartées. Les [autres services](docs/verification/implementation-e105-2026-10-10/README.md) centralisent aussi SDK natif, dialogues, stockage, démonstrations et fichiers. Le [contrôle de leurs frontières](docs/verification/implementation-e106-2026-10-10/README.md) est exécuté par le build et configuré en CI, avec recette locale du vrai worker. La [navigation Motif → Découpe → Dossier atelier](docs/verification/implementation-u2-2026-10-10/README.md) est recettée, avec récupération des saisies et de la quantité. Le [réglage HDPI de 100 à 200 %](docs/verification/implementation-hdpi-2026-10-11/README.md) est vérifié à 4K, avec préférence conservée via Effect. Les [outils du dessin](docs/verification/implementation-u203-2026-10-11/README.md) sont recettés, avec déplacement libre, mesure, pont et historique. Les [messages courts et états courants](docs/verification/implementation-u204-2026-10-11/README.md) sont vérifiés, y compris le blocage après analyse échouée et la reprise explicite. La [bibliothèque et la création manuelle](docs/verification/implementation-u205-2026-10-11/README.md) sont simplifiées et recettées : trois entrées, cartes sobres et étapes idée/prompt/dessin. La [recette du parcours U2.06](docs/verification/implementation-u206-2026-10-11/README.md) distingue captures navigateur, vrai moteur et test humain restant ; le bandeau de Motif affiche désormais seulement mm. Le [contrat d’import](docs/verification/implementation-i301-2026-10-11/README.md) conserve les sources et leurs empreintes, avec une échelle uniforme et des intervalles de panneaux exacts. La [conversion d’image bornée](docs/verification/implementation-i304-2026-10-11/README.md) isole VTracer, vérifie ses contours avant publication et transmet un reçu typé via Effect. Le [cadrage visuel des images](docs/verification/implementation-i302-2026-10-11/README.md) propose recadrage, marges vides et format adapté, sans étirement ni réécriture de l’original. Le [nettoyage physique](docs/verification/implementation-i303-2026-10-11/README.md) est vérifié : poussières en mm², lissage et simplification en mm, ajours conservés et retour à zéro. La [comparaison source/masque/contours](docs/verification/implementation-i305-2026-10-11/README.md) suit les réglages en cours via Effect, avec géométrie réutilisée et cache borné. L’[application du candidat et sa carte des observations](docs/verification/implementation-i306-2026-10-11/README.md) conserve les états avant/après, recontrôle les panneaux et propose une normalisation SVG explicite. La session utilisateur est différée ; mesures de performance, revues persistées, nouveau dossier gelé et génération intégrée restent planifiées. [ROADMAP.md](ROADMAP.md) et [PLAN_EXECUTION.md](PLAN_EXECUTION.md) conservent les historiques ; le registre courant distingue tâches futures, acquis C0 et livraisons prouvées.
