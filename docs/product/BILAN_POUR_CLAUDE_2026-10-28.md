# Bilan Acier Corten pour Claude — 28 octobre 2026

**L’application a beaucoup progressé et ses suites fonctionnelles passent, mais cinq problèmes sont reproduits.** Les priorités sont la provenance des verdicts et le ralentissement de l’analyse des motifs denses. La recette native reste à faire sur un binaire reconstruit.

Audit local par Codex, sur `codex/professional-workbench`, commit `1bc50c9992a5ed00dc86108a2203cd9888b42c9c`, **avec les modifications locales présentes au début de la revue**. Ce bilan ne corrige pas le code de l’application. Aucun commit, push, envoi à l’atelier ou calcul de solveur n’a été effectué.

Les [preuves de cette session](../verification/bilan-claude-2026-10-28/) accompagnent ce document. Les anciens bilans sont des historiques : leurs défauts ne doivent pas être repris automatiquement comme encore ouverts.

## 1. État de l’application

Application locale Tauri/Rust, interface React/TypeScript et three.js, services Effect, moteur Python `oxypanel`. Le parcours principal est **Motif → Découpe → Dossier atelier**. Le navigateur est un mode découverte ; les opérations sur les projets passent par l’application native.

| Domaine | État constaté dans le dépôt et portée de la revue |
|---|---|
| Bibliothèque | **23 motifs décoratifs visibles**, dont variantes plus denses, formats de 1 100/1 200 × 1 800 mm et trois panneaux à piques de 500 × 1 600 mm. |
| Import et préparation | SVG, DXF et images ; normalisation SVG, choix explicite sur les traits épais, placement/cadrage et aperçus. L’interface possède déjà des commandes « Avant / Après » : préciser le besoin restant avant de recréer une comparaison. |
| Contrôles | Ponts, ouvertures, pointes, zones minces, bords, formats et épaisseurs ; règles selon le profil atelier et l’épaisseur ; indicateurs de tenue, de manutention et de planéité. Ajouts récents : ajour global > 50 %, ponts longs et pose plantée. |
| Restitution | Six critères de verdict, observations localisées, planche cotée, rapports. Parcours démonstration → planche → dossier observé dans le navigateur. |
| Atelier | DXF avec arcs/couches, revues, paquet atelier et demande de devis PDF/JSON présents. Les opérations de fichiers système et l’export complet n’ont pas été recettés dans la fenêtre native pendant cette session. |
| 3D | Géométrie avec épaisseur, constats, planche et scènes de présentation ; amplification des déplacements et couleurs de contraintes sur GPU dans le code récent. Le navigateur de cette revue ne fournit pas WebGL : le repli est observé, pas le rendu GPU. |
| Architecture | `App.tsx` : **572 lignes** ; `Plate3D.tsx` : **1 400 lignes** avec les changements locaux. Le découpage d’App est déjà largement réalisé. |

Les corrections du 25 octobre sont présentes : garde d’export au niveau de l’action, garde des corrections sur projet non enregistré, filtrage des marqueurs hors panneau et refus propre d’une relecture DXF invalide. La fiche de devis est également intégrée. Ne pas replanifier ces livraisons comme absentes.

Les valeurs provisoires restent une limite du produit, distincte d’un bug logiciel. La confirmation des données atelier et la validation du modèle de tenue ne sont pas établies par cette revue. FEM et traçabilité sont des périmètres gelés selon la documentation du dépôt ; ne pas y lancer un remaniement général à partir de ce bilan.

## 2. Vérifications exécutées

Environnement : Python 3.14.8, Node 26.12.1, Rust 1.98.0.

