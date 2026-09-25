# PRO-6.3-D3.5 — sensibilité au pas et histoire locale du déchargement

Protocole du 25 septembre 2026 fixé avant le calcul. Un seul nouveau calcul reprend **edge-1 de PRO77, 1 176 éléments**, avec pas initial et maximal 0,025 au lieu de 0,05. Le pas minimal 10⁻⁵, 200 incréments maximum par étape, loi, géométrie, charges, appuis, solveur et tolérances restent inchangés. Deux étapes de durée 1, pression 4 MPa puis décharge complète. Le pseudo-temps décrit le chemin de chargement, pas une durée physique de fatigue.

## Budget et sorties

**Une nouvelle exécution au maximum**, 2 CPU, 3 Gio, 360 s. Aucun nouveau maillage, aucune hausse automatique du budget et aucun recalcul de la référence. Les entrées et sorties brutes PRO77 sont vérifiées par leurs empreintes et par régénération du jeu d’entrée avant préparation.

Les champs S, PEEQ et COORD sont imprimés à chaque incrément pour les **16 éléments** contenant les 56 points dont PEEQ a augmenté de plus de 10⁻¹⁰ pendant la décharge de la référence. Tous leurs 27 points d’intégration sont conservés : 432 points par instant, sans remplacer cette sélection par toute la plaque. Liste explicite : 7, 8, 85, 98, 99, 112, 189, 190, 987, 988, 1065, 1078, 1079, 1092, 1169, 1170. La sélection et ses empreintes sont enregistrées avant exécution.

U sur les sondes médianes et RF sur tous les appuis sont également imprimés à chaque incrément. Les instants réellement produits sont lus ; aucune reconstruction d’incréments absents. Toute différence de temps entre champs et résultats nodaux, sortie tronquée ou point manquant est refusée. L’intervalle maximal entre sorties doit rester ≤0,025, à la tolérance d’impression près. Les coordonnées de points sont contrôlées comme dans PRO75.

## Comparaison fixée

Aux fins de charge et de décharge, comparer les déplacements aux 17 positions physiques communes avec la référence à pas 0,05. Erreur maximale normalisée par l’amplitude maximale des deux champs et 10⁻⁶ mm : **≤1 % pour les deux états**. Bilans force/moment ≤1 % sur les incréments réellement lus, normalisés avec la charge maximale et le côté 20 mm.

Comparer aussi la PEEQ sur les mêmes 432 points aux instants 1 et 2, par identifiants élément/point et coordonnées vérifiées. Erreur maximale normalisée par le maximum de PEEQ des deux champs et 10⁻¹⁰ : **≤1 % dans les deux états**. Les écarts de composantes de contrainte sont rapportés avec l’échelle 250 MPa, sans qualification des maxima locaux. L’évolution de PEEQ doit rester non décroissante à 10⁻¹⁰ près. Relever le premier intervalle de décharge montrant une augmentation au-dessus de cette tolérance et les points concernés ; ne pas inventer un instant exact à l’intérieur du pas.

Si ces critères passent, seul statut favorable `sampled_temporal_criterion_met` : deux pas sur ce maillage et cette sélection. Sinon `insufficient`; échec d’exécution/extraction : `not_evaluated`. La convergence spatiale PRO77 reste refusée et la qualification physique non évaluée. Les zones non sélectionnées ne reçoivent aucun verdict temporel.

Prévu : Sol high, aucun besoin d’Astra pour les formats ou contrôles localisés. Le résultat doit distinguer effet du pas, réponse pendant la décharge et sensibilité spatiale résiduelle avant la prochaine décision.

## Commande et résultat

```sh
.venv/bin/python scripts/run_plate_time_step.py --out artifacts/pro78-time-step-2026-09-25 --run
```

Sans `--run`, préparation seule. `--read-existing` archive le résumé antérieur et relit sans aucun solveur. Les bruts PRO77 vérifiés doivent être présents localement.

Un calcul terminé, 80 incréments. Critères sur champs de déplacement et PEEQ sélectionnée satisfaits : statut limité `sampled_temporal_criterion_met`. Premier intervalle de plasticité en décharge détecté à [1,875 ; 1,900]. Convergence spatiale toujours refusée. [Bilan PRO78](../implementation/PRO78_TIME_STEP_2026-09-25.md).
