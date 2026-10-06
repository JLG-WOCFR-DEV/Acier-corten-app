# Roadmap professionnelle issue de l’audit — 25 septembre 2026

**27 septembre — PRO97 :** [relecture de tous les nœuds communs](../implementation/PRO97_COMMON_NODAL_FIELDS.md), sans nouveau solveur. Le résidu reste à 1,649 % sur 7 565 positions communes ; six/huit couches à 0,6833 % sur 3 857 positions. 41 tests réussis, 34 574 lignes CSV relues et figure inspectée. Refus spatial conservé, aucune convergence globale ni qualification ajoutée ; installation PRO96 inchangée.

**27 septembre — PRO96 :** [profil atelier sourcé](../implementation/PRO96_WORKSHOP_PROFILE.md). Formulaire, dix rubriques, provenance et confirmation déclarée, récupération locale, historique et export versionné ; anciens dossiers lisibles. 48 tests Python et 85 frontend, construction Linux et sauvegarde/restauration installée vérifiées. `release-04b24efc20e04cb8`, 87 fichiers worker. Données fictives uniquement ; règles métier et recette native restantes.

**État courant au 27 septembre : [synthèse de livraison et travaux restants](../archive/ETAT_LIVRAISON.md).** Les sections datées ci-dessous conservent l’historique ; leurs anciennes limites ne remplacent pas les preuves plus récentes.

**27 septembre — PRO94 :** [complétude des dossiers de revue](../implementation/PRO94_REVIEW_COMPLETENESS.md). Documents liés et dépendances exigés dans l’inventaire ; mentions de qualification non prises en charge refusées. Huit défauts reproduits, 28 tests réussis (2 Docker désélectionnés). Linux `release-ad442a4f09f94a6b`, export réel déplacé et relu ; profil manquant refusé, 81 fichiers source inchangés. Aucun solveur lancé ; recette Tauri restante.

**27 septembre — PRO93 :** [sondes 3D et coupes](../implementation/PRO93_VISIBLE_PROBES.md). Face masquée exclue de la sélection, clic sans ancien survol, gestes annulés et effacement explicite. 83 tests frontend et construction Linux réussis ; `release-eee992e487434fc7`, 86 fichiers worker et diagnostic installé vérifiés. Recette GPU ouverte : WebGL indisponible dans le navigateur de contrôle. Aucun nouveau calcul mécanique.

**27 septembre — PRO92 :** [sensibilité au découpage de l’épaisseur](../implementation/PRO92_THICKNESS_DIAGNOSTIC.md). Un calcul de 2 592 éléments, huit couches contre six : écart résiduel 0,683 %, sous charge 0,0495 %. 89 tests réussis, bruts et bilans relus, 853,90 s sous le plafond de 900 s. Diagnostic favorable sur cette paire seulement ; convergence globale et qualification non établies, refus PRO88 conservé. Interface Linux inchangée.

**27 septembre — PRO91 :** [reprise des mises à jour interrompues](../implementation/PRO91_RELEASE_INTERRUPTION.md). Défaut de perte du retour précédent reproduit et corrigé ; journal de bascule, reprise explicite et refus des états incohérents. 42 tests Python réussis (1 ignoré), dont arrêts réels de processus sur préfixes synthétiques. Linux `release-94db0bdbc4cf475c`, 85 fichiers worker vérifiés ; CLI installé contrôlé et 81 fichiers de projet inchangés.

**27 septembre — PRO90 :** [versions réellement utilisées](../implementation/PRO90_RUNTIME_IDENTITY.md). Identité indépendante de l’interface et du worker, alerte en cas de mélange d’installations, vérification des fichiers installés. 27 tests Python réussis (1 ignoré), 80 frontend et 5 Rust ; Linux `release-d9cb19e584754f02`, 85 fichiers worker vérifiés. Diagnostic installé réussi ; recette graphique Tauri restante.

**27 septembre — PRO89 :** [navigation clavier et sélections accessibles](../implementation/PRO89_KEYBOARD_ACCESSIBILITY.md). Palette avec option active annoncée dans l’arbre d’accessibilité, commandes refusées préservées, retour du focus et défilement maintenu après redimensionnement. 78 tests frontend ; Linux `release-de4da467424f4946`, 84 fichiers worker vérifiés. Recette navigateur 1280/320 px ; lecteur d’écran réel, zoom 200 % et parcours Tauri restent ouverts.

**27 septembre — PRO88 :** [raffinement du résidu au pas 0,025](../implementation/PRO88_SPATIAL_FOLLOWUP.md). Deux calculs complets, 1 536 puis 1 944 éléments, 93 tests ciblés réussis. Variation chargée 0,124 %, résiduelle 1,649 % : critère de 1 % non satisfait, statut `not_converged`. Surfaces chargée/déchargée conservées, aucune validation globale ou intégration UI anticipée ; installation PRO87 inchangée.

**27 septembre — PRO87 :** [export autonome des comparaisons historiques](../implementation/PRO87_COMPARISON_EXPORT.md). Rapport HTML, CSV/JSON, géométries et preuves des calculs ; relecture vérifiée après déplacement. 31 tests Python réussis, 1 ignoré, 78 frontend ; Linux `release-9a4fce46a9f64851`, 83 fichiers worker vérifiés. 163 fichiers sources inchangés ; rapport vérifié à 1280 et 320 px. Clic d’export dans Tauri restant à recetter.