| Vérification | Résultat du 28 octobre |
|---|---|
| Python rapide, via `scripts/test-python.sh` | **2 152 réussis, 1 ignoré**, 194,12 s ; hors mesh, Docker, campagnes et budgets. |
| Frontend, relance complète via `scripts/isolated.sh` | **566 réussis**, 91,79 s. |
| Rust/Tauri, `cargo test --locked` | **27 réussis**, 70,10 s, dont échanges avec le vrai worker. |
| Ruff | Réussi ; **141 fichiers hérités** restent exclus par la configuration existante. |
| Format | Réussi. |
| Oxlint | Réussi avec **10 avertissements**. |
| TypeScript, frontières des services, correspondance des opérations et Vite | Réussis via `npm --prefix desktop run build`. |
| Budget JavaScript | **Échec** : `metalRendering` 23,4 Kio pour 20 Kio ; total 1 825,3 Kio pour 1 850 Kio. |
| Budgets de performance, séparément, sans parallélisme de tests | **2 échecs, 5 réussites** ; détails B2. |
| Recette navigateur `journey` | **Échec reproduit dès la première assertion** : nombre de motifs périmé ; détails B5. |
| Cohérence du binaire natif existant | **Échec du reçu** : sources plus récentes ou différentes du binaire. Reconstruction native non effectuée dans cet audit. |

La première suite frontend avait fini à **560 réussites et un échec du fichier `shellContract.test.mjs`**, sans détail d’assertion exploitable ; le journal contient aussi des lignes `context canceled`. Les six tests de ce fichier passent ensuite seuls, puis la suite complète passe dans une session isolée. **La cause de cet échec initial n’est pas établie** : ne pas le présenter comme un défaut fonctionnel corrigé, ni affirmer un SIGKILL sans preuve.

## 3. Bugs et régressions confirmés

Priorités proposées : **P1** avant de s’appuyer sur le résultat pour un dossier réel ; **P2** prochaine correction de stabilité/qualité.

### B1 — P1 : des règles provisoires sont attribuées à un profil confirmé

**Reproduction :** utiliser le profil fictif `complete_v4()` des tests, dont les valeurs sont marquées confirmées, puis analyser les trois géométries du script de reproduction.

- Plaque pleine : Découpe affiche `Découpable`, source `confirmed`, alors que le détail inclut la règle des ponts longs, explicitement `provisional`.
- Deux fentes de 40 × 300 mm séparées par 10 mm : le constat `LONG_BRIDGE` porte `rule_source=long_bridge_factor`, `rule_status=provisional`, mais sa ligne Découpe annonce `profil atelier confirmé`.
- Plaque ajourée à 56,17 %, sous le seuil confirmé de densité : `OPEN_AREA` est un constat `default/provisional`, mais la ligne Planéité annonce aussi `profil atelier confirmé`. Sur une plaque pleine, elle dit simplement `Conforme` tout en citant le repère provisoire de 50 %.

**Cause :** `_cutting()` ne combine que les sources `bridges`, `holes`, `borders` ; `_flatness()` ne lit que la source de densité. `panel_verdict()` reprend ces sources sans les affaiblir selon les autres règles appliquées et les constats.

**Points d’entrée :** `src/oxypanel/verdict.py:86`, `:140`, `:242` ; règle des ponts longs dans `src/oxypanel/geometry.py:297`.

**Correction attendue :** conserver la provenance la plus faible de toutes les règles effectivement appliquées à chaque critère, y compris en l’absence de dépassement. Distinguer les seuils confirmés et provisoires si l’affichage le permet. Ajouter des régressions sur profil confirmé + `LONG_BRIDGE` et profil confirmé + `OPEN_AREA`, avec et sans constat. Certains tests actuels attendent encore le libellé non qualifié et devront être adaptés au nouveau périmètre de règles.

**Portée :** défaut de qualification des lignes et de leur source ; les alertes restent présentes. Ce constat ne démontre pas que le verdict global devient entièrement « confirmé ».

### B2 — P2 : le contrôle des ponts longs ralentit fortement les motifs denses

Mesures de la suite dédiée, après la fin des autres suites :

