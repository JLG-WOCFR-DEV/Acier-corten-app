# I3.02 — Cadrage visuel, marges vides et format adapté

Livraison du 11 octobre 2026. Dans **Motif**, une image PNG/JPEG lisible propose **Cadrer l’image**. Trois choix avec icônes : **Recadrer**, **Marges vides**, **Adapter le format**. L’aperçu permet déplacement à la souris et aux flèches, zoom ou marge selon le mode ; les positions chiffrées sont repliées. Le format en mm et les intervalles des panneaux restent visibles. Les contrôles suivent la taille de texte HDPI.

![Cadrage avec trois panneaux](01-crop.jpg)

Cette capture montre le vrai composant React dans une page de recette : données du vrai dispatcher, application simulée dans le navigateur. Elle ne représente pas une session humaine ni une recette des dialogues natifs.

**Recadrer** utilise une seule échelle, avec position et zoom bornés ; le cadre indique la partie conservée et annonce les pixels retirés. **Marges vides** conserve l’image entière à une seule échelle, avec des marges minimales explicites ; aucun métal n’est ajouté. **Adapter le format** garde la largeur choisie et affiche la hauteur issue du ratio de l’image avant application. Les DPI du fichier ne donnent aucune dimension physique. L’adaptation concerne la composition entière : `nombre × largeur/panneau + intervalles`, jamais un ratio inventé pour chaque panneau.

L’original, son orientation EXIF et ses octets restent conservés. Aucun mode ne rééchantillonne le raster ni ne remplace le fichier source. Le réglage est enregistré avec son empreinte d’entrée ; la transformation uniforme et son inverse, les bounds source, la fenêtre visible, le retrait éventuel et la reprise depuis l’entrée sont figés dans le contrat d’import. L’inverse géométrique ne prétend pas retrouver les pixels retirés : l’entrée entière reste disponible pour un autre cadrage. Les pertes de composition alpha/vectorisation restent déclarées par le contrat I3.01.

**Appliquer et vérifier** enregistre explicitement le cadrage puis demande une nouvelle analyse de tous les panneaux. Entre les deux, le contrat précédent est périmé et aucun dossier issu de cette géométrie ne peut être exporté. Si l’analyse échoue, le réglage enregistré reste à examiner et la géométrie ne devient pas acceptée. Source et timestamp sont contrôlés avant écriture ; un contexte devenu ancien est refusé sans remplacer le cadrage d’un autre processus. Le message de conflit laisse Détails replié et désactive la réapplication de cette copie. Les saisies incomplètes et l’état occupé bloquent également l’application.

Une correction produit ensuite un SVG déjà exprimé en mm : le cadrage de l’image ne lui est pas réappliqué. Undo vers l’image retrouve ce cadrage ; redo vers le SVG utilise ses coordonnées physiques. Le réglage et les pièces vérifiées survivent à sauvegarde/restauration. Les anciennes révisions sans cadrage restent lisibles.

La nouvelle opération **`set_import_framing`** passe par le transport Effect existant, avec demandes et réponses décodées. Le contrat vérifie limites, source, placement, inverse, échelle, fenêtre visible et état courant ; les rapports anciens restent compatibles. La bibliothèque ne crée aucun service parallèle. Les messages de valeurs incomplètes et de proportions ont été raccourcis ; l’ancien avertissement de 0,5 % est aligné sur le lecteur uniforme strict.

| Vérification | Résultat | Preuve |
|---|---:|---|
| Suite Python hors solveurs, maillage et campagnes | 1 044 réussis, 1 ignoré, 16 désélectionnés | [Journal](python-tests.log) |
| Cadrage Python | 20 cas : crop/pad/adapt, PNG alpha et JPEG EXIF, trois panneaux, inverse, source inchangée, conflits, réglages refusés, sauvegarde et undo/redo | [Journal](framing-tests.log), [tests](../../../tests/test_import_framing.py) |
| Suite frontend finale | 349 réussis | [Journal](node-tests.log) |
| Contrats et coordonnées du cadrage | 14 snapshots/demandes du vrai dispatcher, 11 réponses incohérentes et 6 demandes invalides refusées, coordonnées d’aperçu identiques au moteur | [Journal](framing-effect-tests.log), [fixture](../../../desktop/tests/importFraming.fixture.py), [tests](../../../desktop/tests/importFraming.test.mjs) |
| Inventaire Effect | 57 opérations ; corpus étendu à 51 opérations réellement exécutées sans solveur | [Opérations](operation-checks.json), [tests](../../../desktop/tests/workerContracts.test.mjs) |
| Recette visuelle navigateur | 10 contrôles, 9 captures, mouvement souris/clavier, contexte refusé, saisie vide, focus, 4K et fenêtre compacte à 200 % | [Résultats](browser-checks.json), [captures](capture-manifest.json) |
| Vrai worker JSON et fichiers | 11 assertions, trois panneaux analysés, quantité 2, archive relue, adaptation choisie dans le navigateur réutilisée avec l’identité du projet de recette | [Résultats](backend-checks.json), [script](run-worker.py), [journal](backend-run.log), [requêtes](backend-requests.json) |
| Transport Effect et processus réel | 3 lectures directes et 3 via Effect identiques, souscription libérée | [Résultats](effect-real-worker.json), [journal](effect-real-worker.log) |
| Frontières | 142 sources, aucune violation | [Résultats](boundary-checks.json) |
| Build natif propre | TypeScript, Vite et Rust réussis, reçu vérifié avec les sources finales | [Journal](native-build.log), [reçu](native-receipt.json) |
| Format, lint et diff | Réussite | [Format](format-check.log), [lint](lint.log), [nouveau périmètre](new-source-lint.log), [diff](diff-check.log) |

Les captures [marges](02-pad.jpg), [format adapté](03-adapt.jpg), [4K à 200 %](04-4k-200.jpg), [fenêtre compacte](05-compact-200.jpg), [saisie incomplète](06-incomplete.jpg), [conflit](07-conflict.jpg), [action occupée](08-busy.jpg) et [commandes atteignables après défilement](09-compact-footer.jpg) distinguent les états. La recette a corrigé le centrage de la fenêtre, le contraste du mode au survol et le retour du focus après le nettoyage StrictMode. La taille de texte de la fixture agit sur la racine CSS : compatibilité du composant vérifiée ; la persistance native du réglage HDPI relève de la preuve U2.07 déjà livrée.

Le [dossier réel de trois panneaux](exports/dossier-trois-panneaux.zip), son [manifest](package-manifest.json) et le [contrat adapté](framed-source-import.json) permettent de relire cette preuve. Le dossier est destiné à la revue/devis ; il ne donne aucune autorisation de fabrication. Les identités de projet et timestamp de la fixture navigateur sont remplacés par ceux du projet temporaire du worker ; les paramètres et dimensions choisis sont conservés exactement.

Le build garde l’avertissement connu sur la taille des chunks frontend. Aucun gain de performance mesuré, solveur, fournisseur, workflow distant, agent indépendant ou interaction UI native lancé. Le reçu reste `native_ui_tested: false`. Les [empreintes d’implémentation](implementation-sources.json) et le [contrôle final](completion-checks.json) identifient cette livraison. La session humaine U2.06 reste différée à la demande de l’utilisateur ; les jalons la requièrent toujours.

Le cadrage assisté concerne ici PNG/JPEG. La normalisation manuelle des SVG reste I3.06, le nettoyage physique I3.03 et les aperçus source/masque/contours liés aux versions I3.05. L’aperçu du cadrage affiche les pixels source orientés ; il ne remplace pas la vectorisation ni les contrôles après application.