**27 septembre — PRO86 :** [comparaison des résultats entre projets](../implementation/PRO86_PROJECT_RESULTS.md). Sélection explicite des calculs historiques, tableaux et vues 3D communes pour contextes compatibles ; preuves modifiées ou cas incompatibles refusés. 20 tests Python ciblés, 78 frontend ; worker installé vérifié sur deux champs réels, 163 fichiers inchangés. Linux `release-6a61b4a15f1146de`, 82 fichiers worker vérifiés ; recette graphique native et export de cette comparaison restent ouverts.

**26 septembre — PRO85 :** [comparaison des réglages de projets](../implementation/PRO85_PROJECT_COMPARISON.md). Identification des variantes, sélection de deux projets, différences avec unités et actualisation ; aucune assimilation à une comparaison des résultats mécaniques. 19 tests Python ciblés, 78 frontend et protocole installé réussis. Linux `release-063e660bd0e04fc8`, 81 fichiers worker vérifiés ; recette graphique native restante.

**26 septembre — PRO84 :** [variantes indépendantes de projet](../implementation/PRO84_PROJECT_VARIANTS.md). Copie complète nommée dans la bibliothèque, historique conservé et résultats anciens après changement de configuration. 30 tests Python ciblés, 78 frontend ; protocole installé sur deux calculs existants réussi, 80 fichiers originaux inchangés. Linux installé en `release-396e4bef7b8443a1`, 81 fichiers worker vérifiés. Recette graphique native restante.

**26 septembre — PRO83 :** [récupération après panne 3D](../implementation/PRO83_VIEW3D_RECOVERY.md) vérifiée dans le navigateur : interface préservée, retour 2D, commandes de zoom accessibles à 320 px.

PRO-4.3 / PRO-1.6 — [diagnostic des capacités corrigé après audit](../implementation/PRO80_CAPABILITIES_AUDIT_2026-09-25.md) : un outil non interrogé ne devient plus « indisponible » ; limite navigateur, chargement, résultats partiels et causes distincts. 75 tests frontend et construction Tauri réussis ; version locale `release-7af5fcf0aa154df6`, 80 fichiers worker vérifiés. Recette native et zoom 200 % toujours ouverts.

PRO-6.4-A — [surface solide préparée pour la 3D](../implementation/PRO79_SOLID_SURFACE_2026-09-25.md) : 5 865 nœuds complets sur 80 incréments, export chargé/déchargé de 2 186 nœuds de surface ; anciennes sorties identiques à PRO78. 117 tests ciblés hôte/Docker réussis. Extraction compatible, maillage toujours non convergé ; aucune installation UI anticipée.

Statut : **en cours — bibliothèque et collection atelier implémentées, refonte de l’atelier engagée ; recette native L1 restante**. Cette roadmap complète les travaux G0–G8 et la roadmap mécanique existante ; elle ne les remplace pas et ne marque aucune fonction comme livrée par anticipation.

Référence : [bilan, constats et schémas](AUDIT_PRO_2026-09-25.md). Priorité utilisateur : voir des exemples décoratifs intégrés, obtenir une interface agréable et comprendre le comportement de la tôle.

## Avancement au 25 septembre

PRO-6.3-D3.5 — [contrôle temporel satisfait sur la sélection](../implementation/PRO78_TIME_STEP_2026-09-25.md) : un calcul à pas 0,025, 80 incréments et 432 points suivis. Écart résiduel 0,49 %, PEEQ 0,73 % ; première plasticité de décharge détectée entre 1,875 et 1,900. Le contrôle est local à ce maillage, la convergence spatiale PRO77 reste refusée. 103 tests ciblés hôte/Docker réussis.

PRO-6.3-D3.4 — [deux raffinements imbriqués des cellules extérieures](../implementation/PRO77_EDGE_REFINEMENT_2026-09-25.md) : 1 176 puis 1 536 éléments, deux calculs terminés. Dernière variation : 0,20 % sous charge mais 2,65 % sur le résidu ; étude non convergée. 95 tests ciblés hôte/Docker. Évolution plastique en décharge conservée ; contrôle temporel borné à préparer avant un nouvel accroissement spatial.

PRO-6.3-D3.3 — [distribution locale testée à 864 éléments constants](../implementation/PRO76_LOCAL_MESH_2026-09-25.md) : trois calculs, effet X/Y dominant sur le résidu (37 % contre 3 % pour Z seul), évolution de PEEQ pendant le déchargement dans deux variantes. La proximité X/Y–X/Y+Z ne vaut pas convergence. 89 tests ciblés hôte/Docker ; prochaine série à cibler près des bords, avec contrôle du déchargement. Aucun verdict plastique de production.

PRO-6.3-D3.2 — [plasticité localisée aux bords et dans l’épaisseur](../implementation/PRO75_PLATE_FIELDS_2026-09-25.md) : trois diagnostics CalculiX, 27 points par élément, coordonnées et états extrêmes vérifiés. Aucun point plastique au centre ; zones actives dans les bandes encastrées vers les faces. Maxima et volumes encore sensibles au maillage, refus PRO74 conservé. 79 tests ciblés hôte/Docker ; préparer un raffinement local borné avant intégration 3D.

