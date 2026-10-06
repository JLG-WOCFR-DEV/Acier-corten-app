# Roadmap de suite — Grok 4.7 — 23 septembre 2026

**État courant au 27 septembre : [synthèse de livraison et travaux restants](ETAT_LIVRAISON.md).** Les sections datées ci-dessous conservent l’historique ; leurs anciennes limites ne remplacent pas les preuves plus récentes.

**Statut : à exécuter.** Point de départ : commit applicatif `0ee1549`, puis correctifs de conditionnement publiés à sa suite sur `main`. Cette tranche remplace l'ordre de démarrage IF du 22 septembre, sans effacer son historique.

Références : [bilan consolidé](../implementation/BILAN_2026-09-23.md), [validation](../implementation/VALIDATION_2026-09-23.json), [plan général](../../PLAN_EXECUTION.md), [plan IF historique](ROADMAP_GROK_4_7.md), [prompt Grok](GROK_START.md).

## 1. Mission et point de départ

Le moteur, l'application et les incréments IF0–IF7 sont désormais suivis dans Git. Reprendre le dépôt à jour et ses locks ; les résultats volumineux ignorés sous `artifacts/` restent locaux et doivent être reproductibles depuis les sources/scripts. Ne pas dépendre d'une ancienne copie des fichiers non suivis.

Ne pas réimplémenter le comparateur, les recettes, les coupes ou les motifs. **Compléter les critères manquants et consolider les fonctions présentes.** Les statuts « done » du journal précédent ne suppriment pas les limites qu'il contient : études non convergées, édition d'étapes incomplète et certains gestes natifs non rejoués.

Base observée : 173 tests Python répartis en trois sélections disjointes, 24 frontend et 1 Rust ; builds frontend/native réussis. L'image Docker corrigée passe 163 tests, avec 10 tests optionnels ignorés. Les seuils, preuves et limites détaillés restent ceux du bilan. Ces résultats ne qualifient ni le Mac ARM ni un montage réel.

## 2. Livraisons et ordre

| Livraison | Lots | Résultat concret |
|---|---|---|
| S0 — installation reproductible | G0 | Installer, diagnostiquer et tester sans anciens artefacts privés |
| S1 — parcours fiable | G1 | Recette native de la version corrigée, erreurs et changements de contexte maîtrisés |
| S2 — comparateur vérifié | G2 puis G3 | Convergence explicite par variante, dossier exporté autonome |
| S3 — création éditable | G4 puis G5 | Modifier une étape, manipuler une correction, annuler et retrouver le bon état |
| S4 — distribution pilote | G6 puis G7 | Projets robustes, installation autonome Linux puis ARM réellement testé |
| S5 — mécanique étendue expérimentale | G8 | Références non linéaires vérifiées avant application au panneau réel |

Exécuter G0 → G1 → G2 → G3, puis G4 → G5 → G6 → G7. Préparer G8 après S2 : documentation et références synthétiques peuvent avancer sans certificat matière réel. Toute conclusion sur la tôle de l'utilisateur et la fatigue restent conditionnées aux données métier et à la revue d'un ingénieur.

## 3. Règles de travail

- Exécutant demandé : **Grok 4.7**, à sélectionner dans un environnement qui le propose. Aucun appel API, routage ou réglage propriétaire n'est présumé.
- Un agent par défaut. Une tâche = un comportement vérifiable ; lire ses fichiers et son contexte utile plutôt que toute la conversation.
- Niveaux : **E1** ciblé/documentaire, **E2** développement/intégration, **E3** contrats/physique/provenance/migration. Ce sont des catégories de travail, pas des options supposées de Grok.
- Après deux tentatives sans progrès : conserver les preuves, réduire le cas et réexaminer l'hypothèse. Ne jamais inventer une donnée physique manquante.
- Étendre `docs/implementation/grok-worklog.jsonl` avec ID, état, dates, commandes, résultats, preuves, tentatives, temps travail/calcul séparés. Modèle/effort/tokens non exposés de façon fiable = `null`.
- États : `todo`, `in_progress`, `done`, `blocked`. **Tous les IDs G ci-dessous sont `todo`.** Un blocage indique ce qui manque et les tâches indépendantes poursuivables.
- Conserver Python/Gmsh/Code_Aster/CalculiX, les unités mm/N/MPa, les méthodes d'extraction et la distinction exécution/convergence/qualification. Pas de solveur maison, SaaS, portage Code_Aster ARM ou refonte implicite.
- Une variante a ses vrais calculs et son instantané immuable. Aucun champ inventé par interpolation entre épaisseurs. Échelles/caméras communes et amplification explicite.
- Ne pas abaisser les seuils, augmenter les ressources sans borne, ou modifier la matière pour obtenir une couleur favorable. Poids affiché ≠ charge ajoutée.
- Préserver les changements locaux ; ni reset destructif ni push forcé. Commits cohérents après recette ; publication selon les instructions de la session d'exécution.

