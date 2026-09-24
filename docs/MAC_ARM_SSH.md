# Mac ARM et calcul sur Linux

La nouvelle application a été construite et exécutée sur Linux x86. Sa compilation et ses fonctions n'ont pas été validées sur un Mac ARM dans cette session. Aucun port natif Code_Aster ARM n'est ajouté.

## Construction native à vérifier sur le Mac

Installer Python 3.12–3.14, Node, Rust et les outils de développement de la plateforme. Installer le worker comme dans README, puis :

```sh
bash scripts/build-desktop.sh
bash scripts/start-desktop.sh
.venv/bin/acier-corten doctor
```

Le script compile pour l'architecture locale. Il ne fabrique pas un binaire ARM en réétiquetant celui de Linux. Le worker est un environnement Python distinct sélectionné par `ACIER_CORTEN_PYTHON` ; il n'est pas encore embarqué dans un installateur signé. Le bundle Tauri de distribution reste désactivé tant que ce conditionnement et ses licences ne sont pas vérifiés.

Exécuter ensuite les tests rapides, Gmsh, les imports du corpus et CalculiX natif. Comparer les grandeurs physiques, pas les numéros de nœuds. Code_Aster reste explicitement Linux x86.

## Paquet autonome, sans SSH

```sh
acier-corten mechanical-pack --case examples/mechanical/beam.json --out artifacts/paquet-beam
```

Le dossier contient uniquement `case.json`, la source locale et un manifeste. Il peut être copié vers Linux, puis exécuté avec `mechanical-study --case paquet-beam/case.json ...`. Les chemins de la source deviennent relatifs et l'empreinte est vérifiée.

## SSH explicite, sans serveur applicatif

Le worker Python doit être installé sur la machine Linux ; les images Docker doivent être présentes et accessibles. SSH doit déjà fonctionner en mode non interactif avec hôte connu. L'application ne crée pas de clé, ne modifie pas `known_hosts`, ne désactive pas la vérification d'hôte et n'ouvre pas de port.

Créer un fichier de connexion local, par exemple :

```json
{"host":"mon-linux-de-calcul","python":"/chemin/absolu/vers/venv/bin/python"}
```

L'alias est un exemple à remplacer par celui réellement configuré. Le chemin Python distant doit être absolu ou un exécutable du PATH distant ; ne pas utiliser `~`.

```sh
acier-corten remote-submit --case examples/mechanical/beam.json --connection connexion.json --solver aster --out artifacts/job-distant
acier-corten remote-status artifacts/job-distant
acier-corten remote-fetch artifacts/job-distant
```

Le client vérifie l'OS, l'architecture et les capacités avant soumission. Le cas démarre dans un processus détaché sous `~/.local/share/acier-corten/jobs/IDENTIFIANT` sur Linux. `ACIER_CORTEN_JOB_ROOT` permet un emplacement explicite côté worker. L'identifiant et l'empreinte physique sont conservés localement avant la transmission.

Une coupure produit `connection_interrupted_or_submission_unknown`. Elle ne devient pas une réussite. Après rétablissement, interroger le même identifiant et récupérer ses résultats. Ne pas soumettre une nouvelle tâche pour deviner l'état de la précédente. La récupération vérifie l'archive, le manifeste et l'identité physique. Les archives décompressées sont plafonnées à 256 Mio ; un résultat trop volumineux reste sur la machine distante et demande une récupération contrôlée distincte.

Le protocole paquet → processus détaché → statut → archive vérifiée est testé localement sur Linux. Le 24 septembre 2026, la machine observée est Linux x86_64. Aucun Mac ARM n’a été exécuté. `ssh -o BatchMode=yes -o ConnectTimeout=3 -- localhost` a répondu « Connection refused » sur le port 22. Aucun service SSH n’a été démarré. La connexion vers un hôte distinct et la reprise après une coupure réseau restent non testées. Le parcours distant est disponible en CLI ; l'interface graphique affiche les capacités locales, sans écran de configuration SSH.
