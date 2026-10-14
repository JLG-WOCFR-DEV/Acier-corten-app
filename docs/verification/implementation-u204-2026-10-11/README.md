# U2.04 — Messages courts et état courant du projet

Livraison vérifiée le 11 octobre 2026. Les messages principaux donnent une cause et une action en français. Les codes, opérations, traces, chemins, empreintes, preuves mesurées et identifiants de calcul restent accessibles dans **Détails**. Les observations bloquantes gardent leur bordure et leur badge visibles ; les observations inconnues reçoivent un titre compréhensible et conservent leur diagnostic exact.

Le pied de page indique l’état courant : saisie à enregistrer, analyse à refaire, aperçu non appliqué, observations à examiner ou dossier prêt **pour revue**. Il n’affiche plus une ancienne progression comme une opération active. Le dossier tient compte de tous les panneaux et de la quantité, avec les revues persistées toujours explicitement indisponibles jusqu’à A4.

Une analyse ou une ouverture échouée rend le projet **à vérifier**. Une écriture dont le résultat est incertain le rend aussi à vérifier ; une opération refusée avant démarrage ou un calcul facultatif échoué ne déclenche pas ce blocage. Fermer l’alerte garde cette exigence. **Vérifier le projet** utilise la lecture Effect existante, sans rejouer une écriture. Seule une réponse de projet acceptée par le garde de saisie lève l’exigence. L’export et les anciennes corrections restent bloqués entre-temps.

La recette native a révélé une erreur héritée sans code métier spécifique : une source absente est signalée comme « modifiée ». Elle affiche désormais **Source à vérifier**, avec la consigne de rétablir le fichier d’origine ou d’importer une nouvelle copie. Son texte exact reste dans Détails. Les annulations non confirmées gardent explicitement le risque que l’opération continue ; aucun message ne promet un retour arrière non démontré.

| Vérification | Résultat | Preuve |
|---|---:|---|
| Suite frontend | 339 tests ; états périmés/incertains, enveloppes, erreurs héritées, quantité et contre-exemples | [Journal](node-tests.log) |
| Messages dans Chromium | 58 contrôles ; chaque code connu, clavier des détails, diagnostic sûr, observations bloquantes, dossier, état courant, HDPI 200 % | [Résultats](browser-checks.json), [recette](run-browser.cjs) |
| Corrections et scopes Effect | 45 contrôles avec pilotes différés déclarés | [Résultats](correction-regression-checks.json) |
| Navigation et vues avancées | 60 contrôles, copies récupérables et tiroir | [Résultats](navigation-regression-checks.json) |
| Tauri/WebKit et worker Python réels | 40 contrôles ; source absente, fermeture de l’alerte, vérification explicite, dossier et reprise HDPI, plus pont et historique | [Résultats](native-checks.json), [recette](run-native.py), [pilote](native-ui.cjs) |
| Frontières Effect | 138 sources acceptées, 56 opérations couvertes | [Sources](boundary-checks.json), [opérations](operation-checks.json) |
| Installation propre et compilation native | Réussite, binaire et sources cohérents | [Journal](native-build.log), [reçu](native-receipt.json) |
| Formatage et diff | Réussite | [Journal](format-check.log), `git diff --check` |

Les captures [messages](messages-fixture.png), [fenêtre réduite à 200 %](messages-compact-200.png), [détails du calcul](results-details.png), [erreur native](native-error.png), [diagnostic natif développé](native-error-details.png) et [dossier natif](native-final.png) sont inspectées. Les [empreintes](implementation-sources.json) identifient les sources. Le [bundle](bundle-metrics.json) est mesuré sans promesse de gain de performances.

Le scénario natif utilise exclusivement un projet et des données d’application temporaires. Il retire la source corrigée, déclenche explicitement l’analyse, ferme l’alerte et vérifie que le blocage persiste. Une deuxième analyse explicite retrouve l’erreur ; la recette rétablit ensuite le fichier et clique **Vérifier le projet**. Les [requêtes](requests.json) montrent une lecture `open_project`, aucun rejeu d’application/undo/redo, aucun calcul ni export implicite. La quantité invalide remplace le statut prêt. La recette ferme et rouvre l’application pour retrouver HDPI 200 % et la source corrigée.

Le pilotage passe par l’inspecteur WebKit local du processus propriétaire, avec clics et touches DOM synthétiques. Le rendu, Tauri, Effect, Python et les fichiers sont réels ; les captures visent seulement sa fenêtre X11, après contrôle du PID. Cette recette ne qualifie pas la souris du système ni les dialogues natifs de fichiers. Les composants Chromium utilisent une démonstration ou des diagnostics injectés explicitement. Les régressions de navigation/corrections ont précédé l’ajout final du libellé de source héritée ; la suite frontend et la recette native incluent cet ajout.

Aucun solveur, fournisseur payant, workflow distant ou agent de revue indépendant n’a été lancé. La bibliothèque simplifiée reste U2.05 ; la recette utilisateur U2.06 et la matrice de plateformes Q7 restent distinctes de ces vérifications automatiques.
