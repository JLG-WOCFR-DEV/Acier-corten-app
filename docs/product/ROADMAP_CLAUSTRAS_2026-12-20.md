# Claustras Corten · De l’esquisse au dossier atelier

**Révision du 25 décembre 2026** · Code examiné `a8c099a` · Première cible Linux · 1 à 3 panneaux · CI locale uniquement

[Priorités](#priorites) · [Suite I à L](#suite) · [État des étapes](#constats) · [Première livraison](#premiere) · [Création](#creation) · [B3](#b3) · [Performance](#performance) · [Graphisme](#graphisme) · [Composition](#composition) · [Laser](#laser) · [Imbrication et camlib](#camlib) · [Physique](#physique) · [Pilote](#pilote) · [Architecture](#architecture) · [Migration native](#migration) · [Rattle](#rattle) · [SolidCraft](#solidcraft) · [Trancheurs et simulateurs](#trancheurs) · [Recette](#recette)

**Où en est-on.** Les lots A à G sont livrés sous Linux. Le lot H attend des personnes : un concepteur pour les séances chronométrées, trois lecteurs, l’accord d’Oxymax. La suite est découpée en quatre lots, I à L. Ce que les deux premières séances auront gêné passe devant tout le reste.

Le résultat de chaque étape doit rester utilisable si l’IA, la 3D, un solveur ou la réponse de l’atelier manque. Un refus expliqué, avec l’original intact, est une issue valable. Il reste compté dans les échecs du parcours.

<a id="priorites"></a>
## 1. Priorités

### Lots A à H

| Lot | Résultat | État au 25 décembre |
|---|---|---|
| A | Le dessin est protégé, le brief explicite, l’état lisible | Livré |
| B | Témoin et variantes comparables, choix réversible | Livré |
| C | Corriger plus vite et comprendre l’attente | Livré. Mémoire du processus non démontrée stable (C8) |
| D | Comparer dessin, matière et déformée à cadrage constant | Livré |
| E | Motif adapté sur un à trois panneaux, intimité vérifiée | Livré |
| F | Coupon, règles traçables et dossier relu | Livré. camlib non essayé (F5.3), F5.4 attend un devis réel |
| G | Comparer des solutions sous une charge identifiée | Livré |
| H | Décider à partir d’essais et de parcours chronométrés | H5 passé. H1 mesuré pour le moteur seulement. H2, H3 et H4 préparés, en attente de personnes |

« Livré » veut dire testé. Chaque ligne des sections 3 à 9 dit ce qui a aussi été revu dans l’application. Rien n’a été vérifié sur un écran réel, sous macOS, sous Windows, avec un lecteur d’écran ou sur une pièce découpée.

### Ce qui dépend de personnes

| Attendu | Qui | Ce que cela débloque |
|---|---|---|
| Séances 1 et 2 du [pilote](../../benchmarks/claustras-oxymax/pilote-h/README.md), puis les 28 autres | Une personne habituée à l’application | Le premier temps d’opérateur et l’ordre des lots I et K |
| Lecture à l’aveugle (H3) | Trois lecteurs | La place de la retouche IA dans le parcours |
| Accord, coupon découpé et mesuré, devis (H4) | Oxymax, sur décision de Jérôme | Le lot J et les premières règles confirmées |

**Pendant les séances, les deux versions installées ne changent pas.** Les séances comparent `f0eb4b6` et `6da8186`, installées dans un préfixe réservé au pilote. Le dépôt continue d’avancer. Un nouveau paquet s’installe dans un autre préfixe. Si un défaut empêche une séance, noter l’abandon et ne pas remplacer la version en cours de plan.

<a id="suite"></a>
### Suite · Lots I à L

Tailles relatives : **S**, un changement isolé. **M**, plusieurs couches et un écran. **L**, à découper avant de commencer.

#### I · Un dossier et un dessin que l’on peut reprendre · à faire maintenant

| ID | Travail | Taille | Contrôle d’acceptation |
|---|---|---:|---|
| I1 | Donner un nom français à chaque constat du dossier. 23 codes, dont `SHEET_FORMAT` et `WIND_YIELD`, s’imprimaient tels quels dans la première page et la demande de devis. Donner leur propre message dans l’application à `SHEET_FORMAT` et `CUT_DENSITY_OUTSIDE_DOMAIN`. | S | Aucun code en capitales dans les documents. Un nouveau code sans nom fait échouer un test. Les archives des éditions 1 à 3 restent valides. **Fait le 25 décembre** : [relevé](../verification/suite-2026-12-25/README.md). |
| I2 | Retracer un dessin importé avant la correction des contours, depuis l’image conservée dans le projet, sans créer un autre projet. | M | L’image d’origine donne le même tracé qu’un import neuf. Annuler rend le dessin précédent. Les corrections faites à la main qui seraient perdues sont annoncées avant. Sans image dans le projet, l’action n’est pas proposée. **Fait le 25 décembre** pour les projets créés avec un brief et un masque PNG, revu dans l’application installée : [relevé](../verification/suite-2026-12-25/README.md). |
| I3 | Corriger ce que les séances 1 et 2 auront gêné. | À estimer | Chaque correction cite la séance et le geste. Le geste est rejoué. |
| I4 | Solder les petits restes : messages qui disent encore « pièces gelées », brouillon abandonné toujours proposé dans « Réglages à récupérer », correction en un clic absente des renforts alternatifs, code mort `MotifMenu.tsx` et `TrialDialog`. | S | Un test par comportement corrigé. Le code mort est retiré après recherche de ses usages. **Fait le 25 décembre**, revu dans l’application installée : [relevé](../verification/suite-2026-12-25/README.md#i4--petits-restes). |

#### J · La boucle Oxymax · J1 et J3 sans attendre, le reste après la première pièce mesurée

| ID | Travail | Taille | Contrôle d’acceptation |
|---|---|---:|---|
| J1 | Joindre les photos du coupon au relevé (reste de F2), avec leur autorisation. | M | Photo liée par empreinte à la série, au lot et à la révision. Une photo absente ou modifiée est signalée. Rien ne sort du poste. **Fait le 25 décembre**, revu dans l’application installée avec des photos fictives : [relevé](../verification/photos-coupon-2026-12-25/README.md). |
| J2 | Lire le coupon pas à pas : saisir les cotes série par série, puis proposer une mise à jour datée du profil. | M | Aucune règle ne change sans validation. Une série incomplète ne produit aucun seuil. |
| J3 | Montrer l’origine de chaque seuil actif : atelier, matière, brief ou valeur provisoire. Permettre de revenir à la règle de l’atelier. | M | Chaque seuil nomme sa source. Le retour relance l’analyse et s’annule. **Fait le 25 décembre**, revu dans l’application installée avec un profil fictif : [relevé](../verification/origine-seuils-2026-12-25/README.md). |
| J4 | Rapprocher un devis réel du lot demandé (F5.4). | S | Seulement avec un devis reçu. Un champ absent reste inconnu. |

#### K · Dessiner plus finement · après les séances, sauf demande

| ID | Travail | Taille | Contrôle d’acceptation |
|---|---|---:|---|
| K1 | Carte continue des largeurs de métal. | M | Sur des bandes de largeur connue, écart inférieur au pas affiché. Plus fin que la grille : « à mesurer ». Les constats exacts restent ceux de l’analyse. |
| K2 | Zones peintes à la place des seuls rectangles, sous la même règle `check_preserved`. | L | Une zone peinte et ses rectangles équivalents donnent les mêmes refus. Équivalent au clavier. Projets à rectangles lisibles. |
| K3 | Renfort guidé par la sensibilité. | L | À nombre de calculs égal, flèche au moins aussi basse que la recherche actuelle. Sinon garder l’actuelle. |

#### L · Un socle plus facile à modifier · au fil des lots touchés

| ID | Travail | Taille | Contrôle d’acceptation |
|---|---|---:|---|
| L1 | Registre des opérations du worker à la place des branches de [desktop_worker.py](../../src/oxypanel/desktop_worker.py). Un domaine à la fois (R7). | L | Mêmes réponses et mêmes refus sur le corpus. Une opération sans contrat ni politique d’écriture fait échouer un test. **Fait le 25 décembre, 132 opérations :** l’atelier (29), le dessin (22), les projets et l’import (32), les compositions (8), la comparaison de projets (4), les calculs (6), les études d’épaisseur (9), le dossier (3), les revues (10), les reprises (9). [Relevé](../verification/registre-operations-2026-12-25/README.md). |
| L2 | Découper [reinforcement_search.py](../../src/oxypanel/reinforcement_search.py), 1 483 lignes, et [geometry.py](../../src/oxypanel/geometry.py), 1 271 lignes (R3, R4). | L | Sorties identiques avant et après sur les 15 dessins du banc. |
| L3 | Réduire la liste Ruff, 107 fichiers (R8), et le poids de l’interface. | S par groupe | Compteur en baisse à chaque passage. JS principal ramené sous 500 Kio sans déplacer le poids vers `vendor`. **Premier passage le 25 décembre :** 472,9 Kio, `vendor` inchangé, liste de 112 à 107. [Relevé](../verification/poids-interface-2026-12-25/README.md). |
| L4 | Essai de fumée sous macOS et Windows. | M | Ouvrir, importer, analyser, exporter, fermer. Machine et version notées. Demande l’accès aux postes de Jérôme. |

**À mesurer avant d’en faire une tâche.** Rejeu partiel des recettes, Clipper2, camlib, ombre au sol, pont MCP local. Chacun attend un temps ou une gêne relevés, pas une envie. Les conditions sont aux [§13](#solidcraft) et [F5](#camlib).

**Migration native.** Elle ne démarre pas tant que les séances H2 n’ont pas montré une gêne que l’interface actuelle ne peut pas lever. La [phase 0](#migration) reste acquise.

**Ordre retenu.** I1, I2, I4, J1, J3 et L1 sont faits, ainsi qu’un premier passage de L3. Suit I3, dès que les deux premières séances sont rendues. J2 et J4 attendent une pièce mesurée et un devis reçu.

<a id="constats"></a>
## 2. État de chaque étape du parcours

| Étape | Acquis | Ce qui manque encore |
|---|---|---|
| 1. Choisir | 38 motifs, import, brouillons, bibliothèque de compositions, redressement des photos | Préférence des utilisateurs non mesurée |
| 2. Décrire | Brief, arbitrage D11, cinq familles de compositions rejouables hors ligne | Aucune mesure de gain face au parcours précédent |
| 3. Protéger et corriger | Règle unique `check_preserved`, correction en un clic, contours d’image recentrés sur le bord dessiné | Un dessin importé avant se retrace depuis son image (I2). Zones rectangulaires seulement (K2) |
| 4. Choisir un renfort | Jusqu’à trois solutions distinctes, longueur de pont limitée | Les autres solutions sont corrigées pendant la recherche (I4). Changer de renfort après « Annuler » demande une nouvelle recherche |
| 5. Évaluer l’usage | Scène, points de vue, intervalles, besoin comparé à la mesure | Aucun panneau posé pour vérifier |
| 6. Comprendre la tenue | Poids propre, champs, comparateur, rapport de validité par grandeur | Aucune pièce mesurée. Convergence Code_Aster non obtenue à 1,5 mm sur le feuillage renforcé |
| 7. Demander un devis | Fiche de questions, coupon, placement, dossier relu, réponse fournisseur | Aucun coupon découpé, donc aucune photo réelle. Aucune valeur confirmée par Oxymax |

### Mesures à conserver comme références

- **Mesurées le 20 décembre.** Sur 15 dessins, 9 constats éligibles dans 3 dessins, 5 levés, 3 réduits et 1 refus expliqué. Médiane 3,3 s par proposition ou refus, hors interface. Sur le passage profilé, 56 analyses complètes pour 81 appels, 24,61 s cumulées dans `_analyze` sur 54,33 s pour le banc entier. [Détail et protocole](../verification/roadmap-2026-12-20/README.md).
- **Construction du 20 décembre.** JS principal 532,15 Kio sur 533, total 2 122,8 sur 2 125. Les 170 fichiers de calcul préparés pour la démo web pèsent à eux seuls 177,37 Mio compressés dans la distribution. Taille stockée, données lues au lancement et mémoire résidente sont trois mesures différentes.
- **Après B1, le 21 décembre.** Le [suivi des budgets](../../desktop/scripts/check-bundle-budget.mjs) indique 538,4 Kio sur 539 pour le JS principal et 2 138,6 sur 2 140 au total. C6 l’a ramené à 490,3 et 2 120,5 le 22 décembre.
- **Construction du 24 décembre.** JS principal 516,6 Kio sur 520, total 2 346,7 sur 2 347, puis 2 348,6 sur 2 349 avec I1 et I2. Le poids est remonté avec les lots D à G. Il repasse au-dessus de la cible C6 (500 et 2 125), voir L3.
- **Construction du 25 décembre, après L3.** JS principal 472,9 Kio sur 480, total 2 364,8 sur 2 366. Le principal repasse sous la cible C6, pas le total.
- **Historique à remesurer.** La [sonde de novembre](../verification/fluidite-2026-11-09/README.md) relevait 54,3 images/s en médiane pour le zoom métal sous Tauri avec de fortes variations, et 54 à 72 ms pour une finition déjà affichée après correction. Le déplacement des 6 669 cercles a déjà bénéficié d’un aperçu temporaire. Conserver ce cas de non-régression.
- **Données manquantes.** [Relevé manuel](../../benchmarks/claustras-oxymax/releves.csv) vide hors en-tête. Le bénéfice en temps pour un concepteur et la préférence visuelle restent à mesurer. Les observations d’écran viennent de la [recette des 16 et 17 décembre](../verification/recette-demo-2026-12-16/README.md). Aucune nouvelle inspection en fenêtre, mesure GPU, campagne FEM ou qualification de pièce dans ce bilan.

<a id="premiere"></a>
## 3. A · Garantir l’intention du dessinateur

| ID | Travail | Recette bloquante |
|---|---|---|
| A1 | Dans [prepareRepair](../../desktop/src/hooks/useProjectActions.ts), transmettre les rectangles du projet et panneau actifs avec `repair_finding`. Réutiliser le contrat existant. Vérifier le champ dans [le test d’action](../../desktop/tests/useProjectActions.test.mjs). | 02-bambou, premier col, rectangle [115, 110, 25, 25] en mm. Les quatre ponts sont refusés, la cause est lisible et la révision ne change pas. Sans zone, le même pont est proposé. Une zone éloignée demeure intacte. **Fait le 20 décembre**, recette rejouée avec le moteur réel, pas revue en fenêtre ([preuve](../verification/roadmap-2026-12-20/README.md#a1--la-correction-en-un-clic-transmet-les-zones-protégées)). |
| A2 | Créer une règle commune de préparation et d’application. Associer une proposition à sa révision, son panneau, ses zones et ses paramètres. Distinguer « Conserver le dessin » et « Réserver du métal plein ». Contrôler pont libre, liaison d’îlot, épaississement, remplissage, recette et historique. | Changer une zone après l’aperçu force un nouveau calcul. Aucune commande ne peut modifier silencieusement le dessin verrouillé. Si l’opération ne sait pas le garantir, l’expliquer et bloquer l’application. Tester conflit, contact au bord, 0/16/17 zones, changement de projet et de dimensions. **Fait le 21 décembre** : règle unique `check_preserved` (aire + topologie + longueur de contour dans la zone, inspirée de Rattle/AnTT), transmise et vérifiée à la préparation, l’aperçu, l’application, annuler/rétablir et l’application de recette ; contrats TypeScript et Rust mis à jour (`tests/test_protected_zones_a2.py`, pas encore revu en fenêtre). |
| A3 | D11. Consigner dans le brief le choix, l’auteur, le motif, la date, les valeurs avant/après, l’unité et la référence de règle. Conserver le brouillon avant création puis joindre la décision au projet par la voie d’écriture actuelle. | Annuler ne modifie rien. Rouvrir restitue le choix. Modifier cible, tolérance, règle, profil ou format réouvre l’arbitrage. Un ancien projet sans décision reste lisible et ne reçoit aucun accord implicite. **Fait le 21 décembre** : arbitrage D11 typé et validé *fail-closed* dans le brouillon, `cutting-brief.json`, la fiche de décision (`Étude` maintient `usage_fit` en revue) et le manifeste atelier (`tests/test_brief_arbitration_a3.py`, pas encore revu en fenêtre). |
| A4 | Corriger les cinq irritants restants. Afficher la cause d’import et « Choisir un dossier », espacer le statut de vis-à-vis, formater « 1 constat de moins », réserver une ligne de message indépendante, gérer Alt+3 après fermeture d’une liste. | Tester clair/sombre et navigation clavier à 100 et 200 %. Aucun raccourci ne change l’arrière-plan d’un dialogue ou d’une liste ouverte. Fermée, la liste garde un accès prévisible aux étapes. L’import reprend sans nouvelle saisie. **Fait le 21 décembre** : cause explicite + reprise d’import sans ressaisie sur « Choisir un dossier », espacement `.privacy-sightlines`, `formatFindingsDelta` (« 1 constat de moins »), ligne indépendante `.shell-reason-bar`, et `Alt+1..4` actif sur `<select>` fermé mais bloqué sur dialogue ou liste ouverte (`desktop/tests/a4Irritants.test.mjs`, pas encore revu en fenêtre). |
| A5 | Créer les mesures reproductibles du §14. Rapprocher D3, D22, D25 et les protections du [compte rendu](../verification/recette-demo-2026-12-16/README.md). Réconcilier [le registre historique](ETAT_REGISTRE.md) avec les preuves avant de le mettre à jour. | Conserver la distinction « testé », « revu dans l’application » et « vu sur écran réel ». Rejouer une restauration après cinq recherches, vérifier pièces, propositions et rapports. Toute vérification physique non faite reste ouverte. **Fait le 21 décembre** : [benchmark_a5_baseline.py](../../scripts/benchmark_a5_baseline.py), [a5-baseline.json](../verification/roadmap-2026-12-20/a5-baseline.json), [test_backup_restore_after_searches_a5.py](../../tests/test_backup_restore_after_searches_a5.py), compte rendu et registre réconciliés. |

### Arbitrage D11 livré dans A3

L’auteur du brief décide de l’intention. La personne habilitée au profil atelier valide séparément une règle sourcée. Le brouillon conserve le choix avant création. Le projet, la fiche et le manifeste du dossier de consultation reprennent cette décision sans modification du journal gelé.

Exemple du pilote avec 30 % de métal ± 5 points. Le métal couvre entre 25 et 35 % du panneau, donc l’ouverture entre 65 et 75 %. Un maximum d’ouverture provisoire de 50 % est incompatible sur toute la plage.

1. **Ajuster la cible.** Proposer 55 % de métal ± 5 pour rendre toute la plage compatible avec cet exemple. Afficher le changement de composition attendu. Exiger une validation, puis vérifier le dessin réel.
2. **Explorer malgré l’écart.** Enregistrer la justification, garder l’avertissement et la mention « Étude ». Conserver les blocages de fabrication. Une demande d’avis identifie la dérogation recherchée.
3. **Revenir au brief.** Garder les saisies, sans génération ni coût. Si une partie seulement de la plage dépasse la règle, montrer la plage compatible et contrôler chaque variante.

Séparer dans l’interface la proportion de métal de face, l’ajour et la part de la cible masquée depuis un point de vue. Les deux premières sont complémentaires sur la même surface de référence. La troisième dépend de la scène.


<a id="creation"></a>
## 4. B · Explorer plusieurs compositions à partir du même brief

**Parcours cible.** L’auteur importe une branche, dessine la zone où les feuilles doivent rester intactes et indique « cacher la terrasse quand je suis assis, garder du ciel au-dessus ». L’application propose des compositions réellement différentes, explique ce qui varie, puis laisse combiner le bas d’une variante et le haut d’une autre. Seule la composition choisie devient une révision après contrôle.

| ID | Travail | Critère de sortie |
|---|---|---|
| B1 | Enrichir [le brief](../../desktop/src/cuttingPrompt.ts) de champs facultatifs pour rythme, zones denses, direction dominante, degré d’asymétrie, détail à préserver, répétitions interdites et point de vue. Présenter cinq commandes courantes, les autres en détail. | Un brief texte seul reste valable. On peut expliquer quels paramètres ont effectivement piloté le dessin, et lesquels restent des indications pour l’image. **Fait le 21 décembre** : `CompositionIntent` (5 commandes courantes + 2 en détail), `explainCompositionDrivers`, persistance brouillon *fail-closed* (`cuttingPrompt.test.mjs`, `cuttingDraft.test.mjs`). |
| B2 | Ajouter à [la recette](../../src/oxypanel/recipe.py) une description reproductible des grandes lignes, amas, zones sans feuilles et attaches. Commencer par le bambou. Sauver version du générateur, graine, cotes, verrouillages et liens vers la source. | Rejouer hors ligne une recette déterministe donne la même géométrie normalisée. Les anciens projets restent ouvrables sans adoption forcée. Pour une IA non déterministe, le lien par empreinte devra être complété par l’archive de la sortie en B5. **Moteur livré le 21 décembre** : [composition_recipe.py](../../src/oxypanel/composition_recipe.py) (étape `composition` dans `recipe.py`, 3 mises en page bambou, graine, version, bandes denses, zone sans feuilles, attaches, réserves pleines, `source_links`, rejeu normalisé identique hors ligne ; [test_composition_recipe_b2.py](../../tests/test_composition_recipe_b2.py)). |
| B3 | Produire localement un petit ensemble borné de compositions, filtrer les doublons par empreinte puis différence de silhouette et répartition par bande. Présenter jusqu’à trois cartes à même échelle avec un témoin fixe. | Une simple translation ou un changement de graine sans effet ne remplit pas une carte. Quand il n’existe qu’une option admissible, décrire les rejets. Garder l’original accessible. **Fait le 21 décembre** : règle v2 « entièrement vide » (`opening_mode='clear'`, rejeu v1 conservé), moteur [composition_variants.py](../../src/oxypanel/composition_variants.py) (9 candidats, dédoublonnage par empreinte puis silhouette alignée en translation, protection A2, lecture seule), contrats TS/Rust (corpus 101 opérations) et comparateur différé [CompositionVariantsPanel.tsx](../../desktop/src/CompositionVariantsPanel.tsx) ([test_composition_variants_b3.py](../../tests/test_composition_variants_b3.py), pas encore revu en fenêtre). |
| B4 | Donner quatre actions sur une variante, « Épingler », « Varier le rythme », « Conserver cette partie », « Reprendre ici ». Afficher les conséquences sur métal, nombre d’amorçages estimé, longueur de coupe et zones modifiées. | Comparer A et B, revenir à A, en dériver C puis fermer sans appliquer ne change aucune révision. L’action de combinaison reconstruit les raccords et repasse tous les contrôles. **Fait le 21 décembre** : combinaison reproductible `combine` en v2 avec raccord horizontal reconstruit dans [composition_recipe.py](../../src/oxypanel/composition_recipe.py), opération lecture seule `derive_composition_variant` (`vary_rhythm` / `combine_band`) + `compute_consequences` dans [composition_variants.py](../../src/oxypanel/composition_variants.py), contrats TS/Rust (corpus 102 opérations) et les 4 actions + deltas dans [CompositionVariantsPanel.tsx](../../desktop/src/CompositionVariantsPanel.tsx) ([test_composition_variants_b4.py](../../tests/test_composition_variants_b4.py), [compositionVariantsB4.test.mjs](../../desktop/tests/compositionVariantsB4.test.mjs), pas encore revu en fenêtre). |
| B5 | Réserver la génération d’image aux changements de composition. Archiver localement la sortie choisie et vérifier son empreinte à la réouverture. Exposer le gabarit noir/blanc, le masque autorisé, l’échelle et le résultat réinséré par [ai_retouch.py](../../src/oxypanel/ai_retouch.py). Montrer en amont ce qui sortirait de la machine. | Sans modèle local, garder paramètres et import. Aucun envoi externe automatique. Sur dépassement de délai, image inversée, mauvais rapport, couture tangente ou proposition vide, conserver le projet et permettre une reprise ciblée. **Fait le 21 décembre** : aperçu lecture seule `prepare_ai_retouch_handoff` (gabarit noir/blanc, masque autorisé, échelle, divulgation explicite sans envoi automatique), archivage local de `template.svg`/`mask.svg` + vérification SHA-256 à la réouverture (`verify_archives` sur `open_project`), détection et reprise ciblée (`ai_retouch_inverted`, `ai_retouch_aspect`, `ai_retouch_tangent_seam`, `ai_retouch_empty`, interruption) dans [ai_retouch.py](../../src/oxypanel/ai_retouch.py), [actionableError.ts](../../desktop/src/actionableError.ts) et [AiRetouchPanel.tsx](../../desktop/src/AiRetouchPanel.tsx), contrats TS/Rust (corpus 103 opérations) ([test_ai_retouch_b5.py](../../tests/test_ai_retouch_b5.py), [aiRetouchB5.test.mjs](../../desktop/tests/aiRetouchB5.test.mjs), pas encore revu en fenêtre). |
| B6 | Étendre les modèles par famille après validation du bambou. Conserver source, droits, fournisseur, version, paramètres, durée, coût connu et nombre d’essais. Proposer une bibliothèque locale de compositions retenues, avec copie indépendante. | Cinq briefs, trois tirages par méthode, un tirage interrompu et deux briefs inconnus à part. Aucun fichier client dans le corpus partagé sans accord. Vérifier la réouverture et l’export hors ligne. **Fait le 21 décembre** : 5 familles complètes (`bamboo`, `branches`, `foliage`, `waves`, `lattice` — 15 mises en page) dans [composition_recipe.py](../../src/oxypanel/composition_recipe.py) et [composition_variants.py](../../src/oxypanel/composition_variants.py), bibliothèque locale avec provenance complète, exclusion des fichiers client et copie indépendante hors ligne dans [composition_library.py](../../src/oxypanel/composition_library.py), étape `composition` ajoutée à `RecipeStep`, contrats TS/Rust (corpus 106 opérations) et sélecteur 5 familles + bibliothèque dans [CompositionVariantsPanel.tsx](../../desktop/src/CompositionVariantsPanel.tsx) ([test_composition_families_library_b6.py](../../tests/test_composition_families_library_b6.py), pas encore revu en fenêtre). |

<a id="b3"></a>
### B3 · Du brief au choix réversible

**Régler d’abord la promesse de la fenêtre.** Sur le [cas reproductible de graine 42](../verification/roadmap-2026-12-20/README.md#b3-f5), 17,34 % de la zone demandée reste en métal. La recette v1 écarte les feuilles, mais des cannes et des attaches peuvent traverser la zone. La nommer « sans feuilles » et garder son rejeu identique. Pour proposer « entièrement vide », versionner la règle, mesurer l’intersection finale avec le métal et refuser tout empiétement au-delà de la tolérance d’aire documentée en mm². Ne jamais couper automatiquement une attache pour satisfaire la demande.

| Ordre | Travail | Cas à faire passer avant B4 |
|---|---|---|
| 1 · Relier | Compléter l’ajout et la modification dans les [contrats](../../desktop/src/services/contracts/requests.ts) et l’[éditeur de recette](../../desktop/src/RecipePanel.tsx). Tester une requête émise par le client et décodée après passage par le worker, avec corpus Rust R7. | Le champ `dense_zones` du brief pilote `dense_band` pour bas, centre, haut ou aucune. Gauche et droite restent des indications d’image tant que le moteur ne les gère pas. Une version inconnue est refusée sans écriture. |
| 2 · Protéger | Distinguer une réserve pleine B2, une zone de dessin inchangée A2 et une ouverture. Contrôler les trois sur la géométrie finale. | En cas de conflit, localiser le rectangle et écarter la variante. Une feuille protégée garde aussi ses vides. Toute proposition expire si la révision, le panneau, le brief, le profil ou les zones changent. |
| 3 · Diversifier | Essayer au plus 9 candidats au départ, soit 3 dispositions × 3 graines consignées. Après dédoublonnage par empreinte, comparer le motif hors cadre et attaches fixes, aligné en translation, puis la part de métal par tiers bas, milieu et haut. | Publier l’aire de la différence symétrique divisée par celle de l’union, les trois écarts de densité et les seuils choisis sur des paires annotées. Rejeter une translation seule. Des densités égales ne suffisent pas à éliminer deux silhouettes différentes. Rejouer dans le même ordre. |
| 4 · Comparer | Afficher le témoin fixe puis au plus deux alternatives. Donner métal, ajour, masse nette estimée, longueur nominale, contours fermés et alertes de chaque dessin. Conserver la mention « Étude » de D11. | Aucune carte de remplissage. Afficher les raisons des rejets et distinguer un calcul interrompu d’une recherche épuisée. Fermer sans appliquer ne change ni révision ni recette. À l’application explicite, revérifier A2 et réanalyser la pièce retenue. |

**Limite de la comparaison.** À enveloppe, matière, épaisseur et quantité identiques, alléger le motif réduit sa masse nette sans nécessairement réduire le nombre de tôles. Afficher séparément le métal de la pièce (G1), les indicateurs de coupe (F3) et l’estimation de matière du lot (F5). Aucun placement sur tôle dans la boucle de génération.

### Cinq directions à dessiner et à évaluer

| Famille | Variation de grande échelle | Détail et renfort à essayer | Piège à rechercher |
|---|---|---|---|
| Bambou | Bosquet décentré, rideau vertical ou ouverture diagonale | Placer une attache dans le prolongement d’un nœud, conserver la pointe libre | Pont horizontal qui clôt une ouverture importante |
| Ramures | Tronc unique, deux arbres bord à bord ou canopée continue | Bifurcation secondaire tangente à la branche | Extrémité isolée après séparation des panneaux |
| Feuillage | Grandes masses en bas, feuilles espacées en haut, réserves de lumière irrégulières | Renforcer la nervure puis arrondir son pied | Barre droite de 54 mm sur 03-feuillage |
| Vagues | Grande houle lente, interférences de deux rythmes ou rubans obliques | Rejoindre deux courbes sur une crête | Longue languette libre et fente qui se pince |
| Treillis | Maille régulière, gradient local ou transition de direction | Élargir les nœuds proches des bords et poteaux | Densité locale de coupe et alignement trop fragile au joint |

**Évaluation créative.** Faire juger les silhouettes sans patine, puis la matière en contexte. Demander « Laquelle garderiez-vous ? », « Quel détail a disparu ? », « Où voyez-vous le renfort ? ». Mesurer séparément la préférence, la fidélité aux éléments protégés et le nombre de variantes qui passent les contrôles. Une belle image ne compense pas une attache manquante.

<a id="performance"></a>
## 5. C · Réduire les attentes et isoler les coûts

Les objectifs ci-dessous sont des hypothèses de travail sur le poste Linux de référence. Fixer la charge machine, les versions et le cas avant de conclure. Les valeurs d’interface nécessitent un nouveau point zéro sur la même surface de rendu.

| ID | Hypothèse et modification à essayer | Test de décision |
|---|---|---|
| C1 | Instrumenter dans [le service](../../desktop/src/services/workerScheduler.ts) et le worker la file, le démarrage, le décodage, l’analyse, la sérialisation, la réception et la première trame utile. Distinguer annulation demandée, effective et résultat ignoré. | Une action porte un identifiant du début à la fin. Traces locales facultatives sans dessin ni prompt. Surcoût médian inférieur à 3 % sur le banc témoin ou instrumentation désactivée hors diagnostic. **Fait le 21 décembre** : instrumentation opt-in désactivée par défaut dans [worker_trace.py](../../src/oxypanel/worker_trace.py) (`ACIER_CORTEN_TRACE` / `ACIER_CORTEN_TRACE_FILE`), [desktop_worker.py](../../src/oxypanel/desktop_worker.py), [workerTrace.ts](../../desktop/src/services/workerTrace.ts), [workerScheduler.ts](../../desktop/src/services/workerScheduler.ts) et [workerService.ts](../../desktop/src/services/workerService.ts) : identifiant d'action unique de bout en bout, phases `read`/`decode`/`execute`/`serialize`/`queue`/`worker`/`firstFrame`, 4 états d'annulation (`requested`, `effective_before_start`, `effective_in_flight`, `ignored_result`), zéro fuite de dessin/prompt/chemin ([test_worker_trace_c1.py](../../tests/test_worker_trace_c1.py), [workerTraceC1.test.mjs](../../desktop/tests/workerTraceC1.test.mjs)). |
| C2 | Dans [le calcul de règles](../../src/oxypanel/cutting_workflow.py), préparer une seule fois les entrées immuables d’une recherche sous la révision verrouillée. Réutiliser le cache existant de 16 entrées. Compter succès, échecs et clés réellement distinctes. | Modifier une seule entrée à la fois, dont source, épaisseur, site, profil, matière, référence de stock, échelle raster et brief. Résultat identique au recalcul forcé pour chacune. Aucune réponse empruntée à un autre projet. **Fait le 21 décembre** : `PreparedProjectAnalysis` + `prepare_project_analysis` dans [cutting_workflow.py](../../src/oxypanel/cutting_workflow.py), portée par projet + compteurs `hits`/`misses`/`distinct_keys` (`analysis_cache_stats`, `force_recalculate`) sur le cache LRU de 16 entrées dans [geometry.py](../../src/oxypanel/geometry.py), branché sur `finding_repair`, `reinforcement_search`, `composition_variants`, `corrections` et `ai_retouch` ([test_cutting_cache_c2.py](../../tests/test_cutting_cache_c2.py)). |
| C3 | Profiler les différences géométriques, les zones fines et la grille de planéité par candidat. Éliminer les candidats géométriquement identiques avant analyse. Réutiliser les objets préparés si la géométrie est strictement identique. | Comparer scores, gagnant, code, sévérité, position, contour et justification sur les 15 SVG et des cas adverses. Une différence inexpliquée retire l’optimisation. Garder une analyse intégrale du résultat. **Fait le 22 décembre** : `shapely.prepare` + réutilisation par panneau des index `Openings.hole_indexes` (`holes`, `STRtree`) dans `_metal_residue`, cache LRU borné (512 entrées) par découpe et règle dans `_all_cutout_findings`, extraction vectorisée (`shapely.get_parts` + `shapely.area`) dans `polygons`/`_thin_zones` ([geometry.py](../../src/oxypanel/geometry.py)), cache LRU (8 entrées) de grille et masque binaire préparé dans `flatness.metal_mask` ([flatness.py](../../src/oxypanel/flatness.py)), dédoublonnage par `metal_signature` et réutilisation des comptages de vides initiaux avant analyse dans [finding_repair.py](../../src/oxypanel/finding_repair.py) et [reinforcement_search.py](../../src/oxypanel/reinforcement_search.py). Mesure solo sur les 9 constats des 15 SVG du comparatif hybride : `repair_total` **31,40 s → 23,31 s (−25,8 %)**, médiane **3,30 s → 2,61 s (−20,9 %)**, temps horloge **43,49 s → 34,99 s (−19,5 %)**, zéro écart de parité face au recalcul forcé ([test_geometry_c3_parity.py](../../tests/test_geometry_c3_parity.py)). |
| C4 | Mesurer séparément génération, maillage, résolution, vérification et écriture. La recherche a déjà un groupe de calcul parallèle. Tester 1, 2 et 3 tâches selon mémoire cumulée disponible, inclure le coût des processus enfants et conserver l’ordre de sélection. | Même entrée et même budget donnent le même classement indépendamment de l’ordre de retour. Aucun dépassement de mémoire silencieux. En cas de manque, réduire la concurrence, puis expliquer l’impossibilité. Garder l’original si interrompu. **Fait le 22 décembre** : mémoire lue avant chaque lot, tâches réduites puis refus chiffré, calcul coupé repris seul, durées par étape ([search_capacity.py](../../src/oxypanel/search_capacity.py)). Mêmes renforts à 1, 2 et 3 tâches sur bambou et ramures avec CalculiX. Le gain de la troisième tâche est faible : la lecture des résultats sature le processus Python ([mesures](../verification/roadmap-2026-12-20/README.md#c4)). |
| C5 | Autoriser un aperçu progressif de la meilleure piste géométrique pendant la recherche, avec une étiquette « Calcul en cours ». Rendre l’abandon disponible entre les lots. Réutiliser seulement les résultats complets de même cas, version et maille. | Un résultat de criblage ne peut pas être appliqué comme solution vérifiée. Après annulation puis réouverture, aucune proposition fantôme, aucun verrou résiduel, aucune opération d’écriture relancée automatiquement. **Fait le 22 décembre** : aperçu « Calcul en cours · piste non vérifiée » sans action possible, arrêt en moins d’une seconde au lieu de 17 s sur bambou, criblages terminés repris à la relance avec un résultat identique ([search_resume.py](../../src/oxypanel/search_resume.py), [mesures](../verification/roadmap-2026-12-20/README.md#c5)). Aperçu revu dans l’application réelle et arrêt corrigé pendant la préparation du calcul fin ([C7](../verification/roadmap-2026-12-20/README.md#c7)) ; Windows et macOS non essayés. |
| C6 | Mesurer les imports initiaux via [Vite](../../desktop/vite.config.ts). Reporter les dialogues rares et les données de galerie non visibles, sans cascades de chargement. Réduire les champs inutiles du premier échange, puis charger les détails à la demande. | Cible `main` ≤ 500 Kio, JS total ≤ 2 125 Kio. Mesurer aussi les octets réellement lus jusqu’au premier projet. Aucun déplacement de poids vers `vendor` sans gain observé. **Fait le 22 décembre** : `main` 490,3 Kio, total 2 120,5 Kio, `vendor` inchangé, 26 % d’octets en moins jusqu’au premier projet. Quand le moteur n’est pas encore prêt, un projet s’ouvre en 0,22 s au lieu de 0,67 s ([mesures](../verification/roadmap-2026-12-20/README.md#c6)). Zoom et dépôt de fichier (événement simulé) vérifiés dans l’application réelle. |
| C7 | Tester deux sorties de construction distinctes. Conserver les jeux gzip complets pour le navigateur. Inventorier les chemins natifs qui lisent les démonstrations, puis n’embarquer que les ressources requises pour le bureau ou un lot local explicite. | Mesurer construction froide, incrémentale, taille installée et démarrage. Cible de 150 Mio économisés dans la sortie bureau si la parité hors ligne est démontrée. Tester les 38 motifs et les secours sans réseau. Conserver le paquet actuel si une fonctionnalité est perdue. **Fait le 22 décembre** : 171 Mio de moins (383,7 → 212,7) en retirant les informations de débogage, sans toucher aux données. Les 38 motifs donnent les mêmes résultats réseau coupé. Une seconde sortie est écartée : le bureau utilise toutes les données de calcul ([mesures](../verification/roadmap-2026-12-20/README.md#c7)). Windows et macOS non essayés. |
| C8 | Mesurer les transactions de dessin, le transfert des buffers, les allocations Three et la libération au changement de projet. Préparer les cartes de finition hors du fil principal lorsque la mesure le justifie. | Après 30 cycles ouverture, fermeture et changement de matière, aucune croissance continue des textures, abonnements ou tampons. Mémoire stabilisée à +10 % maximum après échauffement à scène identique. **Fait le 22 décembre, avec une réserve** : deux fuites corrigées dans une vue gardée ouverte (40 changements de matière : 372 → 8,7 Mo de tableaux, 77 → 13 tampons). Dans le navigateur, +5 % entre les cycles 5 et 30. Dans l’application, les objets sont constants, mais la mémoire du processus oscille trop pour démontrer +10 % ([mesures](../verification/roadmap-2026-12-20/README.md#c8)). Windows et macOS non essayés. |

### Budgets d’expérience à confirmer

| Parcours et population | Point de départ | Cible proposée | Garde-fou |
|---|---|---|---|
| Saisie, sélection, retour visuel | À mesurer sur le binaire du jour | p95 ≤ 100 ms pour le premier retour | Aucune frappe perdue, virgule conservée |
| Glisser le motif dense, zoom métal | Historique du §2 | p95 de trame ≤ 25 ms sur GPU réel à 60 Hz, moins de 1 % au-delà de 50 ms | Géométrie exacte au repos, même échelle et résolution |
| Analyse après épaisseur, motif dense | 694 ms au p95 historique du [pilote](../../benchmarks/claustras-oxymax/README.md#résultats-ia-et-performances) | p95 ≤ 500 ms, même protocole | Vérification intégrale sans cache à part |
| Correction en un clic | 3,3 s médianes sur 9 cas | Médiane ≤ 2 s et p95 ≤ 4 s sur séries répétées | Aucune perte de correction valide ni refus masqué |
| Recherche sur ramures 900 × 1 800 | 327 s historiques | Réduire de 30 % la médiane reconstituée, environ 229 s si le témoin se confirme | Même cas, candidats, budget, qualité de maille et confirmation |
| Démarrage froid et ouverture répétée | À relever séparément | −20 % sur le plus lent, aucune régression > 5 % sur l’autre | Même bibliothèque, même paquet fonctionnel |
| Disque après recherche | 2 à 5 Mo observés sur le banc après nettoyage | Garder ce niveau sur les mêmes cas et réussir cinq recherches puis restauration | Conserver bilans et preuves nécessaires à la relecture |

**Méthode.** Un passage de chauffe séparé, puis 30 répétitions par petit cas, avant/après alternés, médiane et p95 au rang supérieur par cas. Pour les gestes, au moins 5 passages de 240 trames. Pour les calculs longs, 3 répétitions initiales, publier les trois temps et la médiane, sans p95. Présenter séparément les refus, annulations, erreurs et temps morts. N’adopter un chemin rapide que si le gain se reproduit sur une seconde session et que l’égalité métier est satisfaite. Un test de budget dépendant du matériel reste isolé de la suite rapide.

<a id="graphisme"></a>
## 6. D · Faire du dessin la référence visuelle

Garder les étapes [Motif, Découpe, Dossier atelier](../../desktop/src/journeyContract.ts). Conserver le fond minéral et les couleurs charbon et Corten de la [direction existante](DIRECTION_ATELIER.md). Une action principale par état. Une même feuille doit rester sous le pointeur quand on passe de la silhouette à la carte des constats.

| ID | Intervention | Vérification observable |
|---|---|---|
| D1 | Bibliothèque. Montrer la silhouette exacte par défaut, le format et la famille. Séparer « Mes projets », « Collection » et « Cas techniques ». Ajouter recherche par motif, usage, densité et nombre de panneaux, mémoriser le dernier filtre. | Trouver un bambou, rouvrir un import et accéder à un cas technique au clavier. Les propriétés absentes s’affichent comme inconnues. Aucun calcul mécanique au défilement. **Fait le 23 décembre**, revu dans l’application installée : [compte rendu](../verification/bibliotheque-2026-12-23/README.md). |
| D2 | Atelier. Centre réservé à la tôle, réglages à gauche, constats à droite. En largeur réduite, un seul volet à la fois. Conserver zoom, centre, sélection, défilement et valeurs de saisie par contexte. | À 960 × 540 points, les actions Appliquer et Abandonner restent atteignables. Message visible dans le volet actif ou en bandeau. Réouvrir rend le focus à la commande attendue. **Fait le 23 décembre**, revu dans l’application installée : [compte rendu](../verification/atelier-2026-12-23/README.md). |
| D3 | Plan 2D. Un mode noir métal, blanc vide. Superposer à la demande réserves pleines, protections, ajouts, retraits, traits de coupe et risque local. Doubler couleur par hachures, contour et texte. Prévoir une loupe de raccord avec cote locale. | Un clic sur un constat centre sa région. L’élément reste identifié après zoom. Une largeur non déterminée affiche « À mesurer ». Un mode monochrome permet de distinguer ajout, retrait et verrouillage. **Fait le 23 décembre**, revu dans l’application installée : [compte rendu](../verification/plan-2d-2026-12-23/README.md). |
| D4 | Comparateur. Vues côte à côte, volet coulissant avant/après et différence seule. Verrouiller cadrage, coupe, lumière et échelle du champ. Montrer les écarts signés avec unité et l’origine de chaque mesure. | Un pont apparaît au même endroit dans les deux vues. En cas d’appuis, charges, unités ou grandeurs incompatibles, désactiver le delta et afficher précisément pourquoi. **Fait le 23 décembre**, revu dans l’application installée : [compte rendu](../verification/comparateur-2026-12-23/README.md). |
| D5 | Rendu matière. Réutiliser [les scans et la scène](../../desktop/src/view3d/sceneController.ts). Tester studio neutre, jardin à contre-jour et lumière rasante. Verrouiller l’échelle des grains, distinguer faces et chants. Indiquer « aspect indicatif ». | Les ajours traversent la plaque à angle rasant. Le chanfrein visuel éventuel ne modifie aucune cote. Patine, heure et lumière ne changent ni DXF, ni masse, ni résultat mécanique. **Fait le 23 décembre**, revu dans l’application installée : [compte rendu](../verification/rendu-matiere-2026-12-23/README.md). |
| D6 | Mise en situation. Choisir la distance et la hauteur des yeux, représenter le sol, les supports connus et une cible devant ou derrière le claustra. Ajouter une photo locale comme fond optionnel avec repère de taille et horizon. | Les éléments de décor et les fixations non calculées portent une légende. Une photo sans référence n’autorise aucune mesure. Tester une scène sans texture et le retour 2D après perte du contexte GPU. **Fait le 24 décembre**, revu dans l’application installée : [compte rendu](../verification/mise-en-situation-2026-12-24/README.md). |
| D7 | Accessibilité. Réutiliser Geist, Lucide, les tokens de [workbench.css](../../desktop/src/workbench.css) et les contrôles Base UI. Séparer couleurs scientifiques et couleurs d’état. Ajouter descriptions textuelles, saisie numérique équivalente au geste, mouvement réduit et focus visible. | Vérifier clair/sombre, taille 100/200 %, zoom, ordre Tab, Échap, flèches, annonce de fin et d’erreur. Cibles internes de contraste 4,5:1 pour texte courant et 3:1 pour repères utiles. Lecture d’écran humaine à planifier séparément. **Fait le 24 décembre**, revu dans l’application installée, sans lecteur d’écran : [compte rendu](../verification/accessibilite-2026-12-24/README.md). |

**Trois sorties distinctes.** Planche client avec silhouette, dimensions, mise en situation et variante choisie. Planche atelier avec repères, échelle, conventions, révision, quantité et réserves. Rapport de calcul avec pose, charge, unités, amplification, incertitudes et diagnostics. Exporter le plan de coupe sans patine, ombre, légende ni déformation. Chaque sortie cite la même révision ou signale explicitement son ancienneté.


<a id="composition"></a>
## 7. E · Dessiner pour le lieu et la série

| ID | Travail | Recette |
|---|---|---|
| E1 | Ajouter à la scène un besoin explicite, par exemple « depuis la rue, au plus 15 % de cette cible visible ». Enregistrer le sens de l’inégalité, la cible, la tolérance de mesure et les points d’observation. | Valeur purement illustrative. Une mesure valide à 16 % échoue pour une limite à 15 % sans tolérance. Sans cible, afficher « Mesuré, objectif non défini ». Modifier le joint, la hauteur, le panneau ou l’épaisseur invalide la mesure. **Fait le 24 décembre**, revu dans l’application installée : [compte rendu](../verification/lieu-serie-2026-12-24/README.md). |
| E2 | Étendre [les lignes de vue](../../src/oxypanel/occlusion.py) à une liste de situations nommées, assis, debout, étage et passage latéral. Montrer la moins favorable et les fuites aux joints. | Tester plaque pleine, cadre seul, poteau masquant et jour entre deux plaques. Doubler la résolution pour vérifier les cas proches de la cible. Si l’incertitude change le verdict, demander une revue. Le doublement est remplacé par un calcul exact. **Fait le 24 décembre**, revu dans l’application installée : [compte rendu](../verification/lieu-serie-2026-12-24/README.md). |
| E3 | Adapter la composition à un format en verrouillant cadre, perçages, réserves fonctionnelles et zones fixes. Proposer recadrage ou redistribution du motif, avec résultat avant/après coté. | De 900 × 1 800 à 914,4 × 1 828,8 mm, conserver les cotes fonctionnelles. Réanalyser chaque attache. Si une zone sort des limites, demander son repositionnement avant application. **Fait le 24 décembre**, revu dans l’application installée : [compte rendu](../verification/lieu-serie-2026-12-24/README.md). |
| E4 | Sur un canevas commun, choisir motif répété, miroir ou panorama continu. Introduire largeur réelle des montants, intervalle, sens de lecture et jeu de montage déclaré. Découper par pièce puis restaurer les marges. | Deux puis trois panneaux, avec et sans poteau. Chaque pièce est autonome, identifiée et orientée. Aucune liaison nécessaire à la tenue ne franchit un vide. L’aperçu remonté concorde avec les DXF relus. **Fait le 24 décembre**, revu dans l’application installée : [compte rendu](../verification/lieu-serie-2026-12-24/README.md). |
| E5 | Faire évoluer localement le motif en réponse à une fuite de visibilité, avec conservation du reste de la composition. Quantifier changement de masse, de contour et de vis-à-vis par variante. | Sur le cas « terrasse assise », proposer de densifier seulement la bande utile. Si l’intimité et les règles sont incompatibles, montrer la contrainte limitante et permettre de revoir l’implantation. **Fait le 24 décembre**, revu dans l’application installée : [compte rendu](../verification/lieu-serie-2026-12-24/README.md). |

<a id="laser"></a>
## 8. F · Relier chaque décision de coupe à une donnée vérifiable

Oxymax cite le Corten et S355J2WP dans sa [présentation des nuances](https://www.oxymax.fr/clients/agenceur-mobilier-urbain-decoration/). Les dimensions de ses [tables de découpe](https://www.oxymax.fr/nos-services/decoupe-laser/) servent à écarter un dépassement de capacité. Pour commander une plaque précise, il reste à établir la référence de tôle, son épaisseur, son format utile et les règles applicables au dessin. Garder la date du [relevé embarqué](../../src/oxypanel/data/oxymax_public.json) tant que son inventaire complet n’a pas été révisé.

| ID | Livrable | Contrôle d’acceptation |
|---|---|---|
| F1 | Préparer immédiatement une fiche de questions à partir du [pilote](../../benchmarks/claustras-oxymax/README.md#demande-préparée-pour-oxymax). Demander nuance exacte, format, épaisseur/tolérance, procédé, pont court et long, trou, fente, rayon, bord, densité, amorçage, voile, manutention et convention DXF. Pour le placement, demander aussi format brut et surface utile, rives, espacement, rotations admises, sens de face et prise en charge du trait et des entrées de coupe. | Chaque valeur a unité, domaine, statut, source datée et personne qui confirme. Distinguer « publié », « hypothèse », « confirmé pour ce dossier » et « à reconfirmer ». L’envoi et la commande restent des décisions de Jérôme. **Fait le 24 décembre**, revu dans l’application installée : [compte rendu](../verification/atelier-2026-12-24/README.md). |
| F2 | Générer un coupon paramétrique avec séries graduées de ponts, cols, fentes, pointes, rayons et fenêtres de densité, plus une attache de bambou à taille réelle. Séparer références de mesure et pièces volontairement limites. | Autour d’un repère provisoire r, proposer au référent des essais de part et d’autre de r. Identifiant sur planche, aucun texte ajouté au contour de coupe. Les cas limites restent des éprouvettes pour revue et ne sont jamais validés automatiquement. **Fait le 24 décembre**, revu dans l’application installée : [compte rendu](../verification/atelier-2026-12-24/README.md). L’import de photos est fait depuis le 25 décembre (J1). |
| F3 | Compléter l’inspection laser par zones. Afficher la plus faible largeur réellement mesurée, longueur libre, proximité des coupes et densité locale. Ajouter provenance du seuil et accès au contour concerné. | Rejouer 03-bambou à 64,9 m/m² face au repère provisoire de son banc. Un col corrigé ne fait pas disparaître l’alerte de densité. Un indicateur thermique reste une estimation de risque. Compter les contours fermés et signaler les petits ajours dont le dégagement d’amorçage est à vérifier. Sans règle applicable, indiquer « dégagement inconnu ». **Fait le 24 décembre**, revu dans l’application installée : [compte rendu](../verification/atelier-2026-12-24/README.md). |
| F4 | Valider le DXF relu après chaque transformation finale. Vérifier unité, boîte, fermeture, topologie, polarité, doublons, auto-intersections, calques et écart de contour selon les tolérances versionnées du projet. | Cas d’essai en pouces, trait dupliqué, fente perdue, trou tangent et inversion miroir. Un échec désigne la pièce et empêche le statut « relu ». Conserver les DXF nominaux par pièce. Toute compensation exige une consigne explicite et traçable de l’atelier. **Fait le 24 décembre**, revu dans l’application installée : [compte rendu](../verification/atelier-2026-12-24/README.md). |
| F5 | Rapprocher quantités, format consommé, longueur, amorçages, masse, manutention et prix retourné. Comparer les devis uniquement à périmètre commun, isoler frais fixes, matière, finition et transport si connus. | Champ tarifaire absent = inconnu. Modifier quantité, matière ou révision rend l’accord antérieur historique. Aucun prix fournisseur reconstruit à partir d’un seul devis incomplet. Voir le [protocole de placement](#camlib). **Fait le 24 décembre**, revu dans l’application installée avec des devis fictifs ; F5.3 non essayé, F5.4 attend un devis réel : [compte rendu](../verification/atelier-2026-12-24/README.md). |
| F6 | Exercer [la réponse](../../src/oxypanel/supplier_response.py) et [la fiche de décision](../../src/oxypanel/decision_sheet.py) sur acceptation, réserves et refus. Vérifier le report volontaire de règles et la réanalyse. | Archiver une réponse fictive seulement dans un projet d’essai. Changer de fournisseur ne réutilise pas les limites d’Oxymax. Le profil mis à jour n’étend jamais un accord à une autre pièce. **Fait le 24 décembre**, changement d’atelier revu dans l’application installée, réponses vérifiées par les tests : [compte rendu](../verification/atelier-2026-12-24/README.md). |

**Boucle terrain.** Remettre ensemble DXF, planche, repères de mesure, révision et tableau vierge. À réception, saisir dimensions réelles et incertitudes, importer les photos nécessaires avec leur autorisation et associer chaque anomalie à une zone. Garder les mesures originales. Un bon coupon n’autorise pas à extrapoler à une autre nuance, épaisseur, séquence de coupe ou fixation.

<a id="camlib"></a>
### F5 · Combien de tôles pour les panneaux et le coupon ?

**Décision du 21 décembre.** Conserver [la fiche de devis existante](../../src/oxypanel/quotation.py) et évaluer [camlib](https://github.com/stevecad/camlib) uniquement sur un banc local facultatif. Le projet se déclare expérimental. Sa [documentation d’imbrication](https://github.com/stevecad/camlib/blob/main/docs/nesting.md) distingue la recherche heuristique de placement du contrôle indépendant des distances et de l’inclusion. Ce contrôle porte sur les hypothèses saisies. Il ne garantit ni le minimum de tôles, ni la tenue de la pièce, ni l’accord d’Oxymax.

**Cas qui justifie le travail.** La grille actuelle estime chaque type de panneau séparément et autorise une rotation. Elle ignore les marges et le trait. Sur [un exemple synthétique rejouable](../verification/roadmap-2026-12-20/README.md#b3-f5), un panneau de 900 × 1 800 mm et un coupon de 200 × 300 mm sont comptés sur deux tôles de 1 250 × 2 500 mm. Un placement manuel sur une seule tôle laisse 50 mm entre les pièces. Il faut donc tester le mélange des références avant d’attribuer un gain à un moteur spécialisé.

| Étape et dépendances | Livrable | Condition de passage |
|---|---|---|
| F5.1 · Après F1, sans attendre la réponse | Décrire un lot par révision, empreintes des pièces, quantités, nuance, épaisseur, procédé et [référence de tôle](../../src/oxypanel/workshop_profile.py). Déclarer unités, marges, rotations, espacement et sources. Distinguer une rive déjà déduite du format utile. | Refuser les mélanges incompatibles. Sans stock confirmé, conserver « hypothèse » ou « à confirmer ». Si le trait, les entrées ou le dégagement nécessaires au calcul manquent, garder l’estimation nominale et lister les inconnues. |
| F5.2 · Avec F2 et F4, ou leurs témoins synthétiques | Ajouter au banc une grille mixte simple sur les enveloppes rectangulaires. Garder la grille historique comme repère. Pour comparer à camlib, appliquer à la grille mixte les mêmes distances minimales entre contours, y compris les dégagements de coupe. | Tester un panneau seul, deux types compatibles, trois panneaux avec coupon, rotation interdite, format trop petit et marge juste insuffisante. Chaque exemplaire est placé une seule fois ou listé comme manquant. Tout résultat partiel est exclu du chiffrage global. |
| F5.3 · Essai camlib facultatif après F5.2 | Isoler et épingler une révision du moteur. Essayer `Nest.verify` sur des placements connus puis `Nest.run` sur les mêmes lots. Désactiver explicitement les pièces dans les ajours (`part_in_part=False`) et le miroir. Imposer les rotations déclarées et conserver l’ordre des tôles, la résolution et la graine. | Vérifier aussi côté application les quantités, les transformations, les bords et les écarts entre pièces. Injecter un chevauchement, une copie manquante et une rotation interdite. Toute divergence invalide le résultat. Absence, délai dépassé ou erreur du moteur laissent la fiche nominale disponible. |
| F5.4 · Après F6, si un devis est reçu | Rapprocher quantités, matière, nombre de tôles, longueur nominale, amorçages estimés et prix effectivement communiqués. Dater l’hypothèse et la réponse séparément. | Modifier une seule entrée du lot invalide la comparaison courante. L’ancienne réponse reste consultable avec sa portée. Ne déduire aucun prix ou rendement fournisseur absent du devis. |

**Limiter F5.3 à deux jours supplémentaires**, hors enveloppe initiale. Publier par scénario les exemplaires manquants, les formats et surfaces brutes consommées, les distances minimales, le temps et la mémoire. Comparer uniquement des lots complets, avec mêmes marges effectives et mêmes rotations. Conserver le prototype pour une seconde évaluation s’il réduit la surface brute sur au moins un lot représentatif face à la grille mixte, sans recul sur les autres lots ni acceptation erronée. Sinon garder la solution simple. Une intégration dans le client demanderait une décision séparée.

**Sortie atelier inchangée.** Le plan de placement reste une illustration pour la consultation. Aucun G-code, ordre de coupe, ajout de micro-jonctions ou décalage de contour issu du banc. Vérifier les empreintes des DXF avant et après l’essai. La surface hors enveloppes ne préjuge ni du réemploi des chutes, ni des évidements, ni du prix facturé.

<a id="physique"></a>
## 9. G · Montrer le poids et sa déformation avec les limites du calcul

**Question à laquelle l’écran doit répondre.** Quel panneau regarde-t-on, comment est-il tenu, quelle charge agit, où se situe le déplacement maximal et quel changement réduit la flèche sans dénaturer le motif ?

| ID | Travail sur le périmètre existant | Preuve |
|---|---|---|
| G1 | Rassembler dans un cartouche surface nette, épaisseur, densité et source, masse en kg, poids de référence en N, gravité et charges réellement appliquées. Distinguer masse de tôle, accessoires connus et masse totale inconnue. | Sur les [deux feuilles pilotes](../../benchmarks/claustras-oxymax/README.md#dessins-pilotes), retrouver l’écart théorique de 7,065 g aux hypothèses documentées. Changer la finition graphique ne modifie rien. Aucune double application du poids. **Fait le 24 décembre** : [compte rendu](../verification/poids-et-deformation-2026-12-24/README.md). |
| G2 | Préparer trois fiches de cas, manutention horizontale, plaque dressée sur son bord inférieur, pose de site. Représenter les appuis effectifs, la gravité dans le repère du panneau et la pression avec son sens. | Deux cas réellement calculables restent rejouables. Un montage qui ne dispose que d’une estimation l’indique. Aucun remplacement silencieux par un pourtour encastré. Aucun vent déduit du seul taux d’ouverture. **Fait le 24 décembre** : [compte rendu](../verification/poids-et-deformation-2026-12-24/README.md). |
| G3 | Montrer au repos, à l’échelle réelle ×1 et en amplification annoncée la déformée calculée. Conserver un contour témoin, une sonde au maximum et une coupe passant par la liaison. Afficher déplacement total et composante normale séparément si disponibles. | Changer l’amplification conserve les chiffres de la sonde, la géométrie de fabrication et les appuis. Si le déplacement est invisible à ×1, l’expliquer. Sans champ valide, afficher le modèle seul et la raison. **Fait le 24 décembre** : [compte rendu](../verification/poids-et-deformation-2026-12-24/README.md). |
| G4 | Achever la tâche 1.6. Retenir jusqu’à trois solutions distinctes, par exemple « liaison courte », « masse ajoutée minimale », « flèche minimale ». Permettre une longueur maximale de pont et l’interdiction d’une région. | Sur 03-feuillage, une limite inférieure à 54 mm exclut la grande barre. Les autres solutions sont calculées et contrôlées individuellement ou signalées comme restant à calculer. Ne jamais fabriquer une troisième option identique. **Fait le 24 décembre**, trois solutions distinctes sur 03-feuillage, deux avec une limite de 50 mm : [compte rendu](../verification/poids-et-deformation-2026-12-24/README.md). |
| G5 | Trier d’abord par contraintes éliminatoires, puis garder les compromis non dominés en masse, flèche, longueur visible et coupe ajoutée. Comparer aussi épaisseur ou montage via [le comparateur](../../src/oxypanel/mechanical_comparison.py). | Appliquer une variante, recharger, annuler, refaire. Recalculer sur la géométrie retenue. Une meilleure flèche ne masque ni une surcharge de manutention ni un nouveau constat. Présenter l’échelle de preuve par option. **Fait le 24 décembre**, géométrie retenue recalculée à la valeur annoncée : [compte rendu](../verification/poids-et-deformation-2026-12-24/README.md). |
| G6 | Ajouter un rapport de validité par grandeur. Distinguer flèche, contrainte locale, mode de flambement, retour après décharge et voile de découpe. Conserver les diagnostics de maillage et la provenance des propriétés matière. | Un résultat non convergé ou sans confirmation reste identifié. Aucun glissement de « flèche sous charge » à « déformation permanente ». Vérifier le cas 900 × 1 800 limité en mémoire et le coupon de 400 mm séparément. **Fait le 24 décembre**, coupon et 900 × 1 800 vérifiés séparément : [compte rendu](../verification/poids-et-deformation-2026-12-24/README.md). |

### Périmètre conditionnel, hors enveloppe

La [FEM expérimentale et la traçabilité sont gelées](../README.md#périmètres-gelés). G1 à G6 exploitent les calculs, corrections, comparaisons et interfaces disponibles. Si une évolution touche les modules gelés, l’isoler. La règle actuelle exige un incident documenté ou une demande d’Oxymax citée au commit. Toute autre extension suppose d’abord une décision explicite de réouverture.

| Étape conditionnelle | Dépendance | Condition de sortie |
|---|---|---|
| X1 · Appuis sur poteaux, traverse et fixations | Périmètre rouvert, géométrie des contacts, rigidités et jeux fournis | Cas élémentaire vérifié, bilan des réactions et moments, au moins trois maillages, comparaison indépendante et domaine d’emploi écrit |
| X2 · Recherche sous charge du site | X1 et pression, direction, combinaison et hypothèses fournies par le responsable du site | Résultat par cas, sensibilité au montage, solution contrôlée sur le cas dimensionnant. Refus explicite quand les données manquent |
| X3 · Voile après découpe et résidu | Observations de pièces, lot, matériau et séquence de coupe documentés | Distinguer forme initiale, part réversible et résidu. Évaluer sur des pièces tenues à l’écart du réglage. Tant que les données manquent, garder l’indicateur de risque |

Aucun seuil structurel nouveau n’est fixé ici. La qualification d’une installation revient au responsable compétent sur la base de ses exigences, des cas de charge, du domaine de validité et d’essais adaptés.

<a id="pilote"></a>
## 10. H · Vérifier le gain utilisateur

| ID | Protocole | Décision |
|---|---|---|
| H1 | Dès le départ, enregistrer cinq parcours témoins, un par famille, puis viser trois répétitions par famille et par méthode. Conserver le [CSV existant](../../benchmarks/claustras-oxymax/releves.csv) pour l’étape DXF et un relevé complémentaire jusqu’au dossier relu. **Moteur mesuré le 24 décembre**, temps d’opérateur non mesuré ([relevé](../verification/pilote-h-2026-12-24/README.md)). | Ne pas mélanger temps jusqu’au DXF et temps jusqu’au dossier. Compter génération, saisie, corrections, attente, erreurs, coût, abandons et version. À défaut d’opérateur, publier « non mesuré ». |
| H2 | Comparer parcours actuel et nouveau sur briefs identiques, ordre alterné et utilisateur de même niveau. Garder un lot de briefs inédits pour la fin. **Préparé le 24 décembre**, en attente d’une personne ([mode d’emploi](../../benchmarks/claustras-oxymax/pilote-h/README.md)). | Objectif de −25 % sur le délai médian des parcours réussis, avec taux de réussite au moins égal, aucun blocage contourné et coût par dossier publié. Afficher aussi effectifs et temps des abandons. |
| H3 | Mélanger en aveugle les originaux, corrections déterministes et retouches IA des six reprises. Au moins trois lecteurs, ordre aléatoire enregistré, cadrage identique et droit de répondre « aucune ». **Préparé le 24 décembre**, en attente de trois lecteurs. | Publier résultats par famille et désaccords. Si la variante IA n’est ni préférée ni plus rapide, la laisser optionnelle. Ne pas généraliser à partir de six cas. |
| H4 | Après accord atelier, appliquer le [protocole de mesure existant](../../benchmarks/claustras-oxymax/README.md#mesures-sur-pièces-à-convenir-avec-latelier) avec repères, incertitudes et critères définis avant l’essai. **Préparé le 24 décembre**, en attente de l’accord de l’atelier. | Un rapport relie fichier, lot et pièce. Publier les écarts non expliqués, les refus et les limites. Aucun passage automatique d’un repère provisoire à une règle confirmée. |
| H5 | Sur une installation propre, restaurer un ancien projet, traiter le bambou, comparer deux variantes, consulter le dossier hors ligne puis tester un retour à la version précédente sur copie. **Recette passée le 24 décembre** sous Linux, avec un lecteur automatique. Matériel réel non vérifié. | Un autre lecteur retrouve dessin, choix, contrôles et manques sans accéder au poste de développement. Les points non vérifiés sur matériel réel sont énumérés dans la note de livraison. |


<a id="architecture"></a>
## 11. Refactoring au fil des livraisons

**Garder Python comme autorité du projet** pour la géométrie, le verdict, la mécanique, les preuves et les exports. Les deux interfaces consomment les mêmes réponses. Les optimisations d’affichage restent séparées des contours de fabrication. La taille des fichiers aide à localiser les responsabilités à séparer. Elle ne justifie pas à elle seule une réécriture.

| Lot associé | Point de départ au 20 décembre | Découpage proposé | Garantie de transition |
|---|---|---|---|
| A · R1 | [useProjectActions](../../desktop/src/hooks/useProjectActions.ts), 727 lignes, et [GeometryView](../../desktop/src/views/GeometryView.tsx), 886 lignes | Extraire un constructeur typé de requête par famille de correction et un contexte commun de sélection. Isoler formulaire, prévisualisation, refus et confirmation. | Conserver les signatures des commandes. Vérifier les requêtes réellement émises et les transitions, y compris les réponses tardives. |
| A/B · R2 | [App](../../desktop/src/App.tsx) et [zones](../../desktop/src/protectedZones.ts) en mémoire, clé projet/panneau | Séparer état de vue, brouillon modifiable, révision analysée et proposition. Garder les zones à travers les révisions compatibles. Proposer explicitement d’enregistrer un jeu de protections nommé. | Ne pas restaurer des coordonnées sur un autre panneau par défaut. Après redimensionnement, demander revue ou transformation explicite. Les anciennes sessions sans jeu nommé restent valides. |
| B/C · R3 | [reinforcement_search.py](../../src/oxypanel/reinforcement_search.py), 1 205 lignes, également appelé depuis la correction simple | Extraire dans cet ordre les transformations pures, contraintes communes, génération de candidats, classement et orchestration. Garder la façade actuelle et le solveur injectable. | D’abord comparer les sorties avant/après sans modifier l’algorithme. Ajouter ensuite le choix multiple dans un changement indépendant. Aucun nouveau calcul lors d’une correction simple. |
| C/F · R4 | [geometry.py](../../src/oxypanel/geometry.py), 1 015 lignes, et [cutting_workflow.py](../../src/oxypanel/cutting_workflow.py) | Séparer résolution du profil, contexte d’analyse, calculs locaux, synthèse et enrichissement par le brief. Conserver les index spatiaux existants. | Comparer chaque résultat avec et sans cache. La disponibilité d’une référence de tôle reste liée à la géométrie. Le seuil effectivement utilisé reste explicable. |
| D · R5 | [sceneController](../../desktop/src/view3d/sceneController.ts), 884 lignes | Isoler propriétaire des ressources GPU, caméra/gestes, sélection, rendu à la demande et état de scène sérialisable. Réutiliser cet état pour les essais hors écran du futur moteur. | Continuer à gérer perte de contexte, démontage pendant chargement, vue synchronisée et retour 2D. Aucun port de shader avant définition de sa référence visuelle. |
| F/G · R6 | [variant_study.py](../../src/oxypanel/variant_study.py), 1 143 lignes, et nombreux formats de comparaison | Commencer par un modèle de lecture commun aux comparaisons de projets et études. Distinguer quantité absente, périmée, non comparable et calculée. Laisser les formats archivés et l’exécution intacts. | Relire les anciennes études sans mutation. Tester au moins deux versions de données. Supprimer un adaptateur uniquement après disparition prouvée du dernier consommateur. |
| Tous · R7 | 107 opérations, contrat Effect, [types Rust](../../crates/acier-contracts/src/lib.rs) et [transport](../../crates/acier-worker/) | À chaque écran, rapprocher l’inventaire et les vrais messages du [corpus](../../desktop/scripts/worker-contract-corpus.py). Traiter les [sept opérations non représentées](../verification/roadmap-2026-12-20/README.md#contrôles-ciblés), en commençant par `motif_gaps` pour le placement. Typer les messages touchés et documenter les exceptions. Réduire les usages de données génériques aux frontières. | Tester aller-retour exact, différence d’un ULP, absent contre null, progression, refus et annulation. Aucun ajout d’opération sans contrat, fixture et politique d’écriture. |
| Tous · R8 | [107 fichiers exclus de Ruff](../../scripts/lint-python.sh) sur l’ensemble surveillé | Nettoyer par groupes cohérents de 3 à 5 fichiers touchés, sans toucher les domaines gelés pour raison de style. Baisser le compteur à chaque sortie de liste. | Le lint local interdit la croissance. Séparer formatage, déplacement et changement métier. Conserver le registre généré et les preuves synchronisés. |

### Comment livrer chaque extraction

1. Capturer réponses, géométries, refus et temps de référence avant de déplacer le code. Écrire un test sur la frontière publique.
2. Extraire une responsabilité sans changer le résultat. Garder l’ancien point d’entrée pour les deux clients. Pour comparer une écriture, utiliser deux copies jetables.
3. Activer le nouveau comportement sur les projets pilotes. Rejouer avec données manquantes, version ancienne, annulation et erreur d’écriture.
4. Supprimer l’ancienne voie après parité documentée. Au moindre écart inexpliqué, revenir à l’implémentation précédente et conserver le cas minimal comme test.
5. Pour une évolution de format, lire l’ancien schéma, écrire le nouveau uniquement sur action explicite, vérifier la sauvegarde, refuser proprement un schéma futur. Aucun effacement de preuve pour gagner du temps ou du disque.

<a id="migration"></a>
## 12. Migration NHS · GPUI et wgpu

La [phase 0](../architecture/NHS_MIGRATION_PLAN.md#phase-0--terminée-14-décembre-2026) a livré `acier-worker` et `acier-contracts`. Les deux autres crates sont à créer. Proposer une première tranche de phase 1 après la recette A et les mesures C1, sans bloquer les besoins atelier. Finir chaque écran sur une interface de référence avant de le porter. Les enveloppes ci-dessous sont **séparées** du plan A–L, à réestimer après prototype. Éviter de compter deux fois une extraction partagée.

| Phase | Essai et décision de passage | Estimation initiale |
|---|---|---:|
| N1 · Coquille et 2D | Commencer par 5 jours sur le parcours ouvrir → analyser → choisir un constat → protéger → corriger → annuler. Comparer les 6 669 cercles, le bambou et une source invalide. Étendre à l’import, presse-papiers, palette et récupération de session. | 15–25 j, essai inclus |
| N2 · 3D hors écran | Créer le solide, les chants, la caméra, le matériau, les champs et les sondes dans `acier-render`. Contrôler les trous, le sens des normales, positions projetées et légendes. Mesurer GPU, mémoire et temps de première image. | 20–35 j |
| N3 · Parcours métier | Porter les vues par parcours complet, création, correction, mesures, calcul, comparaison, pliage et dossier. Tester mêmes entrées, mêmes refus et même portée de preuve que le client actuel. Garder les fonctions web utiles dans leur cible dédiée. | 30–50 j |
| N4 · Bascule | Installer les deux clients sur préfixes distincts. Tester migration sur copie, restauration, mise à niveau interrompue, utilisation hors ligne et retour arrière. Retirer la dépendance WebView du bureau après parité constatée à l’usage. | 10–18 j |

**Poursuivre ou suspendre.** Exiger zéro écart de géométrie, de révision, de verdict ou d’export, un clavier utilisable à 200 % et aucun recul sur les projets de référence. Mesurer démarrage, mémoire et p95 des interactions. Viser un gain de 20 % sur au moins un irritant mesuré, sans détérioration supérieure à 5 % sur les autres. Si les gains ne se reproduisent pas, conserver Tauri comme client livré et traiter le blocage avant d’étendre le port. La migration seule ne raccourcit pas une résolution CalculiX.

**Matériel.** GTX 1070 sous Linux en premier, rendu hors écran avec adaptateur matériel identifié. En seconde étape, répéter sur Apple Silicon/Metal. Comparer sur chaque appareil à son propre témoin. Enregistrer séparément les résultats logiciels. Les textures KTX2 ne passent en production qu’après essai sur les deux cibles, comparaison du temps de décodage, de la mémoire GPU et de la lisibilité des chants. Conserver une voie dégradée lisible.

<a id="rattle"></a>
## 13. Rattle · Décision technique

**Décision proposée le 20 décembre 2026 — reprendre la méthode de spécification, laisser la chaîne Rattle hors des dépendances de production.** Étude documentaire du dépôt officiel. Aucune installation ni mesure d’exécution Rattle n’a été faite.

- [Anthropic présente Rattle](https://github.com/anthropics/rattle) comme un langage proche de Rust avec des contrats et des preuves exprimés en AnTT. Le dépôt se déclare expérimental, non maintenu et déconseille l’usage en production. La licence générale est Apache 2.0 avec exceptions à vérifier dans les notices.
- La [documentation du compilateur](https://github.com/anthropics/rattle/blob/main/rattle/README.md) limite la cible actuelle à Linux x86-64. Cela exclut le Mac ARM et Windows comme cibles natives de cette chaîne. Le projet utilise Bazel. Les objectifs de compilation publiés ne prédisent aucune accélération du worker Python.
- Le [périmètre de confiance](https://github.com/anthropics/rattle/blob/main/rattle/docs/THREAT_MODEL.md) et les [limites d’intégration](https://github.com/anthropics/rattle#open-questions) comptent ici. Les preuves ne se propagent pas automatiquement à GEOS, Shapely, Gmsh, aux solveurs externes, au transport Python/Rust ou au pilote GPU. Une preuve sur une formule n’établit pas la pertinence des hypothèses de pose.
- Le [lancer de rayons vérifié](https://github.com/anthropics/rattle/blob/main/rattle/examples/ray_tracer/README.md) compare une spécification mathématique et des implémentations CPU, dont une accélérée par SIMD, hiérarchie de volumes et threads. Sa scène utilise boîtes et sphères. La géométrie ajourée, les champs de résultats et le rendu interactif wgpu de cette application exigeraient un autre travail.
- Le prototype [`cargo-antt` de Gavin Ray](https://gavinray97.github.io/blog/bringing-anthropics-rattle-proof-checker-rust) (20 décembre 2026) montre qu’on peut relier le vérificateur AnTT à du Rust standard via Charon (LLBC) et Aeneas (export JSON Pure IR), sans adopter le compilateur Rattle. Trois principes sont directement repris ici pour déboguer l’application : décodage *fail-closed* aux frontières (`acier-contracts`, `correctionPreview`), contrats explicites pré/post-conditions et invariants sur les mutations (`check_preserved` sur aire, topologie et contour), et jetons de proposition liés linéairement à `(révision, panneau, zones, paramètres)`.

| Besoin | Apport réaliste | Action prioritaire |
|---|---|---|
| Créativité | Indirect. Décrire ce qu’un générateur peut modifier | Propriétés de conservation du contour et des réserves dans B et A2 |
| Rendu | Méthode de comparaison d’un algorithme optimisé à une référence | Cas géométriques simples de visibilité, puis comparaison de la voie accélérée à la référence |
| Performances | Aucun gain démontré sur les coûts observés | Mesurer C2–C4 avant toute réécriture. Garder une version lente de référence pour les tests |
| Exactitude | Intérêt fort pour des fonctions isolées à domaine défini | Énoncer entrées acceptées, résultat, erreurs et invariants, puis tester systématiquement les frontières |
| Fabrication | Aucune validation fournisseur ou mécanique issue du langage | Maintenir contrôles DXF, essais physiques et réponse datée |

### Application immédiate dans la pile actuelle

| Contrat à formaliser | Précondition | Résultat requis et contre-exemple |
|---|---|---|
| Protection d’un motif | Zone dans les limites, repère et version concordants | Dans la zone, la différence symétrique avant/après doit être vide à la précision validée. Contrôler aussi les contours et la connectivité. Une fente très mince peut avoir une aire négligeable. |
| Correction ciblée | Même révision, même occurrence localisée | Lever la bonne occurrence ou documenter sa réduction. Deux cols identiques dont un seul disparaît testent les limites d’un simple comptage par code. |
| Réponse d’atelier | Référence, quantité, révision et archive cohérentes | En changer une seule interdit d’afficher un nouvel accord par héritage. |
| Déformation affichée | Champ, repère, grandeur et maillage compatibles | À ×0, forme nominale. À ×1, positions calculées. Tout facteur visuel laisse les valeurs physiques et l’export invariants. |
| Filtre de proximité | Rectangles exprimés dans le même repère, bornes ordonnées | Un rejet rapide pour séparation certaine ne doit jamais éliminer une paire que la référence géométrique classe à risque. Les contacts et cas limites passent au contrôle complet. |

**Expérience facultative, deux jours maximum, hors chemin critique.** Si une étude formelle devient utile, choisir le dernier contrat. Construire un oracle Python en entiers sur une grille synthétique puis un filtre conservateur de boîtes en micromètres, arrondi vers l’extérieur et marge arrondie vers le haut. Prouver uniquement qu’un écart strictement supérieur à la marge sur un axe suffit à exclure la proximité sur cette grille. Renvoyer les cas de débordement, égalité, conversion douteuse et entrée invalide à la référence. Vérifier séparément la conversion depuis les contours réels.

Sur Linux x86-64 isolé, entrées synthétiques de confiance uniquement, tenter de vérifier ce petit prédicat avec AnTT. Comparer résultats à l’oracle sur le domaine réduit, coûts d’intégration et temps avec preuve. Arrêter si l’outillage absorbe la première journée ou si la propriété exige de faire confiance au code étranger. Conserver dans tous les cas l’oracle et les tests utiles. Une preuve locale réussie ne justifie pas d’introduire Rattle dans le binaire ni dans la CI obligatoire.

<a id="solidcraft"></a>
### SolidCraft · Pistes d’inspiration retenues et écartées

**Décision du 22 décembre 2026 — ne pas ajouter [SolidCraft](https://github.com/tangency-labs/solidcraft) comme dépendance, mais reprendre quatre motifs d’architecture dans la feuille de route.** Étude documentaire du dépôt officiel (CAO 3D paramétrique B-rep en Rust, bureau + WebAssembly/WebGPU/WebGL2, code sous double licence **MIT / Apache-2.0**, marque et ressources séparées sous `LICENSE-BRAND` et `ATTRIBUTION.md`). Aucune intégration du noyau `kernel-solidcore`.

| Motif observé chez SolidCraft | Décision pour Acier-corten-app | Lot / refactoring concerné |
|---|---|---|
| **Évaluation incrémentale de timeline (`L2`)** : recalculer uniquement à partir du premier nœud modifié grâce aux empreintes d’entrée et de paramètres. | **À reprendre** dans `recipe.py` pour ne plus rejouer le préfixe inchangé d’une recette (import → composition → retouches) et préparer la couche métier Rust. | Lot C / B / R7 |
| **Registre de commandes unifié (`L4` : « tout est commande », `list_commands`, `execute`, `batch`) + serveur MCP local optionnel** (`solidcraft-cli mcp`). | **À reprendre** lors du découpage du répartiteur `desktop_worker.py` en catalogue déclaratif typé par domaine, puis comme pont local optionnel (CLI/MCP hors ligne) pour piloter la génération/vérification de variantes sans exposer les fichiers hors du poste. | R7 / Lot B / N3 |
| **Tôlerie (`sheet.flange`, `unfold`/`refold`) et export DXF à plat en lignes/arcs exacts**. | **Déjà fait pour l’export DXF**, qui écrit de vrais cercles et arcs. Reste à vérifier la cohérence développé/plié de `WorkshopBending`. | F2 / F4 / D5 |
| **Aperçu studio GPU (`L5` path tracer + viewport partagé)**. | **Inspiration visuelle uniquement** pour le rendu studio neutre / lumière rasante et la future brique `acier-render` (`wgpu`), sans dériver vers un modeleur 3D généraliste. | D5 / N2 |
| **Noyau B-rep 3D complet (`kernel-solidcore`) + dynamique multicorps**. | **Écarté** : surdimensionné pour des tôles ajourées 2D découpées laser ; le cœur d’Acier-corten-app reste la géométrie 2D exacte (Shapely/GEOS), les règles Oxymax et la mécanique de plaque (CalculiX/Code_Aster). | Hors périmètre |

<a id="trancheurs"></a>
### OrcaSlicer, MuJoCo et Genesis · Ce que l’on reprend

**Décision du 22 décembre 2026 — aucune de ces bibliothèques n’entre dans l’application. Cinq idées rejoignent les lots existants, deux sont à mesurer d’abord.** Étude sur documentation, sans essai des logiciels. [OrcaSlicer](https://github.com/OrcaSlicer/OrcaSlicer) est sous **AGPL-3.0** : reprendre le principe, ne jamais copier son code. [MuJoCo](https://github.com/google-deepmind/mujoco) et [Genesis](https://github.com/Genesis-Embodied-AI/genesis-world) sont sous **Apache-2.0**.

| Idée retenue | Travail à ajouter | Lot | Contrôle d’acceptation |
|---|---|---|---|
| **Carte des largeurs de métal** (principe de l’axe médian) | Colorer la tôle selon la largeur locale en mm, au lieu de seuls points d’alerte. Partir d’une carte de distance calculée avec SciPy, déjà installé. | D3, F3 | Sur des bandes de largeur connue, écart inférieur au pas de la grille affiché. Une largeur plus fine que la grille indique « à mesurer ». Les constats exacts restent ceux de l’analyse. |
| **Zones peintes : protéger, autoriser un renfort, garder ouvert** | Remplacer le rectangle par un contour peint quand il mord sur la région à corriger. Garder la règle unique `check_preserved`. | D3, G4 | Une zone peinte, ses rectangles équivalents et la relecture du projet donnent les mêmes refus. Équivalent au clavier. Les projets à rectangles restent lisibles. |
| **Coupon relu pas à pas** (assistant de calibration) | Après découpe du coupon F2, saisir les cotes mesurées série par série, puis proposer une mise à jour datée du profil atelier. | F2, F6 | Aucune règle ne change sans validation. Mesure, incertitude, nuance, épaisseur et date restent attachées. Une série incomplète ne produit aucun seuil. |
| **Origine visible de chaque seuil** | Distinguer atelier confirmé, matière et brief. Surligner une valeur remplacée et permettre d’y revenir. | F1, F6 | Pour chaque seuil actif, l’écran nomme sa source. Revenir à la règle atelier relance l’analyse et peut s’annuler. |
| **Renfort guidé par la sensibilité** | Classer les régions où un peu de métal réduit le plus la flèche, avant de créer les candidats. L’énergie n’est pas enregistrée aujourd’hui : la déduire des contraintes déjà extraites. | G4, G5 | Mêmes panneaux, même nombre de calculs : flèche au moins aussi basse que la recherche actuelle. Sinon garder la recherche actuelle. Chaque proposition reste vérifiée par CalculiX. |

| À mesurer avant décision | Question | Condition d’adoption |
|---|---|---|
| [Clipper2](https://github.com/AngusJohnson/Clipper2) (**BSL-1.0**) pour les décalages de contour | Est-il plus rapide que GEOS sur nos motifs denses, une fois l’arrondi en coordonnées entières compté ? | Gain reproduit sur deux sessions et écart sous la tolérance du projet. GEOS reste la référence. À reprendre avec C3, F4 ou la couche Rust. |
| Ombre portée au sol selon l’heure et l’orientation | Aide-t-elle à choisir une variante ? | Prototype D6 sur un projet, étiqueté « aspect indicatif ». Sans orientation du site, ne rien projeter. |

**Déjà prévu, sans nouvelle tâche.** Le tri rapide avant calcul fin est la logique de C4 et C5. Le contrôle des découpes proches des fixations relève de E3 et G2, avec une distance fournie par l’atelier. Les amorçages sensibles relèvent de F3. L’état de scène séparé du rendu relève de D5 et N2.

**Écarté : MuJoCo et Genesis pour la flexion de l’acier.** Ces moteurs visent la robotique et le temps réel. Les adopter demanderait une nouvelle validation complète pour une tôle mince, sans remplacer les contrôles déjà faits avec CalculiX et Code_Aster.

Ces ajouts sont repris au [§1](#suite) : carte des largeurs K1, zones peintes K2, renfort guidé K3, coupon pas à pas J2, origine des seuils J3.

<a id="recette"></a>
## 14. Recette et pilotage

### Matrice permanente de régression

| Jeu de données | Contrôle obligatoire | Preuve à conserver |
|---|---|---|
| Bambou v1, graine 42 et variantes B3 | Rejeu, fenêtre, réserves et conservation du dessin, annulation | Empreintes, surface de métal dans la fenêtre, motifs des rejets, révision avant/après |
| Panneaux et coupon F5 | Grille par type, placement mixte, placement invalide, moteur optionnel absent | Hypothèses, exemplaires manquants, surface brute, distances et DXF inchangés |
| Deux feuilles de 400 mm | Masse, métal mince, col, appuis et poids propre | Écart géométrique, valeurs numériques et hypothèses |
| 15 SVG du comparatif hybride | Ciblage, correction, rejet et absence de modification silencieuse | Bilan par dessin, positions et temps. [Référence du jour](../verification/roadmap-2026-12-20/corrections.json) |
| 6 reprises difficiles | Renfort choisi, silhouette, zones conservées et flèche vérifiée | Variante rejetée et raison, métal ajouté/retiré, maille et charge |
| Ramures, bambou, treillis grand format | Recherche avec ou sans solution, budget mémoire, annulation | Durées par phase, pic mémoire des processus, taille avant/après restauration |
| 38 motifs et import de 6 669 cercles | Ouverture, placement, filtre, reprise et perte de contexte | Trames longues, saisie clavier, état du projet et diagnostic graphique |
| 1, 2 et 3 panneaux | Joints, repères, orientation, dimensions, DXF, vue remontée | Contrôles par pièce, planche et statut du dossier |
| Projet ancien, réponse obsolète, stockage insuffisant | Lecture sans écriture implicite, refus et retour arrière | Avant/après sur copies temporaires, aucune perte de projet |

### Exécution locale

- À chaque changement, lancer les tests du module, les contrats concernés et le cas qui a motivé la modification. Les scénarios réels et les doubles de test sont étiquetés séparément.
- Avant jalon, lancer [la CI locale](../../scripts/check.sh) et le lint du client. Lancer à part les campagnes lourdes nécessaires selon le domaine modifié. Une campagne absente ou ignorée ne compte pas comme un succès.
- Les contrôles automatisés ne doivent ouvrir aucune fenêtre ni prendre le focus. Pour le navigateur, utiliser uniquement les outils headless autorisés. Pour le GPU, lire adaptateur, pixels et compteurs, noter tout repli logiciel. Tauri installé, navigateur et futur client GPUI ont des résultats séparés.
- Chaque lot publie dans `docs/verification` la révision, la commande, la machine, les données, les résultats bruts sans données client, les écarts et la décision. Garder code, documentation et état du registre cohérents.

### Responsabilités et décisions ouvertes

| Qui | Décision attendue | Si la décision tarde |
|---|---|---|
| Auteur du motif / Jérôme | Choisir les variantes à défendre, les zones à laisser entièrement libres et l’objectif de visibilité | Tester le parcours sur une copie de démonstration, conserver l’état « Étude » |
| Développement | Livrer les lots I à L dans l’ordre du §1 et garder intactes les versions installées pour le pilote | Garder le client stable et la voie de calcul de référence |
| Jérôme et Oxymax | Choisir le moment de l’envoi, le lot, les coupons et les règles réellement applicables | Préparer le dossier pour avis, conserver « à confirmer » |
| Référent mécanique et responsable du site | Définir montage, charges, mesures et domaine de validation. Décider avec Jérôme de toute réouverture nécessaire | Limiter les conclusions aux hypothèses effectivement calculées |
| Utilisateurs pilotes | Juger les silhouettes, chronométrer le parcours et vérifier les commandes sur le matériel cible | Publier les essais automatiques séparément, sans annoncer de gain utilisateur |

**Fin de la première version pilote.** Une personne extérieure à l’équipe reprend un projet, retrouve le motif avant toute retouche, compare deux options, identifie ce qui a changé et ce qui reste incertain, puis ouvre un dossier cohérent sur un autre poste. Toute affirmation de fabricabilité ou de tenue réelle reste conditionnée aux preuves propres à la pièce concernée.
