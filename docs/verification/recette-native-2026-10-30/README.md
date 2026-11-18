# Recette native du 30 octobre 2026

**En cours : 8 lignes sur 34 observées (R1–R4, R7, R25, R32 en partie, R34), cinq écarts : F-01 à F-04 corrigés et revus en natif, F-05 corrigé (à revoir en natif), les autres restent à faire avec l'utilisateur.** Les cinq bugs du [bilan du 28 octobre](../../product/BILAN_POUR_CLAUDE_2026-10-28.md) (B1–B5) sont corrigés sur `main` avant ce build. Une ligne n'est cochée que sur observation dans la fenêtre native ; un test, une fixture navigateur ou un retour non vérifié ne la remplacent pas.

## Build

| Élément | Valeur |
|---|---|
| Commit | `cae11e1` (`main` = `codex/professional-workbench`) |
| Construction | `bash scripts/build-desktop.sh`, le 30 octobre, réussie |
| Binaire | `desktop/src-tauri/target/debug/acier-corten-desktop`, SHA-256 `2c25f7140719ff6e3ccb0be403ca4da3334f0cbeecec64d9b5cf4aca5fb48ce5` |
| Reçu | `acier-corten-desktop.build.json`, SHA-256 `6c6e75354801faede3d4704a6159872b6c7abd8b5108f62244a22c8f0a5e546c` ; 308 entrées et 69 fichiers d'interface ; `verify` passe ; `native_ui_tested: false` |
| Reconstruction du 1ᵉʳ novembre | Après les corrections F-01 à F-04 (non commitées), `bash scripts/build-desktop.sh` réussi ; binaire SHA-256 `905eb3e3cd115e702c0d01a093291526b8cad5986e62d1aa1a07fadd3f0e7faa`, reçu SHA-256 `4e8352cd711ea91641009476f1a5a99c95997e256fcfb70b2aa4f74686a9648c`, `verify` passe ; bundle 1 826,5 KiB |
| Rust | `cargo test --locked` : 27 réussis, dont échanges avec le vrai worker |
| Lancement | `bash scripts/start-desktop.sh` |
| Poste | Linux (Omarchy, Hyprland 0.56.2), écran HDMI-A-1 3840 × 2160 à 150 %, thème sombre |

Si les sources changent, reconstruire puis revérifier le reçu avant toute nouvelle observation.

## Observé

| # | Observation | Preuve |
|---|---|---|
| R1 | Au lancement, un seul `python -I -u -m oxypanel.desktop_worker`, inactif (`Sl`, 1 s de CPU après 10 s). Journal : `doctor` et `list_drafts` terminés. | `pgrep`, `ps` |
| — | La fenêtre « Acier Corten — atelier expérimental » s'ouvre sur la bibliothèque : « Aucun projet ouvert », **23 motifs**, masses estimées à 3 mm. | [capture](native-launch.jpg) |
| R3 | Fenêtre fermée par le gestionnaire de fenêtres : l'application et son worker ont disparu dans les 15 s ; aucune erreur au journal. | `pgrep` |
| R2 | Ouverture de Ramures denses depuis la bibliothèque : rapide selon l'utilisateur. Le worker préchauffé traite `create_motif_draft` (journal : `completed`) et un nouveau worker inactif le remplace dans la même seconde (20:19:58). | journal, suivi `ps` |
| R25 | Application inactive du 30 octobre 20:19 au 31 octobre 20:20 : le worker a été renouvelé toutes les 9 min, sans erreur. Première action ensuite, l'analyse de Ramures : terminée 1,7 s après Entrée. | journal horodaté, suivi `ps` |
| R34 | Analyses (Entrée → `analyze: completed`) : Ramures 1,7 s, 1 constat (Planéité, « Panneau très ajouré ») ; Ramures denses 3,3 s, aucun constat, « Découpe prête pour revue » ; Bambou serré environ 5 s, aucun constat. | [Ramures](r25-r34-ramures-analyse.jpg), [Ramures denses](r34-ramures-denses.jpg), journal horodaté |
| R32 | Ramures, profil par défaut : la ligne Découpe reste « Découpable selon les seuils provisoires » ; son détail cite « ponts ≥ 8 mm, ouvertures ≥ 4,5 mm, bords ≥ 8 mm (provisoire), ponts de plus de 100 mm ≥ 12 mm (provisoire) ; procédé à confirmer : facteur d'épaisseur le plus strict (plasma) ». Reste à voir avec un profil confirmé (R8). | [capture](r32-verdict-decoupe.jpg) |
| R4 | Ramures denses, « Analyser » puis « Annuler » 1 s après : le moteur s'arrête 0,18 s après le clic (`analyze: failed: cancelled`, « Opération annulée ») ; le verdict précédent et « Révision conservée » restent affichés. **Écart (F-01)** : l'écran dit « Action interrompue — Son résultat n'est pas confirmé. Rouvrez le projet pour vérifier son état » et propose « Ouvrir le projet créé », alors que le projet est déjà ouvert. L'annulation laisse en outre une demande en attente qui bloque les analyses suivantes (F-05). | [capture](r4-annulation.jpg), journal |
| R7 | Import de `examples/demo-atelier-feuilles.svg` (palette → « Importer mon fichier… ») : placement proposé à 900 × 1 800, 3 mm ; analyse en 1 s ; deux observations, « Découpes trop proches » et « Métal fin », repères 1 et 2 sur le plan. **Écart (F-02)** : « Localiser » sur chacune, puis un clic sur le repère 1, ne changent rien de visible sur le plan (ni centrage, ni repère sélectionné, ni cercle de constat), aux étapes Motif et Découpe. | [capture](r7-demo-analyse.jpg), journal |

