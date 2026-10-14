# U2.05 — Bibliothèque et création manuelle simplifiées

Livraison vérifiée le 11 octobre 2026. La bibliothèque propose trois entrées : **Motif existant**, **Importer un fichier**, **Décrire une idée**. Le parcours ChatGPT annonce le copier-coller manuel et l’absence de générateur connecté. L’import reste réservé à l’application native et utilise son opération existante. La génération intégrée reste G6.

Les cartes gardent l’image, le titre, les dimensions et la masse estimée. Les dimensions de plusieurs panneaux sont explicitement données par panneau. La densité, le calcul de masse, les contrôles de référence et les notes sont dans les détails. Recherche, filtres et options restent disponibles ; une recherche vide permet de réinitialiser. Les champs invalides gardent une consigne visible même après fermeture des réglages. Les vignettes ont une hauteur en rem : la taille intrinsèque des SVG ne repousse plus les titres hors écran. Le volet de matière conserve son titre avant les champs dans WebKit.

La session React de l’application garde recherche, famille, nombre de panneaux, matière, présentation et sélection pendant les allers-retours avec un projet. Ces réglages ne modifient pas ce projet. Utiliser un motif crée explicitement une nouvelle copie, avec l’épaisseur et la densité choisies. Les recherches de bibliothèque ne sont pas persistées après redémarrage.

**Décrire un motif** suit trois étapes : idée et dimensions, copie du prompt, collage et vérification du dessin SVG. Règles atelier, prompt complet, brouillons et exemples sont repliés. Les champs et la phase sont conservés lorsqu’on revient en arrière ou ferme la fenêtre. Enregistrer le brouillon permet de retrouver les saisies après redémarrage ; les résultats de contrôle ne sont pas restaurés. Une saisie incomplète ne reçoit pas un remplacement valide implicite.

Une modification du SVG ou des réglages physiques rend le contrôle précédent indisponible pour la création. Les opérations en cours bloquent navigation, fermeture et double création. Une création annulée conserve les saisies. Les alertes de profil/reprise restent visibles dans toutes les étapes ; les refus SVG gardent leur diagnostic exact dans Détails. L’alerte s’affiche une seule fois dans la fenêtre de création et réapparaît dans l’atelier à sa fermeture si elle n’est pas résolue.

| Vérification | Résultat | Preuve |
|---|---:|---|
| Suite frontend | 339 tests | [Journal](node-tests.log) |
| Bibliothèque et formulaire dans Chromium | 33 contrôles : trois entrées, recherche/filtres, état vide, conservation des saisies, copies, invalidation et verrouillage, erreurs de profil, HDPI | [Résultats](browser-checks.json), [recette](run-browser.cjs) |
| Navigation et vues avancées | 60 contrôles | [Résultats](navigation-regression-checks.json) |
| Corrections et scopes Effect | 45 contrôles avec pilotes différés déclarés | [Résultats](correction-regression-checks.json) |
| Tauri/WebKit et Python réels | 22 contrôles : copie de motif à 5 mm, SVG valide/invalide, création distincte, brouillon et HDPI retrouvés après redémarrage, volet natif et alerte unique | [Résultats](native-checks.json), [recette](run-native.py), [pilote](native-ui.cjs) |
| Frontières Effect | 138 sources, 56 opérations | [Sources](boundary-checks.json), [opérations](operation-checks.json) |
| Installation propre et compilation native | Sources et binaire cohérents | [Journal](native-build.log), [reçu](native-receipt.json) |
| Formatage et diff | Réussite | [Journal](format-check.log), `git diff --check` |

Les captures avant [bibliothèque](library-before.png) et [formulaire](prompt-before.png), puis [bibliothèque simplifiée](library-light.png), [prompt repliable](prompt-manual.png), [fenêtre HDPI réduite](prompt-compact-200.png), [bibliothèque native](native-library.png), [contrôle SVG natif](native-svg-check.png), [refus natif](native-svg-refusal.png) et [projet créé](native-created.png) sont inspectées. Les [empreintes](implementation-sources.json) identifient les sources ; le [bundle](bundle-metrics.json) est mesuré sans promesse de gain de performances.

La recette native lance uniquement son application, un projet et des données temporaires. Elle crée une copie de Ramures à 5 mm, puis utilise l’exemple SVG déclaré. Le vrai worker contrôle ce SVG, refuse un fichier invalide, recontrôle le SVG restauré et crée une seule copie distincte. Les [requêtes](requests.json) montrent un `create_motif_draft`, trois `check_generated_svg` et un `create_generated_svg_draft`, sans solveur, fournisseur ni export. Le projet d’origine reste inchangé. Une réouverture retrouve le SVG enregistré, avec vérification à refaire, et HDPI 200 %.

Les clics et touches natifs passent par l’inspecteur WebKit propriétaire et sont synthétiques ; Tauri, Effect, le worker, le lecteur SVG et les fichiers sont réels. Les captures ciblent la fenêtre X11 de ce seul PID. Cette recette ne parcourt pas les dialogues de fichiers du système et ne modifie pas le presse-papiers de l’utilisateur. Le navigateur utilise une démonstration ; son presse-papiers est isolé et les états de contrôle/création différés sont des fixtures déclarées. Les régressions de navigation/corrections ont précédé le dernier déplacement d’alerte et la correction du volet WebKit.

Aucun fournisseur payant, workflow distant ou agent de revue indépendant n’a été lancé. Cette livraison ne remplace pas la session avec un utilisateur demandée en U2.06, ni la matrice de plateformes Q7.
