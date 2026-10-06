# Vérifications locales — parcours atelier du 2 octobre 2026

Les trois lots de la [roadmap](../../product/ROADMAP_ATELIER_2026-10-02.md) sont livrés et vérifiés dans les limites ci-dessous.

| Vérification | Résultat | Preuve |
|---|---|---|
| Suite Python hors mesh/docker/campaign | 927 réussis, 1 ignoré, 16 désélectionnés | [journal](python-tests.log) |
| Suite frontend | 146 réussis, aucun échec | [journal](frontend-tests.log) |
| Tests dossier atelier et reprise | 28 réussis, compris dans les 927 | [journal](targeted-tests.log) |
| Construction TypeScript, Vite et Tauri custom-protocol | Réussie ; reçu du binaire vérifié | [journal](native-build.log) |
| Lancement natif | Nouvelle fenêtre visible, doctor et bibliothèque chargés | [journal worker](native-launch.log) |
| Parcours d’interface | Brouillon restauré, ponts groupés, calques, application, ZIP quantité 4, reprise du SVG corrigé | [mesures](browser-checks.json) |
| Contrastes | Aucun échec sur les textes visibles examinés, clair/sombre, 1440 × 960 et 390 × 844 | [mesures](browser-checks.json) |
| Débordement horizontal | Aucun sur les écrans étroits examinés | [mesures](browser-checks.json) |
| Diff | `git diff --check` réussi | Contrôle local |

## Portée des preuves

Les interactions ont utilisé le navigateur collaboratif et un transport Tauri simulé vers le véritable `desktop_worker.dispatch`, dans une bibliothèque temporaire. L’archive obtenue a été relue indépendamment avec `inspect_package` : huit fichiers inventoriés, quantité quatre, révision appliquée. Le stockage brouillon et le thème d’origine du navigateur ont été restaurés, les mocks retirés et l’adaptateur temporaire arrêté.

La fenêtre native a été construite puis lancée séparément ; son lancement et ses réponses doctor/list_drafts sont vérifiés. Ce compte rendu ne prétend pas à une recette manuelle exhaustive de toutes les actions dans WebKit natif. Les fenêtres précédemment ouvertes ont été conservées.

Les campagnes Docker et de maillage sont exclues de cette vérification. Aucun calcul mécanique n’est nécessaire aux fonctions de cette tranche. La construction conserve l’avertissement Vite existant sur la taille du module 3D. Les règles atelier gardent leurs statuts et provenances ; aucune conformité fournisseur ou résistance mécanique n’est déduite de l’archive.
