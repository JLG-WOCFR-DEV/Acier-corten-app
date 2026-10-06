# Missions Grok après la pause — 27 septembre 2026

L’utilisateur demande une pause après PRO119. **Ce document est une file de missions à reprendre, pas un lancement.** Mac exclu. Ne pas envoyer toute la roadmap à chaque appel : transmettre une mission et ses seuls fichiers utiles.

## État de départ à contrôler

- Branche `codex/professional-workbench`. Lire `git status` et `ETAT_LIVRAISON.md` avant toute modification. Les empreintes et résultats actuels font foi.
- Installation : `release-a815ed6fceb140f7`, frontend PRO106. Les diagnostics PRO113–119 n’ont pas changé cette installation.
- PRO118 : calcul complet, mais écart résiduel de 1,635 % en raffinant l’épaisseur ; convergence insuffisante. PRO119 analyse ces sorties sans solveur. Ne pas transformer la réussite d’un parseur, d’un bilan ou d’un autre raffinement en réussite de ce critère.
- Les deux fonctions ajoutées dans `tests/test_project_comparison_package.py` (trois cas) et le journal non suivi `docs/verification/pro87-grok-tests/python-tests.log` sont apparus pendant la session historique. Ils restent **hors des commits de PRO119**, à relire avant intégration. Le journal indique 34 réussites et un test ignoré ; ce n’est pas une nouvelle exécution de validation par Codex.
- Au dernier contrôle hôte, les processus Grok 694512 et Ghostty 694473 étaient présents. Leur présence n’est pas une preuve de progression ou de livraison finale. Vérifier l’état réel avant toute nouvelle session ; ne pas lancer deux missions concurrentes dans le même arbre.
- Le lancement PRO109 a été refusé par le contrôle automatique : autorisation explicite de transmission à Grok/xAI des six fichiers encore attendue. Aucune relance ou autre voie de transmission ne contourne ce refus.

## Réglage économique

Modèle prévu : **Grok 4.7** pour les missions ci-dessous. Les niveaux faible/moyen/élevé sont des consignes de complexité ; aucun paramètre CLI d’effort n’est supposé disponible. Limiter les tours et les fichiers, puis demander une livraison concrète. Ne pas relancer en boucle une mission muette ou bloquée.

Astra n’est pas prévu. Une divergence mécanique persistante doit d’abord être réduite et documentée ; une revue Sol high peut ensuite être utile, Astra seulement si le problème transversal demeure. Les validations physiques requièrent des données et un ingénieur, quel que soit le modèle.

| Ordre | Mission | Niveau demandé | Budget initial |
|---|---|---|---|
| G0 | Revoir les tests déjà proposés par la session historique | Faible | 6 tours, aucun solveur |
| G1 | Compléter la revue des exports autonomes | Moyen | 8 tours, trois propositions maximum |
| G2 | Exécuter la recette native Linux | Moyen | Un parcours et un compte rendu ; arrêt sur blocage d’environnement |
| G3 | Vérifier la 3D et l’accessibilité réelle | Moyen | Une session ciblée ; réutiliser les résultats existants |
| G4 | Améliorer les écrans à partir d’observations | Moyen | Un écran par livraison |
| G5 | Préparer la décision mécanique suivante | Élevé | 10 tours, zéro solveur dans cette mission |
| G6 | Vérifier interruptions, récupération et projets | Moyen | Une famille de panne par livraison |
| G7 | Préparer la distribution Linux et la CI | Moyen | Un paquet et une recette ; dépendances externes signalées |
| G8 | Compléter le corpus et le dossier atelier | Moyen | Un petit corpus documenté ; données métier requises |

## G0 — revue des changements en attente

**Objectif :** décider si les trois cas ajoutés apportent une protection utile sans répéter PRO101.

Entrées : diff de `tests/test_project_comparison_package.py`, `tests/test_comparison_presentation.py`, implémentation des exports concernée, `docs/implementation/PRO101_COMPARISON_PRESENTATION.md` et PRO110.

Vérifier le scénario où une sélection change pendant l’export, l’état `INCOMPLETE`, le refus de réutiliser le dossier, et les manipulations HTML/CSV avec manifeste recalculé. Distinguer une régression nouvelle d’un doublon. Préserver tout changement concurrent. Exécuter les tests ciblés retenus, sans campagne mécanique.

**Livraison :** verdict par cas (garder, ajuster, doublon), preuve des tests et commit limité si utile. Aucun défaut produit déclaré sans reproduction. Ne pas présenter les trois cas comme trois bugs corrigés.

## G1 — revue des exports

Reprendre `GROK_REVIEW_PRO109.md` après autorisation requise et G0. Six fichiers maximum, lecture seule, trois propositions de tests au plus. Les corrections HTML/CSV PRO101 et SVG/inventaires PRO110 sont déjà présentes.

Examiner paquet déplacé sans sources, données tronquées, chemins externes, sélection obsolète et étude non convergée. Une proposition doit inclure fichier/fonction, comportement problématique, fixture et assertion attendue. Une revue sans manque utile est un résultat acceptable.

**Livraison :** tests proposés ou conclusion motivée ; pas d’édition, pas de solveur, pas de commit de résultat prétendument testé par Grok dans cette mission de lecture.

## G2 — parcours natif Linux de bout en bout

Entrées : `desktop/src/MotifGallery.tsx`, `desktop/src/main.tsx`, contrat worker et installation actuelle. Identifier les méthodes utiles avant de charger les fichiers volumineux.

