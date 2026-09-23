# Revue technique de l'incrément

Revue réalisée dans la session de développement ; ce document ne prétend pas être une revue indépendante ni une qualification d'ingénierie.

| Question | Vérification / correction |
|---|---|
| Les solveurs représentent-ils le même chargement signé ? | Forces nodales intégrées avec fonctions linéaires/quadratiques ; résultantes indépendantes par géométrie |
| Une somme interne nulle pourrait-elle donner un faux bilan ? | Oui : cas CalculiX sans appuis reproduit. Extraction limitée aux nœuds d'appui développés, retrait des charges d'appui, contrôle des degrés libres et déplacements imposés |
| Le maillage peut-il fixer une arête intérieure ? | Ancien risque aux deux extrémités de bord : test et restriction aux arêtes de frontière |
| Un succès précédent pourrait-il être repris ? | Dossiers neufs, tables attendues complètes, manifests et empreintes vérifiés |
| La référence analytique représente-t-elle les mêmes hypothèses ? | Limitée explicitement à la plaque pleine mince simplement appuyée et chargée normalement ; convergence de la série contrôlée |
| Une réponse linéaire prouve-t-elle la précision ? | Non : contrôles de linéarité et d'écart analytique séparés, étude de convergence nécessaire |
| Les maxima de contraintes sont-ils directement comparables ? | Non : Aster moyenne nodale / faces reconstruites ; CalculiX points de Gauss C3D15. Méthodes affichées, pas de verdict |
| Un calcul distant peut-il être récupéré trop tôt ? | Course reproduite par test ; état « en cours » jusqu'au manifeste atomique final |
| La qualification physique pourrait-elle être implicite ? | État indépendant non évalué ; données matière, montage et charges réelles absentes |
| L'application peut-elle calculer une ancienne révision sans le signaler ? | Historique et empreinte de configuration séparés ; calcul exige la géométrie active analysée |
| Les corrections remplacent-elles le dessin sans sélection ? | Proposition seule, application distincte, sources conservées, annuler/rétablir et nouvelle analyse |

Les domaines encore à éprouver sont identifiés dans PLAN_EXECUTION.md : exports clients réels, opérations GUI natives complètes, conditionnement, Mac ARM, SSH réel, atelier et essais physiques. Les seuils des campagnes n'ont pas été réduits pour masquer les échecs.
