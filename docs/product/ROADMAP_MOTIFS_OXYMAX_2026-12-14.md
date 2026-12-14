# Du motif au panneau Corten prêt à chiffrer

Proposition du 14 décembre 2026 · Référence du dépôt `d8ead50` · Première application aux brise-vue

**Premier objectif** — Partir d’une illustration de bambou, protéger les feuilles, corriger une attache, vérifier ce qu’un voisin voit à travers le panneau et produire une demande de devis Oxymax dont chaque réserve est explicite. Refaire le parcours sur les ramures et le treillis sans écrire de script spécifique au motif.

**Mesure principale** — Temps médian entre le brief et le premier dossier relu qui respecte les critères du projet, avec le nombre de réussites sur l’ensemble des tentatives. Compter l’attente, les reprises humaines et les abandons. Chronométrer le parcours actuel avant toute refonte. Les seuils de recette ci-dessous sont des propositions produit.

## Pourquoi commencer par les retouches

- Dans le [test du gabarit bambou](../../benchmarks/claustras-oxymax/raster/bambou-gabarit-2026-12-02/README.md), une retouche IA fait passer les constats de 65 à 63, mais le métal manquant dans la réserve ciblée augmente de 98,6 à 714,1 mm². L’application a ensuite rétabli le cadre et les réserves par construction géométrique. Étendre cette méthode aux raccords.
- Sur la même série, le dernier renfort inférieur central conserve les feuilles et fait passer la flèche simulée de 1,967 à 1,875 mm sur le maillage fin. Sept alertes de métal fin persistent et un avertissement de porte-à-faux apparaît. Ce résultat porte sur un carré de 400 mm posé à plat sous son poids. Le panneau de jardin doit être étudié dans sa propre pose.
- Le [pilote](../../benchmarks/claustras-oxymax/README.md) contient aussi 63 propositions paramétriques dont les DXF sont relus avec succès, toutes avec une alerte d’ajour. Le premier gain est de repérer une cible contradictoire avant de solliciter l’IA.

## Ce que l’utilisateur doit voir

Une grande vue du dessin, un sélecteur **Original / Tracé / Corrigé**, un volet de droite centré sur la décision en cours et un bouton pour l’action suivante. Au clic sur un défaut, zoom commun aux vues, cote en millimètres, règle, source et correction proposée. Montrer le métal ajouté et retiré avec couleurs, hachures et libellés. Dans la vue 3D, basculer entre **Corten**, **Vis-à-vis**, **Déplacement** et **Contraintes** sans perdre la caméra.

Conserver les [six critères techniques](../../src/oxypanel/verdict.py) et les regrouper avec les preuves complémentaires dans une fiche de décision. Aucun score moyen ne peut masquer un blocage.

| Question | Ce qui permet de conclure | Si la preuve manque |
|---|---|---|
| Le dessin est-il fidèle ? | Comparaison au tracé de référence, zones protégées intactes et choix de l’auteur | À revoir par l’auteur |
| Remplit-il son usage ? | Objectifs du brief mesurés dans les zones et vues choisies | Usage non évalué |
| Que reste-t-il à régler pour la découpe ? | Géométrie, seuils sourcés, contrôles du DXF relu et exceptions listées | Règles à confirmer ou défaut à corriger |
| Comment se comporte-t-il en pose ? | Montage, charges, résultats et limites de validité par grandeur | Calcul absent, périmé ou indéterminé |
| Qu’a accepté Oxymax ? | Retour daté pour la référence, la quantité et la révision concernées | Devis à demander ou réponse attendue |

## Ordre de réalisation

### P0 · 1 — Vérifier le brief et préparer le pilote Oxymax

Réutiliser les [formats Europe et États-Unis](../../desktop/src/panelFormats.ts), le profil atelier, le stock et le dossier existants. Saisir l’usage, le format fini, les marges, la matière envisagée, le montage et les parties à préserver. Exposer les incompatibilités avant génération. Pour une cible de 30 % de métal ± 5 points, le panneau restera ouvert à au moins 65 %. Si le repère d’ajour actif est de 50 %, demander un arbitrage et indiquer son statut provisoire.

