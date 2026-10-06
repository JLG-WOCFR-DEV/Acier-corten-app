# Transfert du dossier matière et outillage — 6 octobre 2026

Lot vérifié côté frontend, puis livré en natif lors de la reprise autorisée du 6 octobre. L’arrêt initial avait différé cette dernière étape.

## Parcours

Dans **Pliage atelier → Dossier matière et outillage → Sauvegarder ou reprendre le dossier**, exporter les références et la courbe éventuelle en JSON. Choisir un fichier prépare un aperçu et une comparaison des 16 informations ; seule l’action **Remplacer le dossier courant** applique les valeurs, champs vides et courbe compris. Annuler conserve le dossier courant.

Le format strict `BendingStudyTransfer` v1 inclut les dimensions en mm et un dossier complet. Largeur, hauteur et épaisseur doivent correspondre exactement au panneau courant ; identité du projet et numéro du panneau ne bloquent pas la reprise ailleurs. Le fichier ne contient ni géométrie, ni réglages du pli, ni résultats mécaniques, ni chemin local. La portée des limites est toujours remise à zéro. Les références restent déclarées, non vérifiées.

Le plafond de 100 000 octets s’applique à la lecture et à l’export, avec contrôle UTF-8. Champs inconnus/absents, versions et unités inattendues, valeurs non finies et clés JSON dupliquées sont refusés. La courbe conserve son format, ses unités et sa provenance synthétique/externe. Aucun verdict de faisabilité n’est importé.

Une modification pendant la lecture ou après l’aperçu invalide le remplacement. Nouvelle sélection, annulation ou fermeture rendent les lectures précédentes inopérantes. Le remplacement complet annule aussi une lecture de courbe commencée dans l’ancien dossier et remet le banc indépendant à son état initial. La persistance locale et ses éventuelles erreurs restent gérées par le formulaire existant.

## Vérification

- **236 tests frontend**, zéro échec, dont 11 nouveaux tests de format et de compatibilité.
- **65 contrôles navigateur** dans le véritable formulaire React : 17 sur le transfert, 40 de régression du banc, 8 d’import de courbes. Données synthétiques, stockage scoped sauvegardé/restauré dans `finally`, lectures retardées et téléchargements interceptés pour la recette.
- Bureau sombre 1280 × 800 et mobile clair 390 × 844 : 73 éléments textuels et 3 icônes contrôlés par thème, zéro défaut de contraste final, aucun débordement horizontal du dialogue. Le texte atténué sur le fond `muted` clair mesurait 4,35 ; il utilise désormais `foreground` dans l’aperçu.
- Compilation TypeScript/Vite finale réussie ; avertissement de taille du bundle 3D existant. Aucun calcul de panneau ni campagne Python/solveur exécuté pour ce changement frontend.
- Recette réalisée dans le navigateur collaboratif T3. Les captures ci-dessous ont été relues. Pas de recette native WebKit pour ce lot : arrêt demandé avant la reconstruction native.

[Résultats détaillés](checks.json), [tests frontend](frontend-tests.log), [construction frontend](frontend-build.log).

![Aperçu avant remplacement, bureau sombre](01-preview-dark-desktop.png)

![Comparaison des valeurs, mobile clair](02-comparison-light-mobile.png)

## Reproduire

```sh
npm --prefix desktop test
npm --prefix desktop run build
npm --prefix desktop run dev -- --port 5175
```

Ouvrir `http://localhost:5175/tests/workshopBending.fixture.html`, puis exécuter dans la console :

```js
await (await import('/tests/bendingStudyTransfer.browser.mjs')).exerciseStudyTransfers()
await (await import('/tests/sectionBending.browser.mjs')).exerciseSectionBendingBench()
await (await import('/tests/materialCurve.browser.mjs')).exerciseMaterialCurveImports()
```

À la reprise : `bash scripts/build-desktop.sh`, puis `bash scripts/start-desktop.sh` et recette native du transfert. La compilation frontend seule ne remplace pas le binaire actuellement installé ou lancé.

## Reprise native — C0.03

Binaire reconstruit avec le script officiel, reçu vérifié (160 entrées), worker `doctor`/`list_drafts` et lancement réussis. Recette Tauri/WebKitGTK Linux x86_64 sur un panneau synthétique 200 × 300 × 3 mm : téléchargement JSON avec courbe, aperçu sans mutation, remplacement explicite des références, réouverture du dialogue et conservation locale. Un fichier de 4 mm désactive le remplacement ; annuler conserve le dossier. Les essais utilisent AT-SPI et le sélecteur GTK sous X11, sans changer la configuration d’accessibilité du bureau. macOS, Windows et Linux ARM restent non testés. [Preuves natives](../baseline-2026-10-06/native-checks.json) et [reçu](../baseline-2026-10-06/native-receipt.json).
