# PRO109 — revue ciblée des tests d’export

Mission demandée par l’utilisateur via Grok dans Ghostty ; lancement en attente de l’autorisation explicite de transmission requise par le contrôle automatique. Base de préparation actualisée : 33a99f1. L’ancienne session PRO87 reste active côté hôte, sans livraison finale ni résultat à son dernier appel d’écriture ; ses deux constats HTML/CSV ont été corrigés dans PRO101. Ne les redéclare pas comme bugs actuels. PRO110 a aussi renforcé les contrôles des silhouettes SVG et des inventaires imbriqués : ne redéclare pas ces corrections comme manquantes.

Objectif : proposer au maximum trois régressions utiles manquantes pour l’export autonome des comparaisons historiques. Inspecte seulement les fichiers listés ci-dessous. Aucun changement de fichier, aucune commande terminal, aucun sous-agent, aucun réseau hors fonctionnement normal xAI, aucun solveur, aucun accès aux secrets, configurations personnelles ou projets utilisateur.

Fichiers autorisés :
- src/oxypanel/project_comparison_package.py
- src/oxypanel/project_comparison.py
- src/oxypanel/review_package.py
- tests/test_project_comparison_package.py
- tests/test_comparison_presentation.py
- tests/test_project_comparison.py

Risques : interruption, paquet déplacé sans sources, données tronquées, chemins externes, sélection obsolète, étude non convergée. Réutilise les fixtures existantes. Distingue un défaut lu dans le code d’un défaut reproduit ; aucun test n’est exécuté par toi dans cette mission.

Lis les fichiers utiles puis livre dans ta réponse finale : constat précis avec fichier/fonction, preuve dans le code, test pytest proposé prêt à intégrer si pertinent, et critère d’acceptation. Maximum trois propositions, aucune répétition des tests existants. Si aucun défaut ou manque utile n’est trouvé, dis-le. Pas de simple introduction annonçant une revue future : effectue la revue et livre sa conclusion dans ce passage, au maximum huit tours.
