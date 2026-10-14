# I3.03 — Nettoyage en unités physiques

Livraison du 11 octobre 2026, sur l’arbre de travail issu de `61b8fd2`. Les réglages PNG/JPEG proposent seuil noir/blanc, inversion métal/vide, petits îlots en mm², lissage et simplification en mm. L’interface replie le nettoyage ; zéro désactive chaque traitement. Une saisie vide reste vide et récupérable. Les erreurs demandent de corriger les champs, avec la cause dans Détails.

## Traitements et limites

Le nettoyage s’applique après l’échelle physique uniforme et le cadrage, avant les intervalles entre panneaux. Il repart de l’entrée conservée à chaque analyse. Les SVG issus des corrections ne reçoivent pas à nouveau le nettoyage raster ; annuler revient à l’image et rejoue ses réglages une seule fois. Anciens projets et anciennes copies de saisie restent lisibles sans ajout implicite de valeurs au contexte enregistré.

- Poussières : suppression des composants métalliques strictement plus petits que le seuil, de 0 à 100 mm². Les trous ne sont pas remplis par ce filtre. Un îlot plus grand reste signalé comme métal détaché.
- Lissage : fermeture puis ouverture par un rayon physique de 0 à 0,15 mm. Les contours à moins de deux rayons de l’enveloppe extérieure sont conservés. Un appariement des régions et des trous refuse fusions, séparations ou perte d’ajours.
- Simplification : tolérance physique de 0 à 0,15 mm, topologie et dimensions extérieures contrôlées.
- Lissage et simplification sont aussi bornés par la tolérance du dessin. L’écart de contour est mesuré à chaque étape et sur le résultat cumulé. La différence de surface cumulée après retrait des poussières ne dépasse pas 0,1 % de la surface restante. Les opérations qui dépassent ces budgets sont refusées ; la révision active reste conservée.

Le reçu `RasterCleanup` conserve réglages, limites, mesures avant/après, suppression déclarée et reprise depuis l’entrée. Il est inclus dans le contrat d’import et son empreinte. Effect valide ses unités, étapes, métriques, source et cohérence avec les contrôles courants ; une analyse ancienne reste explicitement périmée après changement.

Un bug de VTracer est également couvert : un pixel noir isolé produit `M0,0 Z`. L’adaptateur reconstitue uniquement cette forme précise, après vérification du pixel noir et de ses huit voisins dans le masque gelé. Le SVG brut reste conservé, et le reçu compte les pixels récupérés. Le lecteur SVG public reste strict. Les autres contours dégénérés, dont ceux qui ne sont pas vérifiables par cette règle, sont refusés avec une action de reprise.

## Vérifications

- [Suite Python](python-tests.log) : **1 068 réussis, 1 ignoré, 16 désélectionnés** ; aucun solveur, Docker ni campagne longue. Les 19 nouveaux cas de nettoyage couvrent deux résolutions, les deux polarités, petits ajours, bordures, seuil exact, retour à zéro, brouillons incomplets, sauvegarde/restauration, correction/annulation et DXF. Cinq nouveaux cas vérifient la récupération d’un pixel réel et le refus des masques incompatibles.
- [Suite React/Effect](node-tests.log) : **353 réussis**. [Contrôles finaux ciblés](final-ui-tests.log) : **20 réussis**, après la correction du message de saisie. Le corpus du nettoyage contient 12 requêtes/réponses du vrai dispatcher, avec conservation des données via Effect et refus des reçus incohérents.
- [Vrai worker JSON](backend-checks.json) : **9 assertions** ; les [valeurs saisies dans le navigateur](browser-configure-request.json) sont rejouées avec l’identité de son projet temporaire. Suppression de 10 mm², deux ajours conservés, retour aux métriques originales, poussières de 0,64 mm² après cadrage à l’échelle 0,8, refus avant écriture et export relu. [Journal](backend-worker.log), [scénario rejouable](run-worker.py), [contrat gelé](source-import.json), [inspection du dossier](package-inspection.json), [archive pour revue](exports/dossier-nettoye.zip).
- [Recette navigateur](browser-checks.json) : **6 contrôles**, dont champs vides, limites, incrément au clavier et HDPI à 200 %. La police racine est de 26 px à 3 840 × 2 160 et 760 × 900, sans débordement horizontal. Les cinq captures montrent les vrais composants React ; l’application et la préférence HDPI sont simulées dans cette page de test. Leur persistance native est couverte séparément par U2.07.
- [Compilation native](native-build.log) avec `npm ci`, guards, TypeScript, Vite et Cargo verrouillé : [reçu](native-receipt.json) vérifié sur les sources courantes. Empreinte du binaire : `f6a15131b580a992f624a5f85eb1f6152c224510d11c532dd98bf9c903534bba`. **Aucune recette de l’interface native effectuée ici.** L’avertissement existant sur le chunk 3D supérieur à 500 Ko reste dans Q7.
- [Frontières](boundary-checks.json), [opérations](operation-checks.json), [lint Python](ci-lint-scope.log), [format](format-check.log), `git diff --check`, [empreintes des sources](implementation-sources.json) et [cohérence de livraison](completion-checks.json).

## Captures

1. [Réglages et unités](01-cleanup-controls.jpg).
2. [Saisie incomplète](02-incomplete.jpg).
3. [Limite dépassée](03-range.jpg).
4. [Écran 4K, 200 %](04-4k-hdpi-200.jpg).
5. [Fenêtre étroite, 200 %](05-compact-hdpi-200.jpg).

## Suite

I3.03 est vérifiée ; **24 tâches sur 52** sont livrées. **I3.05** reste à réaliser pour les aperçus source/masque/contours liés à la version courante, puis I3.06 pour l’application et la localisation des pertes, et I3.07 pour la recette de l’import et ses performances. Aucun gain de performances n’est revendiqué ici. U2.06 reste différée à la demande de l’utilisateur, nécessaire pour clore les jalons. Aucun fournisseur connecté, workflow distant, commit, publication ou revue par un agent indépendant.
