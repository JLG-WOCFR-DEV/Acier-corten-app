# Refonte professionnelle — roadmap exécutable pour Grok, Sol et Astra

Date : 29 septembre 2026. Référence : [bilan et audit](docs/implementation/BILAN_APP_2026-09-29.md). Base examinée : `4882e8b` + modifications locales R5 de Grok. [Direction visuelle clair/sombre](docs/verification/refonte-2026-09-29/proposition-clair-sombre.png).

**Objectif : remplacer le style crème/rouille par un système shadcn neutre, avec modes clair/sombre/système, et rendre le parcours motif → configuration → calcul → comparaison → export plus direct.** Conserver React, Tauri, Three et le worker Python. La maquette est une proposition, pas une implémentation ni une preuve mécanique.

## Règles d’exécution et économie IA

| Responsable | Réglage de planification | Affectation |
|---|---|---|
| Grok 4.7 | Standard pour le code, léger pour documentation/inventaires si son outil propose ce réglage | Composants, styles, écrans, textes, tests utilisateur et empaquetage |
| Sol | `high` pour les tâches difficiles explicitement listées ; `medium` pour une revue ciblée après correction localisée | État projet/résultat, frontières de migration, invariants 3D et numériques |
| Astra | `high`, exceptionnel ; pas de réservation permanente | Blocage transversal après réduction du cas et deux tentatives sans progrès ; `xhigh` seulement après diagnostic justifié |

Ces niveaux ne prétendent pas configurer automatiquement Grok. Consigner le modèle et le réglage effectivement disponibles dans son lanceur. Aucune estimation de tokens n’est annoncée sans mesure.

Une mission = un résultat vérifiable, un diff cohérent, ses tests et un compte rendu court. Transmettre seulement sa fiche, les fichiers nécessaires et le contrat commun. Ne pas donner la roadmap entière à chaque appel. Pas d’agents parallèles systématiques, pas de nouvelle campagne solveur pour un changement CSS. Après deux corrections infructueuses, produire le cas réduit avant escalade. Ne pas relire tout le moteur après une correction de texte.

À chaque livraison : identifiant, modèle/effort réel, commit de départ, fichiers modifiés, durée de travail et des tests séparées, tentatives, tests réussis/échoués/non exécutés, captures, limites ; tokens uniquement s’ils sont accessibles. Préserver les changements existants de Grok ; intégrer R5 et ses preuves dans un commit séparé avant la migration.

## Contrat commun non négociable

1. La sélection de projet, panneau, révision et calcul est unique et partagée par la vue, les chiffres, l’historique et l’export.
2. Un changement de thème est une préférence d’affichage. Il ne modifie ni géométrie, ni matériau, ni charge, ni empreinte, ni état de convergence.
3. Conserver les trois états indépendants : exécution, vérification numérique, qualification physique. Un calcul terminé n’est pas un panneau qualifié.
4. kg = masse ; N = poids de référence ou force explicitement nommée. Le poids de référence n’ajoute pas la gravité au calcul. Unités et orientation restent visibles.
5. Une déformée amplifiée indique son facteur. Aucune représentation de pli permanent inventée ; contraintes absentes, anciennes ou incomplètes clairement signalées.
6. La bibliothèque intégrée ne demande pas un fichier pour utiliser un motif. L’import reste distinct. Les ambiances ne sont pas des montages calculés.
7. Le déplacement de contrôles conserve enregistrement, annulation, récupération, clavier et rapport d’erreur. Ne pas réécrire les commandes worker pour les adapter à une maquette.
8. Ajouter uniquement les composants shadcn nécessaires, depuis la source officielle, avec versions verrouillées. Pas de remplacement généralisé du code existant par un générateur.
9. La migration se fait par écran ; supprimer les règles devenues obsolètes à chaque étape. Pas d’accumulation d’une troisième couche CSS globale qui masque les deux autres.
10. Un paquet de revue reste marqué comme tel. Le thème sombre ne rend pas les exports papier illisibles et ne change pas leur contenu scientifique.

