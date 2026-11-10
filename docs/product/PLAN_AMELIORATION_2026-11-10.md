# Plan d'amélioration — 10 novembre 2026

**Avant d'ajouter quoi que ce soit, récupérer le travail déjà fait et resté hors de la branche : trois branches non fusionnées, des modifications non commitées dans trois worktrees et dans l'arbre principal.** Ensuite, quatre améliorations dans l'ordre de valeur du [bilan concurrence](BILAN_CONCURRENCE_2026-11-01.md) et des [mesures de fluidité](../verification/fluidite-2026-11-09/README.md), puis la recette native.

État de départ : `codex/professional-workbench` à `fe52b79`, 5 commits devant `main`. Plan rédigé par Claude Fable ; exécution prévue par des sessions Claude Opus, vérifiée et fusionnée par la session qui orchestre.

## Ce qui est en suspens aujourd'hui

| Où | Contenu | État |
|---|---|---|
| Arbre principal | Correction F-05 : une analyse annulée supprime sa révision et ne laisse plus de demande en attente (`projects.py`, un test) | Non commitée, test non rejoué ici |
| Arbre principal | Bilan du 28 octobre, recette native du 30 octobre, mesures de fluidité du 9 novembre | Non suivis par git |
| `claude/recette-f01-f03-35faf2` | « Voir » sur un constat groupé, liste unique du menu Outils, titre d'annulation figé | 4 commits, worktree propre, à revoir en natif |
| `claude/seuils-coupable-recommande-978e3c` | Distinguer « coupable » et « recommandé » pour ponts, trous, bords | 1 commit + modifications non commitées |
| `claude/estimation-prix-8cfa56` | Prix indicatif depuis les tarifs déclarés de l'atelier (V1.01, V1.02) | 3 commits + modifications non commitées |
| `claude/motifs-parametriques-cd9ed1` | `parametric_motifs.py` | Un fichier non suivi, aucun commit |

Les branches « seuils » et « prix » modifient les mêmes fichiers (`WorkshopProfile.tsx`, `workshopForm.ts`, `contracts/workshop.ts`) : elles se terminent l'une après l'autre, pas en parallèle. Toutes ont 5 commits de retard sur la branche courante.

## Lots

| Lot | Contenu | Terminé quand | Dépend de |
|---|---|---|---|
| **0 — Consolider** | Rejouer le test F-05 et committer ; committer les trois dossiers de preuves ; fusionner `recette-f01-f03` après rebase et suites vertes. | Arbre principal propre, suites Python, frontend et Rust vertes, build et budget de bundle réussis. | — |
| **1 — Fluidité 3D** (Q7.02) | Découper l'effet unique de `Plate3D.tsx` : un changement de finition ne reconstruit plus la géométrie ; conserver les programmes de shaders ; mettre en cache ou en worker les cartes procédurales ; profiler les vignettes de la bibliothèque sous WebKit ; corriger le commentaire XWayland de `start-desktop.sh`. | Changement de finition sous 150 ms avec la sonde du 9 novembre (350 ms aujourd'hui) ; filtres mesurés avant/après ; rendu inchangé à la capture. | 0 |
| **2 — Seuils coupable / recommandé** | Terminer la branche : le verdict et le détail affichent les deux seuils et leur source ; rapports et dossier suivent. | Un écart entre les deux seuils est dit « coupable, sous le recommandé », avec tests ; provenance la plus faible conservée (B1). | 0 |
| **3 — Estimation de prix** (V1.01, V1.02) | Terminer la branche : longueur de coupe, amorçages, masse, tarifs déclarés ; prix dans la fiche de devis et le paquet. | Prix indicatif affiché et exporté, « à préciser » si un tarif manque ; migration des anciens profils testée. | 2 |
| **4 — Motifs paramétriques** | Treillis, hexagones, moucharabieh : densité et largeur de pont liées à l'épaisseur et au profil, donc conformes dès la création. Entrée dans la bibliothèque, aperçu, projet créé. | Chaque famille génère un panneau sans constat aux réglages par défaut ; tests de bornes ; budget d'analyse tenu. | 0 |
| **5 — Recette native** (F1.01, Q7.04) | Reconstruire le binaire, rejouer R5 à R33 et les points « à revoir en natif », mettre à jour le registre (10 tâches livrées attendent cette recette). | Chaque ligne observée ou notée en écart ; registre régénéré. | 1 à 4, et vous |
| **6 — Entretien** | Réduire la liste Ruff héritée (141 fichiers), réconcilier `docs/README.md` et le registre avec les livraisons, supprimer les worktrees périmés. | Liens et états à jour ; `legacy_count` baissé. | 5 |

Hors de ce plan : la génération d'images (G6.01–G6.07), à reprendre après les lots 2 à 4 comme le recommande le bilan ; l'installation hors Linux ; FEM et pliage, périmètres gelés.

## Exécution par Opus

- **Lot 0** : une session, dans le dossier principal.
- **Lots 1, 2 et 4** : trois sessions en parallèle, chacune dans son worktree ; elles ne touchent pas les mêmes fichiers (3D ; verdict et profil atelier ; moteur de motifs et bibliothèque).
- **Lot 3** : après la fusion du lot 2.
- **Lots 5 et 6** : après les fusions, dans le dossier principal.

Consignes communes des sessions :

- committer tôt et souvent : un arrêt de l'application tue la session sans rapport ;
- dans un worktree, lancer Python avec `PYTHONPATH=src` ;
- tests Python par `bash scripts/test-python.sh`, frontend par `bash scripts/isolated.sh npm --prefix desktop test` ;
- finitions 3D : scans PBR photographiés, le procédural seulement pour les masques ;
- ne pas relever un budget pour faire passer une mesure ;
- pas de push, pas de vérification GitHub Actions.

Après chaque lot, la session qui orchestre relit le diff, rejoue les suites et fusionne.

## Ce qui dépend de vous

1. **Recette native** : les listes déroulantes natives ne se pilotent pas au clavier virtuel, et R16 demande d'envoyer un DXF à Oxymax.
2. **Seuils de l'atelier** : tant qu'Oxymax ne les confirme pas, tout verdict reste « provisoire ». Aucun lot ne remplace cette confirmation.
3. **Public prioritaire** (fabricant de brise-vue ou concepteur) : il décide de l'ordre entre les lots 3 et 4 si vous voulez le changer.
4. **Worktrees périmés** : une quinzaine, à supprimer seulement avec votre accord (lot 6).
