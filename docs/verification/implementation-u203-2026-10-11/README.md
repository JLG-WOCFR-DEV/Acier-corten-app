# U2.03 — Outils du dessin compacts et accessibles

Livraison vérifiée le 11 octobre 2026. Une barre à icônes Lucide propose **Sélectionner, Déplacer, Agrandir/Réduire, Recentrer, Mesurer, Ajouter un pont et Annuler/Rétablir**. Elle est disponible dans le dessin de Motif et Découpe. Ajouter un pont ouvre Découpe et ses paramètres ; les autres corrections restent dans le panneau existant.

Le déplacement fonctionne dans les deux axes, à la souris et au clavier. La sélection retrouve l’observation locale du rapport courant ; une observation globale n’est pas placée arbitrairement. La mesure utilise deux clics, un glissement ou Entrée/flèches/Entrée et affiche une distance en millimètres. Le zoom conserve le point sous le centre du viewport ; métal, repères, mesures, différences et poignées utilisent la même transformation. Recentrer retrouve le dessin initial. Une mesure, une sélection ou un déplacement n’écrit jamais dans le projet.

Les flèches, Début/Fin parcourent la barre avec un seul arrêt Tab. Les outils ont un nom accessible et une infobulle ; une commande désactivée reste consultable au clavier avec sa raison et bloque son activation. Escape annule une mesure ou un déplacement en cours. Les icônes et leurs cibles suivent le réglage HDPI. Les boutons de fermeture des dialogues et tiroirs communs portent maintenant le nom **Fermer**.

Le menu **Exporter** remplace les boutons SVG/DXF du panneau latéral. Il garde les préconditions existantes et affiche la raison d’un refus. **Préparer un dossier ZIP…** ouvre Dossier atelier, avec sa quantité et son action principale, sans lancer d’export implicite. Annuler/Rétablir utilisent les opérations Effect/Python existantes et réanalysent la source restaurée. Les décisions Appliquer et les réserves géométriques restent visibles.

| Vérification | Résultat | Preuve |
|---|---:|---|
| Suite frontend | 327 tests, dont 3 contre-exemples de projection, mesure et sélection | [Journal](node-tests.log) |
| Barre dans l’app Chromium | 29 contrôles : souris/clavier, mesure après pan/zoom, pont après zoom, Escape, menu/focus, désactivation, thèmes, HDPI et tiroir | [Résultats](browser-checks.json), [recette](run-browser.cjs) |
| Corrections et cycle de vie Effect | 45 contrôles, avec pilotes différés injectés | [Résultats](correction-regression-checks.json) |
| Navigation et vues avancées | 60 contrôles : copies, retour, historique, 3D et tiroir | [Résultats](navigation-regression-checks.json) |
| Tauri/WebKit et Python réels | 32 contrôles : sélection, pan, zoom, mesure, aperçu, proposition/application, undo/redo, menu et reprise HDPI | [Résultats](native-checks.json), [recette](run-native.py), [pilote UI](native-ui.cjs) |
| Frontières Effect | 137 sources acceptées, 56 opérations couvertes | [Sources](boundary-checks.json), [opérations](operation-checks.json) |
| Installation propre et compilation native | Réussite ; sources/binaire cohérents | [Journal](native-build.log), [reçu](native-receipt.json) |
| Formatage et diff | Réussite | [Journal](format-check.log), `git diff --check` |

Les captures [claire](toolbar-light.png), [sombre](toolbar-dark.png), [4K à 200 %](toolbar-4k-200.png), [fenêtre compacte](toolbar-compact-200.png), [mesure native](native-measurement.png) et [source native rétablie](native-final.png) ont été inspectées. Les trois audits d’icônes ne relèvent aucun échec de nom, de taille ou de contraste ; les icônes actives dépassent 3:1 dans les thèmes testés. Cela ne constitue pas un audit de contraste de toute l’application. Les [empreintes](implementation-sources.json) identifient les sources ; le [bundle](bundle-metrics.json) est mesuré sans promesse de gain.

La recette native ouvre un SVG isolé et le vrai worker Python, avec un délai de 0,7 s sur analyse/aperçu. Deux positions successives donnent deux aperçus coalescés ; le dernier pont est retrouvé dans les pixels de la fenêtre native, sans modification du projet. Escape restaure le rapport enregistré. Entrée crée ensuite une seule proposition ; Appliquer publie une nouvelle source, Annuler retrouve l’originale et Rétablir retrouve la source corrigée, avec réanalyse à chaque fois. Les [requêtes](requests.json) montrent un seul envoi par mutation, aucune donnée de zoom dans les payloads, aucun calcul ni export implicite. Le choix HDPI est récupéré après fermeture et réouverture.

Le pilotage natif passe par l’[inspecteur HTTP WebKit](https://trac.webkit.org/wiki/EnvironmentVariables), ouvert sur une adresse locale et un port temporaire pour le seul processus lancé par la recette. Les clics et touches DOM sont synthétiques ; le rendu, Tauri, les services Effect, le worker et les fichiers sont réels. Les captures visent uniquement l’identifiant X11 du processus propriétaire, vérifié avant capture. L’application et les données temporaires sont fermées/nettoyées en fin de recette. Les tentatives [AT-SPI/XTest](native-atspi-attempt.log) n’ont pas abouti avec la mise à l’échelle du bureau et ne sont pas comptées comme validation ; cette recette ne qualifie pas l’entrée souris native du système ni les dialogues de fichiers Windows/macOS/Linux. La matrice native finale reste Q7.

Le scénario Chromium utilise une démonstration en lecture seule, avec une observation locale injectée. Les recettes de cycle de vie utilisent leurs pilotes différés déclarés. Aucun solveur, fournisseur payant, workflow CI distant ou agent de revue indépendant n’a été lancé. Les messages courts et la bibliothèque simplifiée continuent en U2.04–U2.05.