| Cas | Mesure | Budget |
|---|---:|---:|
| Analyse de 3 000 trous | **9,544 s** | 5 s |
| Analyse de 6 669 trous | **37,028 s** | 15 s |
| Planéité de 3 200 trous | 0,626 s | 1 s |
| Sections exactes de 6 669 trous | 0,095 s | 1 s |
| Lecture du plus gros SVG du catalogue | 0,063 s | 2 s |
| Écriture DXF de 6 669 trous | 0,787 s | 5 s |
| Réponse du worker préchauffé | 0,125 s | 0,3 s |

Une sonde complémentaire sur **la même géométrie de 3 000 trous**, dans un nouveau processus, donne **9,823 s avec toutes les règles**, contre **1,669 s en omettant seulement `long_bridges` dans les règles de la sonde**. Aucun constat `LONG_BRIDGE` dans les deux cas. Le code de production n’a pas été modifié. Cela localise l’essentiel du surcoût dans ce nouveau contrôle, sans constituer une proposition de le désactiver.

**Points d’entrée :** `src/oxypanel/geometry.py:596` (`_long_bridges`), appel à `:718`, ainsi que `_thin_zones` et l’ouverture morphologique utilisée. Ajout de la règle : commit `4f87c3e`.

**Correction attendue :** profiler ce chemin, éviter les traitements coûteux des régions qui ne peuvent pas être des ponts longs, conserver les constats du catalogue et des fixtures. Rejouer les budgets séparément ; ne pas les relever pour masquer cette régression. Les durées sont celles de cette machine ; la charge moyenne est conservée dans le JSON de mesure.

### B3 — P2 : une profondeur plantée supérieure au panneau est acceptée

**Reproduction :** panneau plein de **500 × 500 × 3 mm**, pose `ground_stakes`, `embedment_mm=1000`. La validation du site accepte la saisie, puis le calcul publie :

```text
span_mm = -500
deflection_limit_mm = -10
max_stress_MPa = null
constat WIND_YIELD : le panneau resterait déformé
```

L’entrée incohérente devrait être signalée avant de produire une portée négative ou un diagnostic de vent. Le problème peut aussi apparaître après une réduction de hauteur d’un projet planté.

**Points d’entrée :** `src/oxypanel/site_conditions.py:81` ne vérifie que 50–1 000 mm ; `desktop/src/siteForm.ts:97` fait de même ; `src/oxypanel/flatness.py:380` soustrait sans garde. La validation des projets appelle la validation du site sans comparer sa profondeur aux dimensions.

**Correction attendue :** valider la relation profondeur/hauteur à la création, à la configuration et à l’analyse, et l’expliquer dans le formulaire. Tester profondeur inférieure, égale et supérieure à la hauteur, ainsi que la réduction ultérieure de hauteur. Définir explicitement le traitement d’un panneau sans partie hors sol au lieu de laisser des métriques négatives.

### B4 — P2 : le contrôle de taille du rendu échoue sur les changements locaux

**Reproduction :** `npm --prefix desktop run build`, puis `npm --prefix desktop run check:bundle`.

```text
Bundle JS total: 1825.3 KiB
metalRendering-D0snAGD7.js: 23.4 KiB > 20 KiB
```

La compilation réussit mais la porte de validation du bundle échoue. Le budget local de `Plate3D` a déjà été relevé à 48 Kio ; celui de `metalRendering` reste à 20 Kio. Ce n’est pas l’avertissement générique de Vite sur les chunks de plus de 500 kB.

**Points d’entrée :** `desktop/scripts/check-bundle-budget.mjs:23`, `desktop/src/metalRendering.ts`, nouveaux modules `desktop/src/view3d/scenery.ts` et `procedural.ts`.

**Correction attendue :** décider du découpage ou de la réduction appropriée ; si un budget change volontairement, en documenter la raison et vérifier le total. Ne pas déclarer la validation complète verte avant cette décision.

### B5 — P2 : la recette du parcours complet s’arrête sur un catalogue périmé

**Reproduction réelle dans le navigateur :** ouvrir `/tests/journey.fixture.html`, cliquer **Run journey checks**. La console retourne `Error: motif library is the first screen`, dans `journey.browser.mjs:7`.