## Jalons et ordre

| Jalon | Missions | Résultat visible |
|---|---|---|
| V0 — Base et contrat | F00–F01 | Changements Grok identifiés ; stratégie de migration et invariants figés |
| V1 — Nouvelle identité | F02–F05 | Bibliothèque et atelier sobres, thèmes clair/sombre/système, navigation cohérente |
| V2 — Parcours complet | F06–F11 | Paramètres, résultats, annulation, 3D, variantes et export intégrés |
| V3 — Pilote livré | F12–F14 | Recette visuelle/native, accessibilité ciblée, paquet vérifié et retour arrière |
| V4 — Usage professionnel | P01–P05 | Corpus atelier, second poste, données métier et qualification séparée |

Ordre recommandé : F00 → F01 → F02 → F03 → F04 → F05 → F06 → F07 → F08 → F09 → F10 → F11 → F12 → F13 → F14. F08 peut être préparée dès F01 ; les travaux parallèles restent exceptionnels pour éviter les conflits dans `main.tsx` et les styles. Livrer V1 avant d’ouvrir de nouvelles fonctionnalités.

## Missions détaillées

### F00 — Figer la livraison de Grok

- **Grok, standard. Dépendance : aucune. Budget indicatif : 0,5 jour.**
- Entrées : `git status`, les quatre fichiers R5, `docs/verification/r1-installation` à `r5-bibliotheque`, `docs/implementation/grok-worklog.jsonl`.
- Travail : inventorier les changements non commités ; vérifier les preuves et intégrer R5 séparément ; actualiser les liens de bilan sans réécrire l’historique. Relever version installée et commit source.
- Acceptation : aucune modification existante perdue ; chaque preuve native distinguée du navigateur ; installation 58ba et sources R5 distinguées.
- Validation : `npm --prefix desktop test`, TypeScript ; capture bibliothèque et fermeture Échap. Pas de solveur.
- Preuves : commit, liste des fichiers, résumé des 87 tests ou nouvelle valeur exacte, limites de recette.

### F01 — Définir la frontière de migration

- **Sol, high. Dépendance : F00. Budget : 0,5–1 jour.**
- Entrées : `desktop/src/main.tsx`, `commands.ts`, `sessionState.ts`, `resultSummary.ts`, `settingsRecovery.ts`, imports CSS, `desktop/package.json`.
- Travail : documenter la propriété des états projet/édition/calcul/vue ; définir les interfaces `AppShell`, navigation, inspecteur et contexte résultat. Choisir l’intégration shadcn/Tailwind compatible avec les versions installées ; inventorier l’effet du reset CSS et des dialogues/portails. Une preuve de compatibilité ciblée suffit.
- Acceptation : contrats courts utilisables par Grok ; un changement d’onglet/thème ne remonte pas le worker ni ne perd des saisies ; politique d’affichage après annulation définie ; périmètre des extractions limité.
- Tests : cas de session/projet existants ; vérifier un composant et un dialogue dans Vite et la construction Tauri. Si une dépendance n’est pas compatible, documenter le blocage plutôt que tout mettre à jour.
- Escalade : Astra uniquement si conflit d’architecture reproduit malgré deux approches ciblées. Pas de réécriture globale de `main.tsx` exigée avant le premier écran.

### F02 — Tokens et thèmes

- **Grok, standard. Dépendance : F01. Budget : 1–1,5 jour.**
- Entrées : `style.css`, `workbench.css`, feuilles des composants, point d’entrée, configuration Vite ; nouveaux fichiers de thème à créer.
- Travail : tokens sémantiques neutres, typographie rem, mode clair/sombre/système et choix persistant ; initialisation avant le premier rendu ; adaptation aux changements système uniquement en mode système.
- Acceptation : tous les fonds/textes/portails migrés sur l’écran pilote ; pas de flash clair visible au démarrage sombre ; aucun état métier ni caméra perdu au changement ; préférence invalide récupérée proprement.
- Tests : rechargement, préférence système, bascule pendant édition, erreurs de stockage ; captures comparables des deux thèmes. Vérifier l’interaction entre la taille relative R5 et les anciennes variables en px.