PRO-6.3-D3.1 — [troisième maillage comparé](../implementation/PRO74_PLATE_REFINEMENT_2026-09-25.md) : quatre calculs supplémentaires, huit historiques relus après contrôle ; accord Aster/CalculiX conservé. Variation entre niveaux fins : 1,63 % en élasticité, 3,65 % sous forte charge et 51,70 % sur le résidu. Étude `not_converged`, 67 tests ciblés hôte/Docker réussis. Prochaine étape : champs plastiques et contraintes localisés avant tout raffinement supplémentaire ; aucune intégration 3D ou qualification anticipée.

PRO-6.3-D3 — [pilote plaque commun aux deux solveurs](../implementation/PRO73_PLATE_PILOT_2026-09-25.md) : huit calculs terminés, bilans et accord entre solveurs vérifiés ; un petit résidu apparaît sur le maillage fin, mais pas sur le grossier. La flèche varie encore de 23 % : pilote global insuffisant, convergence et qualification non évaluées. 53 tests ciblés hôte/Docker réussis. Troisième niveau et champs plastiques à cadrer avant intégration 3D ; aucune escalade Astra.

PRO-6.3-D1/D2 — [écart caractérisé et contraintes internes extraites](../implementation/PRO72_BENDING_DIAGNOSTICS_2026-09-25.md) : cinq diagnostics supplémentaires, 60 tests ciblés sur hôte et Docker. La bande large développe des contraintes transversales absentes du modèle de poutre ; la bande très étroite rejoint la référence à 0,71 % sur un essai isolé. Le cas large reste refusé et n’est pas remplacé. Bilans de section, référence de plaque, grandes rotations et intégration 3D restent à traiter ; aucune escalade Astra.

PRO-6.3 — [benchmark de flexion et décharge ajouté](../implementation/PRO71_BENDING_2026-09-25.md) : douze calculs CalculiX sur bandes fictives de 1 et 3 mm ; références élastiques et inversion des signes vérifiées. Le résidu plastique diffère de 15,94 % de la référence et reste refusé. Courbes, expiration du premier budget et essais conservés ; diagnostic ciblé Sol `high` avant extension à une plaque et affichage d’un pli permanent fiable. Aucune escalade Astra.

PRO-4.2 — [récupération locale des noms de lots et variantes](../implementation/PRO70_NAME_RECOVERY_2026-09-25.md) : changement d’onglet, rechargement et échec de sauvegarde couverts ; conflit de version explicite, focus restauré, copie distincte des noms appliqués. 72 tests frontend et recette du composant dans le navigateur réussis ; installation actualisée. La copie locale n’est pas transportée dans le ZIP. Recette Tauri et variantes générales toujours ouvertes.

[Vérification locale après corrections CI](../implementation/PRO69_LOCAL_RELEASE_2026-09-25.md) : 386 tests Docker réussis, 27 motifs contrôlés depuis le paquet installé, trois références CalculiX exécutées sur Linux x86. Les défauts de dépendance à Git et de réécriture du corpus par la démonstration sont corrigés. La dernière CI n’a démarré aucun test à cause d’une condition externe du compte GitHub ; la validation ARM du dernier correctif reste ouverte. Recette native et qualification physique toujours distinctes.

[Revue du lot pour publication](../implementation/PRO67_RELEASE_REVIEW_2026-09-25.md) : correspondance des anciens lots corrigée après changement de raffinement Aster ; 383 tests Python, 67 frontend et 5 Rust réussis. Preuves récentes légères incluses dans le dépôt, journaux volumineux explicitement locaux. Les gates natifs, physiques et plateformes restent ouverts.

PRO-3 — [consultation 3D cadrée sur écran de bureau](../implementation/PRO66_STUDY_LAYOUT_2026-09-25.md) : panneau et légende visibles ensemble à 1366 × 768 et 1024 × 768, valeurs/hypothèses dans un panneau latéral défilant, textes hors de la géométrie ; déformées ×1 et ×204 inspectées. 67 tests frontend et compilation native réussis. Aucun recalcul mécanique ; recette native restante.

PRO-1.6 — [audit clavier et bibliothèque, corrections vérifiées](../implementation/PRO65_ACCESSIBILITE_2026-09-25.md) : silhouettes visibles plus tôt, focus du détail et retour 3D restaurés, raccourcis de l’atelier masqué désactivés pour éviter une palette invisible bloquante. 67 tests frontend et construction native réussis ; réagencement navigateur vérifié à 683 et 320 px. Zoom texte 200 %, lecteur d’écran et recette native restent ouverts.

**État courant — stabilisation :** [diagnostic borné du projet Ramures](../implementation/PRO6_RAMURES_SUPPORT_DIAGNOSTICS_2026-09-25.md). Deux représentations des appuis essayées séparément : l’une indisponible dans l’image, l’autre toujours refusée pour précision. Pas de modification des paramètres mécaniques de production. Les erreurs distinguent désormais fonction solveur absente et précision insuffisante. La consultation 3D historique reste indépendante ; le parcours Ramures modifiable n’est pas déclaré convergé. Vérification générale et livraison locale détaillées dans le [bilan de stabilisation](../implementation/PRO64_STABILISATION_2026-09-25.md). Les paragraphes suivants conservent l’historique des étapes.

Le [bilan de la bibliothèque](../implementation/PRO0_LIBRARY_2026-09-25.md) détaille les preuves : catalogue commun, 15 exemples installés, galerie de huit motifs décoratifs et sept références/tests, brouillons automatiques et consultation navigateur. PRO-0.1/0.2 sont vérifiés pour le worker ; PRO-0.4/0.6/0.7 sont vérifiés dans le navigateur. PRO-0.3/0.5 attendent la recette native complète. **L1 n’est pas encore déclaré livré.** PRO-1.1 est amorcé par la navigation Bibliothèque/atelier ; les autres lots conservent leurs critères.

