# PRO-6.3-D3.5 — contrôle du pas satisfait sur les grandeurs suivies

Le calcul à pas maximal **0,025**, comparé à la référence **0,05** sur le même maillage de 1 176 éléments, satisfait les critères temporels fixés pour les déplacements et les 432 points suivis. Le résidu change de **0,49 %**. Cela ne valide ni la convergence spatiale ni le panneau réel : le résultat PRO77 reste **non convergé**.

![Historique du cycle et de la décharge](../verification/pro78-time-step-2026-09-25/unloading-history.png)

## Comparaison à géométrie inchangée

Même plaque fictive 20 × 20 × 1 mm, pression 4 MPa puis décharge complète, appuis, matière, formulation et tolérances identiques. Seuls les pas initial/maximal et les demandes d’impression changent. Les 16 éléments observés ont été sélectionnés avant lancement depuis les points ayant continué à plastifier dans PRO77 ; leurs 27 points sont tous conservés, soit **432 points par instant**.

| Grandeur | Pas 0,05 | Pas 0,025 | Écart normalisé observé |
|---|---:|---:|---:|
| Flèche centrale chargée | −50,95285 µm | −50,93638 µm | 0,0323 % sur le champ commun |
| Résidu central | −3,457706 µm | −3,440848 µm | 0,4875 % sur le champ commun |
| PEEQ aux points suivis, fin de charge | — | — | 0,7273 % |
| PEEQ aux points suivis, fin de décharge | — | — | 0,7273 % |

Les déplacements sont comparés aux 17 positions médianes communes. Les erreurs de PEEQ utilisent le maximum des deux champs sélectionnés, avec le plancher défini au protocole ; elles ne constituent pas des pourcentages point par point près de zéro. Les écarts maximaux de composantes de contrainte valent 0,7473 % et 0,7483 % de l’échelle 250 MPa, respectivement à charge et décharge ; les contraintes locales ne sont pas qualifiées.

Le statut est **`sampled_temporal_criterion_met`** : critères satisfaits pour ces deux pas, ce maillage et cette sélection. Une comparaison entre deux pas ne borne pas à elle seule l’erreur absolue ; les points non sélectionnés n’ont pas reçu ce contrôle. L’écart spatial résiduel de 2,65 % mesuré par PRO77 n’est ni soustrait ni remplacé par ce nouvel écart temporel.

## Détection de la plasticité pendant la décharge

L’historique comporte **80 incréments effectivement produits**. La première augmentation détectée de PEEQ pendant la décharge, au seuil de 10⁻¹⁰, se situe dans l’intervalle **[1,875 ; 1,900]** en pseudo-temps, soit une pression imposée passant de **0,5 à 0,4 MPa**. Aucun instant plus précis n’est déduit à l’intérieur de ce pas. Ces valeurs ne décrivent ni une durée physique ni une fréquence de fatigue.

Au total, 56 points suivis montrent une augmentation pendant la décharge, sans diminution de PEEQ au-delà de la tolérance. L’augmentation maximale depuis la charge de pointe atteint **0,000206811**, contre 0,000202085 dans la référence. La hausse relative de ce dernier indicateur est d’environ 2,3 % ; elle est conservée comme observation et n’est pas confondue avec le critère sur la PEEQ totale. Le graphe distingue explicitement augmentation locale depuis t=1 et maximum de von Mises dans la sélection.

La contrainte de von Mises maximale observée diminue d’abord pendant le retrait de charge, puis rejoint à nouveau environ 250 MPa près de la fin de décharge. Les résultats confirment une évolution plastique locale au cours du cycle ; ils ne décrivent pas une fatigue ou une rupture de panneau.

## Implémentation et validation

Le lecteur commun conserve son comportement historique : deux fins de pas et tous les éléments par défaut. Le mode d’historique et la sélection sont explicites. Il contrôle les instants des champs et des résultats nodaux, les 27 points complets par élément choisi, les coordonnées, les composantes, la fin des étapes, le pas maximal observé et la monotonie de PEEQ. Les erreurs ne sont pas comblées par interpolation.

**103 tests ciblés réussis, 1 intégration explicitement sautée**, sur l’hôte et Docker/Python 3.12. Un seul calcul, terminé en **227,87 s** conteneur compris, avec 2 CPU, 3 Gio et limite 360 s. Même image que la référence, aucun avertissement enregistré. Bilans sur les 80 incréments : défaut normalisé maximal de force 5,444×10⁻⁸ et de moment 7,576×10⁻¹⁷. Les sources correspondent aux empreintes du protocole préparé ; aucune référence recalculée.

[Protocole](../mechanics/PRO78_TIME_STEP_PROTOCOL.md), [résumé et historique synthétique](../verification/pro78-time-step-2026-09-25/summary.json), [preuves et empreintes](../verification/pro78-time-step-2026-09-25/verification.json). Les champs complets sélectionnés et les bruts restent locaux dans `artifacts/pro78-time-step-2026-09-25/` ; les phases et synthèses sont versionnées. Aucune modification de l’interface, de l’installation ou des réglages du compte GitHub.

## Suite / IA

**Sol high :** reprendre la sensibilité spatiale résiduelle avec un budget explicitement fixé, en gardant ce contrôle temporel comme preuve limitée au cas testé. La subdivision des seules cellules extérieures ne valide pas le maillage central ou l’épaisseur ; conserver ces distinctions et ne pas extrapoler les maxima de contraintes. Toute augmentation de ressources doit être décidée avant la campagne, sans relance automatique.

**Sol medium après le contrat scientifique :** consultation 3D des états réellement calculés, statut et amplification explicites. Les ajourages, matériau réel, assemblages et grandes rotations restent ouverts. Aucune escalade Astra ; paramètres réels de modèle/effort et consommation de tokens non accessibles, donc non renseignés.
