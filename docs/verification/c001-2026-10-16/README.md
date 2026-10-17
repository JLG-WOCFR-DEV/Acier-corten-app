# C0.01 — Trois commits locaux préparés

Préparation du 16 octobre 2026, après le feu vert utilisateur : « Chantier B terminé : feu vert pour préparer les trois commits locaux ». Lot publié dans `b6881b8` après l’accord utilisateur. Après un second accord utilisateur, le chantier B a été enregistré séparément dans `e96296b`, puis les couleurs du thème dans `ec99ec1`.

## Découpage et contrôles indépendants

Chaque état a été construit dans le worktree `roadmap-c0-check`, à partir du commit précédent, sans les changements du chantier B. Le patch testé a été appliqué à l’index partagé uniquement, en préservant les fichiers de travail de B.

| Commit | Contenu | Tests Node | Tests Python d’import |
|---|---|---|---|
| `7bcf9e51483008e395e95dde252cebad32868b64` | Dossier Documents et préférence du dossier de projets ; tests du service natif et du stockage | 423 réussis | 58 réussis, 2 ignorés |
| `54b58b9ae3596eb5193c367f18820b9bb69d6dd7` | Placement SVG, rôle métal/évidement, transformations et contrats | 425 réussis | 61 réussis, 2 ignorés |
| `5f55bd23aaf003b11fcf5eff0374a022406c084c` | Aperçu 3D dans le dialogue et l’établi ; page de recette SVG/PNG avec épaisseur réelle | 429 réussis | 61 réussis, 2 ignorés |

Les trois états passent aussi `tsc --noEmit -p .`, `check:services`, `format:check`, `build`, `check:bundle` et `scripts/lint-python.sh`. Le bundle final fait **1 762,5 Kio**. Après adaptation de la page de recette, les tests ciblés d’import et d’aperçu, Ruff et Prettier ont été repassés.

La suite Python rapide sur le troisième état donne **1 663 réussis, 1 ignoré, 16 désélectionnés en 755,37 s (12 min 35 s)** avec `--durations=40`. Cette mesure reste une référence séquentielle pour T3.04 ; aucune parallélisation n’a été livrée.

Commandes exécutées dans chaque état :

```bash
cd desktop
node node_modules/typescript/bin/tsc --noEmit -p .
npm test
npm run check:services
npm run format:check
npm run build
npm run check:bundle
cd ..
bash scripts/lint-python.sh
.venv/bin/python -m pytest -q tests/test_import_framing.py tests/test_source_import.py tests/test_projects.py
```

Dernier contrôle global :

```bash
.venv/bin/python -m pytest -q -m 'not mesh and not docker and not campaign' --durations=40
```

## Environnement et limites

La première vérification a réutilisé les dépendances présentes, car `npm ci` était interdit avant le commit de B. Une fois B commité avec l’accord utilisateur, **les trois états ont chacun été repris avec `npm ci` et les huit contrôles ci-dessus**. Tous passent après installation propre. Les [résultats compacts](checks.json) détaillent ces contrôles. Un build du premier re-jeu a été interrompu (code 137) ; sa reprise isolée passe. Aucun contrôle interrompu n’est compté comme réussi.

Le worktree possède ses propres dépendances npm ; aucun lien `node_modules` n’est commité. Son environnement Python sélectionne explicitement ses sources, y compris pour les fixtures lancées avec `-I`.

La fixture JSON de recette contient seulement les deux snapshots nécessaires au navigateur (SVG et PNG) : **18 081 octets**, au lieu de 324 236. Les tests de contrat continuent à recevoir toutes les réponses du vrai moteur via la sortie standard du générateur.

## Observation navigateur, distincte de la recette native

Le dialogue s’ouvre sur le SVG carré avec une plaque de 900 × 1 800 mm, un motif de 540 × 540 mm, les commandes de placement et le choix métal/évidement. Le navigateur intégré désactive WebGL : le repli « Aperçu 3D indisponible sur cet affichage » est visible. Le rendu 3D lui-même n’est donc pas validé par cette observation.

![Placement du SVG et repli WebGL du navigateur intégré](browser-svg-placement.jpg)

Cette capture n’est pas une observation Tauri et ne valide aucune ligne de F1.01. Le nouveau reçu est consigné dans C0.02 et l’accord de push est obtenu ; les contrôles natifs et la CI du travail courant restent attendus. Le [suivi C0.03](../c003-2026-10-16/README.md) consignera la publication et la CI. Les contrôles locaux de C0.01 sont prêts pour C0.03 ; aucun nouveau statut `verified` n’est déclaré avant push et CI verte.

## Suivi du push

La [CI de `b6881b8`](https://github.com/JLG-WOCFR-DEV/Acier-corten-app/actions/runs/38915079603) passe sur les sept jobs existants. Le [relevé C0.03](../c003-2026-10-16/ci-run.json) conserve leurs résultats. La recette native reste distincte.
