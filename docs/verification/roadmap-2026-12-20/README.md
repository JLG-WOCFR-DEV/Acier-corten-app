# Banc de départ du 20 décembre 2026

Révision `f0eb4b6a083597e0c580aee4c7fedd8e6b1d626c`, Linux x86-64, Ryzen 5 3600, Python 3.14.10, Shapely 2.1.2, GEOS 3.13.1. Mesures locales dans des projets temporaires. [Feuille de route](../../product/ROADMAP_CLAUSTRAS_2026-12-20.md).

## Correction d’un constat

[Résultats bruts](corrections.json) avec empreintes des 15 SVG, coordonnées, méthodes, candidats, métal ajouté et temps. Le [script](../../../scripts/benchmark_finding_repair.py) travaille à 400 × 400 × 3 mm, avec les règles provisoires du banc. Chaque constat est traité isolément sur le dessin initial. Aucune proposition appliquée. Les temps par constat excluent l’import, l’affichage et la création du projet.

| Motif | Constats ciblés | Résultat par essai | Secondes |
|---|---|---|---|
| 02-bambou | Deux cols, densité | Levé, levé, réduite | 3,3 / 3,3 / 5,1 |
| 02-ramures | Érosion, métal fin, densité, ajour | Levée, levé, réduite, refus expliqué | 1,1 / 1,1 / 2,9 / 2,0 |
| 03-bambou | Col, densité | Levé, réduite | 3,5 / 5,2 |

Les douze autres dessins ne donnent aucun essai éligible. Médiane 3,3 s sur neuf observations arrondies au dixième. Aucune hausse du nombre par code dans les huit propositions. Ce contrôle ne détecte pas forcément le déplacement d’un défaut de même type. Ces neuf observations ne suffisent pas à estimer un p95 fiable ni un gain de version.

```bash
OUT="$(mktemp -d)"
export OUT
PYTHONPATH=src .venv/bin/python scripts/benchmark_finding_repair.py --work "$OUT/projets" --out "$OUT/banc"
```

## Une protection absente de la commande de correction

Le [bouton](../../../desktop/src/views/GeometryView.tsx) transmet le constat à [prepareRepair](../../../desktop/src/hooks/useProjectActions.ts), qui envoie le code et la position sans `preserved_zones`. Le [contrat](../../../desktop/src/services/contracts/requests.ts), le [worker](../../../src/oxypanel/desktop_worker.py) et le [moteur](../../../src/oxypanel/finding_repair.py) acceptent le champ. Le [test Python](../../../tests/test_finding_repair.py) le fournit directement. Le [test des trois panneaux](../../../desktop/tests/protectedZones.test.mjs) couvre un autre parcours.

Contre-épreuve sur le premier col de 02-bambou, x ≈ 127,31 et y ≈ 123,65 mm. Rectangle de dessin [115, 110, 25, 25] en mm, origine en haut à gauche. Sans le champ, la proposition pose un pont de 10 mm qui change **50,4764 mm²** dans ce rectangle. Avec le champ, les quatre candidats sont refusés car le pont traverse la zone. La révision active reste identique dans les deux cas. C’est une comparaison des deux appels au moteur et une lecture du code de l’interface. Aucun clic en fenêtre ni dommage dans un projet utilisateur n’est allégué.

À exécuter après le banc ci-dessus, depuis la même session pour réutiliser son dossier temporaire.

```bash
PYTHONPATH=src .venv/bin/python - "$OUT" <<'PY'
import json
import sys
from pathlib import Path

from shapely import box, wkt
from oxypanel import finding_repair, projects
from oxypanel.model import InputError

base = Path(sys.argv[1])
root = base / "projets/chatgpt-02-bambou"
draws = json.loads((base / "banc/resultats.json").read_text())["draws"]
draw = next(d for d in draws if d["draw"] == root.name)
point = next(f["position_mm"] for f in draw["findings"] if f["code"] == "CUTOUT_NECK")
_, project = projects.load(root)
_, folder, _ = projects.active(root, project)
before = wkt.loads((folder / "panel-01.wkt").read_text())
for kwargs in ({}, {"preserved_zones": [[115, 110, 25, 25]]}):
    try:
        proposal = finding_repair.repair_project(root, 1, "CUTOUT_NECK", position_mm=point, **kwargs)
    except InputError as error:
        print(kwargs, error)
        continue
    after = wkt.loads((root / "proposals" / proposal["id"] / "geometry.wkt").read_text())
    change = after.symmetric_difference(before).intersection(box(115, 110, 140, 135))
    print(kwargs, proposal["finding_repair"]["chosen"], change.area)
assert projects.load(root)[1]["active_revision"] == project["active_revision"]
PY
```

## A1 · La correction en un clic transmet les zones protégées

