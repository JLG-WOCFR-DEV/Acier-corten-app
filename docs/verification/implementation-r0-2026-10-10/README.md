# Lot R0 — fiabilisation, 10 octobre 2026

Les tâches R0.01–R0.08 sont vérifiées sur l’arbre de travail issu de `61b8fd2`. Aucun commit, installation système ou solveur supplémentaire n’a été lancé. Le [registre](../../product/ROADMAP_IA_EFFORT_2026-10-10.tasks.json) distingue ces huit tâches des 43 tâches encore planifiées. Effect TS et la refonte du parcours restent à implémenter.

## Corrections et reproductions

- **R0.01** : [inventaire des modifications antérieures](inventory.json), [versions](versions.json), audit du 9 octobre conservé avec ses empreintes. Fixtures raster alpha/EXIF/inversion et contours 3D proches ajoutés avant correction : [cinq échecs raster](raster-before.log) et [collision de cache](cache-before.log). Le défaut clavier était déjà reproduit sur ce même commit dans le [bilan précédent](../audit-app-2026-10-09/checks.json).
- **R0.02** : retrait du CLI shadcn, non utilisé par le code ou les commandes de construction. Sa seule ressource importée, le CSS de la sonde, est copiée intégralement avec sa licence MIT : [origine et empreinte](shadcn-css.json). Les composants locaux, Tailwind, Base UI et les tokens sont conservés. `source-map-js` passe de 1.2.1 à 1.2.2, sans mise à jour majeure forcée. [Audit avant](audit-before.json) : 7 paquets high ; [après](audit-after.json) : 0 avis. Installation propre `npm ci` dans le build natif. L’avis [source-map-js](https://github.com/advisories/GHSA-68fv-2mgg-jv7q) annonce le correctif 1.2.2 ; la chaîne [braces](https://github.com/advisories/GHSA-vfj7-8cjw-p6xm) est retirée avec le CLI. Ce résultat décrit le verrou contrôlé, pas une garantie générale de sécurité.
- **R0.03** : normalisation commune à l’aperçu et au vectoriseur : EXIF, alpha sur blanc, puis RGB. Le seuil et l’inversion restent dans le masque ; la miniature reste bornée et le fichier original est conservé octet pour octet. [Régressions raster et repère](raster-coordinate-after.log).
- **R0.04** : la dernière proposition soumise est identifiée par ses paramètres. Un changement de position ou de largeur autorise la proposition suivante ; deux Entrée identiques ou une flèche bloquée au bord ne la doublent pas. Huit contrôles du vrai composant en React StrictMode, avec callback enregistré : [recette](browser-checks.json). Aucun appel worker n’est simulé comme natif dans ce test.
- **R0.05** : clé de contenu exacte, incluant dimensions, épaisseur, contours, trous et limites des anneaux. Cache toujours borné à trois entrées, originals évincés libérés et copies indépendantes pour les appelants : [tests](cache-after.log). La différence 10 / 9,996 mm ne disparaît plus dans un arrondi ou un hash 32 bits.
- **R0.06** : le dessin annonce **X → · Y ↓, Repère du dessin**. Les données métier ne sont pas inversées pour changer le pictogramme. Un test sur une ouverture asymétrique relie le point SVG (20, 20) au point mécanique/DXF (20, 180), avec relecture du DXF. Le résultat 2D mécanique conserve Y vers le haut.
- **R0.07** : [reproduction sur l’App initial](interaction-before.json) : marqueur conservé après A → B ; largeur qui continue à évoluer après pointercancel et blur. La sélection est maintenant liée au projet, à la révision, au panneau et à l’observation effective du rapport courant. Elle est effacée définitivement après invalidation. Les écouteurs de redimensionnement sont libérés sur pointerup, pointercancel, blur, nouveau geste et démontage ; les événements d’un autre pointeur sont ignorés. [Huit contrôles](browser-checks.json) sur le véritable App avec snapshots synthétiques.

## Recette R0.08

| Contrôle | Preuve |
|---|---|
| Python hors mesh/docker/campaign : **955 réussis, 1 ignoré, 16 désélectionnés** | [Journal](python-tests.log) |
| Frontend Node : **254 réussis** | [Journal final](node-tests-final.log) |
| Rust : **10 réussis**, verrou Cargo respecté | [Journal](rust-tests.log) |
| React/navigateur : **48 contrôles**, aucune erreur de page | [Résultats](browser-checks.json) |
| Ruff : périmètre worker existant, plus raster et son nouveau test | [Journal bloquant](ruff.log) ; `ruff check src/oxypanel/raster.py tests/test_raster_preview.py` réussi |
| Prettier : liste explicite du dépôt | [Journal](format.log) |
| TypeScript/Vite, npm ci, Tauri custom-protocol | [Build natif](native-build.log) |
| Sources/binaire concordants | [Reçu vérifié](native-receipt.json) |
| Pont proposé → appliquer → annuler → rétablir dans la WebView native | [Quatre contrôles](native-checks.json), [journal](native-start-final.log), [capture](native-correction-final.png) |

Les annulations/restaurations publient de nouvelles révisions ; elles restaurent les géométries, pas les identifiants des révisions antérieures. Les fichiers WKT [avant](native-before.wkt), [appliqué](native-applied.wkt), [annulé](native-undone.wkt) et [rétabli](native-redone.wkt) proviennent du projet temporaire utilisé par l’interface native.

La première ouverture directe sans le réglage du lanceur produit une surface vide et des erreurs GBM ; son [journal](native-start.log) est conservé. La recette finale utilise le réglage déjà présent dans `scripts/start-desktop.sh`, `WEBKIT_DISABLE_DMABUF_RENDERER=1`, sous Linux x86_64/XWayland avec `GDK_SCALE=1`. La capture reflète la taille effectivement imposée par le compositeur (3834 × 2046 pixels), pas une fenêtre garantie de 1440 × 940.

Le focus AT-SPI des poignées réussit, mais les frappes synthétiques ne sont pas livrées de façon suffisamment régulière pour valider le clavier natif. Le parcours clavier est prouvé dans le composant React réel ; aucune recette clavier native exhaustive, Windows/macOS, campagne mécanique ou nouvelle conformité d’accessibilité n’est revendiquée. Cette limite reste attachée aux tâches et devra être reprise à la recette finale Q7.

Le build garde l’avertissement de chunk supérieur à 500 Ko ; les performances et le découpage des chunks appartiennent au lot Q7. Les modèles/efforts du registre restent des affectations planifiées : aucune commutation ni revue par un agent indépendant n’est prétendue réalisée.

## Reproduire

Les tests Node et Python sont inclus dans les commandes habituelles. Démarrer Vite avec `npm --prefix desktop run dev`, puis, depuis la racine du dépôt :

```sh
# Playwright doit être disponible ; le chemin peut désigner une installation externe.
ACIER_PLAYWRIGHT_MODULE=/chemin/vers/playwright node docs/verification/implementation-r0-2026-10-10/run-browser.cjs
```

[run-before.cjs](run-before.cjs) utilise les fichiers temporaires `.r0Original*` construits depuis `git show 61b8fd2:desktop/src/App.tsx`, avec le harnais `workbenchR0.fixture` ; ils doivent être créés avant son lancement et sont retirés en fin de recette. Le script natif conservé est une trace de la recette datée : il requiert le projet temporaire, les bibliothèques GI/AT-SPI du système et l’application identifiée, et n’est pas un test portable autonome.

Le [récapitulatif](checks.json) contient les preuves et limites. Prochaine tâche : **E1.01**, choix et prototype Effect, avant migration des contrats et transports.
