# I3.06 — Application et carte des observations

Livraison du 11 octobre 2026, sur l’arbre de travail issu de `61b8fd2`. Dans **Comparer le motif**, **Contrôler tous les panneaux** prépare un candidat conservé dans le projet. Avant/Après, compte des observations par panneau et repères sélectionnables au clavier permettent son examen. **Appliquer au projet** sélectionne ensuite la révision et ouvre Découpe. Toute modification des entrées retire la comparaison préparée et désactive son application.

## Conservation et publication

La préparation valide les réglages et contrôle toute la composition, puis chaque panneau après suppression des intervalles. Elle conserve les fichiers et les résultats avant/après sans enregistrer les réglages ni remplacer la révision active. Les demandes portent le timestamp, l’empreinte de la source et la révision de départ ; l’application ajoute l’identifiant et l’empreinte du candidat. Le JSON de comparaison est limité à 8 Mio, et chaque SVG à un million de caractères.

L’application vérifie les empreintes, recalcule les observations de **tous** les panneaux depuis les géométries conservées, puis relit leurs SVG et les DXF disponibles. Elle publie les fichiers immuables avant un unique remplacement du fichier projet. Une erreur avant cette écriture ne sélectionne pas une révision partielle ; des fichiers non sélectionnés peuvent rester après une interruption de publication. Une réponse perdue après l’écriture exige la vérification explicite du projet, sans nouvelle tentative automatique. Annuler/Rétablir restaure les états et révisions conservés ; cet historique d’import ne s’active que lorsque l’état courant correspond exactement à l’un des deux états enregistrés.

Les observations ayant une position réelle portent un repère local, également disponible dans le dessin principal. Une observation sans position reste annoncée comme globale. La recette du triptyque prouve qu’une composition connexe peut devenir deux régions dans le panneau central après séparation. Un candidat appliqué peut donc rester à corriger ; l’application ne lui accorde aucune approbation de fabrication.

## Normalisation SVG explicite

**Normaliser le SVG** accepte les dimensions physiques déclarées en mm, cm, pouces, points ou picas, avec un format de projet de mêmes proportions. La transformation uniforme respecte l’alignement `meet` du SVG ; les unités absentes, relatives ou seulement en pixels sont refusées. Le `viewBox` doit comporter quatre coordonnées sans unités. Sans `viewBox`, les coordonnées utilisateur suivent la conversion CSS fixe de 96 pixels par pouce, lorsque les dimensions physiques sont connues. Ce comportement s’appuie sur [SVG 2](https://www.w3.org/TR/SVG2/coords.html) et les [unités absolues CSS](https://www.w3.org/TR/css-values-4/#absolute-lengths).

Les définitions inutilisées et les métadonnées d’éditeur reconnues sont retirées. Les références, styles dynamiques, transformations de racine et cadrages non pris en charge demandent une préparation dans l’éditeur. Le lecteur SVG public reste strict. Le fichier canonique est relu : surface, contours et topologie sont comparés. L’original, la matrice et le reçu restent conservés. L’annulation retrouve même un SVG original qui n’avait pas de révision analysée ; aucun faux aperçu de cette version n’est présenté.

## Preuves et portée

- [Suite Python](python-tests.log) : **1 116 réussis, 1 ignoré, 16 désélectionnés**. Les 37 nouveaux cas couvrent îlots locaux, trois panneaux recontrôlés, original et états conservés, contexte périmé, pièces altérées, copie/écriture échouée, annulation, réponse perdue après écriture, sauvegarde/restauration, candidat raster, unités physiques, alignements, conversion sans `viewBox`, métadonnées, rendu non pris en charge et coordonnées invalides.
- [Suite frontend](node-tests.log) : **365 réussis**. Trois nouveaux cas vérifient les réponses réelles via Effect, les contrats refusés et l’absence de nouvelle tentative pour les mutations. Le corpus exécute **54 opérations sur 60** hors solveur, sans perte de JSON.
- [Vrai worker JSON](backend-checks.json) : **9 contrôles**, dans des projets temporaires. [Scénario rejouable](run-worker.py), [journal](backend-worker.log), [requêtes](backend-requests.json), [candidat contrôlé](checked-candidate.json).
- [Recette navigateur](browser-checks.json) : **15 contrôles, huit captures**. Les composants React et Effect utilisent des réponses du vrai dispatcher ; transport, application et préférences sont simulés. Repère au clavier, Avant/Après, panneau et zoom sans reconversion, options changées, focus, Échap et application sont vérifiés. À 200 %, la police racine vaut 26 px en 4K et en fenêtre de 760 × 900, sans débordement horizontal. Le panneau entier tient dans la comparaison au zoom initial.
- [Compilation native](native-build.log) et [reçu](native-receipt.json) : **TypeScript, Vite et Cargo verrouillé réussis ; reçu vérifié contre les sources et le binaire courants**. **Aucune recette de l’interface native ni session humaine pour cette livraison.** L’avertissement existant du chunk 3D supérieur à 500 Ko reste dans Q7.
- [Frontières Effect](boundary-checks.json), [inventaire des opérations](operation-checks.json), [format](format-check.log), [lint Python](ci-lint-scope.log), [empreintes](implementation-sources.json) et [cohérence](completion-checks.json). Le premier lancement Python avec l’entrée `pytest` ne trouvait pas `scripts` ; la suite utilise `python -m pytest`. Le premier passage frontend a signalé un message absent pour le quota SVG, ajouté puis vérifié dans la suite complète. Ces journaux initiaux sont conservés.

## Captures

1. [Carte du panneau central](01-panel-2-defect.jpg).
2. [Observation sélectionnée au clavier](02-keyboard-defect.jpg).
3. [Version précédente](03-before.jpg).
4. [Candidat invalidé](04-stale-candidate.jpg).
5. [4K à 200 %](05-4k-hdpi-200.jpg).
6. [Fenêtre étroite à 200 %](06-compact-hdpi-200.jpg).
7. [Résultat adopté dans la recette simulée](07-applied.jpg).
8. [SVG normalisé explicitement](08-svg-normalized.jpg).

## Suite

I3.06 est vérifiée : **26 tâches sur 52** sont livrées. I3.07 poursuit la recette intégrée des outils et les mesures froide/chaude p50/p95 et mémoire. Aucun gain de latence mesuré n’est revendiqué. U2.06 reste différée à la demande de l’utilisateur et nécessaire aux jalons. Aucune revue par un agent indépendant, recette humaine, campagne mécanique, CI distante, publication ou commit n’est revendiqué.
