# Recette de la première démonstration (2.4) — 16 décembre 2026

Première passe du parcours bambou dans l'application de bureau construite, binaire de débogage Tauri (WebKitGTK) avec le moteur Python du dépôt. Base : commit `b0ccd39` ; D4, D5, D6 et D10 corrigés ensuite le même jour (`fe87f22`), puis deuxième passe sur les étapes restantes à partir de `fe87f22`. Les corrections ci-dessous ont été reconstruites et revues dans le binaire final (SHA-256 `b48308bbd9b5d96f…`, reçu `desktop/src-tauri/target/debug/acier-corten-desktop.build.json`). Les seuils affichés sont les valeurs provisoires par défaut, sauf mention d'une règle saisie pour la recette ; aucune n'est confirmée par Oxymax.

## Méthode

- Compositeur sway isolé, sans écran (`WLR_BACKENDS=headless`), sortie 1920 × 1200 à l'échelle 1, puis 3840 × 2160 à l'échelle 2 pour le 200 %. Aucune fenêtre sur le bureau de l'utilisateur.
- Pointeur virtuel Wayland (`zwlr_virtual_pointer_v1`) et clavier virtuel (`wtype`) : vrais clics et vraies frappes, pas d'événements simulés dans la page. Le texte d'un champ est saisi au clavier après un `focus()` posé par script, le pointeur virtuel ne donnant pas le focus aux champs de texte dans ce montage.
- Lecture de l'état par l'inspecteur WebKit (`Runtime.evaluate`) : textes, tailles calculées, hauteur du document.
- Profil utilisateur isolé (`HOME` temporaire) : projet, profil atelier et archive créés pour la recette, puis supprimés.
- Deuxième passe : la zone protégée est tracée au pointeur sur l'aperçu, puis ajustée au clavier dans ses champs ; la géométrie des révisions est relue depuis le projet (WKT et SVG écrits par l'application).

## Parcours exécuté

| Étape | Résultat | Preuve |
|---|---|---|
| Ouvrir le bambou et analyser | 16,56 kg, 56,6 % d'ajour, 20 évidements, 1 constat (planéité) | [01](01-bambou-analyse.jpg) |
| Mesurer le vis-à-vis (2.2) | « Mesure enregistrée … 67,5 % », valable pour la révision active ; la fiche passe « Remplit-il son usage ? » à « Preuve réunie » | [02](02-intimite-enregistree.jpg), [03](03-fiche-usage-prete.jpg) |
| Corriger un constat en un clic (2.1) | Révision nouvelle à 16,64 kg et 56,4 % après correction de D2 ; la fiche signale la mesure de vis-à-vis périmée ; une nouvelle mesure (67,2 %) la rend de nouveau valable | [04](04-fiche-mesure-perimee.jpg) |
| Correction partielle | « Décalage du contour de 2 mm · constat réduit, pas encore levé » : 53,4 % d'ajour, le constat reste affiché, l'aperçu n'est pas appliqué sans clic | [10](10-correction-partielle-apercu.jpg) |
| Constat sans correction possible | « Disponibilité de tôle à confirmer » n'a plus de bouton de correction ; « Panneau très ajouré » le garde | [09](09-constat-corrigeable-11px.jpg) |
| Dossier atelier | Nom, quantités, choix et profil atelier saisis ; revue de découpe et revue du dossier (5 points) ; préparation, enregistrement par le dialogue natif GTK, transmission déclarée | — |
| Réponse d'Oxymax (2.3) | Réponse « acceptée avec réserves » enregistrée avec une règle de ponts à 8 mm (valeur de recette) ; la fiche passe à « À revoir / confirmer » et compte 1 règle à reporter ; « Reporter au profil atelier » demande de repréparer le dossier et de relancer l'analyse ; la fiche signale ensuite une réponse sur un dossier antérieur, sans la transférer | [05](05-formulaire-reponse-oxymax.jpg), [06](06-reponse-enregistree.jpg) |
| Thèmes clair et sombre à 200 % | Rendu net dans les deux thèmes | [07](07-clair-200pc.jpg), [08](08-sombre-200pc.jpg) |
| Clavier | Palette Ctrl+K et saisie, Alt+1/2/3 entre les onglets, Échap ferme les dialogues, anneau de focus visible, listes déroulantes changées par Bas | — |
| Lecture sans couleur | Les verdicts portent une icône (✓, ◐) et un texte en plus de la couleur ; les mesures sont écrites en chiffres et en unités | [09](09-constat-corrigeable-11px.jpg) |

