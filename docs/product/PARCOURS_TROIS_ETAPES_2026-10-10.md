# Contrat du parcours Motif → Découpe → Dossier atelier

U2.01, 10 octobre 2026. Le parcours part d’un motif de la bibliothèque ou d’un import SVG, DXF ou image. Il fonctionne sans générateur ni calcul mécanique. La navigation change la vue et conserve la copie éditée ; elle ne sauvegarde, n’analyse et n’approuve jamais un projet implicitement.

| Écran | À voir immédiatement | Action principale | Détails progressifs |
|---|---|---|---|
| Motif | Dessin et dimensions du panneau, épaisseur | Voir la découpe ; Enregistrer si la copie change | Image d’origine, paramètres de conversion, source |
| Découpe | Dessin, observations, proposition courante | Analyser ; Préparer le dossier lorsque les fichiers sont exportables | Corrections, rapport, contrôles numériques et formats SVG/DXF |
| Dossier atelier | Quantité, état des panneaux et profil atelier | Exporter le dossier pour revue et devis | Relectures, contenu du ZIP et portée des revues |

Les écrans Mécanique, Résultats et Épaisseurs se trouvent dans Avancé. Le profil atelier donne accès au pliage existant. Ces outils sont facultatifs pour le parcours de découpe. Les commandes antérieures restent disponibles dans la palette ; Alt+1/2/3 suivent désormais les trois étapes métier.

| État | Présentation et sortie |
|---|---|
| Vide | Bibliothèque, Importer, Décrire une idée ; aucun calcul automatiquement lancé |
| Chargement | Dernier état du projet conservé, indicateur d’activité et Annuler ; changer d’étape ne relance pas la tâche |
| Erreur | Problème et action utiles visibles ; retour et copie conservés, journal en détails |
| Périmé | Copie à enregistrer ou analyse à refaire ; export indisponible jusqu’aux contrôles actuels |
| Aperçu | Proposition temporaire distincte de la révision ; appliquer ou abandonner avant export |
| Prêt | Fichiers actuels exportables selon les contrôles existants ; observations et revues restent explicites |

Le [contrat d’affichage](../../desktop/src/journeyContract.ts) fixe les trois étapes, les états et l’action de l’en-tête. Les préconditions d’export existantes restent l’autorité : copie enregistrée, analyse actuelle, aucune proposition temporaire, relecture DXF et contrôles de tous les panneaux pour le ZIP. Un dossier exportable ne signifie pas une fabrication approuvée.

Les revues persistées de découpe et de dossier appartiennent au lot A4. Jusque-là, leur état est explicitement indisponible ; aucun badge « validé » n’est dérivé de la navigation. L’export actuel prépare un dossier pour revue et devis. Il n’invente ni transmission ni acceptation fournisseur.

Parcours bibliothèque : choisir un motif → copie locale → dimensions → Enregistrer → Découpe → Analyser → corriger si nécessaire → Dossier atelier → quantité/profil → Exporter. Parcours import : choisir un fichier puis son dossier de projet → mêmes étapes. Les décisions d’unités et de cadrage supplémentaires arrivent avec I3 ; les refus existants restent visibles. Annuler un dialogue ne crée pas de projet. Retourner à la bibliothèque garde le projet courant ; choisir une autre source exige de traiter la copie modifiée.

La [recette U2.02](../verification/implementation-u2-2026-10-10/README.md) vérifie l’ouverture d’un ancien projet, le retour entre étapes, les erreurs et tâches actives, ainsi que fermeture/reprise d’une copie locale. Les [outils U2.03](../verification/implementation-u203-2026-10-11/README.md) sont livrés : sélection, pan, zoom/cadrage, mesure, pont, historique et menu Exporter. Les [messages U2.04](../verification/implementation-u204-2026-10-11/README.md) sont livrés : cause/action visibles, détails techniques repliés, état courant dans le pied de page. Une analyse échouée ou une écriture incertaine garde le projet à vérifier même après fermeture de l’alerte ; une réponse de projet acceptée lève cette exigence. La [bibliothèque U2.05](../verification/implementation-u205-2026-10-11/README.md) est livrée : motif existant, import et idée manuelle distincts ; recherche et matière conservées pendant les retours au projet. Le parcours ChatGPT suit Idée → Prompt → Dessin et conserve les saisies ; un brouillon explicitement enregistré survit au redémarrage sans restaurer ses contrôles. La génération intégrée reste G6. La [recette U2.06](../verification/implementation-u206-2026-10-11/README.md) apporte les captures et le scénario du moteur ; la [session utilisateur](../verification/implementation-u206-2026-10-11/PROTOCOLE_UTILISATEUR.md) reste à réaliser. Le bandeau des dimensions de Motif affiche seulement mm ; les unités mécaniques restent dans Avancé.

Le réglage HDPI demandé le 11 octobre est ajouté en U2.07 : taille du texte et des contrôles de 100 à 200 %, préférence conservée, panneaux adaptés à la lecture sur écran 4K. Les unités des panneaux et les exports ne dépendent pas de ce réglage. La [recette HDPI](../verification/implementation-hdpi-2026-10-11/README.md) vérifie ces comportements à 4K et dans les fenêtres réduites, avec réouverture native.