Corrigé le 20 décembre sur la base `d0eecbf`. [prepareRepair](../../../desktop/src/hooks/useProjectActions.ts) envoie `preserved_zones` avec les zones du projet et du panneau ouverts, et rien quand il n’y en a pas. Une proposition calculée avec d’autres zones n’est plus applicable : la correction en un clic, le raccord, la retouche IA et la recherche de renforts comparent les zones notées dans la proposition à celles de l’écran ([correctionGesture](../../../desktop/src/correctionGesture.ts)).

Même col de 02-bambou, rejoué par le [script](a1-rejouer-zones.py) avec le vrai worker, un processus par requête comme le fait l’application, sur une copie du projet du banc.

| Requête `repair_finding` | Réponse du moteur | Changé dans la feuille | Changé dans la zone éloignée |
|---|---|---:|---:|
| Sans zone | Pont 10 mm (126, 123) → (128, 124) | 50,48 mm² | 0 mm² |
| Zone [115, 110, 25, 25] sur le col | Refus `finding_repair` : « Aucune correction automatique ne convient pour ce constat (4 essayées : Géométrie impossible : Le pont traverse une zone de dessin protégée (4)) » | — | — |
| Zone [300, 300, 25, 25] éloignée | Même pont, zone notée dans la proposition | 50,48 mm² | 0 mm² |

L’empreinte de `project.json` et la révision active sont identiques avant et après les trois requêtes. Le refus s’affiche comme « Aucune correction automatique · Le dessin est inchangé » avec ce motif.

Couvert par les tests : la requête émise par l’action avec et sans zone, et le retour sans proposition après un refus ([test d’action](../../../desktop/tests/useProjectActions.test.mjs)) ; l’invalidation d’une proposition quand une zone change ([test](../../../desktop/tests/correctionGesture.test.mjs)) ; le refus et le projet inchangé par la commande du worker ([test Python](../../../tests/test_finding_repair.py)). Vérifié avec le moteur réel et par les tests. Pas revu dans la fenêtre de l’application.

```bash
cp -r "$OUT/projets/chatgpt-02-bambou" "$OUT/a1-bambou"
.venv/bin/python docs/verification/roadmap-2026-12-20/a1-rejouer-zones.py "$OUT/a1-bambou" "$OUT/banc/resultats.json" "$PWD/.venv/bin/python"
```

Reste de A2 : les outils qui ne savent pas garantir une zone (pont libre, liaison d’îlots, épaississement, suppression d’évidement, simplification, recette) ne la reçoivent pas encore et ne sont pas bloqués.

## Où passe le temps

Deuxième passage indépendant, sous cProfile, avec la construction du client en cours pendant une partie de la mesure. Même bilan fonctionnel. Les temps cumulés comprennent les appels imbriqués et ne s’additionnent pas. Le total de 54,33 s inclut les 15 créations et analyses. Il ne représente ni la latence en interface ni la recherche mécanique.

| Fonction | Appels | Temps cumulé |
|---|---:|---:|
| finding_repair.repair_project | 9 | 30,29 s |
| finding_repair.repair | 9 | 23,62 s |
| geometry.analyze | 81 | 24,69 s |
| geometry._analyze | 56 | 24,61 s |
| shapely.set_operations.difference | 3 527 | 11,16 s |
| flatness.flatness | 56 | 7,97 s |
| dxf.write_dxf | 15 | 7,73 s |
| geometry._thin_zones | 1 255 | 7,22 s |
| corrections._propose | 8 | 6,62 s |

Le cache de [geometry.py](../../../src/oxypanel/geometry.py) est déjà actif. Sur 81 entrées, 56 passent au calcul complet. Isoler les appels depuis les corrections avant de modifier les opérations d’ensemble ou la grille. L’écriture DXF intervient ici pendant la préparation des projets.

```bash
PYTHONPATH=src .venv/bin/python -m cProfile -o "$OUT/profile" scripts/benchmark_finding_repair.py --work "$OUT/pwork" --out "$OUT/pbench"
.venv/bin/python -c 'import os,pstats; pstats.Stats(os.environ["OUT"]+"/profile").strip_dirs().sort_stats("cumtime").print_stats(28)'
```

## Client et ressources

`npm run build --prefix desktop` et `npm run check:bundle --prefix desktop` réussis. Node 26.14.0. Contrôles statiques sur 275 fichiers TS/TSX, 107 opérations sans écart d’inventaire entre le worker et les contrats TS. Le [corpus du worker](../../../desktop/scripts/worker-contract-corpus.py) a produit 136 réponses portant sur 100 opérations distinctes et 143 événements de progression. Les quatre [tests Rust du corpus](../../../crates/acier-contracts/tests/corpus.rs) passent. Certaines réponses utilisent un double de calcul. Ce test contrôle les échanges de données, sans lancer de solveur réel.

