# Acier-corten-app

Application locale de conception de panneaux ajourés et **moteur mécanique expérimental** : import, géométrie, DXF relu, Code_Aster/CalculiX, convergence, rapports et corrections réversibles. Les calculs ne qualifient pas le cadre, les fixations ou un montage réel.

- [Roadmap détaillée IA / effort et état de chaque tâche](PLAN_EXECUTION.md)
- [Bilan mesuré et limites restantes](BILAN_EXECUTION.md)
- [Premier bilan consolidé et corrections du 23 septembre](docs/implementation/BILAN_2026-09-23.md)
- [Prochaine roadmap pour Grok 4.7](ROADMAP_GROK_4_7_SUITE.md) et [prompt de reprise](GROK_START.md)
- [Protocole mécanique et conventions](docs/mechanics/PROTOCOL.md)
- [Installation Linux, Docker et ARM](docs/LINUX_ARM.md)
- [Mac ARM et transport SSH](docs/MAC_ARM_SSH.md)
- [Données métier et accès encore nécessaires](docs/qualification/DONNEES_A_OBTENIR.md)

## Installer le worker

Python 3.12–3.14. Sur Linux, installer les bibliothèques système Gmsh décrites dans le guide Linux. Les solveurs utilisent Docker ; les images doivent être installées explicitement.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -c requirements.lock -e '.[mesh,test]'
.venv/bin/acier-corten doctor
```

```sh
docker build -f docker/calculix.Dockerfile -t oxypanel-calculix:2.20 .
docker pull simvia/code_aster@sha256:4629a21a109309bb97fbdc27d750445cc869e151e2e2ed6290f69539614e4435
```

Code_Aster exige ici Linux x86 natif. Un solveur indisponible ne sera pas remplacé automatiquement. `doctor` distingue interpréteur, architecture, Gmsh, Docker et images. Un accès Docker refusé par l'environnement doit être résolu avant le calcul.

## Lancer l'application Linux

Installer Node, Rust et les [prérequis Tauri de la plateforme](https://v2.tauri.app/start/prerequisites/). Les dépendances frontend et Rust sont verrouillées.

```sh
bash scripts/build-desktop.sh
bash scripts/start-desktop.sh
```

Pour ouvrir directement un projet existant :

```sh
bash scripts/start-desktop.sh --project /chemin/absolu/du/projet
```

Le binaire embarque l'interface et appelle le worker Python distinct. `ACIER_CORTEN_PYTHON` peut désigner un autre environnement installé.

Pour garder la cause de chaque échec, lancer `bash scripts/debug-desktop.sh`. Le fichier `artifacts/debug/desktop.log` reçoit une ligne par opération, avec le message du worker. Dans la fenêtre, **Journal** ou Alt+D affiche la même trace. Alt+D ne s’active pas pendant la saisie dans un champ. Le lanceur Linux utilise le contournement XWayland/DMA-BUF vérifié sur le poste de référence, uniquement pour le processus de l'application. Les variables peuvent être définies explicitement si un autre environnement graphique est validé.

Parcours : **Nouveau** → choisir un SVG/DXF/PNG/JPEG et un dossier parent → régler les dimensions et 1–3 panneaux → **Analyser** → **Configuration mécanique** → enregistrer → choisir le solveur → lancer → **Résultats** → rapport / export. Une étude de convergence utilise trois niveaux, puis un quatrième si nécessaire. Un calcul isolé n'évalue pas la convergence.

Dans **Résultats & historique**, choisir **3D · masse & contraintes**, puis un calcul. La tôle conserve ses évidements et son épaisseur ; rotation, zoom, vues des deux faces, maillage et amplification explicite des déplacements sont disponibles. Le survol indique la contrainte de von Mises en MPa. La masse (kg) et le poids de référence (N à 9,80665 m/s²) sont affichés ensemble. Le poids propre effectivement appliqué est indiqué séparément : aucune charge n’est ajoutée implicitement. [Conventions et vérifications de la vue 3D](docs/mechanics/VUE_3D.md).

Le panneau **Matériau et limite élastique** accepte une limite en MPa, sa source et sa plage d’épaisseurs. Les contrôles distinguent dépassement de cette limite, flèche élevée et répétitions nécessitant une étude de fatigue. La carte 3D peut afficher le rapport contrainte/limite. **Un pli permanent et une durée de vie en fatigue ne sont pas calculés.** [Conventions, essai 3 mm / 1 mm et limites](docs/mechanics/LIMITES_ELASTIQUES.md).

Les corrections se trouvent dans **Corrections locales réversibles** : saisir les positions et dimensions, prévisualiser, examiner la différence, puis appliquer. Annuler/rétablir conserve les sources. Une correction ou une modification de paramètres signale les résultats antérieurs comme obsolètes pour la configuration courante.

Les projets conservent source copiée, réglages, révisions, calculs et empreintes dans leur propre dossier. Les exports sont des dossiers de revue avec DXF séparés, aperçu d'ensemble, matière expérimentale, épaisseur, quantités, rapports et manifeste. Les règles atelier restent à renseigner et confirmer.

Un préfixe pilote sépare l’exécution du `.venv` de développement. Il n’est pas un installateur signé.

```sh
bash scripts/install-pilot.sh /chemin/prefixe
/chemin/prefixe/bin/acier-corten doctor
```

Le lanceur désigne explicitement le Python du préfixe. Une image Docker absente est signalée et n’est pas téléchargée. Les projets restent dans leurs dossiers. L’aperçu navigateur (`npm --prefix desktop run dev`) est en lecture seule : les opérations de fichiers et calculs utilisent l’application Tauri.

## Mécanique en ligne de commande

```sh
.venv/bin/acier-corten mechanical-run --case examples/mechanical/perforated.json --solver aster --out artifacts/panneau-neuf
.venv/bin/acier-corten mechanical-study --case examples/mechanical/beam.json --solver aster --out artifacts/bande-aster
.venv/bin/acier-corten mechanical-study --case examples/mechanical/beam.json --solver calculix --out artifacts/bande-calculix
.venv/bin/acier-corten mechanical-compare --study-a artifacts/bande-aster --study-b artifacts/bande-calculix --out artifacts/comparaison-neuve
```

Les dossiers doivent être nouveaux. Ouvrir `report.html` ; les champs volumineux restent séparés des résumés JSON. Les manifests sont contrôlés avant comparaison. Les états d'exécution, vérification numérique et qualification restent indépendants. Les scripts et l'alias historiques `oxypanel` restent disponibles.

Cas : [corpus mécanique](examples/mechanical/README.md). Géométrie en mm, forces N, module/contraintes MPa, moments N·mm, gravité saisie en m/s². Pression positive vers +Z, appliquée au métal restant. Aucun vent réglementaire généré. La source normalisée suit le repère SVG Y descendant, transformé une seule fois en repère mécanique Y montant.

Codes de sortie : 0 pour opération exécutée selon son périmètre ; 2 pour entrée refusée ; 3 pour exécution échouée, annulée, expirée ou connexion incertaine ; 4 pour contrôles insuffisants ou non-convergence. Une opération terminée ne constitue pas une qualification physique.

## Géométrie et images en CLI

```sh
.venv/bin/acier-corten analyze examples/02-round-holes.svg --out artifacts/geometrie-neuve --width 900 --height 1800 --thickness 3 --mesh
.venv/bin/acier-corten analyze examples/09-raster.png --out artifacts/image-neuve --width 900 --height 1800
.venv/bin/python scripts/run_demo.py --out artifacts/demo-neuve --mesh
```

Sous-ensemble SVG strict : formes remplies et chemins fermés, règles de remplissage explicites, transformations supportées. Les effets, scripts, styles complexes, traits ouverts et fonctions non supportées sont refusés. Pour Illustrator/Inkscape, fournir des silhouettes vectorielles remplies sans effet ; la compatibilité générale de leurs exports reste à tester sur un corpus réel.

DXF : mm explicites, polylignes légères fermées et cercles plans. Contrôle des unités, doublons, croisements et relecture après export. Les îlots empêchent l'export de revue. Les seuils de détails et de ligaments sont des paramètres provisoires, pas des règles atelier confirmées.

PNG/JPEG : seuil et polarité enregistrés, image originale conservée, vectorisation isolée dans un processus. Une image n'acquiert pas une précision de fabrication par sa conversion.

## Tests et campagnes

```sh
# Petites modifications : aucun solveur Docker ni campagne longue
.venv/bin/python -m pytest -q -m 'not mesh and not docker and not campaign'
# Gmsh et deux régressions de maillage connues
.venv/bin/python -m pytest -q -m mesh --run-campaign
# Intégrations réelles, images Docker requises
.venv/bin/python -m pytest -q -m docker --run-docker
# Géométrie du rendu 3D (Node 26 sur le poste de référence)
npm --prefix desktop test
npm --prefix desktop run build
# Recette complète locale
.venv/bin/python -m pytest -q --run-docker --run-campaign
# Campagne numérique explicite ; --panels ajoute les motifs coûteux
.venv/bin/python scripts/run_mechanical_campaign.py --out artifacts/campagne-neuve
```

Le workflow GitHub `Mechanical references and failure tests` est manuel. Une petite modification n'impose pas cette campagne. Aucun nouveau run GitHub n'est annoncé tant que les modifications n'ont pas été poussées et le workflow lancé.

Image applicative :

```sh
docker build --target test -f docker/app.Dockerfile -t acier-corten-app:test .
docker run --rm --network none acier-corten-app:test python -m pytest -q
```

Les tests Docker des solveurs sont séparés ; l'image applicative ne reçoit pas automatiquement le socket Docker de l'hôte.

## Portée actuelle

Modèle élastique linéaire, matériau générique expérimental, panneau plat et appuis idéaux. Les contraintes sont extraites avec une convention documentée, sans verdict de résistance. Les charges, nuance, assemblages, atelier et essais réels restent des données métier. Trois panneaux sont calculés séparément ; leurs supports communs ne sont pas qualifiés.

Mac ARM et SSH : outils préparés, [recette à compléter sur les machines réelles](docs/MAC_ARM_SSH.md). Fournisseur d'images : benchmark et accès requis avant choix ; l'import local fonctionne indépendamment.

Le dépôt reste privé. Aucune licence de redistribution du projet n'est attribuée à ce stade ; une revue des licences de Gmsh, des solveurs et du conditionnement est nécessaire avant distribution.