## Deuxième passe : brief, feuilles, pied, cas sans solution

| Étape | Résultat | Preuve |
|---|---|---|
| Brief contradictoire | « Décrire une idée », cible par défaut de 30 % de métal ± 5 points : « Cible d’occultation en conflit avec le repère d’ajour … ouvert à au moins 65,0 %, au-delà du repère d’ajour provisoire (50 %, à confirmer par l’atelier) ». Le message disparaît à 55 % et revient à 30 % | [12](12-brief-contradictoire.jpg) |
| Protéger les feuilles et corriger le pied | Raccord du pied de la tige x ≈ 305–339 mm (l'une des deux tiges centrales) sur la traverse basse, zone 295 × 1 668, 55 × 27 mm ; feuille voisine protégée (340 × 1 585, 100 × 62 mm), tracée sur l'aperçu. Trois congés (R 3 ; 4,5 ; 6 mm) proposés, feuilles intactes ; R 4,5 mm appliqué après correction de D12 : nouvelle révision, 106,9 mm² ajoutés, aucun retrait | [13](13-raccord-feuilles-protegees.jpg) |
| Vérifier la géométrie | Entre les deux révisions : 106,91 mm² changés, 0 mm² dans la feuille protégée, 0 mm² hors de la zone du raccord ; même résultat sur les SVG écrits par l'application et relus par le moteur | — |
| Comparer les alertes | Le détail de la proposition compare les constats avant et après (« Panneau très ajouré · 1 → 1 ») ; chaque variante indique les constats résolus ou nouveaux s'il y en a | [13](13-raccord-feuilles-protegees.jpg) |
| Cas sans solution (raccord) | Sur le pied voisin (x ≈ 555–589 mm), une zone protégée qui couvre le raccord fait écarter les trois congés avec leur motif ; aperçu seul refusé avec « Aucune proposition · Le dessin est inchangé ». Empreinte de `project.json` identique avant et après, aucun bouton d'application. Sans la protection, le même pied reçoit trois propositions | [14](14-raccord-couvert-refus.jpg), [15](15-cas-sans-solution.jpg) |
| Cas sans solution (recherche de renforts) | Cas par défaut confirmé, environ 4 minutes : « Aucun renfort candidat ne réduit la flèche d’au moins 2 % … et aucun constat de découpe n’est corrigeable », affiché comme « Aucune proposition · Le dessin est inchangé » après correction de D15. Projet inchangé | [16](16-recherche-sans-solution.jpg) |
| Rouvrir le dossier | L'onglet Dossier reprend la nouvelle révision ; la fiche demande de préparer la transmission pour elle | [17](17-dossier-apres-raccord.jpg) |

## Défauts

| | Défaut | État |
|---|---|---|
| D1 | Dans l'onglet Dossier, les libellés masqués de la liste de contrôle se plaçaient sur `<body>` : le document mesurait 1 610 px pour 1 153 px de fenêtre, et Espace ou la molette faisaient défiler toute la fenêtre de 457 px ([capture](d1-document-defile.jpg)) | Corrigé (`.dossier-view` en `position: relative`), revu : 1 153 px, aucun débordement |
| D2 | Correction en un clic : « Appliquer et réanalyser » restait grisé, car la proposition était comparée au geste de l'outil sélectionné | Corrigé (`correctionGesture.ts`), revu : la correction s'applique |
| D3 | Le résumé de la correction en un clic s'affiche dans « Corrections réversibles », sous un formulaire « Ajouter un pont » sans rapport ([capture](10-correction-partielle-apercu.jpg)) | Listé |
| D4 | La taille minimale de fenêtre (1 050 × 700 px logiques, `tauri.conf.json`) dépasse un écran 1920 × 1080 ou 1920 × 1200 à 200 % : la fenêtre est coupée ([capture](d4-200pc-ecran-1920x1200-coupe.jpg)) | Corrigé : minimum 760 × 420. Revu sur un écran 1920 × 1080 à 200 % (fenêtre 960 × 540, 493 px de contenu) : établi, Découpe et Dossier tiennent, sans défilement horizontal ([capture](d4-apres-200pc-ecran-1920x1080.jpg)) |
| D5 | La rubrique « Suite » de la fiche propose « Préparer la transmission » après la transmission et la réponse | Corrigé : la suite dit « Enregistrer la réponse d’Oxymax », « Lever les réserves avec Oxymax » ou « Reporter les règles au profil atelier » selon l’état. Couvert par les tests ; à l’écran, seul l’état avant transmission a été revu ([capture](11-fiche-960px-suite-visible.jpg)) |
| D6 | La fiche dit « un changement de dessin ne transfère aucun accord » quand seul le profil a changé ; des codes anglais bruts apparaissent dans les preuves (« Revue découpe auteur : missing », « Revue dossier : blocked/accepted ») | Corrigé : la fiche dit que le dessin, le profil atelier ou les choix ont changé ; les statuts de revue sont en français (« Revue dossier : bloquée », revu à l’écran) |
| D10 | Sous ~1 180 px de large, les phrases de la fiche ne passaient pas à la ligne : tout l’onglet Dossier défilait de côté et la colonne « Suite » sortait de la fenêtre (trouvé en revoyant D4) | Corrigé, revu à 960 px ([capture](11-fiche-960px-suite-visible.jpg)) |
| D7 | Un refus de correction en un clic affichait le message générique « Opération interrompue… rouvrez le projet » | Corrigé (code `finding_repair` et consigne « Aucune correction automatique · Le dessin est inchangé »), couvert par les tests ; pas revu à l'écran, aucun refus n'étant atteignable depuis ce projet après D8 |
| D8 | Le bouton « Corriger ce constat » était proposé sur « Disponibilité de tôle à confirmer », qu'aucun changement de dessin ne lève ; le moteur cherchait quand même | Corrigé des deux côtés (liste des constats corrigeables, refus immédiat du moteur sans toucher au projet), revu |
| D9 | Le titre d'un constat mesurait 8 px | Corrigé : 11 px, revu |
| D11 | Le brief contradictoire demande d’« arbitrer explicitement cet écart », mais aucune commande ne permet d’enregistrer cet arbitrage | Listé (décision produit : où et par qui l'arbitrage est consigné) |
| D12 | Une proposition de raccord, de retouche IA ou de recherche de renforts ne pouvait jamais être appliquée : « Appliquer et réanalyser » restait grisé, car ces outils ont leur propre volet et aucun geste ne décrit leur proposition. Vrai depuis septembre | Corrigé (`correctionGesture.ts`), revu pour le raccord : la variante s'applique |
| D13 | Comparaison des congés : « Original : 20 000 g · coupe 31 m » pour 16,56 kg et 30,5 m (chiffres significatifs tronqués), « +110 mm² » pour 106,9 mm², « Congé R 4.5 mm » avec un point | Corrigé ; revu à l'écran : « 16,56 kg · coupe 30,5 m », « R 4,5 mm ». L'arrondi des surfaces ajoutées n'a pas été revu à l'écran |
| D14 | Un raccord couvert par une zone protégée, ou déjà arrondi, était écarté avec « La proposition ne change pas le motif », sans la cause | Corrigé : le moteur dit que les zones protégées couvrent le raccord, ou qu'il n'y a aucun angle à arrondir ; revu |
| D15 | Un refus de la recherche de renforts ou d'un raccord s'affichait « Opération interrompue … La réussite de l’action n’est pas confirmée … rouvrez le projet », alors qu'une proposition n'écrit rien | Corrigé : « Aucune proposition · Le dessin est inchangé » et le motif du moteur ; revu pour les deux |
| D16 | Le refus de la recherche écrit « 0.0910 mm » avec un point | Corrigé dans le texte du moteur ; recherche non relancée (4 minutes) |
| — | Les zones protégées tracées pour le raccord ne suivent pas quand on passe à la recherche de renforts : il faut les retracer | Listé |
| — | La ligne d'état du vis-à-vis touche les boutons de préréglage | Listé |
| — | Alt+3 ne change pas d'onglet quand une liste déroulante a le focus | Listé |

Effets attendus, pas des défauts : reporter les règles passe le profil au schéma 6, qui ajoute le constat « Disponibilité de tôle à confirmer » et rend le projet modifié. Le dialogue d'enregistrement s'ouvre dans le dossier de travail de l'application.

## Pas encore exécuté

- une recherche de renforts qui aboutit (cas mécanique déclaré, pas le cas par défaut) et l'application de son résultat, rendue possible par D12 ;
- la réinsertion d'une retouche IA ;
- la comparaison de deux projets (« Comparer deux projets ») ;
- le refus d'une correction en un clic à l'écran (D7) ;
- le parcours complet à 200 % sur un écran 1080 : seuls l'établi, la Découpe et la fiche ont été revus après D4 ;
- un paquet installé (`.deb`, AppImage) : la recette a utilisé le binaire de débogage.