### F03 — Composants partagés

- **Grok, standard. Dépendance : F02. Budget : 1–2 jours.**
- Travail : intégrer Button, Input/Field, Select, Tabs, Dialog/Sheet, DropdownMenu, Tooltip, Badge, Alert, Table et primitives de disposition nécessaires. Une seule variante par besoin réel ; icônes cohérentes. Démonstrateur local léger des états des composants.
- Acceptation : états normal/survol/focus/désactivé/chargement/erreur lisibles dans les deux thèmes ; noms accessibles ; un clic ne déclenche pas deux commandes ; les champs numériques conservent leur comportement et leurs unités.
- Tests : clavier et retour du focus des dialogues ; erreurs de saisie, valeurs nulles et décimales ; construction TypeScript/Vite. Ne pas multiplier les tests qui recopient les classes CSS.

### F04 — Coquille et navigation de l’atelier

- **Grok, standard. Dépendance : F03. Budget : 1–2 jours.**
- Entrées : `main.tsx`, `LocalProjects.tsx`, `CommandPalette.tsx`, `MachineCapabilities.tsx`, `workbench.css`.
- Travail : navigation Projets/Bibliothèque et contexte Géométrie/Mécanique/Résultats/Variantes ; en-tête compact ; dessin central et inspecteur contextuel. Historique repliable. Paramètres en volet accessible dans les fenêtres basses.
- Acceptation : projet, état d’enregistrement et action principale visibles ; aucune perte de modifications en naviguant ; Outils regroupe capacités et journaux ; actions indisponibles accompagnées d’une raison pertinente.
- Tests : 1440 × 900, 1280 × 720, 1280 × 560 et 1024 × 768 ; pas de défilement horizontal de page ; ouverture/fermeture clavier des volets ; redimensionnement sans état perdu.

### F05 — Bibliothèque orientée choix de motif

- **Grok, standard. Dépendance : F04. Budget : 1–2 jours.**
- Entrées : `MotifGallery.tsx`, `motifCatalog.ts`, `motifProperties.ts`, `motifGallery.css`, `LocalProjects.tsx`.
- Travail : grille compacte de motifs réels, recherche par nom, filtres famille/panneaux, fiche de détails ; « Utiliser ce motif » et « Importer un fichier » distincts ; exemples techniques secondaires. Reprendre les corrections R5.
- Acceptation : premiers motifs visibles sans parcourir un long préambule en 1280 × 720 ; résultat vide explicite avec remise à zéro ; utiliser Ramures crée une copie sans boîte de fichiers ; dimensions, masse et ajourage affichés selon les données disponibles ; aucun qualificatif « best-seller » sans source.
- Tests : famille puis recherche, ouverture/Échap/retour focus, silhouette/ambiance, un motif triptyque, zoom texte 200 %, création native et réouverture. Pas de recalcul mécanique à l’ouverture de la galerie.
- **Sortie V1** : montrer les mêmes bibliothèque et atelier en clair/sombre, avec captures et paquet de prévisualisation. Ne pas attendre la qualification physique.

### F06 — Formulaires et erreurs compréhensibles

- **Grok, standard. Dépendance : F04 ; contrat mécanique inchangé. Budget : 1–2 jours.**
- Entrées : sections de configuration de `main.tsx`, `IssueNotice.tsx`, `actionableError.ts`, `SettingsRecovery.tsx`, formulaires existants.
- Travail : groupes Dimensions/Matière/Appuis/Charges/Calcul, résumé avant lancement, unités visibles ; rapprocher erreurs des champs. Le refus de proportions doit citer les dimensions concernées et la correction disponible.
- Acceptation : valeurs non enregistrées explicitement identifiées ; conserver/abandonner fonctionne ; aucune conversion cachée ; réglages avancés secondaires ; comprendre quel panneau sera calculé.
- Tests : saisie invalide, virgule/point selon contrat existant, proportions incompatibles, retour à un projet modifié, refus du worker, limites de ressources. Sol intervient seulement si la correction exige une nouvelle convention ou conversion physique.