PRO-1 est engagé : [bilan de l’atelier](../implementation/PRO1_WORKBENCH_2026-09-25.md), [direction implémentée](DIRECTION_ATELIER.md). Panneau et légende visibles aux deux dimensions demandées dans le navigateur ; tokens, navigation, paramètres contextuels et dialogue clavier améliorés. Recette native, zoom 200 %, raster et couverture des autres écrans restent ouverts.

PRO-2 : [douze motifs originaux intégrés](../implementation/PRO2_CORPUS_2026-09-25.md), seize panneaux vérifiés en géométrie et DXF, 27 entrées ouvertes depuis le paquet installé. PRO-2.1 à 2.4 vérifiés. PRO-2.5 : [épaisseur et densité réglables en galerie](../implementation/PRO2_PROPERTIES_2026-09-25.md), masse totale liée à la surface de référence, choix conservés par le worker à la création/réouverture. Concordance vérifiée après analyse d’un triptyque ; recette native complète restante. Aucun calcul mécanique de ce corpus revendiqué.

PRO-3.1 : [résumé et vues liés au calcul sélectionné](../implementation/PRO3_RESULTS_2026-09-25.md), poids indépendant de WebGL, ancienne révision identifiée, contour 2D historique et captures enrichies. Recette navigateur réussie sur les cas 1/3 mm ; recette native et autres tâches PRO-3 restantes.

PRO-3.2 : [appuis et charges de la révision calculée](../implementation/PRO3_LOADS_2026-09-25.md) présents en 3D, signes et gravité testés, quatre résultats réels relus. Recette navigateur sur pression positive effectuée ; recette native et prévisualisation avant calcul distinctes.

PRO-3.5 et partie de PRO-3.3 : [comparateur vérifié dans le navigateur](../implementation/PRO3_COMPARISON_2026-09-25.md), cache lié aux empreintes des résultats, valeurs refusées masquées, temps solveur affiché, échelles commune/locale explicites et commande ×1 commune. Démo ajourée 1/1,5/2/3 mm issue de calculs réels existants. Recette native et convergence de ce lot exploratoire non réalisées.

PRO-3.4 : [états numériques et qualification séparés](../implementation/PRO3_VERDICT_2026-09-25.md), alertes visibles et preuves repliables. 57 tests frontend réussis ; quatre études convergées et une non convergée relues avec leurs manifestes. Recette navigateur du calcul isolé réalisée ; recette native restante.

PRO-5.1 : [installation hors dépôt vérifiée](../implementation/PRO5_INSTALL_2026-09-25.md), interface reconstruite et liée à ses sources par empreintes ; installation d’une ancienne interface refusée. 27 motifs ouverts, options de galerie conservées et analyse réalisées depuis le worker installé. Dépendances du binaire résolues ; recette graphique native L1 toujours ouverte.

PRO-4.1 : [copies de saisie et restauration explicite](../implementation/PRO4_RECOVERY_2026-09-25.md), fichiers séparés des révisions, stockage local immédiat, conflits et requêtes tardives traités. Recette navigateur après rechargement et redémarrage du worker vérifiés séparément. Recette Tauri et réinstallation du préfixe avec cette évolution restantes.

PRO-4.4 : [dossier de revue autonome](../implementation/PRO4_REVIEW_2026-09-25.md), index HTML, plan coté, fichiers limités aux manifestes vérifiés et commande `review-inspect`. Deux exports réels, relecture après déplacement et liens navigateur vérifiés. Recette depuis Tauri et données atelier confirmées restantes.

PRO-4.3 : [erreurs actionnables](../implementation/PRO4_ERRORS_2026-09-25.md), codes conservés entre Python/Rust/interface, causes et actions distinctes, rapports de tentatives échouées accessibles. Logique et compilation vérifiées ; affichage des pannes et reprise dans Tauri installée à tester.

PRO-4.2 : [noms, historique et copies indépendantes des lots d’épaisseurs](../implementation/PRO4_VARIANTS_2026-09-25.md), métadonnées distinctes des calculs, export et comparaison A/B enrichis. Worker testé et lot réel relu/dupliqué sans recalcul ; lecture navigateur vérifiée. Recette native, récupération de saisie des noms et variantes générales de motif/matière restent ouvertes.

PRO-5.2 engagé : [sauvegarde complète et restauration vérifiées](../implementation/PRO5_BACKUP_2026-09-25.md), archive réelle restaurée par un worker installé en mode isolé, source indisponible pendant l’essai. Les commandes sont intégrées ; recette Tauri, mécanisme de mise à jour et retour de version restent ouverts.

PRO-5.2/5.3 : [installations versionnées, bascule et retour réels](../implementation/PRO5_RELEASES_2026-09-25.md). Deux constructions indépendantes installées, projet de 157 fichiers inchangé après retour/réactivation, worker et interface attestés ; 27 motifs vérifiés depuis le paquet. Recette graphique Tauri, migrations de schéma, signatures et autres plateformes restent ouvertes.

