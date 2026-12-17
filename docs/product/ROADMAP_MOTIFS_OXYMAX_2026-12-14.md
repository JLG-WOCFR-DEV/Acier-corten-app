# Du motif au panneau Corten prêt à chiffrer

Proposition du 14 décembre 2026 · Référence du dépôt `d8ead50` · Première application aux brise-vue

**Mise à jour du 16 décembre 2026** — La plupart des outils prévus en P0 et P1 sont livrés. [État de chaque étape](#état-au-16-décembre-2026) · [Suite en cinq lots](#suite-proposée). Le texte d’origine est conservé entre les deux.

**Premier objectif** — Partir d’une illustration de bambou, protéger les feuilles, corriger une attache, vérifier ce qu’un voisin voit à travers le panneau et produire une demande de devis Oxymax dont chaque réserve est explicite. Refaire le parcours sur les ramures et le treillis sans écrire de script spécifique au motif.

**Mesure principale** — Temps médian entre le brief et le premier dossier relu qui respecte les critères du projet, avec le nombre de réussites sur l’ensemble des tentatives. Compter l’attente, les reprises humaines et les abandons. Chronométrer le parcours actuel avant toute refonte. Les seuils de recette ci-dessous sont des propositions produit.

## État au 16 décembre 2026

Vérifié dans le code de la branche `codex/professional-workbench`. « Livré » signifie codé et testé. Aucune recette complète dans l’application installée n’est enregistrée pour ces étapes.

| Étape | Livré | Manque constaté |
|---|---|---|
| P0 · 1 Brief | Contradiction entre métal visé et ajour maximal expliquée avant génération (`fbb53c4`) | Aucun générateur de coupon d’essai. Demande à Oxymax préparée, aucune réponse enregistrée |
| P0 · 2 Liaison protégée | Congé, pont ou comblement avec zones protégées et variantes (`fbb53c4`), recherche automatique avec calcul (`abec387`, `4b7c9a7`) | La recherche automatique n’offre pas de protéger des zones. La mention « largeur indéterminée » n’est pas affichée |
| P1 · 3 Intimité | Occultation par bande de hauteur, lignes de vue, intervalles et poteaux (`ebca096`) | La mesure n’est pas enregistrée. Pas de répétition d’un dessin importé ni de passage de 900 × 1 800 mm à 36 × 72 pouces |
| P1 · 4 Montages | Comparateur d’épaisseurs et de montages (`ec59d27`) | Poteaux et traverses en estimation rapide seulement. Le calcul par éléments finis ne connaît que le pourtour ou le bas encastré |
| P1 · 5 IA contrôlable | Réinsertion vectorielle hors masque et archive (`c65c5f2`), [banc rejoué](../../benchmarks/claustras-oxymax/raster/reinsertion-vectorielle-2026-12-15/bilan.md) | Gain de 25 % non démontré. Jugement à l’aveugle non fait |
| P2 · 6 Devis | Demande de devis, quantités, format consommé, envoi déclaré | Aucun moyen d’enregistrer la réponse d’Oxymax |
| Fiche de décision | Cinq questions, sans score moyen (`bd43587`) | Deux questions sur cinq ne peuvent jamais passer au vert (voir lot 2) |

**Ce que le banc a appris.** Sur les [six dessins restés en échec](../../benchmarks/claustras-oxymax/raster/recherche-renforts-2026-12-16/README.md#les-six-dessins-en-échec-du-comparatif-hybride), la recherche de renforts en fait accepter cinq depuis la fermeture des cols, contre un pour ChatGPT Image et trois pour ComfyUI. Ordre conseillé dans l’application : correction automatique, recherche de renforts, puis retouche IA seulement pour changer la composition.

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

## Suite proposée

Ajoutée le 16 décembre 2026. Les lots sont classés par utilité pour un premier panneau réel. Les seuils de recette sont des propositions produit.

### Lot 1 — Rendre la recherche de renforts utilisable sur un vrai panneau

C’est la priorité : la recherche n’a été validée que sur des carrés de 400 mm.

| Tâche | Constat | Recette |
|---|---|---|
| **1.1 Adapter la maille au format** · *fait le 16 décembre* | Sur `atelier-ramures` (900 × 1 800 mm), avec les réglages par défaut, la recherche s’arrête dès le calcul de référence : 204 790 triangles pour une limite de 200 000. Demander 15 mm au lieu de 6 mm donne 818 565 triangles. La cause reste à trouver | Ramures, bambou et treillis du catalogue en 900 × 1 800 mm aboutissent à une proposition. Si le budget de triangles est dépassé, l’écran l’annonce avant le lancement. Les résultats du banc de 400 mm restent identiques. **Fait :** maillage du modèle simplifié à 0,01 mm, mailles comptées par Gmsh et plafonnées par la mémoire du cas, annoncées avant le calcul. Ramures : 0,576 → 0,199 mm en 5 min 27 s. Bambou et treillis s’arrêtent sur un message explicite ([bilan](../../benchmarks/claustras-oxymax/raster/recherche-renforts-2026-12-16/README.md#format-réel-900--1800-mm)) |
| **1.2 Fermer les cols d’ouverture** · *fait le 16 décembre* | `CUTOUT_NECK` est le seul constat restant sur les deux bambous refusés. Un pont de 10 mm en travers du col le lève dans les trois cas essayés, pour 44 à 65 mm² chacun, flèche non recalculée | 02-bambou et 03-bambou passent sans constat et sous leur limite de flèche. **Fait :** pont posé sur la plus courte traversée du col. 02-bambou devient conforme ; 03-bambou reste refusé pour sa densité de 64,9 m/m². Les tours de correction qui ne lèvent aucun constat sont annulés |
| **1.3 Protéger les feuilles** · *fait le 16 décembre* | Le moteur accepte des zones protégées, mais l’écran de recherche ne les propose pas. Le décalage global modifie donc tous les contours | Choisir les zones dans l’écran. Le décalage les contourne au lieu d’être refusé. Différence nulle dans les zones sur le SVG relu. **Fait :** zones tracées sur l’aperçu du panneau ou saisies, partagées avec le renfort de raccord. Décalages, congés et épaississements contournent les zones ; un pont qui les traverse ou un comblement qui les touche est écarté. Différence nulle dans les zones vérifiée sur la géométrie de la révision appliquée, pas encore sur un SVG relu dans l’application installée |
| **1.4 Limiter l’espace disque** · *fait le 16 décembre* | Une recherche laisse 0,8 à 1,3 Go dans le projet avec confirmation à 2 mm, 0,3 à 0,5 Go sans. La sauvegarde refuse un projet de plus de 4 Gio, donc après quatre ou cinq recherches | Garder le bilan, les champs utiles et les empreintes, supprimer les fichiers de solveur régénérables. Cinq recherches de suite, puis sauvegarde et restauration réussies. **Fait :** 2 à 5 Mo par recherche ; fichiers du solveur supprimés et listés dans `pruned.json`, criblage hors du dossier temporaire du système. Sauvegarde et restauration après cinq recherches pas encore rejouées |
| **1.5 Montrer le cas calculé** · *fait le 16 décembre* | Un projet neuf part d’un pourtour encastré sous 10 Pa, usage non précisé. L’écran parle du « cas mécanique du projet » sans le décrire | Appuis, charge et épaisseur affichés avant le lancement. Le cas par défaut demande une confirmation explicite. **Fait :** cas enregistré affiché avant le lancement ; le cas par défaut demande une case à cocher, une configuration non enregistrée bloque le lancement |
| **1.6 Laisser choisir entre plusieurs renforts** | Seul le meilleur calcul est proposé. Sur 03-feuillage, c’est une barre droite de 54 mm très visible | Présenter jusqu’à trois variantes avec aperçu, flèche, masse et longueur du pont. Une longueur maximale peut être fixée |

### Lot 2 — Aller du défaut à la décision

- **2.1 Corriger un avertissement en un clic, sans calcul.** *Fait le 16 décembre.* Le bouton « Épaissir cette zone » ne couvre que `THIN_METAL` et `CLOSE_CUTS`. Réutiliser les corrections de la recherche, jugées par l’analyse seule (environ 0,4 s par essai sur le banc), pour les cols, la densité, l’ajour et l’érosion. *Recette : chaque constat du banc propose une correction qui n’en ajoute aucun, ou explique pourquoi aucune ne convient. Fonctionne sans Docker.* **Fait :** bouton « Corriger ce constat » sur chaque avertissement sauf l’îlot, qui garde « Relier l’îlot ». Sur les quinze tirages ChatGPT du banc, 9 constats : 5 levés, 3 réduits sans être levés (densité de coupe), 1 expliqué (ajour), aucun nouveau constat, 4 s médianes par constat ([bilan](../../benchmarks/claustras-oxymax/raster/correction-constats-2026-12-16/README.md)). Pas encore essayé dans l’application installée.
- **2.2 Enregistrer la mesure d’intimité.** *Fait le 16 décembre.* La fiche de décision sait lire cette mesure, mais le projet ne la lui transmet jamais : « Remplit-il son usage ? » reste au mieux « à revoir ». *Recette : la mesure est rattachée à la révision, lue par la fiche et périmée après un changement de dessin.* **Fait :** « Mesurer et enregistrer » écrit la mesure dans `project.json`, liée à la révision active, à l’empreinte de chaque panneau et à la scène (largeur, hauteur, épaisseur, écart). La mesure ne s’enregistre que sur une version analysée et sans modification en cours, et passe par le journal comme toute écriture du projet. Le panneau et la fiche disent si elle vaut encore ; après une nouvelle révision, un dessin ou une scène modifiés, la fiche repasse « à revoir » avec la raison et renvoie à l’aperçu. Limites : pas encore essayé dans l’application installée ; la fiche passe « prête » dès qu’une mesure à jour existe, sans seuil de visibilité cible (à fixer avec Oxymax).
- **2.3 Enregistrer la réponse d’Oxymax.** *Fait le 16 décembre.* L’application garde l’envoi, avec une acceptation toujours « non confirmée ». Ajouter date, référence, quantité, décision (acceptée, avec réserves, refusée) et règles confirmées. *Recette : la réponse s’applique à la seule révision envoyée. Les règles ne passent au profil atelier qu’après validation explicite.* **Fait :** sous la transmission déclarée, un formulaire enregistre la date, la référence, la quantité, la décision, les réserves ou le motif du refus, et les règles chiffrées confirmées (ponts, évidements, bords, tolérance, rayon, amorçage, ajour, densité de coupe, manutention). La réponse est liée à la transmission, à son archive et à sa révision, et passe par le journal. La fiche lit la dernière réponse au dossier actuel : acceptée, « prête » ; avec réserves, « à revoir » ; refusée, « bloqué », avec le motif. Après un changement du dossier, elle signale une réponse sur un dossier antérieur, sans la transférer. Les règles restent dans la réponse jusqu’au bouton « Reporter au profil atelier », qui exige le nom de la personne qui valide et cite la réponse comme source. Limites : reporter les règles change le verdict, donc relance l’analyse, et l’accord d’Oxymax ne couvre plus la nouvelle version tant qu’elle n’est pas renvoyée ; épaisseurs, procédé, formats de tôle et convention DXF se saisissent encore dans le profil atelier ; pas encore essayé dans l’application installée.
- **2.4 Recetter la première démonstration.** Suivre le parcours bambou décrit plus haut dans l’application installée, en clair et en sombre, à 100 % et 200 %, au clavier. *Recette : preuves datées dans `docs/verification`, défauts corrigés ou listés.* **Première passe le 16 décembre** ([compte rendu](../verification/recette-demo-2026-12-16/README.md)) : analyse, mesure de vis-à-vis, correction en un clic, dossier atelier jusqu’à la transmission, réponse d’Oxymax et report des règles, thèmes clair et sombre à 100 % et 200 %, clavier. Neuf défauts corrigés (défilement de la fenêtre dans l’onglet Dossier, correction en un clic impossible à appliquer, bouton de correction sur un constat de stock, message de refus générique, titres de constats à 8 px, fenêtre minimale trop grande à 200 % sur un écran 1080, « Suite » de la fiche après transmission, libellés de la fiche, fiche qui déborde sous 1 180 px). Reste listé : le résumé de correction en un clic, affiché sous un formulaire sans rapport. **Deuxième passe le même jour :** brief contradictoire expliqué, feuille protégée tracée sur l’aperçu, raccord du pied appliqué sans toucher la feuille (vérifié sur le SVG relu), alertes comparées, deux cas sans solution refusés sans rien appliquer. Cinq défauts corrigés, dont un bloquant : aucune proposition de raccord, de retouche IA ou de recherche de renforts ne pouvait être appliquée depuis l’écran. Restent listés : l’arbitrage du brief, qu’aucune commande n’enregistre, et les zones protégées à retracer en changeant d’outil. **Troisième passe le 17 décembre**, à 200 % sur un écran 1080 : recherche de renforts qui aboutit sur le bambou du banc (0,4044 → 0,1734 mm, +20 g, seuils provisoires) puis appliquée, retouche IA réinsérée sans rien changer hors de sa zone, refus de la correction en un clic, comparaison de deux projets, parcours dans la forme installée par `scripts/install-pilot.sh`. Huit défauts corrigés, dont deux bloquants : l'analyse qui suit un placement à l'import échouait sur un conflit de journal, et une virgule décimale tapée disparaissait (« 0,2791 » devenait 2 791 mm). Les autres : refus annoncé « Action interrompue », refus caché sous le volet Paramètres ou dans le volet fermé, codes bruts dans le résultat de recherche, saisie perdue en fermant le volet, chiffres trop précis dans la comparaison. Sont corrigés ensuite : les projets importés absents de « Vos projets », le lanceur installé qui ne posait pas les réglages d'affichage de `start-desktop.sh`, le résumé de correction en un clic affiché sous un formulaire sans rapport (D3, première passe), et les zones protégées à retracer en changeant d'outil (deuxième passe). Reste à voir sur l'écran réel la fenêtre de la forme installée. Pas encore fait : un paquet `.deb` ou AppImage, le paquet n'étant pas activé.

### Lot 3 — Étudier le panneau dans sa vraie pose

- **3.1 Calculer les poteaux et la traverse.** Ajouter ces appuis au calcul par éléments finis, aujourd’hui limité au pourtour ou au bas encastré. Le périmètre FEM est [gelé](../README.md#périmètres-gelés) : cette tâche demande l’accord de Jérôme. *Recette : équilibre des forces, convergence sur trois maillages et comparaison à une poutre de référence.*
- **3.2 Chercher les renforts sous le vent du site.** Utiliser le montage et la pression déclarés. Dépend de 1.1 et 3.1.
- **3.3 Adapter un dessin à un autre format.** Le cadrage actuel applique une échelle uniforme à tout le dessin, cadre compris. Passer de 900 × 1 800 mm à 914,4 × 1 828,8 mm (36 × 72 pouces) en gardant le cadre, les marges et les zones réservées à leur cote. *Recette : cotes fonctionnelles inchangées et attaches revérifiées.*
- **3.4 Composer un panorama.** Le découpage en plusieurs panneaux avec intervalle existe. Ajouter la répétition du motif et le contrôle des attaches au droit des joints, pièce par pièce.

### Lot 4 — Confronter au réel

- **4.1 Générer le coupon d’essai.** Ponts, fentes, rayons, pointes et densités gradués, plus un extrait de bambou à taille réelle, en DXF et planche cotée. *Recette : chaque motif est repéré et les seuils provisoires sont encadrés par des valeurs plus petites et plus grandes.*
- **4.2 Envoyer la demande à Oxymax.** Le texte et les questions sont prêts dans le [pilote](../../benchmarks/claustras-oxymax/README.md). Envoi par Jérôme, réponse saisie avec 2.3.
- **4.3 Mesurer le parcours.** `releves.csv` ne contient que son en-tête : la mesure principale de cette roadmap n’a pas de point de départ. Commencer par un relevé complet sur chacun des cinq motifs, abandons compris.
- **4.4 Juger les silhouettes à l’aveugle.** Mélanger les originaux, les renforts automatiques et les retouches IA des six dessins. Ce jugement décide de la place de l’IA et complète la tâche 1.6.

### Lot 5 — Garder une base saine

- **5.1 Remettre le registre à jour.** Il n’a pas changé depuis le 17 octobre : 10 tâches attendent une recette native et `V1.01` est encore « à faire » alors que la demande de devis chiffre déjà coupe, amorçages et matière.
- **5.2 Reprendre la phase 1 NHS après la démonstration 2.4.** La phase 0 est faite, `acier-render` et `acier-gpui` n’existent pas encore. Porter un parcours déjà recetté évite de migrer deux fois les mêmes écrans.
- **5.3 Continuer la réduction de la dette Ruff.** 133 fichiers restent exclus. Procéder par petits lots, sans changement de comportement.

### Ordre et décisions

1. ~~**1.1, 1.2 et 1.4**~~, faits le 16 décembre.
2. ~~**1.3, 1.5 et 2.1**~~, faits le 16 décembre.
3. ~~**2.2 et 2.3**~~, faites le 16 décembre ; **2.4**, première passe le 16 décembre, à finir avec les étapes non recettées.
4. **4.1 et 4.2 en parallèle**, car le délai d’Oxymax ne dépend pas du développement.
5. **Lot 3**, puis la phase 1 NHS.

Trois décisions reviennent à Jérôme : ouvrir le périmètre FEM gelé pour 3.1, placer NHS après la démonstration et choisir la date d’envoi à Oxymax.
