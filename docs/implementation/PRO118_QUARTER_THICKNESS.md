# PRO118 — discrétisation en épaisseur du quart final

## Préparation vérifiée

**70 tests ciblés réussis** : génération de référence par positions physiques, raffinement imbriqué, charges de surface identiques, quadrature/volume, groupes, réflexion, erreurs et absence de relance. [Preuves](../verification/pro118-quarter-thickness/tests.log).

[Protocole figé](../mechanics/PRO118_QUARTER_THICKNESS_PROTOCOL.md) : toutes les couches Z passent de 8 à 16, X/Y et pas fin inchangés. 3 136 éléments ; une tentative, 4 CPU, 6 Gio, quatre threads, 1 800 s. Critère de déplacement aux deux fins de phase ≤1 % ; aucune qualification ou convergence globale automatique.

## Reproduction

```sh
.venv/bin/python scripts/run_quarter_thickness_diagnostic.py --out artifacts/NOUVEAU_DOSSIER_PRO118
.venv/bin/python scripts/run_quarter_thickness_diagnostic.py --out artifacts/NOUVEAU_DOSSIER_PRO118 --run-prepared
.venv/bin/python scripts/run_quarter_thickness_diagnostic.py --out artifacts/NOUVEAU_DOSSIER_PRO118 --verify
```

Dossier préparé : `artifacts/pro118-quarter-thickness-2026-09-27`. Entrées et sources figées dans le [manifeste](../verification/pro118-quarter-thickness/protocol.json). Tout dossier existant ou calcul déjà tenté est refusé. L'installation est inchangée.

## Résultat et vérification

Un calcul achevé en **1 315,621 s (21 min 56 s)**, 160 incréments, aucun avertissement signalé. Session 1232 terminée, conteneur `33293746ae8b` nettoyé. Le solveur termine correctement ; le script retourne le code 1 parce que le critère numérique échoue.

| Grandeur aux 28 913 positions communes | Sous charge | Après décharge |
|---|---:|---:|
| Écart maximal du vecteur déplacement | 0,115813 % | **1,635372 %** |
| Différence absolue maximale | 0,000059690 mm | 0,000060558 mm |
| Échelle de normalisation | 0,051539880 mm | 0,003703011 mm |
| Positions dépassant 1 % | 0 | 3 157 |

Le maximum résiduel se trouve à (0, 0, −0,3125) mm, à l'intérieur de la plaque. Parmi les dépassements, 3 097 positions sont dans la région intérieure et 60 dans la bande de bord du CSV. Ce résultat ne se réduit donc pas à quelques points au voisinage immédiat des appuis. Les 28 913 positions anciennes sont toutes conservées parmi les 55 361 positions réfléchies du nouveau maillage.

Les bilans normalisés restent inférieurs à 6,01×10⁻⁸ pour les forces et 2,27×10⁻⁹ pour les moments. Les contraintes cinématiques et l'historique temporel satisfont les contrôles. Le critère de déplacement en épaisseur reste **`insufficient`** : seuil de 1 % conservé, aucune relance ni augmentation de budget.

Maxima de déformation plastique équivalente, descriptifs : 0,003832515 → 0,005898322 sous charge et 0,004714190 → 0,006642574 après décharge. Leurs positions d'intégration diffèrent. Une contrainte équivalente voisine du seuil plastique fictif de 250 MPa ne prouve pas la convergence du champ plastique.

[Résumé et empreintes](../verification/pro118-quarter-thickness/study.json), [réextraction](../verification/pro118-quarter-thickness/verification.json), [contrôle CSV](../verification/pro118-quarter-thickness/csv-verification.json), [localisation du dépassement](../verification/pro118-quarter-thickness/threshold-localization.json).

Le résumé et le CSV sont réextraits à l'identique par les parseurs du runner. Un second vérificateur, sans parseur solveur, recalcule couverture physique, normes, normalisation et extrema sur **57 826 lignes** ; il confirme l'échec du critère. **15 tests ciblés supplémentaires** contrôlent les données altérées et le traitement honnête d'un critère échoué. Cette vérification arithmétique n'est pas une résolution mécanique indépendante.

Empreinte du résumé : `fe54b58c26d8d55b0189909db78bc8d1b0a724f93493ff50db06bb981bdb772a`.

```sh
.venv/bin/python scripts/verify_quarter_refinement_csv.py --study artifacts/pro118-quarter-thickness-2026-09-27/study.json --out /tmp/pro118-csv-verification.json
```

Reproduction du comptage des dépassements, sans solveur (régions reprises du CSV) :

```python
import csv, json
from collections import Counter
from pathlib import Path
folder = Path('artifacts/pro118-quarter-thickness-2026-09-27')
study = json.loads((folder/'study.json').read_text())
with (folder/'common-nodes.csv').open() as stream:
    rows = list(csv.DictReader(stream))
for phase in study['comparison']['nodes']['phases']:
    exceeding = [r for r in rows if r['phase'] == phase['phase']
                 and float(r['norm_delta_mm']) / phase['vector_scale_mm'] > .01]
    print(phase['phase'], len(exceeding), dict(Counter(r['region'] for r in exceeding)))
```

## Conséquence et suite

L'essai précédent sur les bords reste valable dans son périmètre, mais ne peut fermer la vérification en épaisseur. La convergence spatiale globale et la qualification restent non évaluées. Aucun verdict produit ou installation n'est modifié ; le pli permanent n'est toujours pas présenté comme une capacité qualifiée.

Avant tout autre calcul coûteux, examiner les profils dans l'épaisseur et les zones plastifiées à partir des sorties déjà acquises, puis établir le protocole suivant. Un autre raffinement ne sera pas lancé automatiquement à partir de cet échec. Les grandes rotations combinées à la plasticité restent à vérifier séparément.
