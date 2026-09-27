# PRO87 — revue et tests de l’export des comparaisons

Demande utilisateur du 27 septembre 2026 : faire continuer Grok et présenter le reste à faire.

Statut de transmission : lancement refusé par le contrôle automatique le 27 septembre ; accord explicite demandé pour l’envoi du code ciblé à xAI et les modifications de tests. Aucun lancement réussi ni résultat Grok revendiqué pour ce lot.

Nouvelle demande utilisateur : « ok, dis à grok de continuer. Tu me dis aussi ce qu'il reste à faire. » Nouvelle tentative également refusée par le contrôle automatique : accord explicite encore requis pour transmettre les fichiers ciblés à xAI et modifier les tests. Question transmise à l’utilisateur. Grok n’a pas démarré ; aucun résultat de cette reprise n’est revendiqué.

Accord utilisateur reçu après la demande explicite de transmission à xAI et de modification des tests : « ok, fais un bilan de l'app puis continue à envoyer du travail à Grok en passant par ghostty ». Les refus ci-dessus sont historiques. Le lancement et son résultat doivent être constatés séparément.

Tu reprends un lot ciblé dans Acier-corten-app, après le commit `116b32d` (PRO97). Lis les AGENTS.md applicables et git status. Préserve les modifications locales des consignes de délégation. Ne charge pas les anciennes roadmaps ou conversations.

Objectif : vérifier l’export autonome de deux résultats historiques, reproduire les défauts et compléter seulement les tests utiles. Une passe de revue et une correction de tests, maximum 12 tours. Modèle demandé grok-4.7, aucun sous-agent, aucune escalade Astra. Ne revendique pas un effort ou une consommation non mesurés.

Fichiers à lire :
- src/oxypanel/project_comparison_package.py
- src/oxypanel/project_comparison.py
- tests/test_project_comparison_package.py
- tests/test_project_comparison.py
- desktop/src/ProjectResultsComparison.tsx
- src/oxypanel/desktop_worker.py et cli.py : uniquement les nouvelles commandes de comparaison/export.
- project_backup.py, projects.py, results.py ou autres dépendances uniquement pour les symboles appelés qui nécessitent une vérification.

Écritures autorisées : tests/test_project_comparison_package.py, docs/verification/pro87-grok-tests/ et docs/implementation/PRO87_GROK_REVIEW.md. Signale les corrections de production nécessaires avec un cas reproduisant le défaut ; laisse leur intégration à Codex. Ne modifie pas les autres fichiers en cours. Pas de commit, push, installation ou nouvelle dépendance.

Risques prioritaires : export après sélection devenue obsolète ; données tronquées ou altérées ; export interrompu ; chemins sortant du paquet ; relecture après déplacement sans les projets sources ; étude non convergée restant non convergée ; incompatibilité supprimant les écarts ; HTML échappé ; annulation/échec ne présentant pas un ancien export comme nouveau. Réutilise les fixtures synthétiques existantes. Distingue tests automatiques, lecture de code et recette native non effectuée. Ne prétends pas valider une interface avec des tests Python.

Commande ciblée : .venv/bin/python -m pytest tests/test_project_comparison_package.py tests/test_project_comparison.py tests/test_view3d.py -q
Conserve la sortie complète dans docs/verification/pro87-grok-tests/python-tests.log.

N’accède à aucun secret, .env, fichier d’identification, configuration personnelle, projet utilisateur, artifacts/ ni stockage installé. Pas de réseau autre que le fonctionnement normal du CLI xAI, pas de solveur, Docker, campagne numérique, capture inventée ni outil de contrôle du bureau. Utilise seulement le code et les fixtures nécessaires à ce lot. N’exécute pas les scripts de recette installée.

Livrer un bilan concis : modèle réel si observable, fichiers modifiés, commandes, résultats, défauts reproduits classés par impact, limites et prochaine action précise. Si un outil manque ou une permission bloque, documente le blocage et termine sans contournement.