PRO-6.2 : [campagne initiale terminée et bilan vérifié](../implementation/PRO6_ATELIER_PROGRESS_2026-09-25.md), selon le [protocole figé](../implementation/PRO6_ATELIER_PROTOCOL_2026-09-25.md). Plaque pleine satisfaisante sur trois maillages ; Frondes arrêté au plafond de triangles, Fentes refusé par le contrôle de précision du solveur, Ramures refusé pour qualité du maillage. Huit exécutions solveur, dix niveaux tentés, preuves conservées. Deux essais de champ de taille réduisent le nombre de triangles mais restent sans validation mécanique. Les prochaines corrections sont décomposées par modèle/effort dans la section 5 du plan IA ; le corpus complet n’est pas déclaré vérifié.

## Affectation IA / effort

PRO-6.2-RAMURES : [défauts localisés et rapport avec zooms](../implementation/PRO6_RAMURES_DIAGNOSTICS_2026-09-25.md). Les deux stratégies présentent 90 et 89 triangles trop aplatis ; leurs arêtes courtes se trouvent toutes sur de minuscules segments du contour source. 51 tests et consultation navigateur réussis. Original conservé et toujours refusé. [Variante réversible préparée et vérifiée en géométrie](../implementation/PRO6_RAMURES_VARIANT_2026-09-25.md) : écart inférieur à 0,05 mm, DXF relu, maillage de 3 351 triangles accepté sans baisse des seuils. Interface ajoutée, 38 tests ciblés réussis ; [Étude de la variante](../implementation/PRO6_RAMURES_CONVERGENCE_2026-09-25.md) insuffisante : troisième niveau refusé pour précision solveur. Un essai séparé de raffinement MUMPS renforcé réussit au seuil inchangé ; paramétrage explicite et nouvelle étude homogène à réaliser. Recette native encore ouverte.

PRO-6 — [Ramures en 3D, consultation indépendante installée](../implementation/PRO6_RAMURES_3D_2026-09-25.md), version `release-2861922144c44a41`. Masse, contraintes, déformées ×1/amplifiée, provenance et limites visibles ; 16 tests ciblés réussis. **Nouvelle limite de reproductibilité :** le calcul du projet réanalysé échoue au troisième niveau malgré `force` ; son échec est conservé et n’alimente pas l’exemple 3D. Robustesse du parcours modifiable et recette native encore ouvertes.

PRO-6 — [Installation Linux durable vérifiée](../implementation/PRO6_REFINEMENT_INSTALLED_2026-09-25.md) dans `~/.local/opt/acier-corten`, version `release-a82764c081fa4d83` : 72 fichiers worker conformes, 27 motifs ouverts, correction/annulation/rétablissement et réglages vérifiés par protocole installé. Pas de migration de l’ancien préfixe temporaire disparu. Recette graphique native ouverte ; études de campagne encore séparées des projets de l’interface.

PRO-6.2-ASTER-REFINEMENT : [option explicite intégrée et nouvelle étude Ramures satisfaisante](../implementation/PRO6_ASTER_REFINEMENT_2026-09-25.md). Trois niveaux homogènes, écart final du champ 0,349 %, équilibre passé, tolérance inchangée. 75 tests et compilation réussis ; interface vérifiée en aperçu. Alerte de petites déformations conservée, contraintes et physique non qualifiées. Distribution à actualiser et recette native ouvertes. Cette étape remplace le statut courant de la variante Ramures ; les échecs historiques restent conservés.

PRO-6.2-FENTES : [nouvelle étude satisfaisante sur trois niveaux](../implementation/PRO6_FENTES_2026-09-25.md), tolérance `RESI_RELA=1e-6` inchangée, 40,42 s de solveur. L’échec historique ne se reproduit pas avec le champ de taille explicite ; sa cause exacte de conditionnement reste non isolée. Comparaison à l’ancien niveau 2 explicitement exploratoire. Ramures reste refusé pour qualité du maillage.

PRO-6.2-MESH : [politique de champ de taille explicite](../implementation/PRO6_MESH_POLICY_2026-09-25.md), comportement et empreintes historiques conservés. [Campagne terminée](../implementation/PRO6_FIELD_CAMPAIGN_2026-09-25.md) : plaque pleine et Frondes satisfont convergence et équilibre sur trois niveaux, six calculs au total. La plaque pleine diffère de moins de 0,08 % du champ historique convergé ; comparaison de Frondes à l’ancien résultat partiel explicitement exploratoire. Option vérifiée pour ces deux cas, pas de changement par défaut ; les suites Fentes et Ramures sont documentées ci-dessus.

PRO-6.2-DIAG : [causes d’échec structurées](../implementation/PRO6_DIAGNOSTICS_2026-09-25.md) implémentées dans le moteur, les rapports et la présentation des erreurs. Trois diagnostics confirmés par relecture des journaux réels ; 44 tests Python, 5 tests frontend et compilation réussis. [Installation de test actualisée](../implementation/PRO6_INSTALLED_2026-09-25.md), 71 fichiers du worker vérifiés, 27 motifs ouverts et projet de contrôle inchangé. Aucun nouveau calcul ni modification des résultats historiques. Recette graphique native restante.

Les 38 tâches sont affectées dans le [plan IA détaillé](PLAN_IA_EFFORT_2026-09-25.md), avec découpage des tâches mixtes, revues ciblées, escalades et suivi du coût. **Aucune tâche ne démarre sur Astra.** Les codes de la dernière colonne désignent :