Parcours : bibliothèque → choisir un motif intégré sans sélecteur de fichier → créer un projet → changer dimensions/épaisseur → analyser → lancer explicitement un calcul compatible → consulter les résultats → exporter → fermer et rouvrir. Vérifier aussi une erreur et une annulation.

**Acceptation :** preuve datée de chaque étape dans Tauri installé, résultat relié au bon projet, messages cohérents, aucune perte de réglage. Un navigateur ou une invocation directe du worker ne prouve pas le parcours natif. Si l’interaction native manque, documenter le blocage et fournir une fiche de recette humaine, sans contourner les restrictions de contrôle du poste.

## G3 — rendu 3D et accessibilité

Dépendance : G2 ou accès natif effectif. Réutiliser une étude complète connue pour éviter un nouveau calcul.

Vérifier WebGL/GPU réel, épaisseur, masse/poids, unités, déformée ×1/amplifiée, couleurs de résultats, coupes et sondes après coupe. Vérifier le mode sans WebGL, le clavier, le lecteur d’écran et le zoom texte réel à 200 %.

**Acceptation :** les sondes pointent vers les données visibles ; valeurs et légendes correspondent au calcul sélectionné ; les actions indisponibles sont expliquées. Aucun pli permanent qualifié ni prédiction de fatigue ajouté sur la base des diagnostics actuels. Un raccourci zoom sans changement observé ne vaut pas test à 200 %.

## G4 — qualité visuelle

Entrées : captures des écrans effectivement utilisés dans G2/G3 et `docs/product/DIRECTION_ATELIER.md`. Utiliser Impeccable si le skill est réellement disponible ; sinon signaler cette indisponibilité et nommer la méthode utilisée.

Priorités : hiérarchie des actions, aperçu central, densité des réglages, lisibilité des résultats, états d’erreur et responsive. Traiter un écran à la fois, conserver avant/après et tester les interactions affectées. Ne pas changer la configuration du bureau ou le thème système pour masquer un problème produit.

**Acceptation :** amélioration visible sur captures comparables, clavier utilisable, aucun masquage des unités, charges, appuis ou limites du modèle.

## G5 — décision mécanique avant un autre calcul coûteux

Entrées : rapports PRO115–119, protocoles et résumés légers ; consulter les champs bruts seulement pour une question précise. Le refus PRO118 porte sur de nombreuses positions intérieures, et pas seulement sur des maxima aux appuis. PRO119 retrouve les volumes exacts et montre une différence centrale presque constante dans l’épaisseur.

Distinguer sensibilité spatiale, temporelle, appuis idéaux et comparaison à une référence indépendante. Proposer **un seul prochain essai discriminant**, avec hypothèse, entrée changée, coût estimé, budget maximal, seuils préalables et interprétation d’un échec. Ne pas simplement augmenter tous les maillages. Ne pas soustraire les écarts des différents diagnostics. Les contraintes/PEEQ maximales à des points différents ne constituent pas une comparaison point à point.

**Livraison :** note de décision et protocole révisable, aucun solveur lancé dans cette mission. Les grandes rotations combinées à la plasticité et la qualification d’un montage réel restent séparées.

## G6 — fiabilité du travail sauvegardé

Entrées : sauvegarde/restauration, variantes, export et récupération de version. Tester une interruption à la fois : export, calcul annulé, fermeture/réouverture ou mise à jour interrompue.

**Acceptation :** originaux récupérables, résultats périmés identifiés, fichiers incomplets refusés, pas de remplacement silencieux d’un résultat. Une simulation de panne doit être distinguée d’un essai natif. Conserver la preuve minimale utile, sans reprendre toute la campagne.

## G7 — distribution Linux

Préparer une recette sur un second poste réellement distinct, avec installation, diagnostic, ouverture de projet et retour à la version précédente. Documenter signature, versions et dépendances. Pour SSH, il faut une vraie cible configurée et un essai de coupure/reprise.

**Dépendances externes :** accès au second poste, cible SSH, méthode de signature, et résolution du paiement/plafond GitHub. La CI distante a été refusée avant les tests ; ne pas relancer sans changement du compte et ne pas présenter les tests locaux comme une réussite distante.

**Livraison :** paquet traçable, fiche de recette et résultats réels disponibles. Pas de Mac.

## G8 — corpus et atelier

Collecter 5–10 motifs métier avec provenance ; comparer import, nettoyage, défauts géométriques et temps opérateur sur les mêmes cas. Les motifs intégrés ne sont pas qualifiés de « best-sellers » sans sources. Préserver licences et provenance des images.

Renseigner matière, épaisseur, quantités, règles et sources dans le profil atelier existant. Les charges, cadres, fixations, seuils de résistance et essais nécessitent des données métier et un ingénieur. Un fournisseur d’images se compare sur un corpus fixé ; l’absence de clé ne bloque pas l’import local.

**Livraison :** corpus documenté, bilan opérateur, dossier de revue cohérent et liste explicite des données manquantes. Aucune qualification physique automatique.

## Format de livraison demandé à Grok

Pour chaque mission : identifiant, fichiers réellement lus/modifiés, constat et preuve, tests exécutés et sortie synthétique, limites, commit éventuel et prochaine dépendance. Les fichiers complets et journaux restent en artefacts ; les réponses sont courtes. À la reprise, commencer par G0, puis G1 si autorisé et G2 dès que l’accès natif existe.
