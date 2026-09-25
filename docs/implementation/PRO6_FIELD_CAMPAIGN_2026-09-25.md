# PRO-6.2-MESH — Campagne de vérification du champ de taille

25 septembre 2026. **Plaque pleine et Frondes satisfont le protocole sur trois maillages.** Six calculs Code_Aster ont été exécutés sur les huit autorisés ; aucun quatrième niveau ni nouvelle tentative nécessaire.

Le [contrat et les limites](PRO6_MESH_POLICY_2026-09-25.md) restent inchangés : 900 × 1 800 × 3 mm, pression expérimentale +10 Pa sur le métal restant, acier élastique générique, encastrement périphérique idéal, sans poids propre. Seule la politique de taille diffère du calcul historique. Les deux études utilisent le même moteur, conforme à l’empreinte du protocole préparé avant lancement.

## Résultats vérifiés

| Cas | Triangles par niveau | Masse | Déplacement maximal final | Dernière variation du champ | Temps solveur cumulé |
|---|---|---:|---:|---:|---:|
| Plaque pleine | 902 / 3 056 / 10 554 | 38,151 kg | 0,0320187 mm | 0,3090 % | 19,56 s |
| Frondes | 5 566 / 8 302 / 26 560 | 33,3555 kg | 0,0323018 mm | 0,4625 % | 65,16 s |

Les dernières variations du déplacement maximal sont respectivement 0,02592 % et 0,33342 %, pour l’objectif de 1 %. Les bilans finaux de forces et moments passent également l’objectif de 1 % (résidu relatif maximal observé sur les deux niveaux finaux : 3,257 × 10⁻⁸).

Sur la plaque pleine, le premier intervalle de raffinement ne satisfait pas le critère de champ (1,1768 %). Le troisième niveau était donc nécessaire. Le bilan ne masque pas cet écart initial.

Temps cumulés : **84,72 s de solveur** et **101,44 s pour les six niveaux**, hors préparation et analyse du bilan. La première campagne utilisait 239,43 s de solveur pour les trois niveaux de plaque pleine ; la nouvelle en utilise 19,56 s. Cette observation dépend de cette géométrie, de cette machine et de cette exécution ; ce n’est pas une promesse générale de performance.

## Comparaison au calcul historique

- **Plaque pleine :** deux études convergées, identité physique identique, 169 positions communes. Écart du déplacement maximal 0,03404 % ; écart maximal du champ, normalisé par le pic, 0,07917 %. L’objectif de 5 % est satisfait. [Comparaison du moteur](../../artifacts/pro62-field-policy-2026-09-25/comparison-solid/comparison.json).
- **Frondes :** l’ancienne étude n’a que deux niveaux terminés et reste insuffisante. La comparaison au dernier niveau disponible est **exploratoire** : 145 positions communes, écart du maximum 0,04456 %, écart du champ 0,11477 %. Ces différences ne rendent pas l’ancienne étude convergée. La nouvelle étude satisfait indépendamment ses trois niveaux.

Les champs sont comparés par la norme maximale de leur différence divisée par le plus grand pic des deux champs. Les positions physiques sont vérifiées identiques. La grille peut manquer des détails fins ; aucun accord entre deux solveurs n’est démontré par cette campagne Aster uniquement.

## Limites et décision

Les maxima de von Mises extraits sont 0,398258 MPa et 0,415246 MPa, mais leur convergence n’est pas démontrée par celle des déplacements. Pas de pli permanent, flambement, fatigue, vent réglementaire ni qualification des fixations. Les données matière restent expérimentales.

Le nouveau réglage devient **une option vérifiée pour ces deux cas**, accessible par JSON/CLI. Le défaut historique reste conservé. Fentes conserve son échec de précision initial, Ramures son refus géométrique ; ils n’ont pas été recalculés ici. Il faut étendre la vérification avant de généraliser cette politique dans l’interface.

## Preuves

- [Synthèse HTML et rapports individuels](../../artifacts/pro62-field-policy-2026-09-25/index.html).
- [Résultats, convergence et coûts](../../artifacts/pro62-field-policy-2026-09-25/verification-final.json).
- `protocol.json`, `preparation.json`, `summary.json`, `campaign.log` et les manifestes des deux études et de chaque niveau dans le même dossier.
- Entrées et moteur relus avant lancement ; manifestes relus après exécution. Les anciens résultats sont conservés sans modification.

Affectation prévue Sol high pour la lecture numérique ; pas d’escalade Astra. Modèle/effort réels et tokens non exposés. Recette native Tauri, Mac ARM et qualification physique restent ouvertes.
