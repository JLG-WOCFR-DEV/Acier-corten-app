# Icônes et lisibilité des actions

L’audit porte sur la bibliothèque, la création de motifs et le pliage atelier. Les actions utilisent maintenant un vocabulaire Lucide commun : fermer, recentrer, copier, télécharger, importer, enregistrer, supprimer, réinitialiser et mémoriser. Les libellés restent visibles pour les actions métier ; seuls fermer et recentrer deviennent des boutons compacts avec nom accessible et infobulle.

L’audit a commencé le 4 octobre et s’est terminé le 5 octobre 2026, heure de Paris. Les captures avant modification proviennent de T3 durant cette recette ; les captures finales proviennent d’un Chromium isolé après déconnexion du navigateur collaboratif. Elles ont été ouvertes et inspectées. Aucun projet utilisateur, solveur ni presse-papiers de session n’est modifié par la recette isolée.

## Parcours et constats

1. **Bibliothèque et navigation — actions plus cohérentes.** Les noms des lieux et les actions de création/import restent explicites. La flèche typographique nord-est du bouton « Voir le motif » pouvait évoquer une navigation externe alors que le bouton ouvre un aperçu interne. Elle devient un chevron ; dans l’application installée, la création d’une copie utilise un plus. La croix de fermeture de l’aperçu devient l’icône X partagée. La recherche conserve son libellé avec une loupe. [Vue avant](01-library-before.png).

   ![Bibliothèque avec les icônes de navigation et d’action](01-library-after-dark.png)

2. **Créer avec ChatGPT — actions compréhensibles.** La copie, l’enregistrement et l’effacement sont repérables par leurs icônes et leurs textes. Le bouton de fermeture compact libère l’en-tête sur mobile. Les actions qui créent un projet, vérifient un SVG ou ajoutent des ponts gardent leur description ; un pictogramme seul serait trop ambigu. [Vue avant](02-prompt-before.png).

   ![Création de motif en thème clair sur mobile](02-prompt-after-light-mobile.png)

3. **Pliage et banc — commandes plus régulières.** Le bouton Recentrer devient une cible compacte, Lire/Pause associe une icône à l’état réel de lecture, et les exports/copies utilisent le même vocabulaire que le prompt. Le banc ajoute téléchargement, réinitialisation, épingle et désépinglage avec libellés conservés. Les états géométriques À plat/Plié et les états mécaniques restent en texte : aucune icône universelle ne distingue suffisamment ces opérations. [Vue avant](03-bending-before.png).

   ![Pliage avec fermeture et recentrage compacts sur mobile](03-bending-after-light-mobile.png)

## Règles mises en œuvre

Les SVG viennent de `lucide-react`, déjà installé ; ils n’expriment pas une norme de fabrication ou une certification ISO. [ActionIcon](../../../desktop/src/ActionIcon.tsx) centralise leur choix. Les icônes décoratives sont masquées aux technologies d’assistance. Chaque bouton compact conserve un `aria-label` qui nomme l’action, conforme au principe de [nom accessible d’un bouton](https://www.w3.org/WAI/ARIA/apg/patterns/button/). Le maintien du texte pour les autres actions suit la préférence du W3C pour les [libellés visibles](https://www.w3.org/WAI/ARIA/apg/practices/names-and-descriptions/#rule-2-prefer-visible-text).

Les icônes mesurent 16 px ; les boutons compacts mesurent 36 px sur bureau et 44 px sur mobile ou pointeur tactile. Ils réutilisent Button et Tooltip shadcn/Base UI avec les tokens existants. L’infobulle se rend dans le dialogue natif quand le bouton lui appartient, et dans le portail par défaut pour l’aperçu de bibliothèque. Cela évite qu’elle passe derrière la fenêtre modale ou qu’un conteneur nul empêche son affichage.

Le contrôle a détecté un contraste insuffisant pour Recentrer sur le fond clair de la vue 3D en mode sombre. Le fond opaque `background` et le texte/icône `foreground` rétablissent une association correcte. Les boutons restent lisibles au survol avec `muted`/`foreground`. Aucun code couleur spécifique n’est ajouté.

## Vérification et reproduction

| Contrôle | Résultat |
| --- | --- |
| Tests frontend | 225 réussis, zéro échec ; [journal](frontend-tests.log) |
| Banc et import | 40 contrôles du banc, huit de l’import, trois dimensions extrêmes mobiles : 51 réussis |
| Recette UX | 29 contrôles réussis : dimensions, noms, contraste, débordement, fermeture, focus, lecture/pause et copie |
| Bibliothèque | 19 icônes et 180 textes/champs contrôlés en clair, sombre et mobile ; zéro échec |
| Prompt | Cinq icônes et 46 textes/champs contrôlés sur bureau et mobile ; zéro échec |
| Pliage | Cinq icônes et 47–48 textes/champs contrôlés en clair/sombre et sur bureau/mobile ; zéro échec |
| Clavier | Entrée et Espace activent les fermetures ; focus rendu au déclencheur ; Échap masque l’infobulle puis ferme le dialogue |
| Interaction | Cliquer sur la zone du pictogramme de copie déclenche une seule copie du prompt complet ; presse-papiers remplacé par un récepteur de recette isolé |
| Construction native | TypeScript, Vite, Cargo et reçu vérifiés ; app redémarrée ; [construction](native-build.log), [démarrage](native-start.log) |

[Résultats](headless-checks.json), [journal navigateur](headless-browser.log) et [reçu de vérification](checks.json). Les contrôles ignorent le contraste des commandes désactivées, mais vérifient que la vérification SVG reste désactivée dans l’aperçu en lecture seule. Les graphiques scientifiques sont distingués des pictogrammes ; une entrée invalide supprime bien les graphiques et l’export, même si les boutons conservent leurs SVG décoratifs.

```sh
npm --prefix desktop test
npm --prefix desktop run dev -- --port 5175 --force
# Dans un autre terminal, avec Playwright disponible :
ACIER_PLAYWRIGHT_MODULE=/chemin/vers/playwright node docs/verification/icons-2026-10-05/browser-recipe.cjs
```

La recette utilise un profil Chromium temporaire, pas le profil du navigateur de l’utilisateur. Le [contrôle des icônes](../../../desktop/tests/actionIcons.browser.mjs) peut aussi être exécuté dans le contexte d’une page ouverte avec `auditActionIcons()` ; il ne modifie aucun état métier.

## Portée et suites

Cette recette ne certifie pas l’accessibilité complète : lecteur d’écran réel, navigation tactile sur appareil physique, tous les états de calcul natif et recette graphique complète WebKit/Tauri restent à vérifier (`native_ui_tested: false`). Le blocage de fermeture pendant une opération conserve les gardes existantes ; aucune opération de découpe native n’est lancée par ce lot.

Le navigateur T3 a fourni les vues initiales, les premiers contrôles de contraste et une fermeture par Entrée. Ses captures finales de bibliothèque et de prompt ont échoué avant la déconnexion explicite du serveur d’automatisation. La dernière fenêtre de prompt T3 et la fermeture du nouvel onglet de recette n’ont pas pu être confirmées ; aucune sauvegarde de brouillon ni préférence de thème utilisateur n’avait été modifiée. La recette finale isolée s’est terminée avec zéro erreur JavaScript et son contexte a été fermé.

Les prochains remplacements peuvent porter sur les commandes des panneaux de résultats et les outils 3D, après capture de ces états. Les critères restent : une seule signification par icône, un libellé pour les opérations métier, un nom accessible pour les commandes compactes, puis contrôle du focus et du contraste. Les unités, avertissements mécaniques et qualifications conservent leur texte.
