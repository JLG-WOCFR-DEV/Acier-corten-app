# Acier-corten-app

Premier worker expérimental pour passer d'une silhouette à des panneaux, un DXF relu, des contrôles géométriques et un maillage. **Aucun résultat n'autorise la fabrication ou ne certifie la tenue mécanique.**

- [Roadmap IA / effort](PLAN_EXECUTION.md)
- [Bilan des essais exécutés](BILAN_EXECUTION.md)
- [Démonstration : neuf cas](artifacts/demo-02/index.html)
- [Cadrage produit et sources](ROADMAP.md)
- [Décision d'architecture](docs/ADR-001.md)

## Tester avec Docker (Linux x86, Linux ARM, Mac Apple Silicon)

La version actuelle est une CLI avec rapports HTML ; l’interface Tauri reste à construire. Docker doit être installé et démarré.

```sh
gh repo clone JLG-WOCFR-DEV/Acier-corten-app
cd Acier-corten-app
bash scripts/docker-demo.sh
```

Le script construit l’image pour l’architecture de la machine, exécute les neuf cas et copie les rapports dans un nouveau dossier `artifacts/demo-…`. Ouvrir son `index.html` dans le navigateur. Aucun serveur ni GPU requis.

[Installation Linux native, calculs et compatibilité ARM](docs/LINUX_ARM.md).

## Installer et essayer sans Docker

Sous Debian/Ubuntu, installer au préalable les bibliothèques listées dans [le guide Linux](docs/LINUX_ARM.md). Python 3.12–3.14. L'environnement exécuté ici est Python 3.14.6 sur macOS ARM. Gmsh peut nécessiter des bibliothèques système sur Linux ; Docker est nécessaire uniquement pour les solveurs.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -c requirements.lock -e '.[mesh,test]'
.venv/bin/python -m pytest -q
.venv/bin/python scripts/run_demo.py --out artifacts/mon-essai --mesh
```

Chaque analyse exige un dossier de sortie vide afin de conserver les essais précédents.

```sh
.venv/bin/acier-corten analyze examples/02-round-holes.svg --out artifacts/mon-panneau --width 900 --height 1800 --thickness 3 --mesh
.venv/bin/acier-corten analyze examples/09-raster.png --out artifacts/mon-image --width 900 --height 1800
```

Ouvrir ensuite `report.html`. Les dimensions sont imposées explicitement en millimètres. Pour un triptyque, `--panels 3 --gap 30` signifie trois panneaux de la largeur déclarée, séparés par deux intervalles supprimés du motif maître.

## Ce que le prototype contrôle

- Silhouettes noires = métal, blanches = évidements ; seuil PNG/JPEG explicite et inversion possible.
- Sous-ensemble SVG strict : chemins fermés, rectangles, ellipses, polygones, transformations simples et règles de remplissage. Les effets, styles complexes, traits et objets non pris en charge sont refusés. Pas encore de compatibilité générale Illustrator.
- DXF en mm : polylignes légères fermées et cercles plans ; rejet des unités implicites, doublons, croisements et réparations automatiques à l'audit.
- Îlots de métal, proximités entre découpes et bords, étranglements détectés par érosion, petits évidements. Les seuils 8 mm / 3 mm sont des paramètres de démonstration, **pas des règles Oxymax**.
- Masse, surface, longueur de coupe, export DXF puis relecture et comparaison géométrique ; hashes et versions dans `report.json`.
- Maillage Gmsh dans un processus séparé : conservation de surface, éléments hors métal et angle minimal. Réussir ces contrôles ne suffit pas à qualifier un maillage mécanique.

Les îlots bloquent l'export DXF. Les avertissements peuvent produire un **DXF de revue**, toujours sans bon pour fabrication. Le code retour 0 signifie que l'analyse a été exécutée : lire les statuts du rapport pour décider de la suite.

## Reproduire l'essai mécanique

Le cas est une bande pleine de 30 × 300 × 3 mm, encastrée sur son bord inférieur, sous une pression uniforme de 0,00001 MPa. Il sert à vérifier la chaîne numérique ; ce n'est pas un panneau de jardin dimensionné.

```sh
docker build -f docker/calculix.Dockerfile -t oxypanel-calculix:2.20 .
.venv/bin/python scripts/prepare_solver_study.py --out artifacts/mon-calcul
.venv/bin/python scripts/run_solvers.py artifacts/mon-calcul/beam-15/solver calculix
.venv/bin/python scripts/run_solvers.py artifacts/mon-calcul/beam-7.5/solver calculix
.venv/bin/python scripts/run_solvers.py artifacts/mon-calcul/beam-3.75/solver calculix
```

Les solveurs tournent dans des conteneurs sans réseau. Seuls leurs fichiers de calcul sont transmis, par archive, sans montage du répertoire utilisateur. Le candidat Code_Aster est épinglé par digest dans `scripts/run_solvers.py` ; son lancement a échoué sous émulation x86 sur ce Mac. Le script accepte `aster` sur Linux x86 ; un premier calcul de bande y a produit ses déplacements et réactions. La qualification mécanique reste à faire.

## À construire / à qualifier

Interface Tauri, connecteur d'images, retouches, corrections de ponts, corpus clients, validation du format atelier, maillage robuste et choix du solveur. Puis charges de vent, poids propre, montages réels, résistance, assemblages et essais physiques. Le voilement pendant la découpe relève d'une étude procédé distincte.

Les calculs présents utilisent une élasticité générique E = 210 000 MPa, ν = 0,3 ; aucune nuance ni limite de résistance Corten n'est qualifiée. Une revue des licences de distribution reste nécessaire, notamment pour Gmsh et les solveurs. L'isolation en processus ne constitue pas à elle seule une exemption de licence.

Le nom du paquet et de l’application est `Acier-corten-app`. La commande principale est `acier-corten` ; `oxypanel` et le module Python de ce nom restent compatibles avec les premiers scripts. Le dépôt reste privé ; aucune licence de redistribution du code du projet n’est attribuée à ce stade.
