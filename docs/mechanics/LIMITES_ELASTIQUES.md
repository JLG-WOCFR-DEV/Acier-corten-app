# Flexion, limite élastique et répétitions — ajout du 20 septembre 2026

## Comportement livré

Le moteur reste élastique linéaire. Il produit désormais une **évaluation de ses limites**, distincte de la réussite du solveur, des contrôles numériques et de la qualification physique. Elle est enregistrée dans `results.model_assessment`, affichée dans les nouveaux rapports HTML, la vue 3D et le résumé 2D.

- **Limite élastique renseignée** : valeur en MPa, source textuelle, bornes d’épaisseur inclusives. Les quatre champs doivent être complets. Sans donnée, aucun acier ni aucune valeur n’est supposé d’après son nom.
- **Épaisseur hors plage** : le calcul élastique reste possible, mais le rapport contrainte/limite n’est pas évalué. La carte du rapport est désactivée.
- **Rapport contrainte/limite** : maximum extrait de von Mises divisé par la limite saisie. À partir de 1, signaler une plastification possible et le dépassement du domaine élastique ; aucune redistribution plastique n’est calculée.
- **Flèche normale/épaisseur** : au-delà de 0,2, le contrôle existant devient visible. Ce seuil de revue du logiciel est indicatif, non normatif, et ne constitue ni un seuil de plastification ni un critère de flambement.
- **Répétitions** : application inconnue, statique isolée ou répétée. Un nombre de cycles positif peut être enregistré. Il s’agit d’une information sur l’usage : chaque solveur exécute encore un seul cas statique à la charge saisie. Une charge répétée déclenche une demande d’analyse de fatigue, même si le maximum extrait reste inférieur à la limite matière.
- **Déformation permanente et durée de vie** : valeurs absentes (`null`), jamais zéro par défaut. L’application les affiche explicitement comme non calculées. Le flambement reste non évalué.