## 4. G0 — Reprise et installation reproductible

Dépendance : aucune. Effort indicatif : **0,5–1 j-p**.

| ID / niveau | Travail | Acceptation / preuve |
|---|---|---|
| G0.1 / E1 | Lire instructions locales, état Git, bilan, journal et locks | Commit exact et divergences consignés ; aucun fichier local perdu |
| G0.2 / E2 | Installer proprement et vérifier le contexte Docker | Exemples mécaniques présents ; tests de transport fonctionnels sans ancien `artifacts/` |
| G0.3 / E2 | Doctor, tests rapides, frontend et construction native | Versions/commandes, succès/échecs/skips distingués ; Docker indisponible séparé d'un échec scientifique |
| G0.4 / E1 | Préparer corpus et dossier de recette | Pleine, trou, fente, DXF, image, triptyque ; paramètres/hashes et statut attendu |

Fichiers : `.dockerignore`, `docker/app.Dockerfile`, `.github/workflows/ci.yml`, `pyproject.toml`, locks, `doctor.py`. Sortie : baseline reproductible depuis un autre checkout.

## 5. G1 — Fermer la recette utilisateur native et les états d'interface

Dépendance : G0. Effort : **2–4 j-p**. Priorité immédiate.

Parcours : nouveau projet → import → dimensions → analyse → matériau/appuis/charges → sauvegarde → préparer lot → lancer → annuler → reprendre → comparer → corriger → exporter → fermer/rouvrir.

| ID / niveau | Travail | Acceptation / preuve |
|---|---|---|
| G1.1 / E2 | Harnais d'intégration UI adapté, navigateur simulé distinct de Tauri | Tests de composants avec réponses structurées ; au moins une recette Tauri réelle, versions et captures pertinentes |
| G1.2 / E3 | Réglages non enregistrés, dirty, opération active et boutons | Configuration calculée conforme à celle annoncée ; sauvegarde/abandon explicites ; échec sans perte de saisie |
| G1.3 / E3 | Changement de projet, panneau, lot, A/B | Ancien champ jamais affiché sous nouvelle étiquette ; contexte calculé visible ; échelles attachées aux bonnes données |
| G1.4 / E2 | Géométrie 3D, absence/perte WebGL | 3D géométrique sans calcul ; champ absent expliqué ; retour 2D/rapports utilisables ; aucune attente infinie |
| G1.5 / E3 | DXF/PNG → adoption → application → réouverture | Même géométrie analysée ; original récupérable ; dimensions différentes refusées et réadoption explicite possible |
| G1.6 / E2 | Compte rendu S1 | Preuve par étape ; recette Linux native distinguée des tests sans GPU ; limites restantes explicites |

Fichiers : `main.tsx`, `VariantStudyPanel.tsx`, `RecipePanel.tsx`, `Plate3D.tsx`, Rust `main.rs`, `desktop_worker.py`. Extraire uniquement les responsabilités nécessaires au test, sans refonte générale.

Cas négatifs : source disparue, dimensions non finies, Docker arrêté, lot annulé, résultat tronqué, pression modifiée et lot d'un autre panneau. Si l'outil natif manque, préparer harnais/protocole et laisser G1.6 partiel ; une compilation ne constitue pas une recette interactive.

## 6. G2 — Campagne de convergence du comparateur

Dépendance : S1. Effort : **3–5 j-p**, temps de calcul séparé.

