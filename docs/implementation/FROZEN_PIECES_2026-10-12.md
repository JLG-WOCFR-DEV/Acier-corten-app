# Pièces gelées et contrats de paquets — D5.01

Le gel produit un composant `FrozenWorkshopPieces`, schema 1, purpose `preindustrial_validated_by_user`. Il constitue une copie exacte des pièces relues après les deux décisions locales courantes ; il ne constitue ni un ZIP atelier complet ni une autorisation de fabrication. Le plan coté et l’assemblage du ZIP relèvent de D5.02/D5.03.

| Famille | Version | Usage accepté |
| --- | --- | --- |
| `CuttingReviewPackage` | 1 | `review_and_quote_not_manufacturing_authorization`, quantité commune |
| `CuttingReviewPackage` | 2 | Même usage, quantités par panneau |
| `FrozenWorkshopPieces` | 1 | `preindustrial_validated_by_user`, après les deux revues locales courantes |

Le format v2 revue/devis existe déjà. Il ne reçoit pas implicitement un nouvel usage. Les inspecteurs refusent tout autre usage pour leur famille/version ; le ZIP préindustriel aura son propre contrat v2, distingué par son usage, lorsqu’il sera assemblé. Les inspecteurs et contrats historiques `AcierCortenReview` et comparaison restent indépendants.

`inspect_workshop_preparation` retourne un état `ready` ou `blocked` et l’empreinte des deux accords. `freeze_workshop_pieces` exige cette empreinte et la révision attendue, sous le verrou du projet et le contrôle concurrent du transport natif. Il relit les SVG/DXF à partir des octets capturés, compare à leurs WKT et enregistre les empreintes des fichiers effectivement relus. Une seconde vérification des accords précède la préparation des fichiers. La publication du projet vérifie et synchronise les artefacts avant de référencer leur manifeste.

Le gel contient les fichiers géométriques et leur rapport d’origine, paramètres/source retenue/cadrage, éventuel brief, quantités, choix, déclarations de pliage, matière/profil et preuves des accords. Les rapports mécaniques sélectionnés voyagent avec leur enregistrement, entrée, inventaire et fichiers de résultat. Ils restent informatifs. Les contours SVG/DXF ne reçoivent aucune annotation de plan. Les versions, liens, fichiers manquants ou hors inventaire, relectures incompatibles et divergences avec les contextes enregistrés sont refusés.

L’empreinte de chaque fichier figure dans le manifeste, qui exclut sa propre entrée. Les décisions ont été prises avant le gel et ne dépendent pas de l’empreinte du manifeste. La référence persistée dans le projet pointe vers l’empreinte des octets du manifeste, sans dépendance circulaire. Ajouter cette référence ne modifie pas les paramètres physiques et ne révoque pas les deux accords.

`inspect_frozen_pieces` relit une copie sans le projet source. Avec `expected_manifest_sha256`, il vérifie aussi l’empreinte déjà enregistrée : recalculer un inventaire après remplacement ne suffit pas à satisfaire cette référence. Sans empreinte attendue, il établit la cohérence interne de la copie, pas son identité par rapport à une copie antérieure. Les identités, dates et publications contrôlées au moment du gel sont des déclarations locales, sans signature indépendante ni certification fournisseur.

Une modification ultérieure du projet rend ses accords non courants sans modifier les fichiers gelés. Une restauration conserve ces fichiers et leurs références ; elle ne réactive pas les décisions anciennes. Les références futures ou incompatibles restent conservées, sans migration automatique. Les limites sont 16 gels référencés, 100 fichiers par gel, 20 Mo par fichier et 100 Mo au total ; les lectures bornées refusent aussi un fichier qui grossit pendant sa lecture.

Les mutations natives disposent d’un reçu. Sa répétition ne crée pas une seconde copie. Une interruption avant la référence peut laisser des fichiers préparés non référencés : ils sont conservés et ne sont jamais rattachés automatiquement. Après interruption, la reprise d’une publication et la fin d’un reçu préparé sont explicites ; l’abandon conserve les fichiers et révoque les accords courants. Le gel ne fournit aucun état de transmission ni autorisation d’export.