Une flèche élastique peut disparaître au retrait de la charge. Une déformation plastique persiste après déchargement ; cela ne signifie pas qu’une flexion répétée finit nécessairement par un pli. La fatigue concerne notamment l’amorçage et la propagation de fissures sous des variations de charge, et peut intervenir sous la limite statique. Ces distinctions sont documentées par le [DOE, Material Science, volume 1](https://www.energy.gov/sites/default/files/2026-04/DOE-HDBK-1017-93_VOL1.pdf) et le cours [Introducing engineering, Open University](https://www.open.edu/openlearn/mod/oucontent/view.php?id=18349&printable=1).

La donnée matière dépend du produit et de sa livraison. Par exemple, la [fiche fabricant COR-TEN A laminé à chaud](https://www.ssab.com/en/brands-and-products/ssab-cor-ten/product-offer/ssab-cor-ten-a-hot-rolled) couvre une plage d’épaisseurs explicite ; elle ne doit pas être appliquée à une tôle d’une autre épaisseur par simple similitude de nom. Aucun préréglage de nuance certifiée n’a été introduit.

## Lecture 3D

La vue propose désormais une carte **σVM / limite renseignée**, sur une échelle fixe de 0 à 2 saturée au-delà, et un avertissement visible avant le graphique. Cette carte est celle d’une extrapolation élastique ; ce n’est pas une carte de matière plastifiée. Les chiffres au survol restent liés aux contraintes d’origine. La saturation de couleur ne modifie pas le maximum numérique affiché.

Les boutons **Déformée réelle ×1**, **Amplifier pour examiner** et **Non déformée** règlent uniquement la visualisation. Le facteur reste visible et limité à 1 000. Ni la charge, ni la masse, ni les contraintes, ni les alertes ne changent lorsqu’on amplifie l’image. La déformée ne représente jamais la forme après déchargement.

Les résultats historiques sont relus avec **leur matière et leurs charges conservées**, sans leur attribuer les valeurs actuelles. Les fichiers et manifestes anciens ne sont pas modifiés. Les nouveaux champs JSON sont optionnels ; les anciens cas restent lisibles. Modifier ces données modifie l’empreinte de configuration et invalide le caractère courant d’un calcul précédent.

## Essai concret 3 mm / 1 mm

Script reproductible :

```sh
.venv/bin/python scripts/demo_elastic_limits.py --out artifacts/nouvelle-demo-limites --solver calculix --solver aster
```

Plaque pleine de 100 × 100 mm, pourtour idéal encastré, pression d’essai **0,1 MPa**, sans gravité, matériau élastique générique. **La limite de 235 MPa est fictive, choisie uniquement pour tester les alertes, applicable à 1–3 mm dans cette démonstration.** Ce n’est pas une nuance qualifiée ni une charge de vent réglementaire. Les 100 000 cycles enregistrés sont des métadonnées de démonstration, pas des cycles simulés. Maillage initial 5 mm, calculs isolés, aucune nouvelle convergence annoncée.

| Solveur | Épaisseur | Masse | Déplacement maximal | Maximum de von Mises extrait | Interprétation des indicateurs |
|---|---:|---:|---:|---:|---|
| CalculiX | 3 mm | 0,2355 kg | 0,024225 mm | 18,336 MPa | Maximum sous la limite saisie ; fatigue à évaluer |
| Code_Aster | 3 mm | 0,2355 kg | 0,024398 mm | 30,047 MPa | Maximum sous la limite saisie ; fatigue à évaluer |
| CalculiX | 1 mm | 0,0785 kg | 0,644857 mm | 164,558 MPa | Flèche/épaisseur élevée ; fatigue à évaluer ; maximum extrait sous la limite |
| Code_Aster | 1 mm | 0,0785 kg | 0,658747 mm | 270,426 MPa | Limite fictive dépassée ; flèche/épaisseur élevée ; fatigue à évaluer |

**La divergence sur le dépassement de limite est conservée et signalée.** Les contraintes DKT reconstruites aux faces, après moyenne nodale, ne sont pas le même observable que les contraintes S6 aux points de Gauss, sans extrapolation aux faces. Un maximum extrait inférieur à la limite n’exclut pas un pic non échantillonné. Les appuis idéaux, le raffinement et les singularités affectent également les pics. Ces résultats ne constituent donc pas un dimensionnement ni une preuve de pli permanent.

Tous les bilans élémentaires passent. Cela reste compatible avec des hypothèses physiques insuffisantes : un solveur peut résoudre correctement un modèle en dehors de son domaine utile. Le statut numérique n’est pas utilisé pour annuler les alertes physiques.

Preuves : `artifacts/elastic-limit-demo-project/demo-summary.json`, quatre dossiers de calcul immuables, `artifacts/elastic-limits-delivery/`. Résumé léger : [ELASTIC_LIMITS_VERIFICATION.json](ELASTIC_LIMITS_VERIFICATION.json).

## Vérification logicielle

- 130 tests Python réussis, dont 24 nouveaux tests ciblant la source matière, les bornes d’épaisseur, le seuil exact, les cycles, la flèche, les anciens cas et la séparation des statuts.
- 5 tests de géométrie/couleurs Three.js : le rapport matière change les couleurs, sans changer les contraintes ni la forme.
- Quatre nouveaux calculs réels ; empreintes et artefacts conservés.
- Interface compilée avec les données réelles ; contrôle visuel des alertes, sélection des deux épaisseurs, carte du rapport, déformée et champs de configuration.

## Étape suivante pour prédire un pli permanent

Il faut introduire et vérifier un véritable calcul élastoplastique avec chargement progressif puis déchargement, avant de présenter une déformation résiduelle. Cela exige notamment la loi matière appropriée, les données d’écrouissage, les conditions réelles d’appui et les limites d’utilisation. La non-linéarité géométrique et l’instabilité doivent être examinées séparément.

La fatigue nécessite une histoire de contraintes et des données de fatigue adaptées à la matière, aux découpes, aux assemblages et à l’environnement. Une limite élastique et un nombre de cycles seuls ne fournissent pas une durée de vie. Ces extensions restent ouvertes, sans calcul maison de pli permanent ni accumulation artificielle de flèche dans l’animation.
