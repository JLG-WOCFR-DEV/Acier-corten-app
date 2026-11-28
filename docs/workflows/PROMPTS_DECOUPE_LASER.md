# Motif ChatGPT → SVG → revue laser Oxymax

Dans **Bibliothèque → Créer avec ChatGPT** (également accessible dans **Outils**), décrire le motif et renseigner le panneau, la matière, l’épaisseur, les ponts, les ouvertures et la bordure. Le procédé par défaut est **laser**, l’atelier cible **Oxymax (Bretagne)**. Le prompt se met à jour avec les valeurs affichées.

1. **Copier le prompt**, puis le coller dans ChatGPT. Demander le code SVG complet. Pour un arbre, le tronc, les branches et les feuilles conservées doivent rester connectés à la bordure ; le noir représente le métal.
2. Coller le SVG reçu dans l’app et choisir **Vérifier le SVG**. Un unique bloc de code SVG/XML est accepté. Le texte d’une conversation entière doit être retiré explicitement.
3. Examiner l’aperçu issu du lecteur géométrique et les observations mesurées. **Copier le prompt de correction** reprend les défauts et leurs mesures pour demander une nouvelle version à ChatGPT.
4. Vérifier de nouveau chaque version. **Créer le projet et ouvrir l’analyse** crée une copie locale indépendante, conserve le SVG, le prompt et ses paramètres, puis effectue l’analyse et la relecture du DXF de revue. Si les seules erreurs sont des morceaux détachés, **Ouvrir dans l’atelier pour ajouter des ponts** permet explicitement une copie pour réparation. Le motif reste refusé et aucun DXF n’est disponible avant correction. Le métal vide et les contours invalides restent bloqués. Les avertissements restent visibles pour examen.

## Ajouter des ponts et exporter le DXF

Dans **Géométrie → Points à examiner**, chaque observation **Métal détaché** propose **Préparer un pont pour cet îlot**. L’app choisit la pièce de métal la plus proche et reprend la largeur d’alerte enregistrée du projet. Les extrémités pénètrent dans les deux pièces d’au moins une demi-largeur pour éviter une jonction étroite sur un coin. Si une pièce est trop étroite pour ces ancrages, la suggestion est refusée et une correction manuelle est nécessaire. Cette proposition n’est pas appliquée automatiquement : vérifiez le trajet, la largeur et le nombre de régions avant/après. Si plusieurs îlots existent, répétez après chaque application.

Les coordonnées et la largeur apparaissent dans **Corrections réversibles → Ajouter un pont**. Vous pouvez les modifier ou déplacer les poignées sur le dessin. Une modification invalide la proposition précédente : prévisualisez à nouveau avant **Appliquer et réanalyser**. **Annuler** et **Rétablir** conservent le SVG original et créent des révisions analysées.

Pour plusieurs îlots, **Préparer les ponts pour tous les îlots** crée une proposition groupée, avec la liste des liaisons et leurs largeurs. Vous pouvez aussi choisir **Relier tous les îlots** dans les corrections, régler **Largeur des ponts**, puis prévisualiser. Chaque pont relie deux pièces distinctes et la proposition doit aboutir à une seule pièce. Les ancrages trop étroits ou plus de 64 îlots interrompent la préparation sans enregistrer de groupe partiel. La pièce voisine choisie doit pouvoir recevoir un ancrage de la largeur demandée. Le groupe s’applique en une seule révision et s’annule en une seule action. Il ne remplace pas l’examen des ouvertures restantes et des trajectoires. **Abandonner la proposition** restitue la révision conservée sans modification du dessin.

**Exporter le DXF du panneau…** enregistre un fichier autonome de la révision appliquée : unités mm explicites, polylignes fermées sur les calques `DECOUPE_INTERIEURE` et `DECOUPE_EXTERIEURE`, sans compensation du trait laser. Chaque fichier est relu et comparé à la géométrie avant publication. Les dimensions, la topologie et l’écart des contours sont contrôlés. L’export reste bloqué pour un panneau refusé, une configuration non enregistrée ou un aperçu de correction ; appliquez d’abord les modifications. Choisissez un nouveau nom hors du dossier du projet : aucun fichier existant n’est remplacé. Les avertissements ne disparaissent pas avec l’export ; consultez le rapport et faites confirmer les conventions de fichier par Oxymax.

**Exporter le SVG corrigé…** conserve les surfaces de la même révision appliquée dans un fichier vectoriel autonome, aux dimensions du panneau en mm. Il est relu et comparé avant enregistrement, avec les mêmes protections contre le remplacement d’un fichier. Ce fichier permet de poursuivre le motif dans un éditeur vectoriel ou de préparer une nouvelle itération avec ChatGPT.

Le bloc **Préparation de l’export** explique l’étape à effectuer : enregistrer les réglages, analyser, appliquer la proposition ou réparer la géométrie. Les observations sont affichées en français, avec leur code conservé pour le diagnostic. Pendant l’aperçu d’une correction, le rapport de la révision conservée ne peut pas être ouvert comme s’il décrivait cet aperçu.