| JS minifié | Taille en Kio | Plafond en Kio |
|---|---:|---:|
| main | 532,15 | 533 |
| vendor | 483,25 | 500 |
| three | 614,09 | 615 |
| Ensemble des morceaux, y compris chargement différé | 2 122,8 | 2 125 |

Le [script de compression](../../../desktop/scripts/compress-browser-assets.mjs) a traité 170 données mécaniques de démonstration, 548 902 479 octets avant gzip et 185 990 739 après, soit 177,37 Mio livrés dans `dist`. [Tauri](../../../desktop/src-tauri/tauri.conf.json) pointe sur ce répertoire. Mesurer séparément la taille du binaire, les lectures et la mémoire avant toute conclusion sur le démarrage.

## Contrôles ciblés

Les sept opérations absentes de cette exécution du corpus sont `calculate`, `launch_variant_study`, `resume_variant_study`, `variant_view`, `compare_project_results`, `export_project_comparison` et `motif_gaps`. Cette absence ne signifie pas que les opérations sont sans tests. Par exemple, [les écarts de coupe](../../../tests/test_motif_gaps.py) ont leur propre suite. Pour la migration, ajouter un message représentatif par opération ou référencer explicitement la preuve séparée.

Résultats sur la base de départ, 68 tests Python, 18 tests du client et 4 tests Rust réussis. La suite intégrale et la recette manuelle n’ont pas été relancées.

```bash
PYTHONPATH=src .venv/bin/python -m pytest -q tests/{test_finding_repair,test_ai_retouch,test_privacy_record,test_decision_sheet,test_supplier_response,test_reinforcement_search}.py
(cd desktop && node --test --test-concurrency=1 tests/{findingRepairButton,findingRepairSummary,protectedZones,useProjectActions}.test.mjs)
cargo test --locked --offline --manifest-path desktop/src-tauri/Cargo.toml -p acier-contracts --test corpus
```

## A2 à A5 · Clôture du lot A (21 décembre 2026)

| Point | État | Niveau de vérification | Preuve |
|---|---|---|---|
| A1 · `repair_finding` + zones protégées | Fait (`ab89804`) | Testé (moteur réel + UI) · pas revu en fenêtre | [a1-rejouer-zones.py](a1-rejouer-zones.py) |
| A2 · Règle unique `check_preserved` (tous outils, `apply`, `undo`/`redo`, `apply_recipe`) | Fait (`a465c31`) | Testé (Python + Rust + 699 UI) · pas revu en fenêtre | [test_protected_zones_a2.py](../../../tests/test_protected_zones_a2.py) |
| A3 · D11 arbitrage du brief contradictoire | Fait (`84adca1`) | Testé (Python + 701 UI) · pas revu en fenêtre | [test_brief_arbitration_a3.py](../../../tests/test_brief_arbitration_a3.py) |
| A4 · Cinq irritants UI / clavier / import | Fait (`3ae8837`) | Testé (704 UI) · pas revu en fenêtre | [a4Irritants.test.mjs](../../../desktop/tests/a4Irritants.test.mjs) |
| A5 · Mesures reproductibles et restauration après 5 recherches | Fait (21 décembre) | Testé (double solveur synthétique, pas de solveur réel) | [a5-baseline.json](a5-baseline.json), [test_backup_restore_after_searches_a5.py](../../../tests/test_backup_restore_after_searches_a5.py) |
| D3, D22, D25 | Corrigés (17 décembre) | Testé / préfixe installé · fenêtre non vue sur écran réel | [recette 16–17 déc.](../recette-demo-2026-12-16/README.md) |

Rejouer la mesure reproductible A5 :

```bash
PYTHONPATH=src .venv/bin/python scripts/benchmark_a5_baseline.py --out docs/verification/roadmap-2026-12-20/a5-baseline.json
```

**Réconciliation avec le registre historique.** [ETAT_REGISTRE.md](../../product/ETAT_REGISTRE.md) est généré automatiquement depuis `ROADMAP_IA_EFFORT_2026-10-10.tasks.json` (registre historique d’octobre, jalons M0–M3) et ne doit pas être modifié à la main. Les lots A à H sont suivis dans [ROADMAP_CLAUSTRAS_2026-12-20.md](../../product/ROADMAP_CLAUSTRAS_2026-12-20.md). Toute vérification en fenêtre native, sur écran réel ou sur pièce physique non exécutée reste explicitement ouverte.

<a id="b3-f5"></a>
## Deux cas de départ pour B3 et F5 · 21 décembre 2026

Mesures locales sur `e959f1c`, avec le moteur Python du dépôt. Les deux exemples utilisent des données synthétiques. Aucun essai de camlib, de machine ou de stock fournisseur. Rejouer depuis la racine du dépôt.

