# Revue de code pour Claude — 12 novembre 2026

**Suivi du 16 novembre :** B1, B2 et B3 ont été corrigés avec Sol et Astra. Voir le [bilan des corrections, tests et publication GPT Site](../verification/corrections-2026-11-16/README.md). Le rapport ci-dessous conserve les constats avant correction.

**Trois défauts P2 reproduits : le cadrage peut enregistrer une hauteur incompatible avec la pose, l'estimation des ponts peut perdre une requête après un changement de rôle, et un arrondi peut la laisser attendre une réponse déjà reçue.** Les suites existantes passent ; les scénarios ci-dessous ne sont pas couverts par elles.

Revue demandée par Jérôme, avec dépôt du rapport dans le projet pour reprise par Claude. Branche `codex/professional-workbench`, commit `07b151866d6c99f7da424365ae89f2cd6f958173`, **modifications locales incluses**. Le code applicatif n'a pas été modifié par cette revue. Les [preuves et sondes](../verification/bilan-claude-2026-11-12/) permettent de rejouer chaque constat.

La lecture a porté en priorité sur les derniers changements de placement, d'estimation, d'import SVG et de rendu 3D, ainsi que sur la validation des dimensions et de la pose. Les suites générales ont été exécutées. Il ne s'agit pas d'une inspection exhaustive de tous les modules ni d'une recette native du parcours complet.

## B1 — P2 : valider la profondeur plantée avant d'enregistrer un cadrage

**Emplacement :** `src/oxypanel/import_framing.py:166–172`, fonction `set_framing`.

Le cadrage accepte de nouvelles dimensions sans appeler `check_embedment(project.get("site"), settings.panel_height_mm)`. Cette vérification existe dans `projects.configure`, à la création et dans le calcul de planéité, mais pas dans cette autre voie d'écriture des dimensions.

**Reproduction sur un projet temporaire réel :** créer un panneau de 500 × 500 mm, avec la pose `ground_stakes` et une profondeur plantée de 200 mm. Proposer une hauteur de 100 mm :

| Voie utilisée | Résultat observé |
| --- | --- |
| `projects.configure` | Refus avant écriture : la profondeur doit rester inférieure à la hauteur. |
| `set_framing`, mode `place` | Succès ; hauteur **100 mm** enregistrée dans `project.json`, profondeur toujours **200 mm**. |
| `projects.analyze_project`, ensuite | Échec de validation de la pose. |

**Impact :** une modification proposée dans le dialogue de placement rend le projet impossible à analyser tant que ses dimensions ou sa pose ne sont pas corrigées. Le refus arrive après la sauvegarde. Le contrôle dans l'analyse évite toutefois de produire une portée négative : ce n'est pas une réapparition complète du B3 du bilan du 28 octobre.

**Correction attendue :** appliquer la validation commune avant toute modification de `project`, pour tous les modes de cadrage, y compris `adapt`. Ajouter les cas hauteur inférieure, égale et supérieure à la profondeur, avec vérification que le projet reste inchangé en cas de refus.

**Preuve :** [framing.json](../verification/bilan-claude-2026-11-12/framing.json), produit par [reproduce_framing.py](../verification/bilan-claude-2026-11-12/reproduce_framing.py).

## B2 — P2 : ne pas confondre une portée demandée et une table reçue

**Emplacements :** `desktop/src/ImportFramingDialog.tsx:220–224`, `desktop/src/services/motifGaps.ts:20–24` ; affichage d'erreur associé dans `ImportFramingDialog.tsx:503–509`.

`asked.current[motif]` mémorise la portée dès l'envoi. Le service n'accepte que la dernière réponse, tous rôles confondus. Une réponse écartée ne remplit donc pas le cache, mais sa portée reste marquée comme demandée et bloque un nouvel envoi.

**Reproduction dans Chromium, avec le vrai composant React et un transport retardé contrôlé :**

1. Ouvrir le dialogue en rôle `cut` et laisser partir sa requête de portée 20.
2. Passer en rôle `metal` avant la réponse ; laisser partir la deuxième requête.
3. Répondre aux deux requêtes. La réponse `cut` est écartée comme ancienne ; celle de `metal` est conservée.
4. Revenir en rôle `cut`, à la même taille.

**Résultat :** seulement deux requêtes au total, aucune nouvelle requête `cut`, aucune table `cut` disponible ; le message reste **« Estimation des ponts en cours… »** alors que les deux requêtes sont terminées. Attendre ne peut pas résoudre cet état. Réouvrir le dialogue permet de repartir.

**Autre manifestation reproduite :** recevoir une première table de portée 20, réduire le motif jusqu'à déclencher une portée 80, puis faire échouer cette lecture. L'ancienne table reste présente mais ne couvre plus la taille courante. Le rendu privilégie `report.text` avant `gapsFailed` et affiche **« Estimation des ponts à cette taille en cours… »**, malgré l'erreur. La portée échouée reste aussi dans `asked`.

**Impact :** disparition durable de l'aide au placement et indication d'activité trompeuse. L'analyse finale reste indépendante ; ces reproductions ne démontrent pas un verdict final incorrect.

**Correction attendue :** distinguer les requêtes réellement en cours des tables disponibles, gérer la fin/obsolescence par rôle et permettre de redemander une table absente. En cas d'échec d'extension, afficher l'indisponibilité au lieu d'une progression sans requête active ; prévoir une reprise explicite ou bornée, sans boucle automatique. Tester l'aller-retour `cut → metal → cut` avec réponses retardées et l'échec après une première table réussie, au niveau du composant.

