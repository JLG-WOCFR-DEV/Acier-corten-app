# Dossier matière et outillage de pliage — 4 octobre 2026

Dans **Géométrie → 3D → Pliage atelier**, ouvrir **Dossier matière et outillage**. Les champs sont initialement inconnus. Les références déclarées complètent la fiche texte Oxymax ; elles ne sont ni vérifiées automatiquement, ni utilisées comme paramètres constitutifs. Aucun calcul de pliage mécanique n’a été ajouté.

## Vérifications

| Contrôle | Résultat | Preuve |
| --- | --- | --- |
| Suites frontend complètes | 173 tests réussis, zéro échec ; 13 nouveaux tests du dossier | [journal](frontend-tests.log), [tests](../../../desktop/tests/bendingStudy.test.mjs) |
| Géométrie existante | Les 2 646 combinaisons du lot géométrique restent contrôlées | [tests](../../../desktop/tests/workshopBending.test.mjs) |
| Dossier inconnu/complet | Manques listés ; références complètes donnent « renseigné, à vérifier » ; qualification toujours `not_evaluated` | [tests](../../../desktop/tests/bendingStudy.test.mjs) |
| Séquence inverse | Données cycliques et essais de fissuration demandés séparément | [tests](../../../desktop/tests/bendingStudy.test.mjs), [recette](checks.json) |
| Limites sans source ou portée | Comparaison suspendue ; données manquantes explicites | [tests](../../../desktop/tests/bendingStudy.test.mjs), [recette](checks.json) |
| Minimum déclaré dépassé | Rayon cible 6 mm / minimum fictif 20 mm : incohérence après confirmation de la portée | [recette](checks.json) |
| Changement de cas | Confirmation retirée après changement de séquence, angle, nuance ou certificat ; jamais restaurée après réouverture | [recette](checks.json), [tests](../../../desktop/tests/bendingStudy.test.mjs) |
| Stockage par révision | Données restaurées ; panneau, dimensions et révision distincts isolés | [tests](../../../desktop/tests/bendingStudy.test.mjs), [recette](checks.json) |
| Stockage corrompu | Message explicite, formulaire utilisable et cache conservé à l’ouverture | [recette](checks.json) |
| Stockage indisponible | Valeur saisie maintenue en mémoire, ancien enregistrement préservé et échec de sauvegarde annoncé | [recette](checks.json) |
| Export texte | Références, incohérences, manques cycliques et portée inclus ; aperçu géométrique utilisable | [recette](checks.json) |
| Contraste | 91 textes/champs contrôlés dans chaque thème ; aucun échec détecté | [recette](checks.json) |
| Petit écran | 390 × 844 px ; formulaire sur une colonne et aucun débordement horizontal | [capture](study-mobile.png), [recette](checks.json) |
| Clavier | Escape ferme le dialogue et rend le focus au bouton d’ouverture | [recette](checks.json) |
| Construction native | TypeScript, Vite et Cargo réussis ; reçu cohérent avec 150 entrées source et le binaire | [journal](native-build.log), [recette](checks.json) |
| Démarrage natif | Fenêtre visible, worker `doctor` et `list_drafts` terminés | [journal](native-start.log), [recette](checks.json) |

Les données utilisées dans le formulaire et les minima sont fictifs, destinés à tester les refus et transitions de statut. [Capture du formulaire](study-desktop.png). Les clés de recette ont été supprimées ; le navigateur est revenu à l’app principale à 1280 × 800 px.

## Reproduction

```sh
npm --prefix desktop test
npm --prefix desktop run dev -- --port 5175
```

Ouvrir `/tests/workshopBending.fixture.html`, puis le panneau ajouré et son dossier. Remplir les références, saisir un minimum fictif, confirmer sa portée, modifier le cas et vérifier le retrait de la confirmation. Activer le repliage et vérifier les nouvelles données manquantes. Fermer/rouvrir : les données se restaurent, la portée reste à confirmer. Les réglages géométriques et la séquence ne sont pas persistés.

Pour le natif : `bash scripts/build-desktop.sh`, puis `bash scripts/start-desktop.sh`. Le lancement direct du binaire a échoué avec une erreur de protocole Wayland ; le lanceur du dépôt fonctionne sur cette machine avec `WEBKIT_DISABLE_DMABUF_RENDERER=1` et le backend Wayland hérité. La fenêtre native et le worker sont vérifiés ; la recette interactive du formulaire a été effectuée dans Chromium via le navigateur collaboratif T3. Le reçu conserve `native_ui_tested: false`.

## Limites

Les tests vérifient le comportement logiciel, la portée des déclarations et la conservation des données. Les distances axe/bord sont celles du rectangle de stock : elles ne qualifient pas l’aile utile ou le support des outils sur un motif découpé. Le rayon de poinçon est distinct du rayon intérieur visé. L’effort de presse, le retour élastique, la déformation permanente et la fissuration restent non calculés, même avec toutes les références renseignées. Aucun nouvel essai solveur ou essai matière réel n’a été effectué dans ce lot.

[Roadmap et données réelles restant à recueillir](../../product/ROADMAP_PLIAGE_ATELIER_2026-10-04.md).