| ID / niveau | Travail | Acceptation / preuve |
|---|---|---|
| G2.1 / E3 | Fixer le protocole : pleine et ajourée compatibles, dimensions, matériau, appuis, pression/gravité séparées | Cas/version/hash, positions d'observation, tolérances et limites écrits avant calcul ; domaine linéaire respecté |
| G2.2 / E3 | Reproduire le non-convergé IF1.7 et diagnostiquer | Courbes/niveaux retrouvés ou reproduits ; distinguer maille grossière, référence incompatible et erreur de code |
| G2.3 / E3 | Code_Aster : 1/1,5/2/3 mm sur les deux géométries | Étude indépendante par épaisseur, bilans et conclusion ; trois niveaux, quatrième borné au maximum |
| G2.4 / E3 | CalculiX : au moins deux épaisseurs par géométrie | Déplacements aux mêmes positions physiques ; contraintes/méthodes décrites sans seuil de 5 % aveugle sur les pics |
| G2.5 / E2 | Automatiser agrégation et rapport | Script versionné, tableaux/JSON/HTML, temps/ressources/échecs ; résultats retrouvables sans anciens fichiers locaux |
| G2.6 / E3 | Statuer sur S2 numérique | Critères atteints ou diagnostic explicite ; « convergé » uniquement pour les cas qui le sont |

Fichiers : `variant_study.py`, `mechanical.py`, `mechanical_study.py`, `mechanical_results.py`, `scripts/run_mechanical_campaign.py`, `test_variant_study.py`, `docs/mechanics/PROTOCOL.md`.

Conserver les seuils du protocole : bilans 1 %, convergence des déplacements 1 %, comparaison/référence 5 % dans leur domaine. Même pression et même gravité n'impliquent pas même force de poids propre. Ne pas appliquer t⁻³ aux cas de gravité ou aux géométries quelconques. Une campagne avec matière générique ne qualifie pas l'acier acheté.

## 7. G3 — Dossier de variantes autonome et inspectable

Dépendance : G2. Effort : **1,5–3 j-p**.

L'export actuel donne tableau et contexte ; compléter le dossier autonome de reproduction sans réécrire les calculs historiques.

| ID / niveau | Travail | Acceptation / preuve |
|---|---|---|
| G3.1 / E3 | Paquet d'étude versionné | Cas, géométrie, paramètres, tentatives, rapports/résultats retenus, manifeste ; options léger/complet explicites si champs volumineux |
| G3.2 / E2 | HTML/CSV complets | Unités, absence/raison, Uz signé, convergence, limites matière, bilans et temps ; texte échappé, cellules CSV de texte traitées |
| G3.3 / E3 | Relecture indépendante | Ouvrir une copie sans projet source ; refuser fichiers tronqués/substitués, chemins extérieurs et hashes incohérents |
| G3.4 / E2 | Comparaison visuelle traçable | Capture facultative avec caméra, champ/plage/amplification, IDs/valeurs ; géométrie exportée inchangée |

Fichiers : `variant_study.py` (`export_from_project`), `projects.py` (`export_review`), `VariantStudyPanel.tsx`, `inspection.ts`. Tests : lot partiel, fy absent, dossier déplacé, substitution entre épaisseurs. Une capture n'est pas une preuve de convergence.

## 8. G4 — Éditer les paramètres des étapes existantes

Dépendance : S2. Effort : **3–5 j-p**.

| ID / niveau | Travail | Acceptation / preuve |
|---|---|---|
| G4.1 / E2 | Sélection d'étape et formulaire initialisé depuis elle | Pont, épaississement, trou, rounds/slots/foliage ; paramètres de l'étape, pas ceux de la création courante |
| G4.2 / E3 | Modifier/appliquer/annuler les paramètres | Brouillon local explicite ; validation déterministe ; échec conserve saisie et dernière sortie appliquée |
| G4.3 / E3 | Dépendances et insertion | Sémantique écrite de liste ordonnée ; insertion ne contourne pas silencieusement les suivantes ; test sur trois étapes |
| G4.4 / E2 | Duplication et gestion bornée | Nouvel ID, dépendances valides, limite 32 ; duplication sans application automatique ; diagnostics conservés |
| G4.5 / E3 | Lier sortie et version de recette | Définition immuable liée au résultat, pas seulement hash d'une recette modifiable ; réouverture/undo exacts |
| G4.6 / E2 | Recette S3 | Modifier rayon d'un motif ancien, provoquer échec en aval, réparer, comparer, appliquer, DXF relu, rouvrir |

Fichiers : `recipe.py`, `RecipePanel.tsx`, `patterns.py`, `projects.py`, `test_recipe.py`. Pas d'éditeur de graphe généraliste ; ne pas inventer les paramètres historiques d'une ancienne géométrie importée.

## 9. G5 — Gestes de correction robustes et accessibles

Dépendance : G4. Effort : **2–4 j-p**.