**Essayer le SVG d’arbre de démonstration** charge un exemple 200 × 300 mm sans appel à ChatGPT. Ce dessin vérifie le parcours ; il ne constitue pas une validation atelier. Le générateur de prompts fonctionne aussi dans l’aperçu navigateur ; les contrôles et les écritures passent par le worker de l’application native.

## Règles et portée

Les seuils initiaux reprennent les réglages affichés du projet, sinon 8 mm pour les ponts, 3 mm pour les ouvertures et une bordure demandée de 20 mm. Ils sont provisoires et ne sont pas attribués à Oxymax comme des consignes confirmées. **Charger le profil atelier enregistré** inclut les déclarations, leurs sources, dates et statuts dans le prompt. Les textes du profil ne sont pas convertis automatiquement en seuils numériques : reporter les valeurs applicables dans les champs et résoudre tout conflit avant génération.

Les limites de petits détails varient avec la matière, l’épaisseur et le procédé ; voir les [consignes de préparation d’un fabricant](https://sendcutsend.com/faq/what-are-common-problems-to-look-for-in-my-files/). Ces consignes ne remplacent pas celles d’Oxymax. Renseigner dans le profil atelier les valeurs et conventions DXF confirmées par Oxymax pour la commande concernée.

Le fichier doit déclarer ses dimensions en mm et `viewBox="0 0 largeur hauteur"` : une unité égale un mm. Le lecteur strict refuse notamment les contours ouverts ou auto-intersectés, les aplats colorés, les traits graphiques, scripts, images, effets et fonctions SVG non prises en charge. L’aperçu affiche uniquement les surfaces normalisées issues de ce lecteur.

Le contrôle mesure les espacements entre contours distincts, l’enveloppe des petits évidements, les pièces de métal détachées et la présence de la bordure demandée. L’érosion détecte certains ponts étroits ; elle ne mesure pas toutes les largeurs minimales des cols internes. Le prompt demande des contours propres, mais le contrôle n’est pas une qualification exhaustive de tous les exports SVG. Les contours sont ensuite normalisés et le DXF exporté est relu par le parcours géométrique existant.

`cutting-brief.json` conserve le prompt utilisé au moment de la création, les paramètres du brief, l’empreinte du SVG et les observations initiales. Les réanalyses et les corrections conservent le contrôle de la bordure dans le rapport géométrique. Un changement de dimensions, d’épaisseur ou de seuils signale que le brief doit être actualisé. Le brief est inclus dans les sauvegardes complètes du projet ; les résultats du contrôle ne constituent pas un bon pour fabrication ni une vérification de résistance du montage.

## Vérifications

```sh
.venv/bin/python -m pytest -q tests/test_cutting_workflow.py tests/test_svg_bridge_export.py tests/test_grouped_bridges.py tests/test_corrections.py
node desktop/tests/cuttingPrompt.test.mjs
npm --prefix desktop test
npm --prefix desktop run build
```

Le corpus comprend l’arbre connecté, les îlots, les petits évidements, les faibles distances au bord, les bordures interrompues, les dimensions erronées, les SVG refusés, la revalidation avant publication et la conservation d’un projet en cas d’interruption. Le parcours îlot → pont → application → relecture DXF → annulation/rétablissement est testé, ainsi que les exports obsolètes, les artefacts altérés et la protection contre le remplacement d’un fichier.


## Reprendre et préparer la revue atelier

Dans le dialogue ChatGPT, **Enregistrer le brouillon local** conserve la description, les paramètres et le SVG sur cet appareil. À la prochaine ouverture après redémarrage, les saisies sont restaurées et le contrôle doit être relancé. **Effacer le brouillon local** supprime cet enregistrement. Les profils fournisseur et verdicts ne sont pas restaurés à partir du brouillon.

Si le projet ouvert possède un brief ChatGPT, **Reprendre le SVG du projet courant** récupère le dessin de la révision appliquée, sa description et les réglages courants. Un brief modifié depuis l’analyse exige une réanalyse. La reprise concerne un panneau ; pour un projet multiple, exporter le SVG du panneau choisi.

Dans une proposition de correction, **Montrer le métal ajouté et retiré** affiche des calques bleu et rouge. Légende et surfaces chiffrées accompagnent les couleurs. Les fichiers exportés conservent leurs conventions de découpe.

Après application des corrections, renseigner **Quantité par panneau**, puis **Exporter le dossier atelier ZIP…**. Tous les panneaux doivent être analysés et leurs DXF relus. Extraire le ZIP et ouvrir `index.html` pour lire la synthèse et les observations ; les SVG/DXF se trouvent dans `geometry/`. Le dossier comprend le brief s’il existe, le profil atelier avec ses sources et un inventaire SHA-256. Un fichier existant n’est jamais remplacé. Le ZIP prépare une revue/devis ; les déclarations du profil ne deviennent pas une qualification physique.

La vérification indépendante de l’inventaire peut être répétée avec le worker Python :

```sh
.venv/bin/python -c 'from oxypanel.cutting_package import inspect_package; import sys; value=inspect_package(sys.argv[1]); print(value["revision"], len(value["files"]), "fichiers vérifiés")' /chemin/dossier-atelier.zip
```
