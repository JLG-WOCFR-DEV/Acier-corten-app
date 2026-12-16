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

- **Guide technique** dans la barre de navigation de l’app. Il décrit le parcours, le moteur de découpe, la mécanique et les formats commerciaux en Europe et aux États-Unis.
- [Guide d’utilisation : matériaux, pliage, sauvegardes, mécanique et CLI](docs/guide/UTILISATION.md)
- [Prompts SVG, découpe laser et portée des contrôles](docs/workflows/PROMPTS_DECOUPE_LASER.md)
- [Index des documents, preuves et archives](docs/README.md)

**Outils → Journal de débogage** affiche les opérations, erreurs et mesures du viewport CSS. Le zoom natif propose Ctrl/⌘ + `=` / `−` ; le journal offre aussi 100 % et 200 %. Sous 800 px de hauteur CSS, les paramètres passent dans un volet. Le thème propose clair, sombre et système. Le réglage **Taille de l’interface**, de 100 à 200 %, agrandit texte et contrôles sur écran 4K et conserve le choix. L’[inspecteur de découpe et ses mesures](docs/verification/implementation-i307-2026-10-11/README.md) utilisent les services Effect ; la [roadmap courante](docs/product/ROADMAP_2026-10-18.md) fixe l’ordre des tâches restantes.

## Vérifier les changements

```sh
bash scripts/test-python.sh            # = pytest -q -n auto -m 'not mesh and not docker and not campaign and not budget'
bash scripts/lint-python.sh
npm --prefix desktop test
npm --prefix desktop run format:check
npm --prefix desktop run lint
npm --prefix desktop run build
```

`scripts/test-python.sh` lance pytest dans sa propre session ([`scripts/isolated.sh`](scripts/isolated.sh)) et transmet Ctrl-C ; des arguments remplacent ceux par défaut (`bash scripts/test-python.sh tests/test_verdict.py -q`). Lancée depuis la commande d’un agent (Claude Code, Codex), une suite restée dans son groupe de processus perd des processus à un SIGKILL extérieur (« node down: Not properly terminated », ou code 137) ; dans sa propre session, elle en perd beaucoup moins, sans jamais en perdre aucun à coup sûr. Sans argument, le script relance donc une fois, seuls et dans un seul processus, les tests tombés : un vrai échec échoue encore, et le script avec lui. `-n auto` répartit la suite rapide sur un processus `pytest-xdist` par cœur : 2 min 38 s au lieu de 14 min 21 s en séquentiel sur 12 cœurs (machine au repos, 19 octobre 2026). Chaque test travaille dans son propre `tmp_path` ; sans `-n`, la suite reste séquentielle. Les tests `budget` sont exclus de la suite rapide et se mesurent seuls, sans parallélisme, machine au repos :

```sh
OXYPANEL_BUDGET_OUTPUT=docs/verification/budgets-<date>.json .venv/bin/python -m pytest -q -n 0 -m budget
```

Le fichier de mesures n'est écrit que si `OXYPANEL_BUDGET_OUTPUT` est déclaré. Les seuils physiques utilisés restent provisoires, sans confirmation d'Oxymax. Les corpus se vérifient sans réécriture ; leur régénération est explicite : `.venv/bin/python scripts/check_svg_corpus.py --update`, `.venv/bin/python scripts/update_dxf_corpus.py --update` et `.venv/bin/python scripts/update_catalog_wind_snapshot.py --update`.

`lint` applique [`@shadcn/lint`](https://github.com/shadcn-ui/lint) via oxlint : les composants `ui/` ne se restylent pas depuis l’appelant (seule la mise en page est permise), sans couleur brute, valeur arbitraire ni style inline. Les hauteurs de contrôle (`--control-height`, 36 px) sont partagées entre boutons natifs, champs et variantes shadcn ; une variante se modifie dans `components/ui/`. La découverte Node exécute tous les `*.test.mjs`, même après un échec. Les recettes `*.browser.mjs` se lancent séparément dans le navigateur. Ruff vérifie `src`, `tests`, `scripts` et les fixtures Python de `desktop/tests` avec la sélection de `pyproject.toml` ; les fichiers hérités figurent dans `extend-exclude`, une liste qui ne peut que diminuer : le script échoue si elle grossit ou si un fichier listé passe sans constat (il faut alors le retirer et baisser `legacy_count`).

## Plan et état de livraison

- **[État du registre](docs/product/ETAT_REGISTRE.md)** : statut, porte de recette et preuve de chaque tâche, généré depuis le [registre](docs/product/ROADMAP_IA_EFFORT_2026-10-10.tasks.json)
- **[Roadmap du 18 octobre](docs/product/ROADMAP_2026-10-18.md)** : ordre courant, issu du [bilan du 17 octobre](docs/product/BILAN_APP_2026-10-17.md) et de son audit indépendant
- [Roadmap du 14 octobre](docs/product/ROADMAP_2026-10-14.md) : règles de conduite et jalons, issus du [bilan du 14 octobre](docs/product/BILAN_APP_2026-10-14.md)
- [Roadmap IA et effort du 10 octobre](docs/product/ROADMAP_IA_EFFORT_2026-10-10.md) : contrats, garanties et affectations des tâches existantes
- [Bilan de l’app et concurrence laser](docs/product/BILAN_APP_2026-10-09.md)
- [Contrats produit et historique du 6 octobre](docs/product/PLAN_CODEX_2026-10-06.md)
- [Preuves du lot 0](docs/verification/baseline-2026-10-06/README.md) et [recette native responsive](docs/verification/native-audit-2026-10/README.md)

[ROADMAP.md](ROADMAP.md) et [PLAN_EXECUTION.md](PLAN_EXECUTION.md) conservent les historiques.
