# U2.07 — Taille de l’interface et écrans 4K

Livraison vérifiée le 11 octobre 2026. Le sélecteur **HDPI** de l’en-tête propose **100, 125, 150, 175 et 200 %**. Il agrandit la police, les champs, les boutons et les panneaux. Le choix est conservé via le service de préférences Effect et retrouvé après fermeture. Un stockage refusé garde la taille choisie pendant la session et affiche un message court.

Les polices de l’interface utilisent des unités relatives. Les largeurs des panneaux et les seuils de disposition suivent le réglage : les fenêtres plus petites passent à une disposition empilée et aux paramètres en tiroir. L’en-tête peut passer sur plusieurs lignes sans comprimer le titre du projet. Les dimensions du dessin, les coordonnées des corrections et les unités d’export ne prennent jamais cette échelle comme entrée. Le réglage n’utilise pas le zoom du WebView.

| Vérification | Résultat | Preuve |
|---|---:|---|
| Suite frontend | 324 tests, dont 2 sur les valeurs de préférence et le viewport logique | [Journal](node-tests.log) |
| App réelle dans Chromium | 26 contrôles : 4K à 100/150/200 %, menu avancé, dossier, tiroir, Escape, rechargement et stockage refusé | [Résultats](browser-checks.json), [recette](run-browser.cjs) |
| Fenêtres réduites à 200 % | Pas de débordement horizontal à 900, 1024, 1280 et 1920 px ; titre lisible à 1280 px | [Capture](dossier-compact-200.png) |
| App Tauri et worker Python réels | 30 contrôles ; taille du texte, fermeture/reprise, copies, analyse et gestes de correction | [Résultats](native-checks.json), [recette](run-native.py) |
| Frontières Effect | 134 sources acceptées, 56 opérations couvertes | [Sources](boundary-checks.json), [opérations](operation-checks.json) |
| Installation propre et compilation native | Réussite, sources et binaire cohérents | [Journal](native-build.log), [reçu](native-receipt.json) |
| Formatage et diff | Réussite | [Journal](format-check.log), `git diff --check` |

Les captures [4K à 100 %](motif-4k-100.png), [150 %](motif-4k-150.png), [200 %](motif-4k-200.png), [dossier à 200 %](dossier-4k-200.png) et [native à 200 %](native-200.png) ont été inspectées. Les [empreintes des sources](implementation-sources.json) et le reçu identifient la version testée. Le [bundle](bundle-metrics.json) est mesuré sans annonce de gain de performance.

La recette native mesure les caractères affichés et la place disponible dans les champs, puis vérifie que changer de taille n’écrit pas dans le projet. À 200 %, la copie de largeur et la quantité sont conservées après réouverture. L’analyse reste unique après changement d’étape ; l’export reste désactivé pendant la tâche. Deux aperçus de pont restent temporaires ; le dernier est vérifié dans les pixels de la fenêtre, et le rapport enregistré revient après abandon. Les sources et le binaire sont vérifiés à la fin de cette recette. Le reçu de compilation seul ne certifie pas le parcours : les contrôles natifs lui sont joints.

Les [60 contrôles de navigation supplémentaires](journey-regression-checks.json) datent de l’intégration HDPI au réglage 100 %, avant le dernier ajustement CSS du titre. Les sources de cette reprise sont consignées dans [U2.02](../implementation-u2-2026-10-10/browser-rerun-sources.json). Les 26 contrôles HDPI et les 30 contrôles natifs portent sur la version finale.

La recette native porte sur Linux x86_64/XWayland, `GDK_SCALE=1`, avec données temporaires isolées et un délai de 0,7 s sur les lectures d’aperçu et d’analyse. Elle ne constitue pas une recette Windows/macOS ni celle des dialogues de fichiers du système. Aucun solveur, fournisseur payant, workflow CI distant ou agent de revue indépendant n’a été lancé. La simplification des outils, messages et bibliothèque continue en U2.03–U2.05.