### F07 — Résultat sélectionné et états scientifiques

- **Sol, high. Dépendance : F01 et F06. Budget : 0,5–1,5 jour.**
- Entrées : `resultSummary.ts`, `NumericalStatus.tsx`, `numericalVerdict.ts`, `ModelAssessment.tsx`, historique de `main.tsx`.
- Travail : centraliser un modèle de présentation liant les valeurs à l’identité du calcul ; figer la distinction données courantes/anciennes, résultat incomplet, calcul isolé, étude convergée et qualification. Grok peut poser les composants une fois ce contrat testé.
- Acceptation : aucune combinaison de chiffres d’un calcul et de géométrie d’un autre ; annulation/échec ne présentent pas de déplacement fictif ; un changement de thème est sans effet sur le résumé ; poids de référence séparé des charges appliquées.
- Tests : deux révisions et épaisseurs, changement rapide de sélection, calcul incomplet, ancien résultat, étude non convergée, modèle sans limite matière. Tests de comportement ciblés, aucun solveur nécessaire.

### F08 — Fin de calcul et annulation

- **Sol, high pour l’état ; Grok standard pour l’habillage. Dépendance : F07. Budget : 0,5–1 jour.**
- Travail : après annulation garder la dernière vue valide ; l’opération interrompue apparaît dans l’historique et le journal. Harmoniser la raison entre résumé projet et détail sans migration destructive. Relancer crée une nouvelle exécution.
- Acceptation : aucun retour automatique vers une carte absente ; bouton relancer disponible au bon moment ; anciens résultats inchangés ; redémarrer l’application ne transforme pas l’annulation en réussite.
- Tests : état simulé et relecture d’historique ; une recette native bornée du cas Plein pour vérifier annulation réelle et relance, seulement après changement du comportement concerné. Conserver ID, état du conteneur et journaux.

### F09 — Vue 3D et thème sans altération des données

- **Sol, high pour invariants ; Grok standard pour les barres d’outils. Dépendance : F07, F03. Budget : 1–2 jours.**
- Entrées : `Plate3D.tsx`, `plateGeometry.ts`, `panelCoordinates.ts`, `loadOverlay.ts`, `View3DBoundary.tsx`, `view3d.css`.
- Travail : fond, grille, axes, sélection, sonde et légende adaptés aux thèmes ; outils regroupés ; amplification explicitement associée au déplacement. Garder les palettes scientifiques et leurs domaines de valeurs indépendants du thème.
- Acceptation : thème ne remonte pas la scène en perdant caméra/coupe/sonde ; valeur sondée identique à une position physique donnée ; absence de contraintes signalée ; légende accessible et lisible ; aucun filtre CSS global n’inverse une carte de contraintes.
- Tests : données existantes, faces ±Z, chant, vide, coupe, ×1 et amplification ; bascule des thèmes sans calcul ; cas sans WebGL, message compact et retour 2D. Comparaison numérique et capture native, pas seulement capture d’une maquette.

### F10 — Variantes et comparaison

- **Grok, standard. Dépendance : F07. Budget : 1–1,5 jour.**
- Entrées : `VariantStudyPanel.tsx`, `VariantNames.tsx`, `ProjectResultsComparison.tsx`, `ProjectVariantDialog.tsx`.
- Travail : tableau lisible, tri sur valeurs réelles, unités dans en-tête, sélection pour comparer, courbe avec légende ; noms de variantes éditables selon contrat existant.
- Acceptation : épaisseur/matière/charges/appuis et révision identifiables ; calculs incompatibles refusés selon règles existantes ; résultats absents affichés comme absents ; export lié à la sélection exacte.
- Tests : résultats d’épaisseurs déjà conservés, annulation, erreur, changement de sélection pendant l’export, noms longs, thèmes et fenêtre basse. Toute modification des règles de compatibilité revient à Sol.