| Code | Modèle | Effort |
|---|---|---|
| LL | GPT-6 Luna | `low` |
| LM | GPT-6 Luna | `medium` |
| SM | GPT-6 Sol | `medium` |
| SH | GPT-6 Sol | `high` |

Réglage de travail par défaut : **SM**. Astra `high`, puis exceptionnellement `xhigh`, uniquement pour les blocages justifiés dans le plan IA. Les tâches scientifiques conservent leur revue humaine lorsqu’elle est nécessaire. Ces affectations n’installent pas de routage automatique et ne changent pas le modèle de la conversation.

## Objectif de la prochaine livraison

Sur une installation Linux indépendante du dépôt : lancer l’application, choisir visuellement un motif intégré, en obtenir une copie locale récupérable sans sélecteur de fichier ni de dossier, ajuster les dimensions et l’épaisseur, inspecter le panneau, lancer volontairement l’analyse, puis un calcul si le solveur est disponible. Réouvrir ensuite exactement le même projet.

La refonte ne modifie pas les unités, les seuils numériques ni les formulations des solveurs. Les nouveaux motifs passent les mêmes contrôles que les imports.

## Lot PRO-0 — Bibliothèque utilisable immédiatement

Dépendances : aucune. Priorité de livraison maximale. Traite A01, A02, A06 et A07.

| ID | Travail | Acceptation observable | IA initiale |
|---|---|---|---|
| PRO-0.1 | Unifier le contrat catalogue du worker et du frontend | Une entrée a un identifiant stable, une version, une source, une miniature, des dimensions, une polarité, une provenance et des empreintes ; valeurs non finies et ressources absentes refusées | SM |
| PRO-0.2 | Embarquer les ressources du catalogue | Installer le worker hors du dépôt, lancer depuis un autre répertoire et ouvrir chaque exemple sans référence à `desktop/src` ni à `examples` du checkout | SM |
| PRO-0.3 | Créer un espace local de brouillons/projets | Chemin utilisateur adapté à l’OS, nom lisible et identifiant unique ; deux clics ne s’écrasent pas ; panne de création expliquée ; données en cours préservées | SH |
| PRO-0.4 | Créer la galerie avec miniatures | Au moins six exemples existants visibles comme images dès la première livraison ; filtre par famille ; « Utiliser ce motif » identifiable ; pas de modale à doubles défilements | SM |
| PRO-0.5 | Ouvrir un exemple en un clic | Une copie apparaît dans l’atelier sans sélection de source ni de dossier ; l’original reste intact ; aucun solveur démarré ; brouillon récupérable après fermeture | SM |
| PRO-0.6 | Distinguer import et exemples techniques | « Importer mon fichier… » ouvre le sélecteur de fichier ; fixtures défectueuses dans Tests techniques ; la bibliothèque décorative ne propose pas un îlot comme modèle normal | LL |
| PRO-0.7 | Rendre la démonstration navigateur consultable | La galerie, ses filtres et les aperçus restent utilisables ; les actions qui demandent Tauri expliquent leur indisponibilité sans désactiver la découverte | LM |

Tests : unité sur catalogue/ressources et erreurs ; intégration de création/réouverture ; recette native de tous les clics principaux ; test installé hors dépôt. Les tests d’un répertoire source ne suffisent pas à valider PRO-0.2.

## Lot PRO-1 — Organisation et système visuel

Dépendance : PRO-0.4 pour le parcours bibliothèque ; peut préparer les composants avant.

| ID | Travail | Acceptation observable | IA initiale |
|---|---|---|---|
| PRO-1.1 | Formaliser la direction retenue | Documenter la structure et les composants de bibliothèque/atelier ; conserver les contraintes scientifiques ; ne pas confondre les schémas de l’audit avec une direction définitivement approuvée | SM |
| PRO-1.2 | Introduire les tokens sémantiques | Couleurs texte/surface/bordure/action/états, échelle typographique et espacements partagés ; ratio du texte courant ≥ 4,5:1 ; unités et erreurs incluses | LM |
| PRO-1.3 | Simplifier la navigation | Bibliothèque et import distincts ; Journal et outils avancés regroupés ; une action principale par étape ; aucun doublon Motifs/Nouveau | LM |
| PRO-1.4 | Donner la priorité au panneau | À 1366 × 768, en géométrie et résultats, panneau, légende et commandes essentielles visibles sans défilement de page ; inspecteurs à défilement indépendant ; comportement défini à 1024 × 768 | SM |
| PRO-1.5 | Afficher les paramètres pertinents | Réglages raster seulement pour raster ; configuration matière/appuis dans son étape ; résultats sans formulaire de vectorisation ; aide détaillée repliable | LM |
| PRO-1.6 | Durcir accessibilité et fenêtres | Ordre Tab cohérent, focus initial/restauré des dialogues, fond inerte, Escape, redimensionnement au clavier, zoom texte 200 %, retours chargement/erreur lisibles | SM |

Preuves : captures desktop avant/après à tailles identiques, parcours clavier et une recette native. Revue visuelle bornée : inspection groupée, corrections groupées, confirmation. Ne pas créer des tests d’instantané CSS pour chaque couleur.

## Lot PRO-2 — Catalogue décoratif de douze motifs

Dépendance : PRO-0.1 et PRO-0.2. Les SVG existants servent à démarrer ; ce lot améliore la qualité et la diversité de la collection.

