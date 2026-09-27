# PRO119 — analyse des champs existants dans l’épaisseur

**Diagnostic terminé sans solveur.** 31 tests ciblés réussis, réextraction identique, figure rendue et inspectée. Le refus en épaisseur PRO118 reste conservé. [Protocole](../mechanics/PRO119_THICKNESS_PROFILES_PROTOCOL.md), [preuves](../verification/pro119-thickness-profiles/diagnostic.json), [tests](../verification/pro119-thickness-profiles/tests.log), [relecture](../verification/pro119-thickness-profiles/verification.log).

![Profils après décharge](../verification/pro119-thickness-profiles/profiles.png)

## Observations

- Les 40 tranches géométriques de chaque phase ont leur volume analytique exact à la tolérance prévue ; total du quart : 100 mm³. Les sommes retrouvent les résumés PRO118.
- Au centre après décharge, UZ varie de −0,003642453 à −0,003642436 mm pour huit couches, contre −0,003703011 à −0,003702993 mm pour seize. La différence entre maillages est presque constante sur les 17 positions centrales : −0,000060558 à −0,000060556 mm. Ce profil ne montre pas d’oscillation significative dans l’épaisseur à ces positions ; il ne prouve pas la cause de l’écart global.
- L’intégrale volumique de PEEQ après décharge passe de 0,001831263544 à 0,001863281903 mm³, soit environ +1,748 %. Le volume estimé plastifié passe de 3,710605114 à 3,580059371 mm³. Une zone estimée plus petite peut donc avoir une plasticité cumulée plus intense ; le seul volume plastifié n’est pas une mesure de convergence.
- Les deux tranches extérieures, qui représentent 25 % du volume, contiennent environ 74,010 % puis 73,692 % de l’intégrale de PEEQ après décharge. Les maxima restent sensibles à la position des points d’intégration et ne sont pas comparés point à point entre maillages.
- Pendant la décharge, PEEQ augmente sur un volume estimé de 0,033234438 puis 0,037107952 mm³ ; son intégrale augmente de 7,668828×10⁻⁶ puis 6,989535×10⁻⁶ mm³. Aucun point ne présente de baisse au-delà de la tolérance. Ces chiffres concernent le modèle plastique fictif et ses sorties de fin de phase.

Les constats sont compatibles avec une sensibilité du champ plastique et du déplacement résiduel à la discrétisation. Ils ne démontrent ni l’origine physique unique de cette sensibilité, ni la convergence des contraintes maximales. La figure expose des agrégats et une coupe ; elle ne remplace pas les 28 913 positions comparées dans PRO118.

## Reproduction

```sh
.venv/bin/python scripts/analyze_quarter_thickness_fields.py --out artifacts/NOUVEAU_DOSSIER_PRO119
.venv/bin/python scripts/analyze_quarter_thickness_fields.py --out artifacts/NOUVEAU_DOSSIER_PRO119 --verify
MPLCONFIGDIR=/tmp/acier-corten-matplotlib artifacts/pro88-plot-runtime/bin/python scripts/plot_quarter_thickness_profiles.py --source artifacts/NOUVEAU_DOSSIER_PRO119/diagnostic.json --out /tmp/pro119-profiles.png
```

Empreinte du diagnostic : `f883f259c829e79c73814b5fc322fdb6897918cea67d32552542084364ba822a`. Les champs bruts et leurs empreintes restent locaux ; aucun nouveau service, paquet installé ou calcul Docker.

## État de sortie

Convergence globale et qualification non évaluées, sensibilité en épaisseur insuffisante. Aucun raffinement supplémentaire lancé. Le protocole suivant devra distinguer sensibilité numérique, appuis idéaux et référence physique avant toute extension du verdict produit. L’objectif est mis en pause à la demande de l’utilisateur après enregistrement de cette étape.