**Preuve :** champs `roleRace` et `failedExpansion` de [browser.json](../verification/bilan-claude-2026-11-12/browser.json). La sonde n'exécute pas le worker natif : elle isole la gestion asynchrone du composant, avec des réponses contrôlées.

## B3 — P2 : utiliser le même critère numérique pour demander et accepter une portée

**Emplacements :** `desktop/src/motifGaps.ts:142`, `:185–187` ; miroir Python dans `src/oxypanel/motif_gaps.py`, champ `covered` de `estimate`.

La modification locale réduit la première demande à `20 / scale`, exactement au seuil supposé. `reachToRequest` considère ensuite la table suffisante avec `table.reach >= threshold / scale`, mais `estimateGaps` utilise `table.reach * scale >= threshold`. Ces comparaisons peuvent diverger à cause de l'arrondi binaire.

**Cas reproduit :** échelle `0.576`, seuils pont/bord de 20 mm. Ces seuils sont notamment possibles pour une tôle de 10 mm avec le facteur provisoire 2.

```text
reach demandée et reçue = 34.72222222222222
reach × scale          = 19.999999999999996
covered                = false
requête suivante       = null
```

**Résultat :** après une réponse réussie, l'interface reste sur **« Estimation des ponts à cette taille en cours… »**, sans lancer aucune autre requête. La sonde de fonctions pures et le vrai composant React reproduisent le problème. Aucun délai ni erreur du moteur n'est nécessaire. La réduction de la première portée dans les changements non commités rend ce cas directement accessible.

**Correction attendue :** partager une condition de couverture cohérente entre la planification de requête et l'estimation, puis aligner le miroir Python. Une marge numérique adaptée peut aussi sécuriser la portée demandée ; conserver la distinction avec une vraie table tronquée. Ajouter le cas `scale=0.576`, seuil 20 et table réussie, en vérifiant qu'une table complète ne produit pas d'attente sans requête.

**Preuves :** [rounding.json](../verification/bilan-claude-2026-11-12/rounding.json) et champ `rounding` de [browser.json](../verification/bilan-claude-2026-11-12/browser.json).

## Vérifications exécutées

Environnement : Python 3.14.8, Node 26.13.1, Rust 1.98.0.

| Vérification | Résultat |
| --- | --- |
| Suite Python rapide, `bash scripts/test-python.sh` | **2 201 réussis, 1 ignoré**, 196,84 s ; hors mesh, Docker, campagnes et budgets. |
| Suite frontend, `npm --prefix desktop test` | **603 réussis**, 196,85 s. |
| Rust/Tauri, `cargo test --locked --manifest-path desktop/src-tauri/Cargo.toml` | **27 réussis**, 29,54 s de tests. |
| Frontières de services, opérations, TypeScript et Vite, via `npm --prefix desktop run build` | Réussis. |
| Budget JavaScript, `npm --prefix desktop run check:bundle` | Réussi ; total **1 872,9 Kio**, selon les plafonds présents dans le dépôt. |
| Ruff, `bash scripts/lint-python.sh` | Réussi. |
| Oxlint, `npm --prefix desktop run lint` | Réussi avec **10 avertissements**. |
| Format, `npm --prefix desktop run format:check` | Réussi. |
| Budgets Python, après les suites générales, `-q -n 0 -m budget` | **8 réussis** ; analyse 3 000 trous : **1,725 s / 5 s** ; 6 669 trous : **4,033 s / 15 s**. |
| Sondes ciblées de cette revue | Les trois défauts ci-dessus sont reproduits. |

Les [journaux](../verification/bilan-claude-2026-11-12/) conservent les sorties des suites et de la compilation. Les mesures de budgets sont celles de cette machine et incluent sa charge dans le JSON ; elles ne constituent pas une comparaison contrôlée avec l'audit d'octobre. Les suites vertes n'incluent pas automatiquement les scénarios navigateur ajoutés ici comme sondes.

Les anciens constats ne sont pas repris comme ouverts sans vérification : les garde-fous de provenance sont présents dans `verdict.py`, la configuration ordinaire refuse désormais une profondeur excessive, et les portes de performance/bundle passent aujourd'hui. B1 identifie précisément la voie de cadrage encore manquante. Les recettes complètes de navigation et le rendu GPU natif n'ont pas été rejoués dans cette revue.

## Reprise proposée à Claude

Traiter B1, puis B2 et B3, avec les cas de régression décrits. Rejouer d'abord les tests ciblés de cadrage, pose et estimation, puis les suites nécessaires aux corrections. Ne pas considérer un état « en cours » sans requête active comme un repli acceptable.

Les quatre fichiers déjà modifiés au début de la revue sont à préserver :

```text
desktop/src/motifGaps.ts
desktop/tests/motifGaps.test.mjs
src/oxypanel/svg.py
tests/test_svg_corpus.py
```

Leur diff est conservé dans [local-changes.patch](../verification/bilan-claude-2026-11-12/local-changes.patch). La revue ajoute uniquement ce rapport, son lien dans l'index et ses preuves. Aucun commit ni push effectué.

Pour rejouer les sondes depuis la racine du dépôt :

```sh
.venv/bin/python docs/verification/bilan-claude-2026-11-12/reproduce_framing.py
node docs/verification/bilan-claude-2026-11-12/reproduce_rounding.mjs
node docs/verification/bilan-claude-2026-11-12/reproduce_browser.mjs
```

La sonde Python crée ses projets dans un dossier temporaire. La sonde navigateur utilise le Chromium installé (`CHROMIUM` peut en remplacer le chemin), un profil temporaire et un serveur Vite privé sur `127.0.0.1:5189`. Elle copie provisoirement sa fixture dans `desktop/tests`, puis supprime ces fichiers et ferme ses processus.
