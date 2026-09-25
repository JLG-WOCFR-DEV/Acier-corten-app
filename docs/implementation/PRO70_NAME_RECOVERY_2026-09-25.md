# Saisie des noms de lots et variantes récupérable

Le formulaire perdait les noms non appliqués en changeant d’onglet ou de lot. Chaque saisie possède désormais une copie locale versionnée, associée au chemin du projet, à l’identifiant du lot et à la version de ses noms enregistrés.

## Comportement

- Au retour, les noms du projet sont affichés ; **Restaurer la saisie des noms** rétablit explicitement la copie, y compris un champ laissé vide. Aucune écriture du projet ni aucun calcul n’est déclenché.
- Un changement de version ou de liste des variantes signale un conflit. La copie reste lisible, sans application automatique ni écrasement des noms enregistrés.
- Une réponse de sauvegarde en échec conserve la copie. La suppression après réussite exige un résultat du bon projet et du bon lot, portant les noms soumis ; une réponse tardive ne supprime pas une copie plus récente observée dans le stockage.
- Les erreurs de quota, de format et de stockage sont affichées. Une copie illisible n’est pas supprimée automatiquement. Une modification détectée depuis une autre fenêtre empêche son remplacement silencieux.
- Appliquer exige des noms valides. Annuler/rétablir les noms enregistrés et dupliquer le lot sont suspendus pendant la saisie ou la récupération. Après restauration ou abandon explicite, le focus revient au nom du lot.

La copie appartient au stockage local de l’application : **elle n’est pas incluse dans le ZIP du projet et n’est pas transportée lors d’un déplacement de dossier ou vers un autre poste**. Il faut appliquer les noms pour les intégrer aux métadonnées sauvegardées du lot. Ce mécanisme n’est pas un système de synchronisation transactionnelle entre plusieurs fenêtres. Les écritures définitives restent soumises au contrôle de version du worker existant.

## Vérification

**72 tests frontend réussis**, dont cinq nouveaux tests de récupération, conflits, réponse tardive, échec de stockage et données incompatibles. TypeScript, Vite et construction Tauri réussis. Avertissement Vite de taille du module 3D conservé ; il n’est pas introduit par cette modification.

Le [parcours navigateur enregistré](../verification/pro70-name-recovery-2026-09-25/browser-states.json) utilise le composant réel et un **worker simulé**, via `desktop/tests/variantNames.fixture.html`. Sortie/retour au formulaire, champ vide, échec puis rechargement, restauration, application, conflit et abandon explicite ont été essayés. La [capture du conflit](../verification/pro70-name-recovery-2026-09-25/conflict.png) montre les noms précédents sous forme lisible. Cette page de recette n’est pas incluse dans le bundle de production et ne prouve pas le parcours Tauri natif.

Installation locale actualisée : `release-2464500582b84bb3`, précédente `release-f9f078b97ad34bb5`. Intégrité contrôlée : 72 fichiers worker concordants et empreintes des sources frontend conformes au reçu embarqué. [Bilan vérifiable](../verification/pro70-name-recovery-2026-09-25/verification.json). Aucun calcul mécanique relancé ; aucun changement du worker ou des résultats.

La recette native reste ouverte. GitHub Actions n’est pas relancé pendant le blocage de compte documenté dans PRO69 ; cette livraison conserve ses preuves locales et attend une vérification distante après rétablissement.

Affectation prévue : Sol `medium`, sans escalade Astra ni agents parallèles. Modèle/effort effectifs et tokens non mesurés. Cette étape avance PRO-4.2 ; elle ne clôt pas les variantes générales de motif/matière ni les autres portes de livraison.
