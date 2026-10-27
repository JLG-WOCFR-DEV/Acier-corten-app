# Bibliothèque de motifs — contrat et maintenance

Le catalogue utilisé par le worker et l’interface est `src/oxypanel/data/motifs/catalog.json`. Ses sources sont dans le sous-dossier `sources`. Le paquet Python et le build Vite embarquent ces ressources : aucune recherche d’assets dans un checkout utilisateur.

Chaque motif possède un identifiant stable, une version, une famille, une catégorie décorative/technique, une source, une miniature, deux SHA-256, des dimensions par panneau, un nombre de panneaux, la polarité et la provenance. La version de schéma est indépendante de la version du motif. Les alias preset/trial, facultatifs pour les nouvelles entrées, préservent les anciennes commandes. Les anciens JSON de `desktop/src` sont conservés pour compatibilité documentaire ; ils ne sont plus lus par l’application.

Le worker vérifie le schéma, l’existence et les empreintes des ressources avant de les utiliser. Les chemins traversants et les liens sortant du répertoire de ressources sont refusés. Le frontend vérifie les métadonnées ; ses tests contrôlent aussi les fichiers et empreintes. Les sources actuelles servent de miniatures exactes ; leur affichage noir/clair indique métal/vide, sans prétendre représenter un rendu matière ou un résultat calculé.

## Modifier la collection

1. Modifier les fichiers de référence dans `examples`, ou ajouter une nouvelle entrée avec une provenance explicite.
2. Exécuter `.venv/bin/python scripts/sync_motif_library.py` pour détecter les écarts.
3. Après examen, utiliser `--update` pour copier les sources modifiées, recalculer leurs empreintes et incrémenter les versions affectées. Ce script ne crée pas de nouvelle entrée à votre place.
4. Vérifier les contrôles Python et frontend, le build et l’installation hors dépôt.

Aucune source commerciale n’a été copiée. Les 15 exemples hérités sont répartis en huit motifs décoratifs et sept références/cas techniques. La collection atelier ajoute vingt-trois dessins originaux, dont quatre variantes moins ajourées, quatre formats 1 100 et 1 200 mm et trois piquets à planter : 38 entrées au total. Un piquet porte `mounting` (`ground_stakes`, `embedmentMm`) : `open_motif` crée son projet avec cette pose. Voir [le brief et les paramètres](COLLECTION_ATELIER.md). La référence géométrique optionnelle associe dimensions, panneaux, épaisseur, densité, surface, masse, ajourage, statut et relecture DXF à l’empreinte source. Les deux validateurs vérifient leur cohérence.

## Parcours de projet

`motif_catalog` fournit le contrat commun. `new_project_from_motif` conserve la création dans un dossier explicite. `create_motif_draft` crée une copie automatique dans l’espace utilisateur ; `list_drafts` permet de la retrouver au prochain lancement.

- Linux : `$XDG_DATA_HOME/acier-corten-app/projects`, avec repli sur `~/.local/share/acier-corten-app/projects` lorsque la variable est absente ou relative.
- macOS : `~/Library/Application Support/acier-corten-app/projects` (convention implémentée, machine réelle non testée).
- Une copie porte un nom lisible, une date UTC et un suffixe exclusif généré par le système.
- La création prépare un répertoire caché `.creating-*`, y valide le projet, puis le renomme. Une interruption conserve le dossier ; la liste distingue copie récupérable et création incomplète. Aucun nettoyage destructif automatique.
- Les réglages non enregistrés du projet ouvert bloquent son remplacement ; l’utilisateur peut revenir à l’atelier pour les enregistrer ou les abandonner.
- Le projet conserve l’identifiant/version, l’empreinte et la provenance du motif d’origine. Les corrections utilisent le mécanisme existant d’historique des sources.
- Ouvrir un motif ne lance ni analyse géométrique ni solveur. L’aperçu initial est explicitement celui de la source, avant analyse.

Le renommage protège la publication contre une interruption du processus ; il ne constitue pas une preuve de résistance à toute panne matérielle ou coupure électrique. L’autosauvegarde générale des réglages relève de PRO-4.1.

## Validation reproductible

```sh
.venv/bin/python -m pytest -q tests/test_motif_catalog.py tests/test_motif_presets.py tests/test_privacy_trials.py tests/test_drafts.py tests/test_projects.py
.venv/bin/python scripts/sync_motif_library.py
npm test --prefix desktop
npm run build --prefix desktop
.venv/bin/python -m pip wheel --no-deps . --wheel-dir /tmp/acier-wheel
```

Installer ce wheel dans un environnement neuf, puis lancer avec son Python :

```sh
/path/to/installed/python -I scripts/check_installed_motif_library.py --forbid-root "$PWD" --out /tmp/acier-installed-check-unique
```

Le script refuse un import du checkout, ouvre et relit les 27 exemples, vérifie les alias historiques, analyse un motif, puis appelle le protocole worker depuis un autre répertoire. Sous Linux, il crée et retrouve un brouillon via deux processus distincts avec un espace utilisateur isolé. Il ne valide pas l’interface native Tauri ni les solveurs. La CI contient cette recette ; son exécution distante reste à constater.