À partir du 31 octobre, la recette est pilotée par Claude : clavier virtuel (`wtype`), pointeur virtuel Wayland et captures `grim` de l'écran HDMI-A-2, où la fenêtre a été déplacée.

Les listes déroulantes natives (`<select>`) ne réagissent pas au pointeur ni au clavier virtuels : leurs choix restent à faire à la main.

Essai du 18 novembre : remplacer la seule liste « Appuis » de `SiteDialog` par le Select de base-ui (`components/ui/select.tsx`) porte le JavaScript total de 1 872,0 à 1 905,8 Kio. Les 34 Kio vont dans le morceau `vendor`, chargé au démarrage (476 → 504,6 Kio, budget 500), parce que `vite.config` y range tout `@base-ui`. Dans un `<dialog>` ouvert par `showModal()`, la liste doit aussi être rendue dans le dialogue (`container` du portail), sinon elle reste derrière. L'essai n'a pas été gardé. Il reste 43 `<select>` dans 22 fichiers ; les remplacer demande d'abord de décider où charger le Select et de relever le budget de démarrage.

Les notifications « Process crashed: chromium » visibles en haut à droite des captures viennent du Chromium de test d'une autre session, pas de l'application.

## À faire avec l'utilisateur

L'analyse se lance depuis l'onglet **Découpe** (« Voir la découpe », puis « Analyser ») ; l'onglet Motif n'a pas de bouton d'analyse. Dans l'application installée, le bouton de démonstration est masqué : importer `examples/demo-atelier-feuilles.svg` à la place. Les valeurs attendues marquées « à relever » datent d'avant des changements de calcul : noter la valeur affichée, sans la juger contre l'ancienne.

