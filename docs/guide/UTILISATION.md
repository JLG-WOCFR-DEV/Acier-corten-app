<!-- Copie des détails du README déplacés le 7 octobre 2026. -->
# Guide d’utilisation et références techniques

Application locale de conception de panneaux ajourés et **moteur mécanique expérimental** : import, géométrie, DXF relu, Code_Aster/CalculiX, convergence, rapports et corrections réversibles. Les calculs ne qualifient pas le cadre, les fixations ou un montage réel.

- [Plan Studio ajusté du 6 octobre](../product/PLAN_CODEX_2026-10-06.md) et [67 tâches avec affectation IA, effort et recette](../product/PLAN_IA_EFFORT_CODEX_2026-10-06.md) — statuts courants dans le registre JSON du plan.
- [Roadmap atelier du 2 octobre : reprise des motifs, calques de correction et dossier ZIP](../product/ROADMAP_ATELIER_2026-10-02.md)
- [Rendu des matériaux : finitions, textures et vérifications du 2 octobre](../verification/materials-2026-10-02/README.md)
- [Pliage atelier : aperçu géométrique, matrice de tests et validation à poursuivre](../product/ROADMAP_PLIAGE_ATELIER_2026-10-04.md)
- [Transfert du dossier matière/outillage : export/import JSON vérifié dans le navigateur et Tauri Linux](../verification/study-transfer-2026-10-06/README.md)
- [Roadmap détaillée IA / effort et état de chaque tâche](../../PLAN_EXECUTION.md)
- [Bilan mesuré et limites restantes](../archive/BILAN_EXECUTION.md)
- [Bilan du lot professionnel du 25 septembre et vérifications](../implementation/PRO67_RELEASE_REVIEW_2026-09-25.md)
- [Derniers contrôles Linux locaux et statut de la CI x86/ARM](../implementation/PRO69_LOCAL_RELEASE_2026-09-25.md)
- [Roadmap professionnelle et affectation IA/effort](../product/PLAN_IA_EFFORT_2026-09-25.md)
- [Premier bilan consolidé et corrections du 23 septembre](../implementation/BILAN_2026-09-23.md)
- [Prochaine roadmap pour Grok 4.7](../archive/ROADMAP_GROK_4_7_SUITE.md) et [prompt de reprise](../archive/GROK_START.md)
- [Protocole mécanique et conventions](../mechanics/PROTOCOL.md)
- [Installation Linux, Docker et ARM](../LINUX_ARM.md)
- [Mac ARM et transport SSH](../MAC_ARM_SSH.md)
- [Données métier et accès encore nécessaires](../qualification/DONNEES_A_OBTENIR.md)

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

Pour garder la cause de chaque échec, lancer `bash scripts/debug-desktop.sh`. Le fichier `artifacts/debug/desktop.log` reçoit une ligne par opération, avec le code d’erreur du worker ; les erreurs internes ne publient pas stderr brut. Dans la fenêtre, **Journal** ou Alt+D affiche la même trace. Alt+D ne s’active pas pendant la saisie dans un champ.