```bash
PYTHONPATH=src .venv/bin/python - <<'PY'
from shapely.geometry import box
from oxypanel.composition_recipe import generate_bamboo_composition
from oxypanel.model import Settings
from oxypanel.quotation import _allocation

# Même entrée que le premier test de test_composition_recipe_b2.py.
panel, report = generate_bamboo_composition(
    Settings(panel_width_mm=900, panel_height_mm=1800, thickness_mm=3),
    dict(family="bamboo", generator_version=1, seed=42, layout="offcenter_grove",
         cane_count=4, dense_band="bottom", opening_zone=[480, 200, 320, 420],
         locked_zones=[[45, 1600, 120, 120]],
         source_links={"brief_sha256": "a" * 64, "deterministic": True}),
)
window = box(480, 200, 800, 620)
metal = panel.intersection(window).area
print(report["normalized_sha256"], round(metal, 2), round(100 * metal / window.area, 2))

# Le coupon est représenté par un deuxième rectangle, sans changer l'application.
parts = [dict(panel=i, width_mm=w, height_mm=h, quantity=1)
         for i, (w, h) in enumerate([(900, 1800), (200, 300)], 1)]
stock = dict(width_mm=1250, height_mm=2500)
print(_allocation(parts, [stock])["by_format"])

# Témoin construit à la main. Enveloppes nominales, sans hypothèse de coupe.
sheet = box(0, 0, stock["width_mm"], stock["height_mm"])
a, b = box(50, 50, 950, 1850), box(1000, 50, 1200, 350)
assert sheet.contains(a) and sheet.contains(b) and a.disjoint(b)
print(a.distance(b), min(sheet.boundary.distance(p) for p in (a, b)),
      round(100 * (1 - (a.area + b.area) / sheet.area), 2))
PY
```