### F11 — Projets, atelier et export

- **Grok, standard. Dépendance : F04, F10. Budget : 1–2 jours.**
- Entrées : `LocalProjects.tsx`, `WorkshopProfile.tsx`, `RecipePanel.tsx`, commandes d’export et styles associés.
- Travail : états vide/récent/manquant/récupérable, dossier de destination clair, résumé du contenu de revue, progression et fin d’export ; traiter les fonctions secondaires avec les mêmes composants. Préserver les recettes et corrections existantes.
- Acceptation : réouverture conforme, destination identifiable, export « revue » explicite, erreurs actionnables ; fichiers issus du calcul sélectionné, même en thème sombre ; éviter toute action irréversible ajoutée par la refonte.
- Tests : projet déplacé ou absent, export interrompu, fichiers de comparaison anciens, profil incomplet, parcours natif catalogue → projet → analyse → export → réouverture.

### F12 — Recette visuelle et accessibilité

- **Grok, standard. Dépendance : F05–F11. Budget : 1–2 jours.**
- Travail : matrice ci-dessous, journal des écarts avec capture et reproduction ; audit Impeccable si le skill est effectivement disponible, en enregistrant son chemin/version ; sinon signaler cette absence.
- Acceptation : navigation clavier complète, focus visible et restauré, intitulés et états corrects, textes agrandis 200 % sans perte d’action ; mesurer les contrastes des textes ordinaires à au moins 4,5:1 ; informations critiques non portées par la seule couleur. Essai lecteur d’écran si disponible, sinon explicitement non exécuté.
- Contrôle spécifique : tous les dialogues et menus suivent le thème ; la 3D a une alternative textuelle ; comportement `prefers-reduced-motion` respecté. Un badge « tests passent » ne remplace pas les captures.

### F13 — Revue ciblée des risques

- **Sol, medium ; high uniquement en cas d’anomalie d’état ou de données. Dépendance : F12. Budget : 0,5–1 jour.**
- Travail : revue du diff touchant sélection, invalidation, annulation, unités, export et scène ; comparer les résultats conservés avant/après. Pas de revue complète du worker si celui-ci n’a pas changé.
- Acceptation : aucun défaut bloquant non traité ; chaque réserve donne un cas reproduit et une mission locale à Grok. Pas de migration destructive ni fallback solveur implicite.
- Escalade Astra : seulement problème transversal non résolu, avec petit dossier reproduction/approches/mesures/question précise. Retour attendu : diagnostic ou décision, pas réécriture de l’ensemble.

### F14 — Paquet pilote et retour arrière

- **Grok, standard. Dépendance : F13. Budget : 0,5–1 jour.**
- Travail : construction, installation versionnée, diagnostic hors dépôt, recette native clair/sombre, vérification des empreintes et activation de la version précédente puis retour au nouveau paquet.
- Acceptation : installation et sources reliées au même commit ; projets existants relus, thème conservé, aucun composant manquant en mode hors ligne ; dossier de revue contrôlé ; version précédente récupérable.
- Preuves : version/commit/empreintes, commande de construction, captures natives, contrôles d’export, tests exécutés, limites. Second poste distinct de ce test local.

## Matrice de recette à joindre à V3