Sous Linux, `scripts/start-desktop.sh` fixe deux valeurs par défaut pour l’application qu’il lance. Si `GDK_BACKEND` est absente ou vide, il choisit `x11` (XWayland sous Wayland). Si `WEBKIT_DISABLE_DMABUF_RENDERER` est absente ou vide, il la fixe à `1` pour désactiver DMA-BUF dans WebKitGTK. Sur le poste Omarchy de référence, la session exporte déjà `GDK_BACKEND=wayland,x11,*` et l’application tourne en Wayland natif. Seul le réglage DMA-BUF s’applique. Avec DMA-BUF actif sur cette GTX 1070, WebKitGTK plante au démarrage en Wayland et affiche une page vide en XWayland. Passer en XWayland n’apporte rien sur ce poste. [Mesure du 9 novembre](../verification/fluidite-2026-11-09/README.md#configuration-réelle-de-lapplication).

Parcours intégré : **Bibliothèque** → choisir un motif visuel, son épaisseur et sa densité → **Utiliser ce motif** → copie locale automatique sans sélecteur de fichier ni de dossier. Pour une source personnelle, **Importer mon fichier…** propose SVG/DXF/PNG/JPEG et un dossier parent. Puis régler les dimensions et 1–3 panneaux → **Analyser** → **Configuration mécanique** → enregistrer → choisir le solveur → lancer → **Résultats** → rapport / export. Une étude de convergence utilise trois niveaux, puis un quatrième si nécessaire. Un calcul isolé n'évalue pas la convergence.

Pour un nouveau motif généré avec ChatGPT : **Bibliothèque → Créer avec ChatGPT** → décrire le motif et les seuils laser pour Oxymax → copier le prompt → coller le SVG → vérifier et demander des corrections → créer un projet déjà analysé. Les îlots peuvent être ouverts pour réparation : **Préparer un pont pour cet îlot** ou **Préparer les ponts pour tous les îlots → Appliquer et réanalyser → Exporter le DXF du panneau…**. Le DXF en mm contient des contours fermés sur `CUT`, relus et comparés avant export. **Exporter le SVG corrigé…** permet aussi de reprendre le motif dans un éditeur vectoriel. Un état de préparation explique les blocages d’export. [Parcours et portée des contrôles](../workflows/PROMPTS_DECOUPE_LASER.md). Les seuils atelier restent à confirmer ; le prompt ne constitue pas une validation de fabrication.

Dans **3D → Apparence du matériau**, comparer neuf finitions : trois états de Corten, inox brossé/poli, aluminium satiné, acier brut/galvanisé et peinture anthracite. Le sens du brossage, l’ambiance Studio/Jardin et l’export PNG annoté sont disponibles. Les textures procédurales fonctionnent hors ligne et gardent leur échelle en millimètres. Ces préférences visuelles ne changent ni la matière renseignée, ni la masse, ni les contours de découpe ou les calculs. Sur un résultat, sélectionner **Affichage → Métal** pour les activer ; les cartes de contraintes gardent leur palette scientifique.

Dans **Géométrie → 3D → Pliage atelier**, régler un pli droit (direction, position, rotation et rayon intérieur), explorer à plat/plié/déplié/replié et préparer une fiche de faisabilité pour Oxymax. Les ajours suivent la forme ; un ajour traversé par la zone de pli déclenche une observation. Cet aperçu géométrique ne calcule ni effort de presse, ni retour élastique, ni rupture et ne produit pas de développé machine. Le dépliage prescrit ne garantit pas qu’une tôle réelle peut être redressée sans fissure. [Couverture et limites testées](../verification/bending-2026-10-04/README.md). Le dossier **matière et outillage** recueille les références et limites atelier, signale les manques/incohérences et complète la fiche Oxymax. Il se conserve par révision ; la portée des limites doit être reconfirmée après changement de cas. Les références déclarées ne valent pas qualification mécanique. [Recette du dossier](../verification/bending-study-2026-10-04/README.md). Le dossier accepte maintenant une courbe matière JSON avec contrôles de conventions, unités, points et domaine déclaré. Graphique, exemple fictif, table et export restent séparés du solveur. [Format et recette des courbes](../verification/material-curves-2026-10-04/README.md).

Le **banc mécanique expérimental** associé à une courbe explore la plastification et la courbure résiduelle d’un coupon plein en flexion pure et petites déformations, avec diagramme de contraintes et rapport JSON. Une décharge qui exigerait une plastification inverse est refusée pour les résultats résiduels. Ce laboratoire indépendant ne simule ni la presse, ni le panneau ajouré, ni les cycles ou la rupture. [Modèle et vérifications](../verification/section-bending-2026-10-04/README.md). Le parcours de décharge montre aussi les étapes intermédiaires et s’arrête au premier seuil inverse ; le rapport JSON conserve les étapes et la sélection affichée. [Recette de déchargement](../verification/section-unloading-2026-10-04/README.md). La forme du coupon montre désormais les déplacements sous charge et à l’étape de décharge, avec amplification visuelle explicite et valeurs physiques conservées. [Géométrie et recette](../verification/section-shape-2026-10-04/README.md). Une étape peut être mémorisée pour comparer moment, courbure, rotation et déplacement avec le curseur. Le rapport v3 conserve les deux états et leurs écarts signés. [Comparaison et vérifications](../verification/section-comparison-2026-10-04/README.md). Les actions de bibliothèque, prompt et pliage utilisent des icônes Lucide communes ; les commandes compactes gardent un nom accessible et une infobulle. [Audit UX et recette](../verification/icons-2026-10-05/README.md).

Dans **Résultats & historique**, choisir **3D · masse & contraintes**, puis un calcul. La tôle conserve ses évidements et son épaisseur ; rotation, zoom, vues des deux faces, maillage et amplification explicite des déplacements sont disponibles. Le survol indique la contrainte de von Mises en MPa. La masse (kg) et le poids de référence (N à 9,80665 m/s²) sont affichés ensemble. Le poids propre effectivement appliqué est indiqué séparément : aucune charge n’est ajoutée implicitement. [Conventions et vérifications de la vue 3D](../mechanics/VUE_3D.md).

Le panneau **Matériau et limite élastique** accepte une limite en MPa, sa source et sa plage d’épaisseurs. Les contrôles distinguent dépassement de cette limite, flèche élevée et répétitions nécessitant une étude de fatigue. La carte 3D peut afficher le rapport contrainte/limite. **Un pli permanent et une durée de vie en fatigue ne sont pas calculés.** [Conventions, essai 3 mm / 1 mm et limites](../mechanics/LIMITES_ELASTIQUES.md).

Les corrections se trouvent dans **Corrections locales réversibles** : saisir les positions et dimensions, prévisualiser, examiner la différence, puis appliquer. Annuler/rétablir conserve les sources. Une correction ou une modification de paramètres signale les résultats antérieurs comme obsolètes pour la configuration courante. Un projet créé avec un brief et un masque PNG propose aussi « Retracer depuis l’image d’origine » : le contour est refait avec le tracé actuel, et les corrections faites depuis l’import quittent le dessin. « Annuler » les rend.

Les projets conservent source copiée, réglages, révisions, calculs et empreintes dans leur propre dossier. Les exports sont des dossiers de revue avec DXF séparés, aperçu d'ensemble, matière expérimentale, épaisseur, quantités, rapports et manifeste. Les règles atelier restent à renseigner et confirmer.

Ouvrir `index.html` dans le dossier exporté pour consulter le plan coté, les pièces et les rapports associés. Conserver le dossier complet lors d’un déplacement. La commande `acier-corten review-inspect --package /chemin/du/dossier` contrôle ses fichiers et la concordance entre géométrie, pièces et calculs sans dépendre du projet d’origine.

### Photos du coupon

Dans « Dossier atelier », ouvrez un coupon enregistré, puis « Photos du coupon ». Joignez un fichier JPEG, PNG ou WebP, avec sa date, le photographe et la personne qui autorise. Les photos restent dans le dossier du projet. Elles n’entrent dans aucun dossier d’atelier, mais une sauvegarde complète ou une copie du projet les contient. « Retirer » supprime la copie du projet et garde la trace de l’ajout. [Contrôles et limites](../verification/photos-coupon-2026-12-25/README.md).

### Origine des seuils

Sous le verdict, ouvrez « Origine des seuils ». Chaque seuil appliqué y porte sa valeur et sa source : profil atelier, brief, matière, site et pose, réglages du projet, capacité publiée par Oxymax ou repère provisoire de l’application. Seule une règle du profil atelier peut être « confirmée », et seulement pour la nuance, l’épaisseur et le procédé pour lesquels elle a été donnée.

Quand une saisie a remplacé une règle confirmée par le même atelier, la liste montre les deux valeurs. **Revenir à la règle de l’atelier** reprend la règle entière, avec sa source, sa date et sa portée, puis refait l’analyse. **Annuler ce retour** remet l’autre valeur et refait l’analyse. L’annulation reste proposée jusqu’à la prochaine modification du profil.

### Sauvegarde complète du projet

Dans **Outils & commandes**, utiliser **Sauvegarder le projet complet…** ou **Restaurer une sauvegarde complète…**. Enregistrer les réglages avant la sauvegarde. Le dossier de revue est destiné à la consultation ; la sauvegarde ZIP conserve les fichiers du projet, ses révisions, copies de saisie et calculs.

```bash
acier-corten project-backup --project /chemin/projet --out /chemin/sauvegardes/projet.acier.zip
acier-corten project-backup-inspect --archive /chemin/sauvegardes/projet.acier.zip
acier-corten project-restore --archive /chemin/sauvegardes/projet.acier.zip --out /chemin/nouveau-projet
```

La destination doit être nouvelle et la sauvegarde doit être extérieure au projet. Les empreintes et tailles sont vérifiées avant publication ; les verrous de processus sont exclus. Un fichier supplémentaire, absent ou modifié dans l’archive provoque un refus. Les liens symboliques sont refusés. Limites : 20 000 fichiers, 1 Gio par fichier et 4 Gio de données décompressées. Une préparation interrompue est conservée au chemin indiqué dans l’erreur.

La restauration conserve les statuts scientifiques. Une archive intacte ne prouve pas la validité mécanique de son contenu. Un projet d’une version future reste conservé et doit être ouvert avec une version compatible ; aucune migration automatique ni mise à jour du programme n’est exécutée. Worker installé et restauration hors dépôt vérifiés ; dialogues de sauvegarde/restauration Tauri encore à recetter.


Un préfixe pilote sépare l’exécution du `.venv` de développement. Il n’est pas un installateur signé.

```sh
bash scripts/build-desktop.sh
bash scripts/install-pilot.sh /chemin/prefixe
/chemin/prefixe/bin/acier-corten doctor
```

La construction écrit une preuve `acier-corten-desktop.build.json` à côté du binaire : empreintes de ses sources, ressources et fichiers frontend compilés. L’installateur refuse un binaire modifié, sans preuve ou construit à partir d’autres sources. Reconstruire après toute modification de l’interface. Cette vérification de concordance ne constitue ni une signature de distribution ni une recette graphique. Le manifeste installé conserve cette preuve. Si aucun binaire n’a été construit, une première installation du seul worker reste possible ; une ancienne interface déjà installée ne sera pas conservée silencieusement en l’absence de son remplacement.

L’installation est désormais versionnée : chaque préparation reste sous `PREFIXE/releases/release-…`, à son emplacement définitif. Le sélecteur `current` bascule uniquement après vérification de l’interface, du worker et de l’inventaire. Une préparation interrompue ne remplace pas la version active. Pendant la bascule, un journal permet de rétablir le lien de retour selon que la nouvelle version a été activée ou non. Les anciens préfixes directs sont conservés : choisir un nouveau préfixe versionné, sans déplacer leur environnement Python.

```sh
/chemin/prefixe/bin/acier-corten installation-list --prefix /chemin/prefixe
# Réconcilier une bascule interrompue sans demander une autre version :
/chemin/prefixe/bin/acier-corten installation-recover --prefix /chemin/prefixe
# Revenir explicitement à la version précédente :
/chemin/prefixe/bin/acier-corten installation-activate --prefix /chemin/prefixe
# Ou sélectionner un identifiant indiqué par installation-list :
/chemin/prefixe/bin/acier-corten installation-activate --prefix /chemin/prefixe --release release-IDENTIFIANT
```

Relancer `scripts/install-pilot.sh` sur un préfixe versionné prépare une nouvelle version indépendante. Les anciennes versions ne sont pas effacées automatiquement. Les projets restent à leur place ; sauvegarder leur version avant changement de logiciel. Le retour du programme ne convertit pas un projet plus récent dans un ancien format. Deux constructions peuvent annoncer `0.1.0` et sont alors distinguées par leurs identifiants et empreintes.

`installation-list` indique un éventuel `pending_activation` sans modifier les sélecteurs. Une installation ou activation suivante réconcilie d’abord ce journal. Si le journal est tronqué ou si les sélecteurs ont été modifiés entre-temps, l’opération est refusée et les fichiers restent conservés. Pour une première installation interrompue sans lanceur actif, ou une ancienne version ne connaissant pas cette commande, utiliser le Python de construction avec les sources à jour : `.venv/bin/python -m oxypanel.releases recover --prefix /chemin/prefixe`. Les essais couvrent l’arrêt brutal d’un processus ; la résistance à une coupure électrique ou à une corruption du système de fichiers n’est pas qualifiée.

Le lanceur désigne explicitement le Python du préfixe. Une image Docker absente est signalée et n’est pas téléchargée. Les projets restent dans leurs dossiers. L’aperçu navigateur (`npm --prefix desktop run dev`) est en lecture seule : les opérations de fichiers et calculs utilisent l’application Tauri.

## Mécanique en ligne de commande

```sh
.venv/bin/acier-corten mechanical-run --case examples/mechanical/perforated.json --solver aster --out artifacts/panneau-neuf
.venv/bin/acier-corten mechanical-study --case examples/mechanical/beam.json --solver aster --out artifacts/bande-aster
.venv/bin/acier-corten mechanical-study --case examples/mechanical/beam.json --solver calculix --out artifacts/bande-calculix
.venv/bin/acier-corten mechanical-compare --study-a artifacts/bande-aster --study-b artifacts/bande-calculix --out artifacts/comparaison-neuve
```

Les dossiers doivent être nouveaux. Ouvrir `report.html` ; les champs volumineux restent séparés des résumés JSON. Les manifests sont contrôlés avant comparaison. Les états d'exécution, vérification numérique et qualification restent indépendants. Les scripts et l'alias historiques `oxypanel` restent disponibles.

Cas : [corpus mécanique](../../examples/mechanical/README.md). Géométrie en mm, forces N, module/contraintes MPa, moments N·mm, gravité saisie en m/s². Pression positive vers +Z, appliquée au métal restant. Aucun vent réglementaire généré. La source normalisée suit le repère SVG Y descendant, transformé une seule fois en repère mécanique Y montant.

Codes de sortie : 0 pour opération exécutée selon son périmètre ; 2 pour entrée refusée ; 3 pour exécution échouée, annulée, expirée ou connexion incertaine ; 4 pour contrôles insuffisants ou non-convergence. Une opération terminée ne constitue pas une qualification physique.

## Géométrie et images en CLI

```sh
.venv/bin/acier-corten analyze examples/02-round-holes.svg --out artifacts/geometrie-neuve --width 900 --height 1800 --thickness 3 --mesh
.venv/bin/acier-corten analyze examples/09-raster.png --out artifacts/image-neuve --width 900 --height 1800
.venv/bin/python scripts/run_demo.py --out artifacts/demo-neuve --mesh
```

Sous-ensemble SVG strict : formes remplies et chemins fermés, règles de remplissage explicites, transformations supportées. Les effets, scripts, styles complexes, traits ouverts et fonctions non supportées sont refusés. Les classes suivent l'ordre de la feuille de style, comme dans un navigateur, et `!important` est refusé. Une forme rendue visible dans un groupe masqué est bien découpée ; ce qui reste masqué ne l'est pas. Pour Illustrator/Inkscape, fournir des silhouettes vectorielles remplies sans effet ; la compatibilité générale de leurs exports reste à tester sur un corpus réel.

DXF : mm explicites, polylignes légères fermées et cercles plans. Un cercle dessiné dans un SVG est exporté en vrai cercle, à son diamètre, et un bout de fente ou un coin arrondi en vrai arc, dans la tolérance du projet ; les angles dessinés sont conservés. Un projet analysé avant cette règle doit être réanalysé. Contrôle des unités, doublons, croisements et relecture après export. Les îlots empêchent l'export de revue. Les seuils de détails et de ligaments sont des paramètres provisoires, pas des règles atelier confirmées.

STEP : solide 3D du panneau plat, extrudé à l'épaisseur du projet, pour l'insérer dans un assemblage (Fusion, SolidWorks, FreeCAD). Dans l'atelier : **Exporter → STEP · solide 3D pour assemblage**. En ligne de commande, sur la révision appliquée d'un projet :

```sh
.venv/bin/acier-corten step-export --project chemin/du/projet --panel 1 --out panneau-01.step
```

Le solide est construit à partir du DXF contrôlé : mêmes contours, mêmes arcs, même orientation. Il est relu avant publication et comparé au panneau. **Le DXF reste le fichier de découpe.** Pliage, traverses, poteaux et fixations ne sont pas inclus. Gmsh est requis ; sans lui, l'export STEP l'indique et les exports DXF et SVG restent disponibles. Un contour que le DXF décrit en petits segments donne une face par segment : le fichier est alors plus lourd et plus long à produire.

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

La CI automatique `Linux x86 and ARM` vérifie Python, Gmsh, la démonstration géométrique, la bibliothèque installée et le frontend. Elle ne construit plus d’image Docker et ne lance pas de solveur.

Les workflows `Docker and CalculiX integration` (image applicative et bande de référence sur Linux x86/ARM), `Mechanical references and failure tests` (deux solveurs et campagne numérique) et `Code_Aster native x86 experiment` sont manuels. À lancer explicitement après les changements concernés ; une petite modification ne les déclenche pas. Aucun nouveau run GitHub n'est annoncé tant que les modifications n'ont pas été poussées et le workflow lancé.

Image applicative :

```sh
docker build --target test -f docker/app.Dockerfile -t acier-corten-app:test .
docker run --rm --network none acier-corten-app:test python -m pytest -q
```

Les tests Docker des solveurs sont séparés ; l'image applicative ne reçoit pas automatiquement le socket Docker de l'hôte.

## Portée actuelle

Modèle élastique linéaire, matériau générique expérimental, panneau plat et appuis idéaux. Les contraintes sont extraites avec une convention documentée, sans verdict de résistance. Les charges, nuance, assemblages, atelier et essais réels restent des données métier. Trois panneaux sont calculés séparément ; leurs supports communs ne sont pas qualifiés.

Mac ARM et SSH : outils préparés, [recette à compléter sur les machines réelles](../MAC_ARM_SSH.md). Fournisseur d'images : benchmark et accès requis avant choix ; l'import local fonctionne indépendamment.

Le dépôt reste privé. Aucune licence de redistribution du projet n'est attribuée à ce stade ; une revue des licences de Gmsh, des solveurs et du conditionnement est nécessaire avant distribution.