| ID / niveau | Travail | Acceptation / preuve |
|---|---|---|
| G5.1 / E3 | Geste annulé, sortie de panneau, capture perdue | `pointercancel`, Échap, nouvel outil/panneau/projet invalident minuterie/requête ; aucun aperçu tardif |
| G5.2 / E3 | Coordonner previews et worker unique | Pas de concurrence avec calcul lourd ; requêtes coalescées/bornées et réponse liée au contexte |
| G5.3 / E2 | Poignées visibles et clavier | Points/largeur de pont et zone locale identifiables ; saisie précise, focus visible ; un glisser = une transaction |
| G5.4 / E3 | Régression repères et triptyque | Zoom/pan, coins/bords/trous ; seul panneau ciblé modifié ; DXF relu, undo |
| G5.5 / E2 | Petite séance opérateur mesurée | Même motif avant/après, temps/erreurs ; aucune économie revendiquée sans mesure |

Fichiers : `CorrectionOverlay.tsx`, `panelCoordinates.ts`, `main.tsx`, `corrections.py`, tests coordonnées/corrections. Aperçu transitoire sans accumulation de dossiers, action appliquer distincte.

## 10. G6 — Schémas, récupération et intégrité

Dépendance : G4/G5 pour les nouveaux contrats. Effort : **2–4 j-p**.

| ID / niveau | Travail | Acceptation / preuve |
|---|---|---|
| G6.1 / E3 | Valider schémas persistés et paramètres aux frontières | Types stricts, booléen ≠ nombre, données finies, IDs/chemins/versions/clé requises ; erreur structurée sans plantage UI |
| G6.2 / E3 | Récupération des recettes/sauvegardes | Version future jamais remplacée silencieusement par l'ancienne ; copie restaurée validée ; opération expliquée |
| G6.3 / E3 | Toutes les lectures de résultats | Liste/historique/export/3D refusent mauvais cas/tentative ; aucune réussite sur fichier partiel |
| G6.4 / E3 | Concurrence et crash aux frontières d'écriture | Deux fenêtres, interruption worker, écriture partielle ; dernier état cohérent conservé ; reprise explicite |
| G6.5 / E2 | Transport et journaux worker | Gros stderr drainé entièrement avec mémoire bornée ; nettoyage du processus en cas d'échec IPC ; tests de panne |

Fichiers : `model.py`, `projects.py`, `recipe.py`, `variant_study.py`, `mechanical_study.py`, `view3d.py`, `desktop_worker.py`, Rust `main.rs`. Étendre les gardes du 23 septembre, ne pas les supprimer ; tests de bout en bout en plus des helpers.

## 11. G7 — Distribution pilote Linux puis Mac ARM

Dépendance : S1–S3 et G6. Effort : **4–7 j-p**, disponibilité matérielle en sus.

| ID / niveau | Travail | Acceptation / preuve |
|---|---|---|
| G7.1 / E2 | Séparer distribution et environnement de développement | Aucun chemin de compilation ni `.venv` du développeur nécessaire ; résolution explicite du worker |
| G7.2 / E3 | Paquet Linux sur environnement propre | Import/analyse/3D sans solveur ; diagnostic Docker ; calcul explicite avec image disponible ; pas de téléchargement silencieux |
| G7.3 / E2 | Installation/mise à jour/sauvegarde | Versions/dépendances/licences ; projets préservés ; composant manquant expliqué |
| G7.4 / E3 | Mac ARM réel | Imports, Gmsh, rendu et capacités CalculiX testées selon disponibilité ; OS/architecture/backend conservés ; absence de machine = non testé |
| G7.5 / E3 | Fermer P4 SSH réel | Linux cible vérifié, paquet minimal, coupure réseau/reprise par ID, résultat lié au projet ; aucun service public |

Linux ARM en CI n'est pas Mac ARM. Une migration WebGPU ne remplace pas un diagnostic de packaging/WebGL. Le calcul Code_Aster reste Linux x86 dans cette tranche.

## 12. G8 — Mécanique non linéaire expérimentale

Dépendance : S2 pour les conventions/références. Données réelles requises pour une conclusion concernant la tôle de l'utilisateur. Charge à estimer après G8.1, hors total logiciel ci-dessous.

