# PRO-6.3-D3.4 — raffinement imbriqué des cellules de bord

Protocole fixé le 25 septembre 2026 avant exécution. PRO76 montre une sensibilité dominante à la distribution X/Y. Partir de sa variante **xy**, conserver Z uniforme à six couches et scinder successivement les cellules les plus proches de X/Y=±10 mm. Les anciennes frontières de cellules et le maillage central sont conservés : série imbriquée dans le plan, différente des redistributions à coût constant de PRO76.

Niveau 0 : référence xy à 12 × 12 × 6 = 864 éléments, cellule extérieure de 0,5 mm. Niveau 1 : ajout des frontières X/Y=±9,75 mm, **14 × 14 × 6 = 1 176 éléments**, cellule extérieure 0,25 mm. Niveau 2 : ajout de X/Y=±9,875 mm, **16 × 16 × 6 = 1 536 éléments**, cellule extérieure 0,125 mm. Les autres intervalles restent intacts, avec les nœuds médians aux milieux exacts. La limite de génération 1 536 est explicitement activée par ce diagnostic ; la limite par défaut des anciens cas reste 1 024.

Même plaque fictive 20 × 20 × 1 mm, maintien des faces latérales, pression 4 MPa puis décharge, E=210 000 MPa, ν=0, plasticité parfaite fy=250 MPa, petites déformations. C3D20 complet, même CalculiX que PRO76. Sorties S/PEEQ/COORD et U/RF aux seules fins de pas. Aucun changement du pas de temps, de la loi, du chargement ou des tolérances.

## Budget fixé

**Deux nouveaux calculs maximum**, 2 CPU, 3 Gio, 360 s chacun. Exécution séquentielle ; arrêt au premier échec ou extraction invalide. Une expiration ne déclenche ni réduction silencieuse du modèle ni augmentation des ressources. Référence xy relue après contrôle des empreintes et de l’identité du jeu d’entrée régénéré ; aucun recalcul historique.

## Critères et portée

- Même volume, pression cohérente recalculée sur les faces, résultante, moments et travail virtuel X²/Y² vérifiés.
- Comparaison des champs chargés et déchargés aux 17 positions médianes physiques communes, sans correspondance par identifiant.
- Variation maximale normalisée entre les deux derniers niveaux ≤1 % sur **les deux champs** ; normalisation par amplitude maximale des deux champs avec plancher de 10⁻⁶ mm.
- Bilans des forces et moments ≤1 % aux deux états disponibles ; résidu central vers −Z d’amplitude >10⁻⁵ mm.
- Conserver les variations entre chaque paire, les champs plastiques, volumes estimés, rapports d’aspect et évolution de PEEQ entre charge et décharge. Ne pas supposer un déchargement entièrement élastique.

Si tous les critères de déplacement passent : statut limité `edge_displacement_criterion_met`. Sinon `not_converged`. En cas de série incomplète : `not_evaluated`. Aucun de ces états ne valide les contraintes, la convergence globale en X/Y/Z, les régions centrales laissées identiques, les appuis réels, grandes rotations ou ajourages. Qualification `not_evaluated` et refus historique PRO74 conservés. Ce lot ne suffit pas à livrer un pli permanent fiable pour le panneau utilisateur.

IA prévue : Sol high pour calcul et conventions. Pas d’escalade Astra pour un cas qui progresse par diagnostics localisés. Les éventuels contrôles temporels aux points évoluant pendant la décharge formeront un lot borné distinct.

## Commande et résultat

```sh
.venv/bin/python scripts/run_edge_refinement.py --out artifacts/pro77-edge-refinement-2026-09-25 --run
```

Sans `--run`, préparation seule. `--read-existing` relit sans nouveau solveur et archive les résumés précédents. Les bruts PRO76 vérifiés doivent être disponibles localement.

Les deux calculs terminent. Dernière variation : 0,196 % sous charge, 2,646 % sur le résidu. Critère de 1 % non satisfait sur les deux champs, donc `not_converged`. Aucun calcul supplémentaire ajouté au lot. [Bilan PRO77](../implementation/PRO77_EDGE_REFINEMENT_2026-09-25.md).
