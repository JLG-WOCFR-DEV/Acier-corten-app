# I3.04 — Conversion d’image bornée et vérifiée

Livraison du 11 octobre 2026. La conversion PNG/JPEG utilise un processus Python isolé, avec **VTracer 0.6.15 fixé**. Les paramètres portent des noms dans l’adaptateur ; l’appel natif conserve leur ordre positionnel documenté pour le contournement PyO3 existant. Aucun essai des arguments nommés sur macOS n’a été réalisé ici. Le commentaire générateur du SVG brut annonce 0.6.12 ; le reçu identifie la version du paquet installé, 0.6.15, sans réécrire ce commentaire.

Les limites de production sont : **16 777 216 pixels**, **8 192 pixels par côté**, **64 Mio d’entrée**, **10 Mio par pièce produite**, **64 Kio pour chaque flux du processus**, **90 secondes pour le processus de conversion**. Les profils internes peuvent seulement abaisser ces limites. Les dimensions et la taille sont contrôlées avant chargement des pixels et lancement du moteur ; les images animées et formats différents de PNG/JPEG sont refusés. Le plafond temporel ne mesure pas la durée totale d’import : lecture initiale, empreintes et publication sont hors chronomètre du processus. La surveillance des écritures peut constater un dépassement après une écriture ; ce n’est pas un quota disque du système.

La source reste intacte. Un masque binaire conserve le seuil et la polarité choisis. Le SVG brut est lu avec le lecteur strict, normalisé en **px**, puis relu : dimensions, nombre de composantes/trous, écart de contour et différence d’aire doivent être cohérents. L’écart de contour maximal de normalisation est 10⁻⁷ px ; il ne donne aucune tolérance physique ni précision garantie de la vectorisation. Les dimensions physiques choisies gardent une échelle X/Y uniforme.

Les trois pièces — SVG canonique, SVG brut et masque — restent dans un dossier provisoire jusqu’à validation du reçu, des empreintes, des tailles et de l’identité de la source. La publication refuse les fichiers déjà présents. Un échec de publication ou une interruption enlève seulement les fichiers appartenant à cette tentative, sans effacer un fichier concurrent. Après délai dépassé ou annulation, le processus enfant est arrêté et récolté, le dossier provisoire nettoyé, aucun résultat réussi renvoyé. L’arrivée de SIGINT pendant la création du processus est différée jusqu’à sa prise en charge, dans le worker principal avec son gestionnaire standard.

Une image blanche produit un SVG explicitement vide ; le lecteur SVG accepte cette absence de contour et les contrôles géométriques continuent de rejeter une pièce vide. Aucun contour n’est fabriqué pour masquer cet état.

Le contrat d’import contient maintenant le reçu de conversion : version, paramètres, limites, orientation, identité de l’entrée, contrôle de normalisation et empreintes des pièces. **Effect le décode avant présentation dans React**. Les rapports anciens restent lisibles ; un reçu récent incomplet ou incohérent ne peut pas se faire accepter par le schéma ancien. Les erreurs distinguent image illisible, limite, délai, version, sortie, protocole et interruption. L’interface propose une action courte ; les codes, chemins et détails du moteur restent secondaires.

| Vérification | Résultat | Preuve |
|---|---:|---|
| Suite Python hors solveurs, maillage et campagnes | 1 024 réussis, 1 ignoré, 16 désélectionnés | [Journal](python-tests.log) |
| Adaptateur raster | 36 cas : vrai moteur et processus isolé, polarités/seuil, version/ordre, entrées et pièces refusées, publication concurrente, délai et SIGINT | [Journal](raster-tests.log), [tests](../../../tests/test_raster_adapter.py) |
| Suite frontend | 344 réussis | [Journal](node-tests.log) |
| Contrats Effect et messages | 15 tests ciblés, 10 snapshots réels, 41 altérations incohérentes refusées et ancien rapport conservé | [Journal](effect-contract-tests.log), [tests](../../../desktop/tests/sourceImport.test.mjs) |
| Vrai worker, moteur et fichiers | 11 assertions : reçu, échelle, sauvegarde restaurée, export relu, image illisible et trop large refusées sans révision publiée | [Résultats](backend-checks.json), [script](run-worker.py), [journal](backend-run.log), [requêtes](backend-requests.json), [reçu raster](raster-receipt.json) |
| Transport Effect et vrai worker | 3 lectures directes et 3 via Effect identiques, souscription libérée | [Résultats](effect-real-worker.json), [journal](effect-real-worker.log) |
| Frontières et opérations | 139 sources, 56 opérations | [Frontières](boundary-checks.json), [opérations](operation-checks.json) |
| Installation propre et build TypeScript/Vite/Rust | Réussite, reçu actuel vérifié | [Journal](native-build.log), [reçu](native-receipt.json) |
| Format, lint et diff | Réussite | [Format](format-check.log), [lint](lint.log), [script de recette](recipe-lint.log), [diff](diff-check.log) |

Les essais de délai, excès de sorties et annulation emploient des enfants contrôlés explicitement déclarés dans les tests. Le test SIGINT lance le vrai `desktop_worker` et son protocole, avec un enfant de conversion volontairement lent : il vérifie sortie `cancelled`, absence de résultat et de révision active, arrêt de l’enfant et nettoyage. Les essais positifs et la recette fichier utilisent le vrai VTracer. Ils ne simulent aucune session humaine.

Le reçu confirme une compilation native, avec `native_ui_tested: false`. Aucun dialogue OS, parcours natif, solveur, fournisseur, CI distante ou agent indépendant lancé. Le build conserve l’avertissement connu sur les gros chunks frontend ; leur optimisation reste Q7. Les [empreintes des sources](implementation-sources.json) et le [contrôle final du registre](completion-checks.json) situent cette livraison. Aucun gain de performance mesuré n’est annoncé.

L’utilisateur a différé la session U2.06 (« Session à organiser plus tard »). Cette recette reste obligatoire pour clore les jalons. Le registre réordonne I3.02 après I3.01 et le parcours U2.05 livré : prochain travail, recadrage/marges/format explicites. Les estimations et affectations IA prévues restent identiques.
