# Roadmap atelier — 2 octobre 2026

Cette tranche améliore la continuité du parcours motif → corrections → revue atelier. Les seuils chiffrés reprennent le projet et le brief ; leur confirmation reste déclarée dans le profil atelier.

| Priorité | Lot | Résultat attendu | Critères de livraison | État |
|---|---|---|---|---|
| P1 | Reprise des motifs | Retrouver une saisie ChatGPT après fermeture et reprendre le motif d’un projet | Brouillon local versionné, restauration des saisies sans ancien verdict, effacement explicite, reprise du SVG de la révision courante et de la description | Livré |
| P1 | Lecture des corrections | Identifier précisément le métal ajouté et retiré | Calques d’aperçu distincts, légende, absence de modification des fichiers exportés, contrôle de la bordure du brief avant et après correction | Livré |
| P2 | Dossier atelier autonome | Préparer une archive pour revue et devis | SVG/DXF relus, rapport géométrique, quantités par panneau, brief et profil atelier, inventaire d’empreintes, relecture du ZIP, aucun remplacement de fichier existant | Livré |

## Vérifications prévues

- Tests de restauration et de refus des brouillons incompatibles ; un résultat géométrique n’est jamais restauré comme une preuve actuelle.
- Tests du métal ajouté/retiré, des observations de bordure et de l’application/annulation des corrections.
- Tests des archives atelier : intégrité des fichiers, quantité bornée, révision obsolète, panneaux refusés, fichiers modifiés et publication interrompue.
- Suite Python hors campagnes lourdes, suite frontend et construction native.
- Parcours d’interface, thèmes clair/sombre et écran étroit.

## Bilan d’exécution

Les trois lots sont implémentés. La sauvegarde du brouillon est explicite via **Enregistrer le brouillon local** ; seule la saisie est conservée sur cet appareil, sans ancien résultat ni confirmation fournisseur. La reprise depuis un projet utilise le SVG de la révision appliquée et ses dimensions/seuils courants ; un nouveau contrôle reste nécessaire.

Les calques apparaissent via **Montrer le métal ajouté et retiré** dans une proposition de correction. Ils ne sont pas enregistrés dans les fichiers de découpe. Les aperçus et révisions appliquées utilisent les mêmes contrôles de bordure du brief et signalent les réglages modifiés.

**Exporter le dossier atelier ZIP…** est disponible après analyse de tous les panneaux. La quantité est un entier de 1 à 999 par panneau. L’archive contient une page de synthèse, les observations, les fichiers géométriques SVG/DXF/WKT, les rapports JSON/HTML, le brief lorsqu’il existe, le profil avec provenance, et un inventaire SHA-256. SVG et DXF sont relus, puis chaque entrée du ZIP est vérifiée avant publication exclusive. Les observations restent visibles ; l’archive est destinée à une revue et un devis.

Vérifications et limites : voir le [compte rendu local](../verification/atelier-2026-10-02/README.md). Les tests de parcours utilisent l’interface navigateur avec transport Tauri simulé vers le véritable worker Python, sur projets temporaires. Le lancement de la fenêtre native est contrôlé séparément. Les campagnes de calcul Docker et de maillage ne font pas partie de cette tranche.

Résultat local : **927 tests Python et 146 tests frontend réussis**, construction native et lancement vérifiés. Aucun défaut de contraste relevé dans les vues examinées en clair/sombre.
