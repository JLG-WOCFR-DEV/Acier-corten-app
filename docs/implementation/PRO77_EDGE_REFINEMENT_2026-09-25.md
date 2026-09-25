# PRO-6.3-D3.4 — raffinement imbriqué des cellules de bord

Les deux calculs terminent. Le champ sous charge varie de **0,20 %** entre les derniers niveaux, mais le champ résiduel varie encore de **2,65 %**, au-dessus du critère préalable de 1 %. L’étude est donc **`not_converged`**. Ce résultat réduit l’incertitude observée, sans valider le pli permanent du panneau utilisateur.

![Évolution sous raffinement local](../verification/pro77-edge-refinement-2026-09-25/edge-refinement.png)

## Série réellement imbriquée

La référence est la variante X/Y de PRO76 : même plaque fictive 20 × 20 × 1 mm, pression 4 MPa puis décharge, mêmes faces encastrées, matière et formulation. Les cellules extérieures de largeur 0,5 mm sont subdivisées successivement ; toutes les anciennes frontières, les cellules centrales et les six couches uniformes dans l’épaisseur sont conservées. Les nœuds médians restent aux milieux d’arêtes et les forces cohérentes de pression sont recalculées sur les aires réelles.

| Éléments | Largeur extérieure X/Y | Flèche centrale sous charge | Résidu central | Volume plastifié estimé chargé |
|---:|---:|---:|---:|---:|
| 864, référence relue | 0,5 mm | −50,66741 µm | −3,184596 µm | 14,6011 mm³ |
| 1 176 | 0,25 mm | −50,95285 µm | −3,457706 µm | 14,3996 mm³ |
| 1 536 | 0,125 mm | −51,05270 µm | −3,551674 µm | 14,4835 mm³ |

Les comparaisons utilisent les **17 mêmes positions physiques**, sans interpolation ni correspondance par identifiant de nœud. Entre les deux premiers niveaux, les variations normalisées valent 0,560 % sous charge et 7,899 % après décharge. Entre les deux derniers : **0,196 % et 2,646 %**. La normalisation reste celle du protocole, maximum d’amplitude des deux champs avec plancher de 10⁻⁶ mm ; aucun seuil n’a changé après observation.

Les volumes sont estimés par quadrature et ne varient pas de manière monotone. Les maxima de PEEQ à charge maximale augmentent de 0,00160817 dans la référence à 0,00209913 puis 0,00255318. Ni ces maxima ni les contraintes ne sont déclarés convergés. La série ne modifie que les cellules les plus extérieures : elle ne démontre pas la précision du maillage central ou dans l’épaisseur.

## Déchargement suivi séparément

PEEQ augmente de plus de 10⁻¹⁰ sur **56 points** au premier niveau ajouté et **104 points** au second. L’augmentation locale maximale vaut respectivement 0,000202085 et 0,000373569. Aucune diminution n’est observée. La plasticité pendant le déchargement doit donc rester prise en compte ; la différence chargé/résiduel ne peut pas être présentée comme un retour partout élastique.

Les deux fins de pas suffisent à détecter cette évolution mais pas à dater son apparition. Un contrôle temporel sur ces zones est utile avant d’augmenter encore le nombre d’éléments. La loi reste expérimentale, sans fatigue, grandes rotations ou données matière certifiées.

## Implémentation, validation et budget

Le constructeur de maillage accepte maintenant une limite explicite, plafonnée à 1 536 éléments ; **son défaut reste 1 024**. Les anciennes variantes conservent leurs jeux d’entrée. Le lanceur commun accepte une référence géométrique explicite et un nombre de travaux borné par le protocole, afin de réutiliser les contrôles existants sans confondre la référence X/Y avec le maillage uniforme.

Les tests vérifient l’imbrication, la conservation du centre et des anciennes frontières, le volume, le travail virtuel de la pression, les sondes communes, les limites de ressources et la distinction entre critère local et qualification. Une série incomplète reste non évaluée. Même si tous les critères passaient, le seul statut favorable permis serait `edge_displacement_criterion_met`, jamais une convergence globale ou une qualification physique.

**95 tests ciblés réussis, 1 intégration explicitement sautée**, sur l’hôte et dans Docker/Python 3.12. Les deux calculs prennent **114,05 s et 170,25 s**, soit **284,30 s** cumulées conteneurs compris. Aucun avertissement solveur enregistré, même image que PRO76, référence historique non recalculée. Les bilans aux deux états passent : défaut maximal normalisé de force 9,010×10⁻⁸ et de moment 6,214×10⁻¹⁷.

[Protocole préalable](../mechanics/PRO77_EDGE_REFINEMENT_PROTOCOL.md), [étude et variations](../verification/pro77-edge-refinement-2026-09-25/study.json), [vérification et empreintes](../verification/pro77-edge-refinement-2026-09-25/verification.json). Les sources correspondent aux empreintes enregistrées avant exécution. Champs complets et bruts locaux dans `artifacts/pro77-edge-refinement-2026-09-25/`. Aucun troisième calcul ajouté, aucune augmentation automatique du temps ou de la mémoire, aucune modification de l’installation utilisateur ni relance de la CI distante.

## Suite bornée / IA

**Sol high :** contrôler la sensibilité temporelle et l’évolution de PEEQ pendant le déchargement sur un maillage déjà calculé, avec un budget établi avant lancement. Le niveau 1 176 éléments constitue un candidat moins coûteux que le plus fin ; comparer les mêmes états et extraire un historique limité aux zones pertinentes. Décider ensuite de la prochaine série spatiale sur la base de ces résultats, sans extrapoler une qualification à partir de la seule baisse de l’écart.

**Sol medium après le contrat scientifique :** consultation 3D des phases réellement calculées, avec statut, unités et amplification. Les ajourages, appuis réels et grandes rotations restent séparés. Aucune escalade Astra ; modèle/effort réels et tokens non accessibles restent non renseignés.
