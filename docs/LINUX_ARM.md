# Installer Acier-corten-app sur Linux et ARM

Le dépôt contient un worker Python, des rapports HTML locaux et une interface Tauri/React expérimentale. La bibliothèque fournit 27 motifs intégrés, dont 12 motifs originaux atelier ; aucune clé API n’est nécessaire pour les utiliser. Les images personnelles peuvent aussi être importées.

Les commandes Docker ci-dessous vérifient le worker et ses rapports. Pour construire et lancer l’interface, suivre le [parcours Linux du README](../README-GUIDE.md#installer-et-lancer-sur-linux). La construction du binaire et les essais du worker installé sont vérifiés sur le poste Linux x86 ; la recette graphique native complète reste ouverte. Linux ARM et Mac ARM doivent être vérifiés séparément.

## Parcours recommandé avec Docker

Après installation de Docker et authentification GitHub pour ce dépôt privé :

```sh
gh repo clone JLG-WOCFR-DEV/Acier-corten-app
cd Acier-corten-app
bash scripts/docker-demo.sh
```

La construction sélectionne automatiquement l'architecture native. Le script exécute les seize cas du corpus de démonstration et copie les résultats dans `artifacts/demo-<date>-<heure>/`. Ce corpus technique est distinct des 27 entrées de la bibliothèque. Ouvrir le fichier `index.html` de ce dossier. Chaque cas propose un aperçu, un rapport et, si la géométrie le permet, son DXF de revue. Les îlots et les deux maillages refusés font partie du corpus attendu.

Les sorties passent par `docker cp` pour fonctionner aussi avec les volumes macOS qui ne sont pas partagés dans Colima. Aucun port n'est ouvert et le conteneur d'essai est supprimé après copie.

L'image minimale doit installer explicitement `libgl1`, `libxft2` et `libfontconfig1`, en plus des autres bibliothèques listées dans le Dockerfile. Leur absence empêchait le chargement du Gmsh PyPI sur Linux x86 (`libGL.so.1`, puis `libXft.so.2` et `libfontconfig.so.1` introuvables). Ce défaut de dépendances Docker est distinct du problème d'émulation Code_Aster sur ARM décrit plus bas.

Pour vérifier aussi les tests dans l'image construite :

```sh
docker build --target test -f docker/app.Dockerfile -t acier-corten-app:test .
docker run --rm --network none acier-corten-app:test python -m pytest -q
```

## Installation native Debian / Ubuntu

Python 3.12 est utilisé dans l'image et les vérifications Linux. Python 3.12 à 3.14 est déclaré dans le paquet ; toutes les combinaisons de versions et distributions ne sont pas testées.

```sh
sudo apt-get update
sudo apt-get install -y python3-venv python3-pip libgl1 libglu1-mesa libxft2 libfontconfig1 libgomp1 libxrender1 libxcursor1 libxinerama1 libsm6 libxext6
if [ "$(uname -m)" = aarch64 ]; then sudo apt-get install -y python3-gmsh; fi
python3 --version
python3 -m venv .venv
.venv/bin/python -m pip install -c requirements.lock -e '.[mesh,test]'
.venv/bin/python -m pytest -q
.venv/bin/python scripts/run_demo.py --out artifacts/mon-essai-linux --mesh
xdg-open artifacts/mon-essai-linux/index.html
```

Le préfixe pilote est distinct de cet environnement de développement :

```sh
bash scripts/install-pilot.sh "$HOME/.local/acier-corten"
"$HOME/.local/acier-corten/bin/acier-corten" doctor
```

Il installe le paquet sans lien éditable vers le dépôt et ne lance pas `docker pull`. Chaque version possède son environnement sous `releases/` ; `current` sélectionne la version active après contrôle. Utiliser `acier-corten installation-list --prefix PREFIXE` et `acier-corten installation-activate --prefix PREFIXE` pour inspecter les versions et revenir explicitement à la précédente. Un ancien préfixe direct n’est pas migré en place : choisir un nouveau préfixe. Les projets ne sont pas modifiés par cette activation.

Si `python3` est antérieur à 3.12, utiliser l'image Docker ou un interpréteur compatible déjà installé. Ne pas remplacer le Python système.

Gmsh 4.15.2 n'a pas de roue PyPI Linux ARM. Sur cette plateforme, le worker charge uniquement le module `gmsh.py` du paquet système `python3-gmsh` : Debian Bookworm fournit le paquet 4.8.4 (son binding déclare 4.8.0) et Ubuntu Noble 4.12.1. La version déclarée par le binding est inscrite dans chaque rapport de maillage ; des différences de triangulation sont possibles. Les autres plateformes utilisent le paquet PyPI épinglé. [Fichiers publiés par Gmsh](https://pypi.org/project/gmsh/4.15.2/).

Pour un motif personnel :

```sh
.venv/bin/acier-corten analyze /chemin/motif.svg --out artifacts/mon-motif --width 900 --height 1800 --thickness 3 --mesh
```

Noir = métal conservé, blanc = évidement. Le dossier de sortie doit être nouveau. Pour PNG/JPEG, les mêmes dimensions fixent l'échelle physique ; un dessin complexe nécessite une revue après vectorisation.

## CalculiX : parcours utilisable sur ARM

Le calcul est facultatif et indépendant de la génération du rapport géométrique. Docker utilise un paquet CalculiX de l'architecture native, sans forcer x86.

```sh
docker build -f docker/calculix.Dockerfile -t oxypanel-calculix:2.20 .
.venv/bin/python scripts/prepare_solver_study.py --out artifacts/calcul-linux
for size in 15 7.5 3.75; do
  .venv/bin/python scripts/run_solvers.py artifacts/calcul-linux/beam-$size/solver calculix
done
.venv/bin/python scripts/summarize_solver_study.py artifacts/calcul-linux
```

L'étiquette Docker historique `oxypanel-calculix` reste inchangée pour réutiliser l'image existante. Elle ne change pas le nom de l'application.

## Code_Aster : limitation de l'image x86 sous émulation

L'image Simvia 18.1.0 intégrée est publiée en **linux/amd64**, pas en ARM64. [Liste des images du mainteneur](https://hub.docker.com/r/simvia/code_aster/tags).

Sur le Mac ARM avec Colima, le diagnostic du 20 septembre montre :

- le Python système de l'image exécute `print(123)` ;
- le Python scientifique de Spack affiche sa version mais plante en exécutant `print(123)`, même avec `-S` ;
- NumPy et `run_aster` plantent également ; les réglages BLAS conservateurs et `QEMU_CPU=max` testés ne résolvent pas le problème.

Le défaut est donc plus bas que le modèle mécanique et ne se résout pas en retouchant les fichiers de calcul. Sa cause exacte dans le binaire scientifique ou l'émulation n'est pas établie. Cela ne prouve pas que Code_Aster est impossible à compiler pour ARM ; un tel portage n'est pas livré ici.

Le lanceur refuse désormais cette émulation ARM par défaut, avec un message explicite. `--allow-emulation` reste disponible uniquement pour poursuivre le diagnostic volontairement.

Sur un moteur Docker Linux x86 natif :

```sh
.venv/bin/python scripts/run_solvers.py artifacts/calcul-linux/beam-15/solver aster
```

Le workflow GitHub **Code_Aster native x86 experiment** permet également cet essai manuellement. Lire son journal et ses fichiers de résultats : l'existence du workflow ne signifie pas que la comparaison mécanique est qualifiée.

Le 20 septembre, ce calcul a effectivement produit les tables sur Linux x86 natif : 66 nœuds, déplacement maximal absolu **0,0211157 mm**, somme des réactions normales **0,0900002 N** pour une charge de 0,09 N. Le jeu de commandes sélectionne désormais explicitement le groupe de nœuds pour le post-traitement ; le lanceur reconnaît le diagnostic `OK` de Code_Aster 18 et exige les deux fichiers de sortie. C'est un premier essai d'intégration sur bande pleine, pas une validation des panneaux ajourés ni une étude de convergence Code_Aster complète.

## Vérifications continues

État du code `bda3ee9`, le 25 septembre : **386 tests réussis dans l’image Docker x86**, 27 motifs vérifiés depuis le paquet installé hors dépôt et trois calculs de référence CalculiX terminés. Le [bilan actuel](implementation/PRO69_LOCAL_RELEASE_2026-09-25.md) contient les preuves et les limites. La dernière CI n’a exécuté aucune étape à cause d’une condition externe du compte GitHub : ne pas attribuer au dernier correctif un succès ARM non observé. Les résultats du 20 septembre ci-dessous restent des références historiques.

Vérifié localement le 20 septembre 2026 : **38 tests passent sur macOS ARM et dans l'image Linux ARM native**, et les **neuf cas de démonstration passent sous Linux ARM**, avec export puis copie des rapports par `scripts/docker-demo.sh`. Le motif dense demande environ 18 s dans cette VM ; les deux maillages de mauvaise qualité restent signalés. Ces observations ne valent pas encore vérification de tous les systèmes Linux.

Le workflow **Linux x86 and ARM** lance les tests, la démonstration avec maillage et les trois calculs CalculiX sur deux runners Linux natifs : `ubuntu-24.04` et `ubuntu-24.04-arm`. Il vérifie aussi les tests et la démonstration dans l'image Docker construite pour chaque architecture : les bibliothèques déjà présentes sur le runner ne doivent pas masquer une dépendance manquante dans le conteneur. Les résultats sont téléchargeables comme artefacts pendant sept jours. GitHub confirme la [disponibilité des runners ARM pour les dépôts privés](https://github.blog/changelog/2026-01-29-arm64-standard-runners-are-now-available-in-private-repositories/).

Les deux parcours Linux ont effectivement réussi lors de la [première exécution GitHub](https://github.com/JLG-WOCFR-DEV/Acier-corten-app/actions/runs/35474189099) : tests, neuf cas et trois calculs CalculiX sur chaque architecture.

La [vérification finale du code fc4b9d4](https://github.com/JLG-WOCFR-DEV/Acier-corten-app/actions/runs/35474592713) est également réussie sur les deux architectures, avec **43 tests** après ajout des régressions du lanceur. Le [calcul Code_Aster x86 et son export complet](https://github.com/JLG-WOCFR-DEV/Acier-corten-app/actions/runs/35474603268) sont aussi réussis. Aucun succès Code_Aster sous ARM n'est revendiqué.

Ces vérifications portent sur le fonctionnement logiciel. Le profil atelier, les appuis réels, les charges et la qualification de la tenue des panneaux restent hors de cette démonstration.