**B3 · La fenêtre laisse passer des cannes et des attaches.** La recette v1 de graine 42 donne l’empreinte `bce28c6155c06699a4d4880495659743381e55d057de1164f90b1e58eca856e5`. Sur les 134 400 mm² de la fenêtre, 23 308,88 mm² restent en métal (17,34 %). [Le générateur](../../../src/oxypanel/composition_recipe.py) écarte les feuilles qui touchent la fenêtre. [Le test de rejeu](../../../tests/test_composition_recipe_b2.py) contrôle la réserve pleine et la densité relative, sans exiger une fenêtre vide. Garder cette référence pour lire les projets v1. Voir [le contrat prévu pour B3](../../product/ROADMAP_CLAUSTRAS_2026-12-20.md#b3).

**F5 · Deux types de pièces sont comptés séparément.** [La grille du devis](../../../src/oxypanel/quotation.py) retourne deux tôles et 73,12 % de surface hors rectangles. Le témoin place les deux rectangles sur une tôle avec 50 mm entre eux et au minimum 50 mm au bord, soit 46,24 % hors rectangles. Ces distances résultent des coordonnées choisies. Elles ne prescrivent aucune marge atelier. Le témoin donne un cas de test pour un placement mixte. Il ne chiffre ni les chutes réutilisables, ni une économie réelle, ni un gain attribuable à camlib. Voir [le protocole F5](../../product/ROADMAP_CLAUSTRAS_2026-12-20.md#camlib).

<a id="c4"></a>
## C4 · Mémoire et calculs simultanés dans la recherche de renforts (22 décembre 2026)

**Le nombre de calculs simultanés ne change plus que l’attente.** Sur bambou et ramures, avec le vrai CalculiX, les recherches à 1, 2 et 3 tâches retiennent les mêmes étapes, le même classement, les mêmes flèches et le même contour. Le résultat est aussi celui du code précédent (`49fcbb6`).

| Panneau | Code et tâches | Durée | Pic cumulé, processus enfants compris | Mémoire libre minimale |
|---|---|---:|---:|---:|
| Bambou, 9 calculs | Avant C4, 3 tâches | 164 s | 5 297 Mo | 12 393 Mo |
| | C4, 3 tâches | 162 s | 5 206 Mo | 12 093 Mo |
| | C4, 2 tâches | 172 s | 5 202 Mo | 12 364 Mo |
| | C4, 1 tâche | 263 s | 2 725 Mo | 14 687 Mo |
| Ramures, 17 calculs | Avant C4, 3 tâches | 217 s | 4 060 Mo | 12 869 Mo |
| | C4, 3 tâches | 220 s | 4 355 Mo | 12 622 Mo |
| | C4, 2 tâches | 234 s | 4 369 Mo | 13 219 Mo |
| | C4, 1 tâche | 315 s | 2 359 Mo | 14 996 Mo |

Une seule répétition par ligne : ces durées donnent un ordre de grandeur, pas un gain démontré. Données : [c4-mesures.json](c4-mesures.json), relevées avec [c4-mesurer-memoire.py](c4-mesurer-memoire.py).

**Trois défauts corrigés.**

1. Le nombre de réparations dont la flèche est vérifiée suivait le nombre de tâches : une à 1 tâche, deux à 3 tâches. Deux postes pouvaient donc retenir un renfort différent. Il est fixé à deux.
2. Un calcul tué faute de mémoire, ou arrêté par le délai parce que d’autres tournaient, comptait comme un mauvais candidat. Il est maintenant repris seul avant d’être jugé.
3. Rien ne regardait la mémoire libre. Elle est lue avant chaque lot, avec 1 Go laissé au poste et 512 Mo comptés pour le mailleur et la lecture de chaque calcul. Si elle manque, le nombre de tâches baisse et l’écran le dit. Si un seul calcul ne tient pas, la recherche s’arrête avec les chiffres.

**Coupure réelle.** Avec un conteneur limité à 512 Mo, CalculiX est tué (code 137) et le manque de mémoire est reconnu. Repris avec 5 000 Mo dans le même dossier, le calcul redonne 0,4044063 mm.

**Où passe le temps.** Passer de 2 à 3 tâches ne gagne que 10 s sur bambou et 14 s sur ramures. La résolution reste stable (147 à 153 s cumulées sur bambou), mais la lecture des résultats double, de 46 à 94 s, et la préparation des fichiers aussi, de 46 à 103 s. Ces deux étapes se font dans le même processus Python. Les isoler est la prochaine piste à mesurer.

**À surveiller.** Le budget de triangles suppose 60 Mo pour 1 000 triangles. Bambou en demande 66 à 69. À la limite par défaut de 3 072 Mo, une maille de vérification au plafond pourrait la dépasser. La recherche le signalerait et garderait l’original. La constante n’est pas modifiée ici, car elle changerait les mailles des grands panneaux.

**Niveau de vérification.** Testé : [24 essais](../../../tests/test_search_capacity_c4.py), vrai solveur sur deux panneaux. La baisse du nombre de tâches et le refus par manque de mémoire sont testés avec une mémoire simulée, pas sur un poste saturé. Le message du panneau n’a pas été revu en fenêtre. macOS et Windows, où la mémoire lue est celle de Docker, n’ont pas été essayés.

<a id="c5"></a>

## C5 · Aperçu pendant la recherche et abandon (22 décembre 2026)

**Une recherche s’arrête en moins d’une seconde et ne laisse rien à appliquer.** Avant, l’arrêt attendait la fin des calculs lancés.

| Bambou, vrai CalculiX | Arrêt | Propositions | Conteneurs restants |
|---|---:|---:|---:|
| Avant C5 (`f5ceb6c`), pendant un calcul | 17,4 s | 0 | 0 |
| C5, pendant le criblage | 0,6 s | 0 | 0 |
| C5, pendant la vérification | 0,7 s | 0 | 0 |

Après ces abandons, `project.json` est inchangé. La réouverture prend 0,8 s et ne relance aucun calcul. Seul reste le dossier `reinforcement-search-resume`, qui contient les criblages terminés.

**Reprise.** Relancée, la recherche réutilise 7 criblages et dure 69 s, contre 158 s sans interruption. Étapes, classement, flèches et contour sont identiques. Une seule répétition : l’ordre de grandeur est établi, pas le gain exact. Un criblage n’est repris que si le cas, la maille, l’image du solveur, le code du moteur et les versions des bibliothèques sont les mêmes. Les vérifications sont toujours recalculées. Le dossier est supprimé quand une recherche va à son terme.

**Aperçu.** La meilleure piste s’affiche avec « Calcul en cours · piste non vérifiée ». Elle n’est pas écrite dans le projet et n’a pas de bouton pour l’appliquer. Sur bambou, elle arrive après 104 s sur 158, quand le premier tour de renforts est jugé. Avant, l’écran ne montre que l’avancement.

**Défaut trouvé pendant le rejeu réel.** La première version arrêtait le client `docker run`. Interrompu pendant la création du conteneur, il en laissait deux derrière lui. L’arrêt passe maintenant par le nom du conteneur. Sur 40 arrêts à des instants différents, dont 38 avec un solveur en cours, le pire délai est de 0,53 s et aucun conteneur ne reste.

Données : [c5-abandon.json](c5-abandon.json), relevées avec [c5-rejouer-abandon.py](c5-rejouer-abandon.py).

**Niveau de vérification.** Testé : [essais Python](../../../tests/test_search_preview_resume_c5.py), essais de l’interface, contrats TypeScript et Rust, vrai solveur sur un panneau. Revu ensuite dans l’application réelle, sur un écran invisible : voir [C7](#c7), qui corrige aussi un arrêt lent pendant la préparation du calcul fin. macOS et Windows n’ont pas été essayés. Sans les commandes `pgrep` et `ps`, donc sous Windows, l’arrêt attend la fin des calculs en cours, comme avant. Un projet dont la recherche est abandonnée garde quelques mégaoctets de criblages (6,5 Mo au plus ici) jusqu’à la prochaine recherche terminée.

**Suite complète.** 2 541 essais Python passent, 15 sont ignorés, 1 échoue : l’analyse de 3 000 trous dépasse son budget de 5 s (5,1 à 5,6 s, mesurée seule). Le même dépassement apparaît ce jour-là sur `1152536`, `7a0499f`, `43da17e`, `49fcbb6` et `f5ceb6c`. C5 n’en est pas la cause. D’autres programmes tournaient sur le poste. Le seuil n’est pas modifié ; à remesurer au repos.

<a id="c6"></a>

## C6 · Chargement initial et premier échange (22 décembre 2026)

**Les deux cibles sont atteintes. Une action lancée avant que le moteur soit prêt répond trois fois plus vite.**

| Mesure | Avant (`a22dce4`) | Après | Cible |
|---|---:|---:|---:|
| `main` | 549,7 Kio | 490,3 Kio | 500 |
| `three` | 614,1 Kio | 597,1 Kio | |
| `vendor` | 483,3 Kio | 483,3 Kio | inchangé |
| JS total | 2 170,2 Kio | 2 120,5 Kio | 2 125 |
| Octets lus jusqu’à la bibliothèque | 3,51 Mo | 2,42 Mo | |
| Octets lus jusqu’au premier projet | 4,27 Mo | 3,16 Mo | |
| Ouvrir un projet, moteur déjà prêt | 0,15 à 0,17 s | 0,15 à 0,17 s | |
| Ouvrir un projet, moteur pas encore prêt | 0,66 à 0,67 s | 0,21 à 0,22 s | |

**Ce qui a disparu.**

- *Catalogue des motifs.* Il est contrôlé pendant la construction au lieu de l’être à chaque démarrage. L’application n’embarque plus les champs répétés ou jamais lus ([bundlePlugins.ts](../../../desktop/bundlePlugins.ts)). Un essai vérifie que tous les champs lus sont restitués.
- *Tauri.* Le dépôt de fichier et le zoom chargeaient toute l’interface des fenêtres. Ils passent par les deux mêmes commandes natives, appelées directement.
- *three.* L’indentation des shaders et un système d’animation que rien n’utilise. La construction s’arrête s’il devient utilisé.

**Ce qui est reporté.** Le rédacteur du brief et le calcul du poids propre se chargent avec leur dialogue. La galerie lit un dessin quand il approche de l’écran : au premier écran, 1,27 Mo de dessins au lieu de 2,29.

**Premier échange.** L’application prépare un processus Python d’avance. Une demande arrivée pendant cette préparation, au lancement ou juste après une autre action, attendait le chargement de scipy et d’ezdxf, même pour lire un projet. La préparation s’arrête maintenant dès que la demande est là, et ces bibliothèques se chargent seulement si un tracé ou un DXF est lu. Quand le processus est prêt, rien ne change : l’analyse du motif le plus dense prend 1,15 s avant et après.

**Deux pistes écartées après mesure.**

- *Retirer l’image d’origine de la réponse d’ouverture.* Elle en fait jusqu’à 98 %, mais ne coûte que 0,5 ms à décoder. La demander à part demanderait une seconde commande, au moins 0,15 s, et un projet non analysé l’affiche tout de suite.
- *Charger à la demande le dossier atelier et les études enregistrées.* `main` baissait à 449 Kio, mais la première ouverture du dossier passait de 0,05 à 0,34 s, même avec un préchargement. Ils restent dans `main`.

Données : [c6-mesures.json](c6-mesures.json), relevées avec [c6-mesurer-chargement.mjs](c6-mesurer-chargement.mjs).

**Niveau de vérification.** Testé : essais de l’interface, contrats TypeScript et Rust, [essais Python](../../../tests/test_worker_startup_c6.py), parcours de six écrans dans Chromium sans fenêtre. Les captures avant et après sont identiques, à 7 pixels près d’une unité sur 255. Le zoom et le dépôt d’un fichier ont été essayés ensuite sous WebKitGTK ([C7](#c7)). Non essayé : macOS et Windows. Les tailles sont celles des fichiers, avant compression.

**Suite complète.** 2 543 essais Python passent, 15 sont ignorés, 3 échouent, tous des budgets de temps dépassés pendant que la suite occupe le poste. Mesurés seuls, en alternance avec `a22dce4`, les deux codes sont au même niveau : 5,03 s et 5,07 s pour l’analyse de 3 000 trous, budget 5 s. D’autres mesures du même jour vont jusqu’à 5,8 s, et une fois 15,3 s pour 15 s sur 6 669 trous. C6 n’en est pas la cause ; à remesurer au repos.

<a id="c7"></a>

## C7 · Taille de l’application installée (22 décembre 2026)

**L’application pèse 171 Mio de moins et ne perd rien hors ligne.** La cible était de 150 Mio.

| Mesure | Avant (`743cdcc`) | Après |
|---|---:|---:|
| Binaire de l’application | 383,7 Mio | 212,7 Mio |
| Dossier de construction | 3 418 Mo | 2 265 Mo |
| Construction complète, deux mesures | 2 min 57 s et 2 min 36 s | 1 min 57 s et 2 min 10 s |
| Reconstruction, une ligne de Rust | 14,7 s | 19,1 s |
| Reconstruction, interface seule | 15,9 s | 14,3 s |
| Démarrage jusqu’au premier motif affiché, médiane de 8 | 0,62 s | 0,63 s |

Les reconstructions n’ont été mesurées qu’une fois : ces écarts ne permettent pas de conclure.

**Ce qui a été retiré.** Les informations de débogage du code Rust, que l’application ne lit jamais ([Cargo.toml](../../../desktop/src-tauri/Cargo.toml)). Une erreur interne indique toujours son fichier et sa ligne. Une variable, notée au même endroit, les rétablit pour une session de débogage.

**Ce qui n’a pas été retiré.** Le lot prévoyait une seconde sortie de construction, sans les données de démonstration. L’inventaire l’écarte. Les données de calcul (177 Mio compressées) servent à « Aperçu rapide poids propre » pour les 38 motifs et à l’aperçu du poids dans un projet. Les retirer supprimerait ces calculs hors ligne. Seuls trois fichiers, environ 0,5 Mo, ne servent qu’au navigateur. Il reste donc une seule sortie, identique pour le navigateur et le bureau.

**Parité hors ligne.** Les 38 motifs ont été ouverts et calculés dans les deux binaires réels, réseau coupé. Textes, flèches et avertissements sont identiques. Quatre motifs affichent le même avertissement avant et après : deux ont des morceaux détachés, « Pont mince » n’atteint pas l’équilibre, « Horizon » sort du domaine du modèle réduit.

**Deux pistes gardées pour plus tard.** Ranger les données de calcul par colonnes, sans perte, retirerait environ un tiers de la partie non linéaire (un seul fichier essayé). Recalculer les courbures au lieu de les stocker retirerait davantage, mais demande une validation mécanique.

### Défaut de C5 trouvé et corrigé

La section [C5](#c5) annonçait un arrêt en moins d’une seconde. **C’était faux pendant la préparation du calcul fin** : dans l’application réelle, l’arrêt a pris 10,2 s. Python écrit alors les données du solveur, et il n’y a encore aucun processus à arrêter. Mes essais de C5 tombaient à côté de ce moment.

L’arrêt interrompt maintenant aussi cette préparation ([search_capacity.py](../../../src/oxypanel/search_capacity.py)). Dans l’application, il prend 0,8 s. Sur 18 arrêts répartis de 0,2 à 30 s après l’aperçu, le pire prend 1,6 s et les autres moins d’une seconde. Aucun conteneur ne reste, aucune proposition n’est créée, `project.json` est inchangé.

### Réserves de C5 et C6 levées dans l’application réelle

- *Aperçu de recherche.* « Calcul en cours · piste non vérifiée » s’affiche après 108 à 115 s sur bambou, sans action pour l’appliquer. Après l’arrêt, le dessin d’origine revient avec « Recherche arrêtée » et « Le dessin est inchangé ».
- *Zoom.* 200 %, puis retour à 100 %, sans erreur.
- *Dépôt d’un fichier.* L’événement natif crée le projet à partir du SVG. L’événement a été simulé : aucun fichier n’a été glissé à la souris.

Données : [c7-mesures.json](c7-mesures.json), relevées avec [c7-comparer-motifs.mjs](c7-comparer-motifs.mjs), [c7-banc-natif.mjs](c7-banc-natif.mjs) et [c7-rejouer-arrets.py](c7-rejouer-arrets.py).

**Niveau de vérification.** Testé : [essais Python](../../../tests/test_search_preview_resume_c5.py) et vrai binaire Linux sur un écran invisible, avec un rendu logiciel. Non essayé : une installation complète avec le nouveau binaire, un écran réel, macOS et Windows. Le binaire déjà présent sur le poste garde son ancienne taille jusqu’à la prochaine construction.

**Rejeu complet avec le vrai solveur.** Abandon, réouverture, reprise et témoin de C5 ont été rejoués avec ce correctif : la reprise donne le même résultat que la recherche ininterrompue (68,5 s contre 155 s). Pendant le criblage, l’arrêt a pris cette fois 1,2 s, sur un poste chargé.

**Suite complète.** 2 546 essais Python passent, 15 sont ignorés (Docker et campagnes, à lancer explicitement), 2 échouent : l’analyse de 3 000 et de 6 669 trous dépasse son budget (5 s et 15 s). Remesurés quatre fois en alternance avec `743cdcc`, les deux codes sont au même niveau : 5,0 à 5,4 s, et 14,2 à 15,2 s. C7 n’en est pas la cause. Les 719 essais de l’interface et le contrat Rust passent.

<a id="c8"></a>

## C8 · Mémoire stable après 30 cycles (22 décembre 2026)

**Ouvrir et fermer des projets ne laissait rien derrière. Changer de matière dans une vue gardée ouverte, si.** Deux fuites ont été trouvées à cet endroit et corrigées.

Un cycle ouvre un projet et sa vue 3D, change trois fois de matière, passe au jardin puis au studio, et ferme.

| Navigateur, carte graphique réelle | Avant (`4e4f7a7`) | Après |
|---|---:|---:|
| Tableaux de la page, vue ouverte, cycles 5 à 30 | 132 Mo | 8,7 Mo |
| Tableaux de la page, vue fermée | 55 Mo | 8,2 Mo |
| Mémoire JavaScript totale, cycle 5 puis 30 | 146 → 147 Mo | 23,3 → 24,4 Mo (+5 %) |
| Textures, tampons graphiques, vue ouverte | 18, 23 | 18, 13 |
| Textures, tampons graphiques, vue fermée | 0, 0 | 0, 0 |
| Même vue, tableaux après 40 changements de matière | 372 Mo, sans limite | 8,7 Mo, constant |
| Même vue, tampons après 40 changements | 77, sans limite | 13, constant |

Le nombre d’abonnements, d’observateurs et de workers ne bouge pas d’un cycle à l’autre.

**Première fuite : la mémoire de la page.** Chaque matière gardait un lien vers la précédente, et donc vers toutes celles montrées depuis l’ouverture ([sceneController.ts](../../../desktop/src/view3d/sceneController.ts)). Environ 7,6 Mo restaient à chaque changement.

**Seconde fuite : la carte graphique.** Changer l’échelle d’une matière remplaçait les coordonnées de texture sans libérer les anciennes. Elles sont maintenant réécrites sur place ([metalRendering.ts](../../../desktop/src/metalRendering.ts)). La fuite était petite sur la plaque mesurée (0,14 Mo par changement), et proportionnelle au nombre de sommets.

**Copies retirées.** Les pixels des photos de matière sont libérés dès leur envoi à la carte graphique. Les photos brutes sont déplacées vers le worker au lieu d’être copiées ([scans.ts](../../../desktop/src/view3d/scans.ts)).

**Aspect inchangé.** 25 vues (plaques, toutes les finitions, trois expositions, jardin, studio) sont identiques au pixel près avant et après.

**Préparation hors du fil principal : rien à ajouter.** Les cartes issues des photos sont déjà composées dans un worker. Les cartes calculées prennent 15 à 50 ms par changement, et 100 à 330 ms la première fois. Elles restent ensuite en mémoire.

### Dans l’application réelle

| Mémoire du processus d’affichage | Avant | Après |
|---|---:|---:|
| Même vue, après 60 changements de matière | 968 Mo | 449 Mo |
| 30 cycles, minimum par dizaine (vue fermée) | 538, 574, 583 Mo | 478, 516, 524 Mo |
| 30 cycles, maximum (vue ouverte) | 861 Mo | 750 Mo |

**La cible de +10 % n’est pas démontrée dans l’application.** Les objets 3D sont constants, mais la mémoire du processus oscille d’environ 200 à 270 Mo d’un cycle à l’autre. La décomposition par zone place l’essentiel de cette variation dans l’allocateur interne de WebKit. Sur 40 cycles, le minimum revient vers 490 Mo ; je n’observe pas de croissance continue. Sans vue 3D, 200 ouvertures et fermetures font passer la médiane de 312 Mo (cycles 21 à 40) à 372 Mo (cycles 181 à 200). Sur les 80 dernières, elle varie peu (362, 360, 373, 372 Mo).

### Pièges du banc

La première mesure annonçait 15 vues jamais libérées. C’était le banc : il gardait lui-même des références aux pages fermées. La [sonde](c8-sonde.mjs) ne retient plus rien.

**Défaut remarqué, non corrigé.** Un fichier déposé pendant le diagnostic de démarrage est ignoré sans message.

Données : [c8-mesures.json](c8-mesures.json), relevées avec [c8-mesurer-cycles.mjs](c8-mesurer-cycles.mjs) et [c8-cycles-natif.mjs](c8-cycles-natif.mjs).

**Niveau de vérification.** Testé : 723 essais de l’interface, dont quatre nouveaux, contrat Rust, navigateur et vrai binaire Linux sur un écran invisible. WebKit masque le rendu utilisé : l’usage de la carte graphique n’est pas prouvé dans l’application. Relu sans mesure : la libération de la vue des modes de vibration. Non essayé : un écran réel, macOS et Windows. Les essais Python n’ont pas été relancés, aucun fichier Python n’a changé.