La recette attend **12 cartes**, alors que la bibliothèque courante en affiche **23**. Elle s’arrête avant d’exercer le reste du parcours. La suite Node reste verte : elle vérifie notamment la syntaxe des recettes navigateur, sans exécuter leur parcours complet.

**Correction attendue :** utiliser un contrat de catalogue à jour ou une fixture explicitement figée, puis rejouer toute la recette avec WebGL. Après cette première correction, vérifier également l’ouverture du groupe « Démonstrations et exemples techniques » : le helper cherche un bouton visible et le groupe est replié au lancement. Ce second point est à vérifier, pas compté ici comme bug reproduit.

## 4. Travail local à préserver et limites

Au début de l’audit, les modifications existantes concernaient :

```text
M  desktop/scripts/check-bundle-budget.mjs
M  desktop/src/Plate3D.tsx
M  desktop/src/metalRendering.ts
M  desktop/src/view3d.css
M  desktop/src/view3d/AppearancePanel.tsx
?? desktop/src/view3d/procedural.ts
?? desktop/src/view3d/scenery.ts
?? desktop/src/view3d/sun.ts
?? desktop/tests/sun.test.mjs
```

Elles ajoutent notamment le soleil réglable et un décor procédural. **Le présent bilan inclut cet arbre de travail, pas seulement HEAD.** Préserver ces fichiers ; ne pas les remplacer par une version d’un ancien bilan.

Points à vérifier séparément, sans les déclarer confirmés :

- **WebView native et GPU réel** : import système → placement → contrôle → correction → sauvegarde → réouverture → dossier exporté, ainsi que soleil, ombres, capture PNG, sonde et fermeture du worker. Le navigateur de diagnostic a `GL_RENDERER=Disabled` ; cela ne prouve pas une panne native.
- **Reflets et soleil réglable** : `skyEnvironment()` met l’environnement réfléchi en cache par renderer, alors que `aimSun()` déplace la lumière et le soleil du ciel. Vérifier visuellement la cohérence des reflets après changement d’heure/orientation ; pas de validation GPU pendant cette revue.
- **Pose plantée dans la scène jardin** : les repères de présentation restent illustratifs ; vérifier que l’on ne les confond pas avec la pose et la profondeur utilisées par le calcul.
- **Planification documentaire** : `docs/README.md` oriente encore vers le 18/19 octobre ; la roadmap du 21 comporte des synthèses périmées et le registre garde `T3.01` à faire. Réconcilier les états avec les livraisons, sans effacer les preuves historiques.
- **Données atelier** : obtenir les valeurs et confirmations attendues avant de qualifier un dossier. Ce bilan n’évalue ni la conformité normative ni la fabrication réelle.

## 5. Reprise proposée à Claude

1. Traiter B1 et ajouter les cas de provenance manquants ; vérifier leur propagation dans les rapports et le dossier.
2. Corriger B3 avec une validation commune aux dimensions et à la pose.
3. Optimiser B2 sans retirer le contrôle des ponts longs ; conserver les résultats et rejouer les budgets.
4. Résoudre B4, remettre B5 en état et exécuter les recettes pertinentes.
5. Reconstruire le binaire natif, contrôler son reçu, puis mener la recette native R1–R30 avec l’utilisateur. Mettre à jour le registre sur preuves.

Commandes de départ, depuis la racine du dépôt :

```sh
.venv/bin/python docs/verification/bilan-claude-2026-10-28/reproduce_findings.py
bash scripts/test-python.sh
bash scripts/isolated.sh npm --prefix desktop test
bash scripts/lint-python.sh
npm --prefix desktop run format:check
npm --prefix desktop run lint
npm --prefix desktop run build
npm --prefix desktop run check:bundle
cargo test --locked --manifest-path desktop/src-tauri/Cargo.toml
# Séparément, une fois les autres suites terminées :
bash scripts/test-python.sh -q -n 0 -m budget
```

Les scripts de reproduction sont des sondes de diagnostic, pas des corrections. Le dossier de preuves conserve les succès comme les échecs de cette session.