| ID | Travail | Acceptation observable | IA initiale |
|---|---|---|---|
| PRO-2.1 | Constituer le brief des familles | Quatre botaniques : ramures, feuillage large, frondes, bambou ; trois géométriques : chevrons, treillis, cellules ; trois linéaires/organiques : fentes, vagues, gradient de perforations ; deux triptyques continus. Noms indicatifs, motifs originaux | LL |
| PRO-2.2 | Produire les sources canoniques | SVG déterministes, métal/vide explicites, bordure et détails maîtrisés ; aucune photo de produit vectorisée et présentée comme source industrielle vérifiée | SH |
| PRO-2.3 | Relier images et géométrie | Miniature calculée depuis le SVG canonique ; empreinte concordante ; illustrations d’ambiance identifiées séparément ; comparaison à l’import sans changement de silhouette | SM |
| PRO-2.4 | Qualifier le corpus géométrique | Contrôles de continuité, proximités, dimensions et DXF relu pour chacun ; refus clairement motivés ; exemples de défauts déplacés hors collection normale | SH |
| PRO-2.5 | Ajouter les propriétés utiles | Dimensions, nombre de panneaux, ouverture calculée, masse selon épaisseur/matière, statut des contrôles ; aucun badge « meilleure vente », « résistant » ou « intimité garantie » non étayé | SM |

