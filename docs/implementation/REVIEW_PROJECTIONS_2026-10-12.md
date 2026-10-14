# Projection des états de revue — A4.07

`projects.snapshot` expose `review_projection_version: 1`. Chaque revue porte un `ReviewDiagnostics` de schema 1 : portée, état identique à la revue, codes fermés et journal de publication. Ce contrat est produit par le backend, indépendamment de React. Il n’ajoute aucune autorisation d’export et ne modifie ni la matrice découpe 1 ni la matrice dossier 2.

| État | Code principal | Décision courante exposée |
| --- | --- | --- |
| `missing` | `not_started` | Non |
| `reviewing` | `examination_remaining` ou `ready_to_confirm` | Non |
| `accepted` | `current_decision` | Oui, accord local déclaré |
| `stale` | `context_changed` | Non |
| `blocked` | `inputs_incomplete` ou `context_unavailable` | Non |
| `invalid` | `publication_invalid` | Non |
| `revoked` | `decision_withdrawn` | Non |
| `awaiting_reviewer` | `second_reviewer_required` | Non |

Un code journal précède le code principal lorsque l’inspection ne donne pas `current` : `journal_legacy`, `journal_pending`, `journal_command_pending`, `journal_inconsistent`, `journal_unreadable` ou `journal_busy`. `identity_required` complète un examen ouvert sans personne déclarée. Le texte `reason` conserve le détail du blocage ; les codes expriment une catégorie et ne prétendent pas identifier chaque fichier modifié.

Le journal du diagnostic décrit **la dernière publication projet**, avec identifiant, numéro d’événement de publication, empreinte et compteurs. Les événements `command_begin` / `command_finish` et les écritures auxiliaires ne deviennent pas de nouvelles publications projet. Une commande propre au worker n’affiche pas un blocage de commande concurrente. Cette stabilité permet de comparer le contenu des snapshots lors d’une répétition de reçu, sans relancer l’action.

La lecture normale du snapshot utilise un seul verrou pour le projet et ses deux projections. Si une autre écriture possède ce verrou, la consultation du projet reste possible, mais les deux revues sont explicitement fermées avec `journal_busy`, sans décision ni action disponible. Même si le verrou se libère pendant cette lecture, cette réponse ne devient pas un accord courant. Une nouvelle lecture normale est nécessaire. Un journal illisible n’est ni réparé ni tronqué par cette inspection ; les fichiers originaux sont conservés.

Effect vérifie états, causes, valeurs nulles, compteur lié à la portée, identifiant de journal, décision et capacités. Un snapshot annonçant la version 1 doit fournir les deux diagnostics, les identités et les métadonnées d’auteur/relecture ; les deux journaux de publication doivent correspondre. Les projections historiques sans marqueur restent décodables sans diagnostics inventés. Ce maintien de lecture ne transforme pas un ancien accord sans auteur en accord courant dans le backend. Les reçus anciens dont le contenu ne correspond plus au snapshot actuel sont refusés, jamais recalculés automatiquement.

Dans l’interface, les blocages utilisent une consigne courte. Le détail de revue est replié. Les noms, dates et décisions historiques restent dans l’historique. Les vérifications API, contrats Effect et fixture navigateur sont distinctes de la recette WebView native et de la session humaine U2.06.
