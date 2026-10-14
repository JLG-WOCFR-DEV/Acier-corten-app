# Contextes des deux revues — A4.01

Le [module backend](../../src/oxypanel/review_context.py) construit des contextes sans enregistrer de décision. Les [schemas Effect](../../desktop/src/services/contracts/reviewContext.ts) décodent ces structures. Ils sont préparés pour le journal et les actions des tâches A4.02–A4.07 ; aucune nouvelle opération IPC, aucun badge validé et aucun nouveau droit d’export ne sont exposés par A4.01.

## Contenu et empreintes

`ReviewContext`, version 1, distingue `cutting` et `dossier`. Son empreinte SHA-256 couvre tous les champs excepté elle-même : JSON Python trié, séparateurs compacts, nombres finis. Elle identifie le contenu enregistré, sans signature de confiance ni identité certifiée. Le backend reste l’autorité pour recalculer l’empreinte ; le frontend conserve la valeur et les champs décodés, sans réécrire le JSON numérique pour calculer une identité concurrente.

La revue de découpe inclut la révision active et son rapport, les empreintes agrégées de source/contrat d’import, paramètres, géométrie, contrôles et observations. Les paramètres comprennent tous les réglages physiques, raster/nettoyage, cadrage et brief courant. La liste couvre **tous les panneaux**, avec WKT/SVG et DXF lorsqu’il existe. Les contrôles comprennent versions enregistrées, statut, comparaison DXF, métriques et limites ; les observations conservent code, sévérité, texte et position. `source_sha256` est ici l’empreinte agrégée de l’entrée et du contrat conservé, et non une seconde empreinte brute du seul fichier.

Le constructeur relit le projet, vérifie source, contrat, révision, paramètres enregistrés, rapport et artefacts. Une modification externe des réglages avec `dirty=false` ne permet pas de présenter une ancienne révision comme courante. Un brief ajouté ou modifié depuis l’analyse impose un nouveau contrôle. Un ancien projet sans contrat doit être réanalysé avant d’obtenir ce contexte.

La revue du dossier comprend l’empreinte du contexte de découpe, les identités et dimensions physiques des pièces, leurs quantités explicites, la matière et le profil atelier avec provenance/statuts. Les quantités de chaque panneau sont obligatoires, entières de 1 à 10 000 ; le constructeur ne les lit pas dans localStorage et ne les persiste pas. Un profil provisoire reste provisoire. La persistance/migration appartient à A4.04, la checklist complète à A4.05. Les fiches de pliage et rapports sélectionnés seront ajoutés par une extension versionnée : leur couverture n’est pas revendiquée dans la version 1.

## Invalidation

La [matrice versionnée](REVIEW_INVALIDATION_V1.json) porte la version 1, également présente dans chaque contexte et liaison de décision. Changer sa version ou la structure d’un contexte invalide les anciennes liaisons prises en charge par cette version.

| Changement | Revue découpe | Revue dossier |
|---|---|---|
| Source, contrat d’import, paramètres, raster/nettoyage, cadrage ou brief | Périmée ou contrôle requis | Périmée ou contrôle requis |
| Révision, géométrie d’un panneau, contrôles ou observations | Périmée | Périmée |
| Épaisseur ou densité utilisée pour les métriques | Contrôle requis | Contrôle requis |
| Matière, hors densité/épaisseur | Conservée | Périmée |
| Profil atelier, ses valeurs ou provenance | Conservée | Périmée |
| Quantités seules | Conservée | Périmée |
| Caméra, sélection, zoom, thème ou HDPI | Conservée | Conservée |
| Nom du projet, timestamp ou déplacement du dossier | Conservée | Conservée |

L’empreinte ne dépend ni du chemin racine, ni de la date globale du projet, ni des préférences de lecture. Une nouvelle révision est distincte même si son dessin semble équivalent. Réordonner des observations enregistrées modifie leur contexte : aucune déduplication silencieuse n’est faite.

## Liaison de décision et limites de l’autorité

`match_decision` vérifie une liaison de contenu : état absent, version future, décision rejetée/révoquée, périmée ou structure incompatible ne correspond jamais à une revue courante. Un panneau rejeté, au statut inconnu/absent, avec observation en erreur ou sans DXF vérifié bloque toute la composition. `geometry_eligible` indique seulement cette précondition ; il ne signifie pas que les observations ont été examinées ni que le dossier est complet.

**Même l’état `matched` renvoie toujours `authorizes_export=false`.** A4.02 devra vérifier journal, séquence, epoch et révocation, sous le verrou d’écriture ; A4.03 recontrôlera les préconditions lors de la décision. Une égalité d’empreinte après restauration, undo/redo ou retour à d’anciens paramètres ne doit jamais réactiver un accord historique. A4.01 ne persiste aucune décision et ne ferme pas les exports de revue déjà existants dans l’application.

Les builders sont en lecture seule. Toute future mutation qui s’appuie sur leur résultat doit les appeler sous le verrou du projet et vérifier le contexte attendu dans cette même section critique. Une empreinte locale et des fichiers modifiables sur le poste ne constituent pas une signature ni une acceptation atelier.

## Extension dossier A4.05 — 12 octobre

La [matrice dossier version 2](REVIEW_INVALIDATION_V2.json) ajoute les choix enregistrés par panneau, les plis déclarés et leurs fiches courantes, les rapports sélectionnés et la revue de découpe publiée. Les contextes de découpe restent en matrice 1. Le constructeur historique `review_context.dossier_context` et son `match_decision` restent limités à la matrice 1 ; la nouvelle checklist passe par `dossier_checklist.build` et les décisions par `dossier_review`.

Chaque pièce reprend quantité, dimensions et empreinte WKT de la révision courante. Une quantité absente reste nulle dans le contexte et bloque la revue. La mécanique est facultative sans rapport sélectionné ; un rapport sélectionné doit être terminé, lié à ses fichiers réels et aux hypothèses physiques courantes. Une différence tuple/liste dans les coordonnées est normalisée par l’empreinte JSON, sans ignorer une différence numérique. Une fiche de pliage est demandée uniquement pour un panneau déclaré plié ; une fiche historique ne la remplace pas.

Les rapports et règles fournisseur restent informatifs ou déclaratifs. Les avertissements non bloquants doivent être examinés, mais aucune confirmation de fabrication n’est déduite. La décision locale comprend le contexte, le compteur dossier, l’identité du journal et la publication ; une restauration ou un retour aux anciennes valeurs ne réactive pas une ancienne décision. Les identités locales ne sont pas certifiées. Les exports existants pour revue/devis restent soumis à leurs propres contrôles et ne prennent pas cette décision pour une autorisation de fabrication.