| # | Faire | Attendu | Résultat |
|---|---|---|---|
| R5 | Importer un SVG Illustrator (`<style>`, `class`), un SVG Inkscape, un rectangle arrondi, un `<use>`. | Les quatre sont acceptés, géométrie conforme. | |
| R6 | Importer un SVG `opacity="50%"` et un trait de 2 mm. | Refus clair (« Transparence… », « Convertir les traits… »), sans plantage. | |
| R8 | Profil atelier : ponts à 10 mm, confirmer, réanalyser. | Écarts sous 10 mm signalés, citant le profil atelier ; la ligne Découpe reste qualifiée tant que la règle des ponts longs est provisoire (B1). | |
| R9 | Profil atelier : épaisseurs 1,5–2 mm, projet à 3 mm. | « Épaisseur hors profil ». | |
| R10 | Bloc « Tenue et planéité » sur Feuilles, Bambou, Canopée. | Pourcentages de la limite élastique : à relever ; manutention « À deux personnes » au-delà de 25 kg. | |
| R11 | Bambou de 3 à 1,5 mm, réanalyser. | « Pliage au vent », bloc en alerte. | |
| R12 | Vue 3D : 3/4, Face, Dos, Dessus, Côté ; Ortho/Perspective ; zoom. | Caméra conforme ; aucune erreur WebGL. | |
| R13 | « Planche cotée » sur le projet R7, thème clair puis sombre. | Coupe A-A ou B-B, cartouche, symbole du 1ᵉʳ dièdre ; curseur et « Coupe automatique ». | |
| R14 | DXF de « Pluie de lumière » dans LibreCAD, QCAD ou la FAO. | mm, 900 × 1 800 ; couches `DECOUPE_INTERIEURE` puis `DECOUPE_EXTERIEURE`. | |
| R15 | DXF de Ramures et de Feuilles. | Arcs en arcs, contours fermés, relecture « concordante ». | |
| R16 | Envoyer un DXF à Oxymax pour avis. | Couches, sens et ordre acceptés (sinon noter la convention). | |
| R17 | Bibliothèque : Bambou et Canopée. | Statut « contrôles passés » ; masses à relever. | |
| R18 | Outils (Profil atelier, Pliage, Capacités, Journal, Taille), Ctrl/⌘ + K, Alt + 1 à 4, Échap, Enregistrer/Abandonner, aperçu et application d'un pont, annuler/rétablir, exports, sauvegarde et restauration, duplication. | Comportements inchangés. | |
| R19 | Volets : glisser et flèches, redémarrer ; fenêtre de moins de 800 px. | Largeurs conservées ; paramètres en volet pour une fenêtre basse. | |
| R20 | Verdict par critère. | Six lignes ; chaque source affichée correspond à la plus faible des règles appliquées. | |
| R21 | Paquet atelier. | Contient la fiche de devis. | |
| R22 | Dialogue « Site et pose ». | S'ouvre, enregistre, réanalyse. | |
| R23 | Planche : coupe B-B et cartouche. | Présents et lisibles. | |
| R24 | Marqueurs de constats en 3D. | Visibles sur la plaque, numérotés comme en 2D. | |
| R26 | Ouvrir un profil atelier v3. | Ouvert sans perte, enregistré en v4 ; procédé inconnu → facteurs les plus stricts. | |
| R27 | Site et pose : vent 0,8 kN/m², rails haut et bas, réanalyser Bambou. | Le bloc cite 0,8 × coefficient × 1,5 et les rails. | |
| R28 | Feuilles puis Frondes. | Feuilles cite le coefficient de paroi ajourée ; Frondes cite `cp_net` et passe « à examiner ». | |
| R29 | Outils → Profil atelier, puis Site et pose, dès le lancement. | Ouverture sans délai visible ni erreur. | |
| R30 | SVG importé → placement → analyse → 3D et planche → paquet atelier avec fiche de devis. | Aucune erreur interne ; DXF, planche, fiche et verdict concordants. | |
| R31 | Ouvrir un panneau à piques (`atelier-piquet-bambou`, 500 × 1 600) ; Site et pose : profondeur plantée 1 600 mm, puis 400 mm. | 1 600 mm refusé dans le formulaire (moins que la hauteur) ; 400 mm accepté et cité dans la tenue (B3). | |
| R32 | Analyser un motif du catalogue, déplier la ligne Découpe du verdict. | Le détail cite « ponts de plus de 100 mm ≥ 12 mm (provisoire) » et la ligne reste « provisoire », même avec un profil confirmé (B1). Aucun motif du catalogue ne porte de pont long. | Profil par défaut observé (voir plus haut) ; reste le profil confirmé, avec R8. |
| R33 | Vue 3D, scène Jardin : changer mois, heure, orientation, latitude. | Soleil, ombre et reflets du ciel suivent ; réglage conservé après redémarrage. | |

## Écarts

