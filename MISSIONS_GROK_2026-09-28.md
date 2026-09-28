# Missions Grok — état vérifié du 28 septembre 2026

Référence : [bilan actuel](docs/implementation/BILAN_APP_2026-09-28.md), code examiné `34b615e`, branche `codex/professional-workbench`. Liste préparée, **aucune mission lancée**. Le développement autonome reste en pause. Mac exclu.

Ne pas reprendre aveuglément G0–G8 : plusieurs tâches ont avancé. Les tests de sélection modifiée, l’échappement HTML du panneau, le refus du lien extérieur et les deux pannes simulées sont présents et viennent d’être testés. Les séances natives G2/G3 sont partielles ; G4 n’est pas installé ; G5 est une proposition à revoir ; G7 et G8 ne ferment pas les dépendances matérielles ou métier.

## Mode de travail économique

Grok 4.7 prévu pour toutes les missions. « Faible / moyen / élevé » désigne le niveau de difficulté demandé, pas un paramètre CLI d’effort confirmé. Une mission à la fois ; lire les symboles utiles, pas tout le dépôt. Trois sorties attendues : changement ou constat, preuve, limites. Fournir uniquement la fiche choisie et ses fichiers. Aucun recours à Astra prévu ; une escalade doit reposer sur un cas réduit et deux tentatives sans progrès.

Avant toute exécution, lire l’état Git et préserver les changements concurrents. Ne pas déclarer réussi un test natif remplacé par une simulation. Ne pas relancer de solveur pour un contrôle qui utilise déjà un résultat complet. Ne pas transmettre du code par une autre voie pour contourner un refus d’autorisation ; le consentement requis pour le lancement PRO109 n’est pas réputé fourni par cette liste.

| Priorité | ID | Mission | Niveau | Limite initiale |
|---|---|---|---|---|
| P0 | R1 | Aligner l’installation avec les correctifs du dépôt | Moyen | Une construction et une installation vérifiées |
| P0 | R2 | Terminer le parcours natif jusqu’à l’export relu | Moyen | Un projet Plein et un motif décoratif |
| P0 | R3 | Vérifier une annulation effective et la reprise | Moyen | Un essai contrôlé, sans campagne longue |
| P0 | R4 | Reproduire puis corriger si nécessaire les sondes 3D | Moyen | Un résultat existant, puis un second cas de contrôle |
| P1 | R5 | Finir accessibilité et lisibilité des écrans | Moyen | Un écran par livraison |
| P1 | R6 | Revoir le protocole mécanique suivant | Élevé | Note et préparation seulement, aucun solveur |
| P1 | R7 | Compléter le corpus de motifs réellement représentatifs | Moyen | 5–10 motifs documentés |
| P2 | R8 | Vérifier distribution, second Linux et SSH | Moyen | Une vraie cible, aucun service public |
| P2 | R9 | Rassembler les données atelier et de qualification | Faible pour la collecte | Données sourcées, revue humaine nécessaire |

## R1 — nouvelle version installée

**Dépendance :** aucune ; les vérifications ciblées du bilan sont disponibles.

Entrées : scripts de construction/installation, `desktop/src/Plate3D.tsx`, `desktop/src/workbench.css`, `src/oxypanel/project_comparison_package.py`, manifestes de version. Le release courant est `release-a815ed6fceb140f7`.

Construire le code courant, installer avec le mécanisme versionné existant, puis lancer le diagnostic hors du checkout. Vérifier l’identité réellement exécutée et le comportement d’export sur une copie de projet. Préserver les projets et le release précédent.

**Acceptation :** la nouvelle application contient la vue agrandie et le correctif d’export ; empreintes vérifiées, version précédente récupérable, ancien paquet compatible toujours lisible. Enregistrer identifiant du release et commit source. Ne pas confondre des tests ajoutés avec un changement de comportement du worker.

## R2 — export natif complet

**Dépendance :** R1 et contrôle natif réellement disponible.

Entrées : compte rendu G2, galerie, actions de projet et export. Reprendre un projet de test, pas un original métier. Choisir un motif sans sélecteur de fichier, régler/analyser, utiliser un résultat compatible existant, exporter dans un dossier choisi, inspecter le paquet, fermer et rouvrir.

Vérifier aussi l’erreur de proportions du SVG : cause compréhensible et action corrective explicite, sans déformation silencieuse. Distinguer le choix de motif intégré du sélecteur normal de destination d’un export.

**Acceptation :** dossier réellement créé depuis Tauri, inspection `verified`, données reliées au projet, réglages conservés après réouverture. Le blocage du sélecteur doit être décrit avec reproduction ; un appel direct au worker ne clôt pas la recette native.

## R3 — annulation et résultat antérieur

**Dépendance :** R1 ; le test simulé existant reste utile.

Entrées : G2, note G6 annulation, `tests/test_projects.py`, gestion des commandes Tauri/worker. Le clic de G2 est arrivé après la fin : ne pas le présenter comme un bug déjà prouvé.

Préparer une opération assez longue pour observer le passage en cours, puis annuler pendant son exécution. Employer un cas borné ou un mécanisme de test contrôlé ; ne pas augmenter arbitrairement le coût mécanique. Vérifier fin du processus/conteneur concerné, statut `cancelled`, historique, résultat précédent et relancement distinct.