| ID / niveau | Travail | Acceptation / preuve |
|---|---|---|
| G8.1 / E3 | Vérifier les documentations officielles des versions installées | Note sourcée : éléments, loi matière, incréments, variables, unités, charges fixes/suiveuses, limites et référence retenue |
| G8.2 / E3 | Protocole charge-décharge synthétique | Matière explicitement fictive ; référence analytique/publiée indépendante ; loi/valeurs/tolérances fixées avant calcul |
| G8.3 / E3 | Premier calcul élastoplastique borné | Sous fy : retour quasi nul dans la tolérance ; au-delà : résidu comparé à référence ; équilibre et convergence incrémentale |
| G8.4 / E3 | Géométrie non linéaire séparée | Petite charge compatible linéaire ; référence grande déformation ; sensibilité maillage/incréments ; divergence ≠ flambement |
| G8.5 / E3 | Cas combiné grande flexion/plasticité si compatible | Référence et domaine propres ; pas de déduction depuis deux validations séparées ; sinon blocage explicite |
| G8.6 / E2 | Résultats et phases effectivement calculées | Phase charge/décharge, niveau de charge, résidu et statut ; animation limitée aux incréments calculés |
| G8.7 / E3 + ingénieur | Fatigue et application réelle | Spectre/amplitude, matière/épaisseur, assemblages, méthode/domaine ; cycles saisis restent informatifs sans protocole |

G8.1–3/6 prolongent M6.3 ; G8.4–5 M6.4 ; G8.7 M6.5/Q1. Ne pas ajouter un drapeau aux DKT/S6 actuels sans vérifier leurs formulations. L'absence de certificat matière ne bloque pas une étude synthétique, mais bloque sa conversion en conclusion sur le panneau réel.

## 13. Validation et preuves

Commandes de départ à confirmer dans le checkout :

```sh
.venv/bin/python -m oxypanel.cli doctor
.venv/bin/python -m pytest -q -m 'not docker and not campaign'
npm --prefix desktop test
npm --prefix desktop run build
cargo test --locked -j 2 --features custom-protocol --manifest-path desktop/src-tauri/Cargo.toml
```

Selon les changements :

```sh
.venv/bin/python -m pytest -q --run-docker -m docker
.venv/bin/python -m pytest -q --run-campaign -m campaign
docker build --target test -f docker/app.Dockerfile -t acier-corten-app:test .
docker run --rm --network none acier-corten-app:test python -m pytest -q
```

Les tests `campaign` actuels sont deux refus de maillage ; **ils ne remplacent pas G2**. Fournir un script et sa commande de campagne versionnés. Tests ciblés pendant les changements, suites pertinentes au jalon ; pas de relance mécanique intégrale après modification documentaire.

| Changement | Validation minimale |
|---|---|
| État UI | Composant/interactions puis parcours natif concerné |
| Géométrie/recette | Topologie, aire/dimensions, undo, DXF relu, triptyque |
| Persistance | Ancien projet, version inconnue, troncature, interruption, fichiers substitués |
| Comparateur | Cas figés, contexte, tableau/3D cohérents, lot partiel/annulation |
| Solveur/extraction | Intégration réelle, signes/unités, bilans, référence/convergence pertinentes |
| Distribution | Installation sans repo/venv du développeur, architecture observée |

Pour chaque tâche : commandes exactes, code retour, version du code, entrées/hashes, attendu/observé et limites. Gros journaux dans `artifacts/grok-suite/<ID>-<identifiant-neuf>/`, synthèses légères dans `docs/implementation/`. Pas de copie de fichiers utilisateur vers un service tiers pour produire une preuve.

## 14. Charge indicative et définition de fin

| Lot | Charge |
|---|---:|
| G0 | 0,5–1 j-p |
| G1 | 2–4 j-p |
| G2 | 3–5 j-p |
| G3 | 1,5–3 j-p |
| G4 | 3–5 j-p |
| G5 | 2–4 j-p |
| G6 | 2–4 j-p |
| G7 | 4–7 j-p |
| Total G0–G7 | **18–33 j-p** |
| Avec réserve indicative de 25 % | **environ 23–42 j-p** |

Charges de développement/test/revue, pas durée d'inférence ni budget de tokens. Recalibrer après S1/G2. G8, qualification, attente de données et disponibilité matérielle exclus. Ne pas additionner les anciennes enveloppes comme si les fonctions présentes devaient être refaites.

Fin d'une tâche : comportement présent, tests pertinents, preuve retrouvable, limites écrites, état actualisé. Un refus scientifique expliqué peut être une conclusion utile ; il ne remplit pas un objectif de convergence non atteint.

Restitution : **changement, validation, limites, prochaine tâche**. À chaque jalon, synchroniser bilan et plan général sans réécrire les dates des anciennes preuves. Ne pas déclarer toute la roadmap terminée parce que certaines données ou plateformes sont indisponibles.
