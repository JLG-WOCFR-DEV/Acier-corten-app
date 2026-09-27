# Ordre des contours mécaniques — contrat v1

Option du JSON `MechanicalCase.mesh` : `"contour_order": "canonical_v1"`. La valeur par défaut `source` préserve l’ordre reçu ; elle est omise lors de la sérialisation, afin de conserver exactement les anciens contrats et signatures. Toute autre valeur est refusée avant maillage. L’option est conservée par les niveaux d’étude et par la configuration de projet.

`canonical_v1` applique `shapely.normalize` à un polygone 2D valide et non vide, dans le repère SVG Y descendant, **avant l’unique conversion Y vers le repère mécanique**. Elle ordonne les anneaux, leur sens et leur point de départ. Elle ne simplifie, ne répare, ne quantifie ni ne décale les coordonnées. L’égalité géométrique, le nombre de trous et les coordonnées avec leur multiplicité sont contrôlés. Une différence provoque un refus.

Le worker conserve `ordered-contours.wkt` avec `rounding_precision=-1`. Le fichier d’entrée reste inchangé. `quality.contour_order` indique politique, étape, empreintes WKB avant/après, versions Shapely et GEOS, et contrôle de conservation. Les groupes d’appuis et de découpes sont construits ensuite, sur la géométrie convertie comme auparavant. Taille de maille, algorithme, seuils de qualité, solveurs et tolérances restent indépendants de ce réglage.

L’option participe à l’identité des entrées du calcul et des lots de variantes, mais pas à l’identité physique. Un changement d’option invalide la correspondance avec la configuration active, sans modifier les historiques. La valeur explicite `source` et son omission sont équivalentes lors de la comparaison de configuration.

La reproductibilité exacte observée est bornée aux versions enregistrées et au même environnement Gmsh. Aucune identité des numéros de nœuds n’est promise entre versions, plateformes ou paramètres. Un changement d’implémentation du contrat requiert un nouvel identifiant ; les versions d’environnement restent toujours nécessaires à la reproduction.

Cette option expérimentale est disponible dans le moteur JSON/CLI, dans la configuration structurée de projet et, depuis PRO106, dans l’interface sous « Préparation des contours → Reproductible · essai ». Elle n’est ni le nouveau défaut ni un remède automatique à un échec solveur. L’étude homogène PRO105 et la recette worker installée PRO106 vérifient le cas Ramures documenté ; une qualité géométrique acceptable ne démontre pas à elle seule la convergence mécanique.
