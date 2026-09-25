# PRO-6.3-D3.2 — plasticité localisée près des encastrements

Les trois diagnostics localisent la plasticité dans les bandes de bord, vers les faces supérieure et inférieure de la plaque fictive. Aucun point plastifié n’est détecté dans la zone centrale ou les coins aux instants examinés. **Le résultat de convergence PRO74 reste refusé** : cette localisation oriente le maillage suivant, elle ne qualifie pas la tôle réelle.

![Localisation de la plasticité](../verification/pro75-plate-fields-2026-09-25/plasticity-location.png)

## Résultat mécanique observé

Même plaque pleine fictive 20 × 20 × 1 mm, pression 4 MPa puis décharge complète, faces latérales encastrées, plasticité parfaite à 250 MPa et petites déformations. Aucun changement de loi, d’appui, de charge ni de seuil. Les trois exécutions conservent **exactement les déplacements et réactions aux deux fins de pas** des calculs historiques PRO73/74.

| Éléments | Points lus par état | Maximum von Mises chargé | Maximum PEEQ | Volume plastifié estimé | Maximum von Mises après décharge |
|---:|---:|---:|---:|---:|---:|
| 32 | 864 | 211,075 MPa | 0 | 0 mm³ | ≈0 |
| 256 | 6 912 | ≈250 MPa | 0,000451222 | 11,746 mm³ | 113,930 MPa |
| 864 | 23 328 | ≈250 MPa | 0,000816369 | 15,380 mm³ | 172,275 MPa |

PEEQ est une déformation plastique équivalente sans unité. Les volumes sont estimés par quadrature sur les points dont PEEQ dépasse 10⁻¹⁰, pour un volume total intégré de 400 mm³ ; ils ne sont pas des pourcentages de points. Les maxima et volumes ne sont pas convergés.

Pour les deux maillages fins, tous les points actifs appartiennent aux bandes de bord définies avant calcul, hors coins. Leur distance absolue au plan médian se situe entre **0,375 et 0,472 mm** au niveau 2, puis entre **0,250 et 0,481 mm** au niveau 3. Le maximum de PEEQ du dernier niveau se trouve vers X=−0,188 mm, Y=−9,812 mm, Z=+0,481 mm ; des zones symétriques sont visibles. La PEEQ de chaque point reste identique entre charge maximale et décharge, tandis que des contraintes internes subsistent.

**Interprétation :** le maillage grossier reste sous la limite plastique aux points intégrés ; le raffinement fait apparaître puis évoluer la plasticité près des encastrements. Cela explique pourquoi le résidu ne peut pas être accepté à partir du maillage grossier. Ces données ne séparent pas encore tous les effets de discrétisation et de formulation. Le maintien idéal et l’intégration complète restent des hypothèses à examiner.

## Lecture et contrôles

Les six composantes de contrainte sont lues en repère global aux 27 points C3D20, sans extrapolation ni lissage. Leur convention et les sorties finales suivent le [manuel officiel CalculiX 2.20, §6.2.4 et §7.51](https://www.dhondt.de/ccx_2.20.pdf). La fréquence d’impression choisie affecte aussi les sorties nodales : seuls t=1 et t=2 sont produits par ces nouveaux calculs ; aucun historique intermédiaire n’est inventé.

Les sources officielles 2.20 ont été consultées pour l’ordre des points et les coordonnées. Les coordonnées COORD imprimées sont confrontées à celles calculées depuis les éléments, à 10⁻⁵ mm près. Les tests vérifient indépendamment l’intégration du volume et des moments quadratiques, puis les doublons, troncatures, coordonnées incompatibles, permutations de composantes, valeurs non finies et PEEQ négative. Le lecteur commun de réactions a été extrait sans changer sa correction des charges sur appuis.

**79 tests ciblés réussis, 1 intégration explicitement sautée**, sur l’hôte et dans Docker/Python 3.12. Trois calculs terminés en **92,72 s** cumulées conteneurs compris. Les images et états nodaux correspondent aux références ; les sources correspondent aux empreintes enregistrées avant exécution. Aucun recalcul Aster, aucun quatrième maillage, aucun relâchement des seuils.

[Protocole](../mechanics/PRO75_PLATE_FIELDS_PROTOCOL.md), [résumé](../verification/pro75-plate-fields-2026-09-25/summary.json), [preuves et empreintes](../verification/pro75-plate-fields-2026-09-25/verification.json). La carte conserve une échelle de couleur commune ; la vue de dessus prend le maximum dans l’épaisseur et les coupes indiquent leur X échantillonné, différent selon le maillage. Elle représente les points réellement calculés, pas un champ continu interpolé. Les bruts et champs complets sont locaux dans `artifacts/pro75-plate-fields-2026-09-25/` ; le dépôt conserve les points tracés et les synthèses.

## Prochaine étape IA / effort

**Sol high :** fixer un essai de raffinement local, symétrique, près des bords et des faces, en conservant le cas physique. Garder des ressources bornées et comparer les déplacements, résidus, bilans et volumes de plasticité sur des positions et régions compatibles. Distinguer le raffinement dans le plan de celui dans l’épaisseur avant de conclure. Une seule stratégie changée par essai ; aucune bascule opportuniste de formulation.

**Sol medium ensuite :** intégrer la consultation des phases et des champs à la 3D selon un contrat explicite, avec statuts et échelles. Le domaine réel, les grandes rotations, ajourages, matière certifiée et fixations restent ouverts. Aucune modification de l’interface ou de l’installation dans ce diagnostic. Aucune escalade Astra ; modèle/effort réels et tokens non disponibles, donc laissés non renseignés.