Oxymax cite les [claustras, brise-vue et aciers Corten](https://www.oxymax.fr/clients/agenceur-mobilier-urbain-decoration/) et décrit son [parc laser](https://www.oxymax.fr/nos-services/decoupe-laser/). Séparer capacité machine, disponibilité de la tôle et accord sur le dessin. Conserver la provenance des [données publiques](../../src/oxypanel/data/oxymax_public.json).

Préparer en parallèle un coupon avec des ponts, fentes, rayons, pointes et densités gradués, plus un extrait de bambou à taille réelle. Demander nuance, épaisseurs, format utile, tolérances, perçages, amorçage, calques DXF et responsable de la compensation. Faire relire le plan d’essai avant découpe. L’atelier peut répondre pendant le développement.

**Recette** — Le brief contradictoire est expliqué. Sans réponse fournisseur, la demande de devis reste possible et les inconnues figurent dans le PDF. Un changement de dessin ne transfère aucun accord à la nouvelle révision.

### P0 · 2 — Corriger une liaison en protégeant les feuilles

Ajouter deux outils distincts à l’éditeur existant. **Protéger le dessin** fige le contour, vides compris. **Réserver du métal** impose du plein, par exemple sous une fixation. Détecter un conflit entre les deux. Distinguer une pointe libre, un col porteur et une fente intérieure. Afficher la section mesurée ou « largeur indéterminée ».

Pour chaque zone autorisée, proposer un congé, un pont court ou la fermeture d’une fente. Présenter l’original à côté des variantes. Comparer le défaut ciblé, les nouvelles alertes, la surface modifiée, la masse et la longueur de coupe. Conserver l’original si aucune proposition ne convient. Toute application est réversible.

**Recette** — Rejouer le raccord central du bambou dans l’app. Sur les SVG relus, vérifier la différence symétrique hors masque et sur les feuilles protégées à la tolérance numérique du banc. Rejeter toute retouche qui aggrave le défaut ciblé. Signaler les nouvelles alertes et contrôler le DXF après export. Annuler doit restituer la géométrie initiale.

### P1 · 3 — Mesurer l’intimité et composer plusieurs panneaux

Commencer par une carte d’occultation par bande de hauteur et par zone. Ajouter ensuite des points d’observation cotés de part et d’autre du panneau, assis ou debout. Projeter des rayons vers une cible définie, fenêtre ou terrasse, et afficher la fraction visible de cette cible. Inclure les intervalles entre panneaux, les poteaux et les vues qui contournent le cadre. Afficher séparément le taux de métal et la visibilité géométrique.

Composer un panorama sur plusieurs panneaux avec joints et marges fixes. Adapter les motifs par recadrage ou répétition et revérifier les attaches de chaque pièce. Préserver les cotes fonctionnelles lors du passage de 900 × 1 800 mm à 36 × 72 pouces.

**Recette** — Deux panneaux de même ajour total, dont un seul a une ouverture à hauteur des yeux, donnent des visibilités distinctes. Vérifier aussi un panneau plein, une ouverture connue et un joint traversant la ligne de vue. Contrôler chaque pièce puis l’ensemble posé.

### P1 · 4 — Comparer les solutions mécaniques à taille réelle

À partir du même dessin, comparer d’abord poteaux latéraux seuls et poteaux avec traverse médiane. Puis faire varier l’épaisseur à montage constant. Présenter séparément poids propre en manutention, poids propre en pose et pression normale. Conserver 600 Pa comme scénario de comparaison du banc, sans en faire la charge d’un site réel.

Afficher les appuis réellement modélisés, les forces, la position du maximum et l’échelle réelle. Séparer déplacement hors plan, déplacement total et contrainte. Distinguer estimation rapide, calcul par éléments finis et mesure. Si un montage n’est disponible qu’en estimation, l’indiquer avant la comparaison. N’inférer ni résistance d’une flèche convergée ni absence de pli permanent d’une décharge élastique.

**Recette** — Recalculer les deux formats à 4 et 5 mm, avec et sans traverse, si le modèle représente ces appuis. Sinon signaler les cas non couverts. Vérifier l’équilibre, la sensibilité au maillage et la validité par grandeur. Toute modification pertinente périme le résultat correspondant. Comparer ensuite au prototype selon un [protocole fixé avant essai](../qualification/DONNEES_A_OBTENIR.md).

### P1 · 5 — Faire de l’IA un outil d’illustration contrôlable

Garder ChatGPT Image pour les silhouettes et les variantes de composition. Fournir un gabarit et un masque à la bonne résolution. Réinsérer les contours vectoriels d’origine hors zone avant contrôle. Laisser les cotes, réserves et raccords exacts au moteur. Archiver le brief, la réponse d’origine, les paramètres de tracé et les retouches.

**Recette** — Reprendre le [banc des cinq motifs](../../benchmarks/claustras-oxymax/raster/README.md) avec trois tirages par motif. Comparer sur les mêmes entrées la correction géométrique seule, puis les reprises ChatGPT Image et ComfyUI sur les échecs. Deux tours maximum. Conserver l’hybride uniquement si le temps médian de reprise, attente comprise, baisse d’au moins 25 % à réussite au moins égale et sans altération des zones protégées. Faire également juger les silhouettes à l’aveugle par l’auteur.

### P2 · 6 — Boucler le devis et élargir les usages

Regrouper dans la demande de devis existante le DXF nominal relu, la planche cotée, les quantités, le sens de pose, la version, les questions ouvertes et un aperçu Corten. Comparer masse, longueur de coupe, nombre de contours et format consommé avant de disposer de prix. Rattacher le retour atelier au bon dessin. Enregistrer largeur effective des cols, rayons, voile avant et après découpe, écarts de montage et mesures sous charge. Ne généraliser les règles qu’au domaine éprouvé.

**Recette** — Relire une archive déplacée et retrouver la révision depuis le retour atelier. Comparer l’éprouvette puis un panneau complet aux critères convenus. Conserver « à confirmer » en l’absence de preuve. Un coupon seul ne valide pas le voile d’un grand panneau.

Réutiliser ensuite le même éditeur avec des critères propres à chaque usage.

| Usage | Contrôle spécifique à ajouter |
|---|---|
| Décor mural ou fresque | Continuité du dessin aux joints, écart au mur, ombres et points d’accroche |
| Enseigne ou numéro de maison | Lisibilité à distance, maintien des centres de lettres, contraste en rétroéclairage |
| Habillage de bac ou de mobilier | Zones de pliage, retours, dégagement des fixations et continuité entre faces |

## Exécution et première livraison

Suivre le [plan NHS](../architecture/NHS_MIGRATION_PLAN.md). Le transport Rust est extrait. La prochaine étape technique consiste à typer les réponses du moteur dans `acier-contracts` et à vérifier le corpus réel. Conserver les règles de géométrie et les verdicts dans le moteur Python partagé. Comparer les mêmes projets dans Tauri et la future interface GPUI/wgpu avant bascule.

**Première démonstration** — Ouvrir le bambou, détecter un brief contradictoire, protéger les feuilles, corriger le pied central, comparer les alertes et rouvrir le dossier de devis. Tester en thème clair et sombre, à 100 % et 200 %, au clavier, avec les mesures lisibles sans dépendre de la couleur. Rejouer un cas sans solution et vérifier qu’aucune correction silencieuse n’est appliquée.