| Axe | Cas minimaux | Preuve attendue |
|---|---|---|
| Thème | Clair, sombre, système ; démarrage, changement à chaud | Captures appariées et préférence relue |
| Taille | 1440×900, 1280×720, 1280×560, 1024×768 | Paramètres et actions accessibles, pas de débordement de page |
| Texte / clavier | 200 %, Tab/Maj+Tab, Entrée, Échap, dialogues, menus | Parcours consigné, focus lisible, retour au déclencheur |
| Bibliothèque | Recherche vide, familles, 1 et 3 panneaux, aperçu | Motifs réels ; création intégrée sans choisir un fichier |
| Projet | Nouveau, existant, modifié, ancien résultat, récupération | Identité et sauvegarde correctes |
| Calcul | En cours, terminé, annulé, échec, non convergé | Aucun état favorable attribué par défaut |
| 3D | Métal, contraintes disponibles, sonde, coupe, amplification, sans WebGL | Valeurs stables et limites visibles |
| Export | Réussite, interruption, sélection modifiée, ancien paquet | Manifeste/inspection, aucune sortie périmée réutilisée |
| Native | Application installée hors dépôt, fichiers, réouverture | Identité du paquet et captures natives |

Tests rapides : `npm --prefix desktop test`, TypeScript et build frontend. Tests Python ciblés uniquement si contrat worker/export modifié. Ne pas relancer une campagne de convergence pour prouver une couleur. Vérifier la compilation Tauri aux frontières d’intégration et pour V3. La recette sans WebGL ne remplace jamais l’essai 3D natif.

## Travaux professionnels après la refonte

| ID | Mission / acceptation | Responsable |
|---|---|---|
| P01 | Corpus de 5–10 vrais motifs de privacy screens : provenance/droits, formats, difficultés, attendu et temps de nettoyage. Motifs commerciaux uniquement comme références autorisées ; ne pas inventer le statut best-seller | Grok standard, données fournies/confirmées par utilisateur |
| P02 | Atelier : profils de découpe versionnés, tolérances et règles confirmées, dossier de revue complet ; mesure du gain opérateur | Grok standard + atelier ; Sol pour changement géométrique sensible |
| P03 | Distribution : second Linux, reprise d’installation interrompue, dépendances/licences, diagnostic et support ; Mac ARM dans une tranche séparée avec vraie machine | Grok standard ; Sol si problème de plateforme ou de transport de calcul |
| P04 | Revoir G5/PRO118–119 : identifier CalculiX correctement, corriger l’interprétation, définir l’essai discriminant et son budget avant exécution. Aucun nouveau calcul automatique | Sol high ; Astra seulement si divergence transversale persistante |
| P05 | Données matière, cadre/fixations, charges réelles, plasticité/déchargement et fatigue : protocole et essais avec ingénieur ; distinguer fonctions expérimentales et domaine qualifié | Sol high + ingénieur/atelier ; Astra ponctuel sur architecture scientifique |

## Charge et contrôle du périmètre

Estimation de planification, non mesurée : environ **12–23 jours-personnes** pour V0–V3, dont environ **3–6,5 jours de travail sensible/revue pour Sol**. Grok porte la majorité de l’implémentation. Les plages se recouvrent car les missions mixtes partagent leur temps ; ne pas additionner deux fois leur partie Sol et Grok. Astra n’a pas d’enveloppe systématique. Recalibrer après V1 à partir des durées et reprises réellement constatées.

Ces charges ne sont ni une durée d’attente de l’IA ni une prévision fiable de tokens. P01–P05 sont hors estimation. Le premier objectif de contrôle est le coût d’une mission acceptée, reprise comprise.

## Premier ordre de mission à transmettre à Grok

> Exécute F00 de ROADMAP_REFONTE_2026-09-29.md. Préserve le diff existant, vérifie puis intègre séparément la livraison R5 et ses preuves. Confirme les tests frontend, TypeScript et la version installée. Rends le commit et les preuves, avec ce qui n’a pas été testé. Ne commence pas F02 avant le contrat F01 de Sol. Aucun solveur ni réécriture du worker pour cette mission.

Après F01, donner à Grok F02 puis F03, avec seulement le contrat de thème, les composants concernés et leurs critères. Ne pas lui demander de refaire le bilan ou de reconstruire toute la roadmap à chaque mission.
