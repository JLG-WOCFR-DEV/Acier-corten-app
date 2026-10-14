# U2.01–U2.02 — Trois étapes métier et saisies conservées

Recette terminée le 11 octobre 2026. Le [contrat UX](../../product/PARCOURS_TROIS_ETAPES_2026-10-10.md) définit Motif, Découpe et Dossier atelier, leurs états et leurs transitions. La navigation de l’application utilise maintenant ces trois étapes, avec une action principale dans l’en-tête. Mécanique, Résultats et Épaisseurs restent dans Avancé ; le profil atelier conserve l’accès au pliage.

Motif présente les dimensions et les réglages d’image. Découpe présente les corrections et les exports SVG/DXF. Dossier atelier présente la quantité, le contrôle des panneaux, le profil atelier et l’action d’export ZIP existante. Les revues persistées sont explicitement indisponibles, jusqu’au lot A4. La navigation n’enregistre aucune approbation et ne transmet aucun dossier.

Une copie modifiée reste partagée entre les écrans. Sa récupération existante est vérifiée après fermeture et réouverture. La quantité a maintenant sa copie locale par projet, via le service de préférences Effect : les valeurs incomplètes restent corrigeables, une copie incompatible est conservée et une autre fenêtre ne peut pas être écrasée silencieusement. Un refus de stockage conserve la saisie à l’écran avec un message.

La recette a aussi révélé un défaut de précision du parseur JSON natif. Le test témoin échoue avant correction : une coordonnée peut changer d’une unité du dernier bit. `serde_json` utilise désormais `float_roundtrip` ; le test passe, sans affaiblir les contrôles exacts des aperçus.

| Vérification | Résultat | Preuve |
|---|---:|---|
| Suite frontend | 322 tests, dont 8 tests de contrat et de copies du dossier | [Journal](node-tests.log) |
| Transport Rust | 20 tests ; précision JSON corrigée | [Journal](rust-tests.log), [témoin avant correction](decimal-before.log) |
| Ancien projet de démonstration et outils avancés | 35 contrôles navigateur | [Résultats](browser-checks.json) |
| Navigation, saisies, reprise, clavier et fenêtre étroite | 25 contrôles navigateur | [Résultats](browser-checks.json), [recette](run-navigation.cjs) |
| Application native et worker réels | 20 contrôles | [Résultats](native-checks.json), [recette](run-native.py) |
| Frontières Effect | 132 sources acceptées, 56 opérations couvertes | [Sources](boundary-checks.json), [opérations](operation-checks.json) |
| Lecture avec le vrai worker | 6 requêtes, données identiques et abonnement libéré | [Résultat](real-worker.json) |
| Installation propre et compilation native | Réussite | [Journal](native-build.log), [reçu](native-receipt.json) |
| Formatage et diff | Réussite | [Journal](format-check.log) et `git diff --check` |

La recette native édite la largeur, change d’étape, ferme l’application puis récupère explicitement la copie sans l’appliquer. La quantité est aussi retrouvée. Une analyse réelle continue après navigation et n’est envoyée qu’une fois ; l’export reste désactivé pendant la tâche. Deux aperçus restent temporaires, le dernier pont est vérifié dans les pixels de la fenêtre native, puis le rapport d’origine revient après abandon. Le projet et les données d’application sont isolés et supprimés à la fermeture.

Les [captures Motif](motif.png), [Découpe](cutting.png) et [Dossier](dossier.png) ont été inspectées. Les [empreintes](implementation-sources.json) et le reçu natif identifient l’implémentation testée. Le [bundle](bundle-metrics.json) est mesuré sans annonce de gain.

Cette livraison construit la navigation ; la barre d’outils compacte, les messages courts et la bibliothèque simplifiée restent U2.03–U2.05. Les revues enregistrées et le nouveau dossier gelé restent A4/D5. La recette navigateur utilise une base de copie synthétique pour la reprise ; la recette native utilise les vraies copies locales et le vrai fichier de récupération Python. Elle ne parcourt pas les dialogues d’import ou d’export du système. Aucun solveur ni fournisseur payant n’a été lancé. Le workflow CI distant et une revue indépendante par agent ne sont pas déclarés.

Les captures et les 60 contrôles navigateur ont été réexécutés lors de l’intégration HDPI, au réglage standard de 100 % ; leurs [sources](browser-rerun-sources.json) sont distinctes du reçu natif U2.02 antérieur. La validation du réglage HDPI relève de U2.07.
