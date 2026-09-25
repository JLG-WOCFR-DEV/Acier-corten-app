# PRO-6.4-A — données complètes préparées pour la surface 3D

Le moteur conserve maintenant les déplacements XYZ des **5 865 nœuds** de la plaque expérimentale aux **80 incréments réellement calculés**. L'export de diagnostic contient les deux états extrêmes, sous charge et après décharge, sur une surface de **2 186 nœuds et 4 368 triangles**. Aucune forme n'est reconstruite depuis les seules lignes de sondes.

![Plaque chargée et déchargée, amplifications explicites](../verification/pro79-solid-surface-2026-09-25/loaded-unloaded-surface.png)

Les deux amplifications sont différentes (×20 et ×200) pour examiner les formes ; les couleurs donnent les déplacements Z réels, moyennés par facette pour cette figure. Elles ne donnent pas des contraintes. Le maillage reste **non convergé** : cette image est un diagnostic du calcul, pas une qualification du pli permanent d'un panneau réel.

## Résultat mesuré et validation

Un seul calcul, terminé en **232,71 s** avec 2 CPU, 3 Gio et limite 360 s, même image que PRO78, aucun avertissement enregistré. La modification se limite aux sorties nodales. L'ensemble des sondes, réactions et champs WATCH est **strictement identique à PRO78 à la précision imprimée**, sur les 80 incréments.

- Déplacement Z au centre médian sous charge : **−0,05093638 mm**.
- Déplacement Z au centre médian après décharge : **−0,003440848 mm**.
- Erreurs maximales normalisées des bilans : forces **5,444×10⁻⁸**, moments **7,576×10⁻¹⁷**.
- Tous les nœuds attendus sont présents à chaque instant, trois composantes finies chacun ; concordance des sondes et immobilité des appuis contrôlées.
- **117 tests ciblés réussis, 1 intégration explicitement sautée**, sur l'hôte et Docker/Python 3.12. Quatorze nouveaux cas couvrent notamment champs tronqués/non finis/dupliqués, instants incohérents, appuis mobiles, surface fermée et absence de relance lors d'une relecture échouée.

La surface conserve les nœuds de milieu d'arête C3D20. Les tests vérifient indépendamment le volume orienté (400 mm³), l'aire (880 mm²), les arêtes partagées et la présence de tous les nœuds extérieurs, sur deux maillages. Il s'agit d'une triangulation facettisée ; les fonctions de forme quadratiques ne sont pas évaluées entre ces nœuds.

## Contrat et preuves

[Contrat de données](../mechanics/EXPERIMENTAL_SOLID_SURFACE.md), [protocole préalable](../mechanics/PRO79_SURFACE_PROTOCOL.md), [preuves et empreintes](../verification/pro79-solid-surface-2026-09-25/verification.json), [surface de diagnostic](../verification/pro79-solid-surface-2026-09-25/surface.json).

`ExperimentalSolidSurface` reste séparé des études vérifiées et des résultats de coque existants. Son résumé doit être réussi et son empreinte contrôlée avant lecture. Les tableaux bruts de tous les incréments restent locaux dans `artifacts/pro79-solid-surface-2026-09-25/` ; seuls les deux états de surface utiles et les preuves compactes sont versionnés. La présence d'un fichier ancien ne suffit pas à accepter un résultat.

Aucun lissage des contraintes internes vers la surface, aucun calcul de fatigue, aucune densité matière inventée. Les maxima de déplacement de surface sont distincts du déplacement central médian. Aucun changement de l'application installée ou de la galerie des études vérifiées.

## Reproduction

```sh
.venv/bin/python scripts/run_plate_surface.py --out artifacts/NOUVEAU_DOSSIER --run
# Relire le calcul existant sans lancer de solveur :
.venv/bin/python scripts/run_plate_surface.py --out artifacts/pro79-solid-surface-2026-09-25 --read-existing
# Environnement Python avec numpy et matplotlib, indépendant du worker :
python scripts/plot_plate_surface.py --surface artifacts/pro79-solid-surface-2026-09-25/surface.json --out surface.png
```

Les bruts PRO78 contrôlés sont requis. Une nouvelle exécution demande un nouveau dossier ; les échecs ne sont pas écrasés. La relecture archive le résumé précédent.

## Suite / allocation IA

**Sol high** : convergence spatiale du résidu, puis contrat d'extraction des contraintes/PEEQ compatible avec une consultation explicite des points d'intégration. Le succès de ce lot ne franchit pas la porte de vérification mécanique de PRO-6.4.

**Sol medium**, une fois cette porte satisfaite : brancher la consultation de la plaque chargée/déchargée sur les états disponibles, avec choix ×1/amplifié, valeur réelle et limites toujours lisibles. La mécanique de coques linéaires existante ne devient pas implicitement plastique.

Aucune escalade Astra. Modèle/effort effectivement exécutés et tokens non accessibles : valeurs non renseignées dans le journal. La base commune de données et sa preuve évitent de recalculer une mécanique différente pour chaque essai de rendu.
