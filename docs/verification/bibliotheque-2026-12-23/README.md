# D1 · Bibliothèque en trois rubriques

23 décembre 2026. Tâche D1 de la [feuille de route](../../product/ROADMAP_CLAUSTRAS_2026-12-20.md).

## Ce qui change

- **Trois rubriques** : « Mes projets », « Collection », « Cas techniques ». Chacune affiche le nombre de résultats de la recherche en cours. Les exemples historiques restent dans la Collection, par un filtre. Les études en lecture seule passent dans les Cas techniques.
- **Une seule recherche** : titre, description et famille, sans tenir compte des accents ni de l’ordre des mots. Pour un projet : nom, fichier importé, origine et motif d’origine. Les titres trouvés passent en premier.
- **Filtres** : famille, panneaux, ajour, usage. Rubrique et filtres sont retrouvés au lancement suivant ; le texte cherché ne l’est pas, car il cacherait des motifs sans raison visible.
- **Cartes** : silhouette, famille, format, ajour, masse. Sans mesure de référence : « Ajour et masse inconnus ».
- **Projets** : dessin découpé de la dernière analyse, famille et ajour. Une copie non analysée montre son motif d’origine. Si les réglages ont changé depuis, le dessin porte « Avant les derniers réglages » et l’ajour redevient inconnu.

## Règles

- **Le repère de 45 % d’ajour est provisoire.** Il vient de l’[étude des brise-vue](../../product/ETUDE_BRISE_VUE_2026-10-26.md) (20 à 45 %) et sépare « Brise-vue » de « Claustra ajouré ». Il trie, il ne valide pas un usage.
- La famille d’un projet n’est donnée que si son dessin est encore celui du motif d’origine. Un import a une famille inconnue.
- « À planter au sol » ne vaut que pour les motifs prévus avec une pique et leurs copies au dessin inchangé. La pose réglée dans « Site et pose » n’est pas lue.
- Aucun calcul : `list_drafts` lit la surface de métal du rapport enregistré, `project_drawing` lit les SVG enregistrés, un projet à la fois, quand la ligne approche de l’écran. Les empreintes sont vérifiées.

## Vérification

Revu dans l’application installée, sans écran, avec cinq projets :

| Contrôle demandé par D1 | Résultat |
|---|---|
| Trouver un bambou au clavier | « bambou » → Bambou, Bambou serré, Piquet bambou ; aperçu ouvert puis fermé, retour sur la carte |
| Rouvrir un import au clavier | « 6682 » → « Mes projets 1 » → projet ouvert |
| Accéder à un cas technique au clavier | « pont mince » → « Cas techniques 1 » |
| Propriétés absentes | « Ajour et masse inconnus », « Famille inconnue », « ajour inconnu » |
| Aucun calcul au défilement | journal du moteur : `doctor`, `list_drafts`, `project_drawing` seulement |

Dernier filtre retrouvé après redémarrage. Vu en clair et en sombre, à 960 × 540 et à 200 %. Non vu : écran réel, macOS, Windows, bibliothèque de plusieurs dizaines de projets.

Le parcours navigateur `journey.browser.mjs` passe la bibliothèque, puis s’arrête à l’étape Découpe (« the two findings are available for review »). Le même arrêt existe sur le commit précédent. Corrigé avec [D2](../atelier-2026-12-23/README.md).
