# Recette du pliage atelier — 4 octobre 2026

Le parcours **Géométrie → 3D → Pliage atelier** est livré pour un pli droit prescrit. La vue est distincte des calculs mécaniques et de leur amplification. Les réglages ne modifient pas les fichiers SVG/DXF, les propriétés physiques ou l’historique de calcul.

## Vérifications

| Contrôle | Résultat | Preuve |
| --- | --- | --- |
| Suites frontend complètes | 160 tests réussis, dont 8 de pliage | [journal](frontend-tests.log) |
| Matrice géométrique | 2 646 combinaisons : 3 épaisseurs × 2 directions × 7 angles × 3 rayons × 3 cas d’ajours × 7 étapes | [tests](../../../desktop/tests/workshopBending.test.mjs) |
| Géométrie | Continuité aux tangences, rayons intérieur/extérieur, épaisseur, surface à plat et ajours conservés ; UV stables et normales/tangentes unitaires | [tests](../../../desktop/tests/workshopBending.test.mjs) |
| Bords et cadrage | Cas valides proches des deux bords ; enveloppe contenant les étapes intermédiaires | [tests](../../../desktop/tests/workshopBending.test.mjs), [petit écran](mobile.png) |
| Tests mécaniques ciblés existants | 47 réussis, 1 Docker désélectionné | [journal](python-tests.log) |
| Construction native | TypeScript, Vite, Cargo, reçu de construction comparé aux sources et au binaire | [journal](native-build.log), [résumé](checks.json) |
| Panneau ajouré dans le navigateur | Pli à 90° visible, ajour conservé et alerte atelier ; largeur 390 px sans débordement | [vue](folded.png), [petit écran](mobile.png) |
| Contraste | Aucun échec détecté en clair/sombre sur les textes et champs contrôlés | [résumé](checks.json) |
| Saisie invalide | Rayon nul : message, canvas retiré et exports désactivés | [résumé](checks.json) |
| Séquence | Étapes prescrites, lecture/pause, retour à plat et repliage | [résumé](checks.json) |
| Export | Fiche texte avec paramètres, avertissement d’ajour, portée et demande de faisabilité ; aucun programme machine | [résumé](checks.json) |
| Pannes graphiques | Contexte perdu et WebGL absent : erreur locale, paramètres et export disponibles ; fermeture/réouverture | [résumé](checks.json) |
| Clavier | Escape ferme le dialogue et rend le focus au bouton d’ouverture | [résumé](checks.json) |
| Démarrage Tauri | Fenêtre visible, worker `doctor` et `list_drafts` terminés | [journal](native-start.log), [résumé](checks.json) |

Le défaut de cadrage après dépliage/redimensionnement a été observé puis corrigé. La caméra utilise une enveloppe de toute la séquence et adapte sa distance à la fenêtre. Les captures finales montrent le panneau entier.

## Reproduire la recette navigateur

```sh
npm --prefix desktop run dev -- --port 5175
```

Ouvrir `/tests/workshopBending.fixture.html` : composant réel, panneau synthétique 200 × 300 × 3 mm avec un ajour traversant le pli ; aucun fichier utilisateur. Tester angle/rayon/position, directions, séquence, fiche et thèmes. La case « Simuler WebGL indisponible » est limitée à cette recette. Un contexte perdu peut être provoqué avec l’extension WebGL `WEBGL_lose_context` du canvas, puis le dialogue fermé et rouvert.

Le parcours intégré a également été contrôlé sur le projet de démonstration en lecture seule : ouverture depuis la vue de géométrie, réglage invalide et fermeture clavier. Les préférences de navigateur initiales ont été restaurées. Les snapshots, interactions et redimensionnements proviennent du navigateur collaboratif T3.

## Portée

Ces preuves établissent le comportement logiciel et des invariants de l’aperçu géométrique. Elles ne valident pas une réponse mécanique réelle de Corten/inox/alu, l’effort de presse, les contraintes du pli, le retour élastique ou le risque de rupture. Les tests mécaniques ciblés relisent les références et refus existants ; aucun nouveau solveur n’a été lancé. La recette graphique s’est déroulée dans Chromium ; le démarrage natif est contrôlé, sans recette graphique complète WebKit/Tauri. Le reçu conserve `native_ui_tested: false`.

[Matrice de capacités et suite de validation mécanique](../../product/ROADMAP_PLIAGE_ATELIER_2026-10-04.md).