| # | Ligne | Constat | Piste |
|---|---|---|---|
| F-01 | R4 | Après l'annulation d'une analyse, l'avis propose « Ouvrir le projet créé » alors que ce projet est déjà ouvert. Le titre « Action interrompue — résultat non confirmé » est voulu : une analyse écrit une révision, et l'interruption peut tomber après l'écriture ; « Vérifier le projet » relit l'état enregistré. | **Corrigé, vu en natif le 1ᵉʳ novembre** : l'avis n'offre plus que « Vérifier le projet » ([capture](f01-annulation.jpg)) ; `projectRecovery.ts`, test (`d982433`). Vérifié dans le worker : `analyze_project` écrit `revisions/<id>` puis `project.json`, et l'annulation est un signal qui peut tomber après l'une ou l'autre écriture ; « Analyse annulée » serait donc faux. Un test fige ce titre pour `analyze` (`185baeb`, branche `claude/recette-f01-f03-35faf2`). |
| F-02 | R7 | « Localiser » n'avait aucun effet visible, en natif comme dans le navigateur : la vue ne se déplaçait pas, le repère choisi gardait le style des autres (le style « sélectionné » n'était chargé qu'avec l'aperçu d'import) et le cercle de constat, plus petit que le repère, restait caché dessous. | **Corrigé, vu en natif le 1ᵉʳ novembre** sur Ramures ([capture](f02-localiser.jpg)) : « Localiser » zoome ×2,5 et centre le constat (`centreOn`, test), le repère choisi passe en orange et le cercle l'entoure ; vérifié dans Chromium sans écran (`b120ef2`). Même trou dans la revue de découpe : « Voir » recopiait le constat sans son étendue, et un constat groupé comme « Découpes trop proches » ne trouvait rien sur le plan ; **corrigé dans `e0c8529` et `996e5a7`** (branche `claude/recette-f01-f03-35faf2`, test), **à revoir en natif** : « Revoir la découpe » → « Voir » sur un constat groupé. |
| F-03 | R18, R29 | La palette (Ctrl + K) répondait « Aucune commande » à « Profil atelier » ; « Site et pose » manquait aussi. | **Corrigé, vu en natif le 1ᵉʳ novembre** : les deux entrées du menu Outils sont dans la palette, avec les mêmes conditions (`f959b9c`, test). Ensuite, toutes les entrées du menu Outils viennent d'une seule liste (`d9dc2fd`, branche `claude/recette-f01-f03-35faf2`, test) ; vu dans le navigateur, **à revoir en natif**. |
| F-04 | R8 | L'option « Confirmation déclarée par l'atelier » restait grisée sans dire pourquoi. Cause confirmée : WebKitGTK affiche la date du jour, en gris, dans un champ `type="date"` vide ; la date de la source semblait remplie mais restait vide. | **Corrigé, vu en natif le 1ᵉʳ novembre** ([capture](f04-confirmation-manquante.jpg)) : sous la liste, « Pour la confirmer, renseignez : … » nomme les champs qui manquent, date comprise (`workshopConfirmationMissing`, test). |
| F-05 (corrigé, à revoir en natif) | R4 | Chaque analyse annulée laisse une demande en attente dans le journal de revue : à la réouverture, « Action interrompue — La demande reste conservée » ; toute nouvelle analyse est refusée (« Reprenez l'enregistrement avant cette modification ») jusqu'à « Conserver l'état et arrêter la demande ». Vu deux fois sur Ramures denses (30 octobre et 1ᵉʳ novembre), résolu à chaque fois par ce bouton. | Décidé le 10 novembre : abandon d'office d'une analyse annulée avant publication. Corrigé dans `_analyze_project` (`projects.py`, commit bb25b00) : l'analyse interrompue, annulation comprise, supprime sa révision en cours, que rien ne référence encore, puis relaie l'erreur ; la commande native se termine en échec sans demande en attente, et l'analyse suivante part sans étape de reprise (test `test_cancelled_analysis_leaves_no_pending_command_and_no_revision`). À revoir en natif. |

Chaque défaut trouvé devient une tâche F-xx traitée avant tout nouveau lot.
