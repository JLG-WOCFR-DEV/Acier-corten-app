# E1.05 — Services existants migrés vers Effect

Livraison du 10 octobre 2026. Les composants n’appellent plus directement Tauri, les dialogues, `fetch`, le stockage local, la lecture des fichiers, le presse-papiers ou les téléchargements. L’[inventaire courant](boundary-inventory.json) identifie leurs cinq adaptateurs de production. Les états visuels, le rendu Three.js/canvas, le focus et les abonnements DOM restent React.

## Services et comportement

| Service | Frontière traitée |
|---|---|
| `nativeWorker.ts` / `WorkerService` | Projets, diagnostics Python, sauvegardes, exports, corrections et autres opérations métier déjà migrées en E1.01–E1.04 |
| `DesktopService` | Capacité native, dialogues d’ouverture/enregistrement, projet de démarrage, identité de l’application, rapport externe, diagnostic graphique et zoom du webview |
| `PreferencesService` | Préférences et copies locales : thème, panneaux, vue 3D, apparence, pliage, noms des variantes, réglages, prompt/SVG et profil atelier |
| `DemoResources` | Projets et variantes de démonstration, scènes 3D et étude Ramures enregistrée |
| `BrowserFiles` | Lecture des imports JSON, copie de texte, exports JSON/texte et captures PNG |

Les dialogues distinguent annulation normale et réponse incompatible ; une sélection multiple est refusée quand elle n’est pas demandée. Les retours de commandes natives sont décodés avant utilisation. Les fautes publiques conservent une enveloppe compatible avec les erreurs actionnables, sans cause brute ni chemin interne issu d’une exception.

Le stockage reste synchrone pour les copies éditables, mais ses lectures et écritures exécutent une couche Effect injectable. Les contrôles existants de version et de copie modifiée dans une autre fenêtre restent actifs ; aucune copie n’est réécrite pour la migrer. Les préférences facultatives peuvent échouer sans empêcher le rendu. Un refus de récupération reste visible dans son formulaire.

Les trois ressources de démonstration sont décodées intégralement, y compris leurs vues et comparaisons. L’étude historique garde son format et sa provenance ; aucune révision ou qualification physique n’est inventée. Versions, unités déclarées, statuts, dimensions et indices de maillage incompatibles sont refusés. Les lectures HTTP sont limitées à ces ressources locales.

Les imports conservent leurs gardes de taille et de contexte ; le service ajoute une frontière commune de lecture. Les URL d’objet des téléchargements ont une acquisition et une libération Effect, après dispatch ou échec. Les captures passent par un téléchargement PNG contrôlé. Le presse-papiers et les téléchargements ne sont jamais relancés automatiquement. L’interface parle de téléchargement proposé, sans prétendre que le navigateur a enregistré le fichier.

## Vérification

| Vérification | Résultat | Preuve |
|---|---:|---|
| Suite frontend | 306 tests passés, dont 18 nouveaux tests de services | [Journal](node-tests.log) |
| Transport Rust, inchangé dans ce lot | 19 tests passés | [Journal](rust-tests.log) |
| Parcours principal, clavier, sélection et redimensionnement | 48 contrôles navigateur | [Résultats](workbench-checks.json), [recette](run-workbench-regression.cjs) |
| Imports, transferts de dossiers, banc mécanique et exports | 68 contrôles navigateur | [Résultats](files-browser-checks.json), [recette](run-files-regression.cjs) |
| Stockage refusé avant initialisation | 6 contrôles navigateur | [Résultats](storage-browser-checks.json), [recette](run-storage-browser.cjs) |
| Application native et vrai worker | 11 contrôles | [Résultats](native-checks.json), [recette](run-native.py) |
| Installation propre, TypeScript/Vite et compilation native | Réussite | [Construction](native-build.log), [reçu](native-receipt.json) |
| Formatage et diff | Réussite | [Formatage](format-check.log) et `git diff --check` |

La recette native ouvre un projet isolé via le service de démarrage, conserve les champs du vrai worker et reprend la recette de correction : deux aperçus temporaires, dernier pont réellement peint, rapport corrigé puis restauré après abandon, aucune révision ou proposition créée. Elle ajoute un délai de 0,7 seconde aux lectures d’aperçu et ne lance aucun solveur. Son projet et ses données d’application sont supprimés à la fermeture. Le reçu lie les sources au binaire `8e46660fa8ee590e28e82e2f79d124bb6d272a55a8f9d465feaf86716fcf66ac`.

## Limites

Les tests de réponses de dialogues, commandes shell, presse-papiers et erreurs de fichiers utilisent des pilotes injectés. La recette native ne parcourt pas chaque dialogue OS et ne vérifie pas l’enregistrement effectif d’un fichier téléchargé. Les dossiers et courbes utilisés dans les recettes d’import/export sont synthétiques ; les exemples numériques préexistants ne constituent pas une nouvelle campagne de calcul.

Fermer un scope interrompt l’attente frontend ; une action native déjà envoyée peut encore terminer. Cela ne garantit ni fermeture d’un dialogue OS ni rollback d’une écriture. Les contrôles automatiques de ces frontières en CI restent E1.06. La refonte du parcours produit reste à livrer.

Le [poids du bundle](bundle-metrics.json) est mesuré sans annonce de gain de performance. Les preuves précédentes restent historiques. Aucune revue indépendante par agent ni changement des modèles planifiés n’est déclaré.
