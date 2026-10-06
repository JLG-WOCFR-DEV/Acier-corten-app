# Rendu des matériaux — 2 octobre 2026

Le panneau affiche désormais des finitions indicatives sélectionnables : Corten brut, patine naissante et développée ; inox brossé et poli ; aluminium satiné ; acier brut et galvanisé ; peinture anthracite mate. Le parcours est **3D → Apparence du matériau** ; sur un calcul, choisir **Affichage → Métal**.

L’éclairage utilise un environnement de studio calculé localement avec PMREM, une lumière directionnelle, les ombres PCF et le tone mapping ACES. Les faces ont des cartes procédurales de couleur, rugosité et normales. Leur échelle est exprimée en millimètres, avec coordonnées ancrées à la géométrie non déformée. Les tangentes explicites stabilisent les reflets anisotropes sur les petits triangles ; le défaut de reflets ponctuels observé sur l’inox a été reproduit et corrigé. Les chants utilisent un matériau distinct. L’environnement, les textures, les géométries et la carte d’ombres sont libérés à la fermeture.

Studio et Jardin sont deux présentations. Le jardin utilise un sol et une végétation stylisée, sans cadre ni fixations. Le PNG annoté indique dimensions, épaisseur, masse, finition et portée indicative. La capture de géométrie et l’affichage Métal ne présentent pas de légende de contraintes.

Les préférences sont locales (`oxypanel.material-appearance.v1`), séparées des propriétés physiques. Les cartes scientifiques sont rendues sans tone mapping ; les réglages de finition y sont désactivés. Ces modifications ne changent pas les SVG/DXF, la densité, la nuance saisie ou les résultats mécaniques.

## Vérifications

| Vérification | Résultat | Preuve |
| --- | --- | --- |
| Tests frontend | 152 réussis, aucun échec ; dont 6 tests de textures, tangentes, invariance et libération des ressources | [journal](frontend-tests.log) |
| Python hors mesh/docker/campaign | 927 réussis, 1 ignoré, 16 désélectionnés | [journal](python-tests.log) |
| Construction Tauri avec interface embarquée | TypeScript, Vite et Cargo réussis ; reçu comparé aux sources et au binaire | [journal](native-build.log), [résumé](checks.json) |
| Arbre ajouré réel du workflow SVG | Corten et inox inspectés ; ajours et chants conservés ; 0,5993 kg et 3 mm inchangés | [inox](inox-brushed.jpg), [ambiance](garden.jpg) |
| Capture PNG | Export intercepté en mémoire : PNG annoté, nom de fichier géométrie sans calcul | [résumé](checks.json) |
| Contraste du texte | 95 éléments en clair et sombre sans défaut détecté ; 172 sur la vue de contraintes sombre | [résumé](checks.json) |
| Largeur 390 px | Pas de débordement horizontal ; panneau de finition et contrôles visibles, 95 éléments sans défaut détecté | [résumé](checks.json) |
| Résultats mécaniques | Palette et légende conservées ; finitions désactivées, activables en Métal, retour aux contraintes vérifié | [carte](stress.jpg) |
| Projet de test | Empreintes du projet, SVG, DXF, WKT et rapport inchangées | [résumé](checks.json) |
| Démarrage natif | Fenêtre visible ; opérations worker `doctor` et `list_drafts` terminées | [journal](native-start.log), [résumé](checks.json) |

Le navigateur collaboratif a fourni les contrôles DOM et les captures de canvas. Ses commandes de capture de page et de redimensionnement ont échoué ; le petit écran a été contrôlé dans un iframe de même origine, avec un viewport réel de 390 × 844 px. Les images jointes sont des réductions du canvas pour inspection visuelle, pas les exports PNG annotés. Le reçu de compilation conserve `native_ui_tested: false` : démarrage natif vérifié, parcours graphique complet contrôlé dans Chromium, pas dans WebKit/Tauri. Aucun nouveau calcul de solveur n’a été lancé pour ce lot.

## Matières Oxymax et limites

Oxymax mentionne les **brise-vue et claustras**, avec inox, aluminium et acier standard jusqu’au Corten, sur sa [page agencement et décoration](https://www.oxymax.fr/clients/agenceur-mobilier-urbain-decoration/). Sa [page découpe laser](https://www.oxymax.fr/nos-services/decoupe-laser/) cite notamment inox 304L/316L, aluminium AG3/AG4 et plusieurs nuances d’acier. Sources consultées le 2 octobre 2026.

Les finitions proposées dans l’aperçu ne constituent pas un catalogue confirmé du fournisseur : brossage, polissage, galvanisation ou peinture doivent être précisés au devis. Les textures sont générées, non mesurées sur des échantillons ; la patine réelle dépend du matériau, de l’exposition et du temps. Le rendu n’est pas une simulation de corrosion ni une validation de fabrication ou de résistance. Les règles laser du profil atelier restent à confirmer avec Oxymax.