Sources d’inspiration possibles : [collection Veradek](https://veradek.com/collections/outdoor-privacy-screens), notamment familles feuilles, chevrons, blocs, lignes. Ce sont des références de familles commerciales ; leurs fichiers de découpe et leurs noms ne deviennent pas nos modèles.

Validation : montrer les douze silhouettes ensemble, puis en situation avec le même cadrage ; vérifier qu’il s’agit de choix visuels distincts, pas de variantes de densité d’un seul motif. Les sorties d’IA restent soumises aux contrôles déterministes.

## Lot PRO-3 — Lecture mécanique et inspection 3D

Dépendance : PRO-1 ; réutilise la 3D, les comparaisons et les preuves déjà réalisées.

| ID | Travail | Acceptation observable | IA initiale |
|---|---|---|---|
| PRO-3.1 | Recomposer le résumé des résultats | Masse kg, poids N, déplacement mm, contrainte MPa et révision clairement associés ; résultat périmé signalé ; pas de valeurs remplacées silencieusement | SM |
| PRO-3.2 | Visualiser appuis et charges | Repères cohérents X/Y/Z, groupes d’appui sur métal extérieur, flèches signées et légende ; poids affiché distinct de la gravité effectivement appliquée | SH |
| PRO-3.3 | Clarifier déformée et couleurs | État non déformé/×1/amplifié explicite ; amplification dans les captures ; échelles locales/communes identifiées ; valeurs aux sondes provenant du résultat compatible | SH |
| PRO-3.4 | Clarifier le verdict numérique | Exécution, convergence, équilibre et domaine physique séparés ; alerte synthétique visible ; détails repliables ; « géométrie contrôlée » ne devient jamais « résistance validée » | SH |
| PRO-3.5 | Fiabiliser le comparateur opérateur | Même cas physique et échelles choisies explicitement ; colonnes épaisseur/masse/flèche/statut/coût de calcul ; aucun champ interpolé depuis une autre épaisseur présenté comme calcul réel | SH |

Recette : panneau plein et ajouré, 1 et 3 mm, charge inversée, sortie ancienne, calcul non convergé et solveur absent. Conserver les tests d’intégrité existants. Pas de nouvelle campagne lourde tant que seuls les écrans changent.

## Lot PRO-4 — Projet professionnel et dossier atelier

Dépendance : PRO-0 pour l’espace de projets, PRO-1 pour l’interface.

| ID | Travail | Acceptation observable | IA initiale |
|---|---|---|---|
| PRO-4.1 | Autosauvegarde et récupération | Enregistrer les réglages sans marquer un ancien calcul courant ; fermer/réouvrir après interruption ; restaurer un brouillon identifiable ; aucune configuration perdue lors d’un changement de projet | SH |
| PRO-4.2 | Nommer et comparer les variantes | Nom, révision, matière, épaisseur, motif et origine conservés ; sélection de variantes claire ; duplication indépendante et annuler/rétablir cohérents | SM |
| PRO-4.3 | Rendre les erreurs actionnables | Pour import incompatible, image absente, Docker absent, erreur solveur, délai et annulation : cause, conséquence et action suivante ; journaux détaillés accessibles à la demande | LM |
| PRO-4.4 | Finaliser l’export de revue/atelier | DXF séparé par panneau, plan coté, matière/épaisseur/quantité, liste des contrôles, images et manifeste ; ouverture autonome hors projet ; même révision partout | SM |
| PRO-4.5 | Ajouter un profil atelier confirmé | Règles laser, largeurs minimales, trous, bordures, tolérances, finition et manutention avec source/date ; valeurs provisoires visiblement distinctes ; validation avec l’atelier | SM |

Limite : un devis automatique fiable dépend des règles, temps machine et tarifs atelier. Commencer par les métriques mesurables (surface, masse, longueur de coupe, quantité), sans inventer un prix de production.

## Lot PRO-5 — Distribution et exploitation

Dépendance : PRO-0.2 ; termine le parcours au-delà du poste développeur.

| ID | Travail | Acceptation observable | IA initiale |
|---|---|---|---|
| PRO-5.1 | Recetter le paquet Linux installé | Machine/préfixe propre, sans dépôt ni venv développeur ; fenêtre, bibliothèque, import, analyse et réouverture fonctionnent ; diagnostic correct si solveur absent | SM |
| PRO-5.2 | Sécuriser les mises à jour | Versions, migrations non destructives, sauvegarde et retour à une version compatible ; projets utilisateur séparés des fichiers du programme | SH |
| PRO-5.3 | Distribuer de façon identifiable | Version d’application et worker cohérentes, empreintes des solveurs, licences et dépendances inventoriées ; signatures selon plateforme ; notice d’installation testée | LM |
| PRO-5.4 | Valider Mac ARM sur matériel réel | Réutiliser G7/P4 : UI, worker, ressources, imports, Gmsh et parcours calcul disponibles explicitement vérifiés ; ne pas assimiler Linux ARM à Mac ARM | SH |
| PRO-5.5 | Valider SSH réel | Cible Linux configurée, identité et architecture contrôlées, coupure et reprise par identifiant, résultats liés aux bonnes empreintes ; pas de service public | SH |

Recette supplémentaire : sauvegarder/exporter un projet complet, supprimer uniquement sa copie de test, restaurer et réouvrir sur une autre installation compatible.

## Lot PRO-6 — Étendre la promesse mécanique avec des preuves

Dépendance : contrats existants et protocole scientifique. Peut progresser indépendamment de certaines tâches d’interface. Ne bloque pas la galerie.

| ID | Travail | Acceptation observable | IA initiale |
|---|---|---|---|
| PRO-6.1 | Compléter le domaine des références | Reprendre les non-convergences documentées sans abaisser les seuils ; définir les cas comparables et les limites de ressources avant lancement | SH |
| PRO-6.2 | Vérifier les panneaux du nouveau corpus | Sélection représentative pleine/feuillage/ligne/pont, appuis et charges explicites, convergence et équilibre ; un cas refusé reste un résultat correctement documenté | SH |
| PRO-6.3 | Définir un protocole de panneau non linéaire | Choix formulation, matière, chargement/déchargement, référence et tolérances fixés avant implémentation ; ne pas transposer la barre G8 sans démonstration | SH |
| PRO-6.4 | Calculer et présenter le résidu si vérifié | Déformation sous charge distincte de la forme après déchargement ; seuls les incréments réellement calculés sont affichés ; échec ou divergence jamais déguisé en pli physique | SH |
| PRO-6.5 | Préparer la qualification métier | Matière certifiée, cadre, fixations, charges, protocole d’essai et mesures avec ingénieur/atelier ; fatigue uniquement avec les données et la méthode nécessaires | SM |

La flexion élastique, le pli permanent, le flambement et la fatigue ne sont pas un même phénomène. L’application doit expliciter ce qu’elle calcule. Aucun résultat de fatigue ne sera produit à partir du seul nombre de cycles.

## Portes de livraison

| Porte | Preuves requises |
|---|---|
| L1 — Exemples accessibles | PRO-0 complet ; parcours sans dialogue pour choisir un motif ; catalogue dans le paquet ; source originale intacte |
| L2 — Interface utilisable | PRO-1 et lecture essentielle PRO-3 ; captures à tailles fixes, clavier et tests d’erreur ; tôle visible dès l’entrée |
| L3 — Pilote professionnel | PRO-2, PRO-4 et Linux PRO-5 ; douze motifs, projet récupérable, export autonome, recette sur installation propre |
| L4 — Extension plateforme | Mac ARM et SSH effectivement testés ; capacités visibles, limites conservées |
| L5 — Extension scientifique | PRO-6 validé pour un domaine écrit ; revue humaine et données physiques avant une promesse de qualification |

## Ordre d’exécution conseillé

1. PRO-0.1/0.2/0.3 : contrat, ressources et brouillons.
2. PRO-0.4 à 0.7 : galerie et parcours corrigé.
3. PRO-1 : système visuel, disposition et accessibilité.
4. PRO-2 et PRO-3 : collection décorative et lecture mécanique.
5. PRO-4 puis recette Linux PRO-5.
6. Mac/SSH et extension mécanique selon les moyens matériels et les données disponibles.

Pour la prochaine exécution, appliquer les modèles et efforts du plan IA lié ci-dessus. L’ancienne reprise Grok reste historique ; ses réglages ne sont pas assimilés à ceux de Luna/Sol/Astra. Une tâche à la fois avec son identifiant, les fichiers pertinents, son résultat attendu et ses critères de recette. Ne pas recharger toute l’ancienne roadmap à chaque tâche. Ne pas changer de solveur ou de seuil pour faire passer une démonstration.

## Fiche minimale par tâche

```text
ID et objectif :
État de départ / commit / modifications locales :
Fichiers concernés :
Dépendances terminées :
Comportement attendu et erreurs à traiter :
Critères d’acceptation :
Tests réellement exécutés :
Preuves (captures, journaux, empreintes) :
Modèle/effort prévus :
Modèle/effort réellement utilisés :
Tentatives, reprises, motif d’escalade et revue :
Durée de développement / calcul, tokens et coût si accessibles :
Limites et statut final : proposé / en cours / vérifié / bloqué :
```

Une tâche n’est pas terminée parce que le code compile. Une tâche de parcours doit être essayée dans l’interface native, une tâche de distribution depuis le paquet installé et une tâche scientifique avec ses preuves numériques. Distinguer toujours validation de logique, validation du parcours et qualification physique.