**Acceptation :** annulation réellement enregistrée ; aucune ancienne sortie récupérée comme nouveau résultat ; ancien résultat complet toujours consultable ; interface disponible après l’arrêt. Conserver la preuve de l’ordre temporel des événements.

## R4 — sonde et coupe 3D

**Dépendance :** R1 et rendu fonctionnel.

Entrées : `desktop/src/Plate3D.tsx`, géométrie/picking, tests de coupe, G3. Les valeurs de masse/poids/contrainte sont déjà concordantes sur Plein ; le problème restant est la sonde sans valeur lors de la séance.

Reproduire un clic sur un point de métal visible connu, en ×1 puis amplifié, avant/après coupe, avec plusieurs orientations. Vérifier la conversion écran/maillage et le filtrage des faces cachées. Corriger seulement après reproduction ; ajouter une régression ciblée.

**Acceptation :** la sonde indique position et valeur cohérentes avec la surface visible et le résultat choisi. Vide et face supprimée donnent un message correct. Consigner le moteur de rendu lorsqu’il est accessible ; ne pas déduire un GPU matériel d’un simple état `rendered`.

## R5 — accessibilité et finition visuelle

**Dépendance :** R1 ; commencer par les écrans Bibliothèque, Atelier, Résultats.

Entrées : direction atelier, comptes rendus G3/G4, captures à dimensions identiques. L’amélioration de G4 ne constitue pas un audit de toute l’interface.

Tester navigation clavier, raccourci de changement d’onglet, focus, zoom texte réellement mesuré à 200 %, et lecteur d’écran si disponible. À faible hauteur, garder aperçu et échelle lisibles sans cacher la commande principale. Traiter un seul écran par livraison avec avant/après.

**Acceptation :** tâches faisables au clavier, pas de contenu essentiel coupé, unités et limites visibles, preuves natives sur la version installée. Impeccable était absent lors de G4 : vérifier sa disponibilité avant de prétendre l’utiliser ; nommer toute méthode de remplacement.

## R6 — révision scientifique de G5

**Dépendance :** rapports PRO118/119 et note G5 existante.

Corriger d’abord l’identité du solveur : les essais concernés sont CalculiX. Revoir l’hypothèse causale et l’interprétation de chaque résultat possible : un raffinement laissant plus de 1 % d’écart ne permet pas d’exclure la sensibilité à cette direction de maillage. Ne pas additionner/soustraire les écarts de protocoles différents.

Établir le nombre exact d’éléments, la conservation des positions communes, l’intérêt discriminant de l’essai et son coût. Comparer la proposition de 90 minutes aux alternatives plus courtes, sans choisir un cas artificiellement facile pour obtenir un seuil favorable. Produire un protocole borné avant toute exécution.

**Acceptation :** note cohérente avec les métadonnées, seuils préalables, une seule variation isolée, interprétation prudente de succès/échec. **Aucun solveur dans R6.** Grandes rotations/plasticité combinées, fatigue et qualification réelle demeurent distinctes.

## R7 — motifs et benchmark opérateur

G8 a analysé huit motifs internes ; cela ne remplace pas 5–10 dessins réels ni une mesure du travail humain. Réunir des motifs représentatifs avec origine, droits et caractéristiques. Ne pas attribuer « best-seller » sans source.

Comparer import, détails perdus, nettoyage, analyse et DXF sur le même corpus ; mesurer séparément temps machine et temps opérateur. Les exemples doivent se choisir dans la galerie sans ouvrir une boîte d’import. Un connecteur d’images reste optionnel et dépend d’un accès disponible.

**Acceptation :** corpus documenté, attentes par cas, essais reproductibles et défauts résiduels. Les licences et données absentes restent explicites.

## R8 — distribution Linux et transport

**Dépendances externes :** second ordinateur, cible SSH configurée, décision de signature, état du compte GitHub.

Reprendre G7 sur un poste réellement distinct avec la version R1 : installation, diagnostic, projet copié, réouverture et retour de version. Tester coupure/récupération SSH seulement sur une cible autorisée. Clarifier la signature et les dépendances de distribution.

**Acceptation :** identité et empreintes vérifiées sur l’autre poste, retour possible, résultats associés au bon projet. Vérifier l’état CI avant une relance ; un ancien refus de facturation n’est ni un succès ni une preuve de l’état actuel. Pas de Mac ni de service public ajouté.

## R9 — données atelier et qualification

Les dix rubriques provisoires de G8 ne sont pas des règles métier validées. Recueillir nuance/fiches matière, épaisseurs, ponts et évidements minimaux, bordures, convention DXF, tolérances, finition, quantités et manutention, avec source/date/responsable.

Avec l’ingénieur : cadre, fixations, charges, combinaisons, critères, domaine d’usage et prototypes d’essai. Préparer les fiches de mesure ; ne pas transformer les paramètres génériques en propriétés Corten qualifiées.

**Acceptation :** dossier traçable distinguant confirmé, provisoire et manquant ; validation humaine des choix physiques. Les informations manquantes ne se remplacent pas par un effort IA supérieur.

## Ordre pratique

R1 → R2 → R3 → R4. Puis R5, R6 et R7 par petites livraisons. R8/R9 avancent dès que leurs données et machines sont disponibles. Ne pas envoyer toute cette liste à Grok d’un coup. Chaque livraison indique fichiers touchés, tests réellement exécutés, preuve et limite ; interrompre proprement une mission bloquée sans inventer sa réussite.
