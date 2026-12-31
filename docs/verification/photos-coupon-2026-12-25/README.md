# Photos du coupon · 25 décembre 2026

Travail de la ligne J1 de la [feuille de route](../../product/ROADMAP_CLAUSTRAS_2026-12-20.md#suite), qui termine F2.

## Ce qui est fait

Sous chaque coupon enregistré, « Photos du coupon » joint une photo JPEG, PNG ou WebP. L’application demande la date, le photographe et la personne qui autorise. Les éprouvettes visibles se cochent ; sans rien cocher, la photo montre le coupon entier.

- **Lien.** La photo garde l’empreinte de son fichier, celle du ZIP du coupon, la révision du panneau et les repères des éprouvettes.
- **Contrôle.** Chaque fichier est relu à l’ouverture de la liste. Un fichier absent ou modifié est signalé et n’est pas affiché. Le projet s’ouvre quand même.
- **Confidentialité.** Le fichier est copié dans le dossier du projet, sans retouche. Il n’entre ni dans le dossier de revue, ni dans le ZIP du coupon. Une sauvegarde complète ou une copie du projet le contient, et l’écran le dit.
- **Lieu de prise de vue.** Si le fichier contient une position, l’application le signale. Elle ne l’efface pas.
- **Retrait.** Le retrait demande une confirmation. Il supprime la copie du projet et garde la trace de l’ajout. Le fichier d’origine et les sauvegardes déjà faites ne changent pas.

Une photo ne prouve aucune cote et ne change aucune règle.

Limites par photo : 40 Mio et 80 millions de pixels. Un coupon garde 40 photos au plus.

## Essais

Toutes les photos de ces essais sont **fictives**, fabriquées par un script. Aucun coupon n’a été découpé.

| Photo de 48 millions de pixels, 6 Mo, un passage | Temps |
|---|---:|
| Ajout | 0,3 s |
| Vignette | 0,1 s |
| Grande vue | 0,3 s |

Ces temps sont ceux du moteur seul, sans le démarrage de son processus.

**Dans l’application installée**, sur un écran caché et dans un préfixe distinct de celui du pilote :

- quatre photos jointes par la fenêtre de fichiers du système, dont une verticale avec une position et une de 48 millions de pixels ;
- ajout sans autorisation bloqué ;
- grande vue ouverte, puis fermée au clavier ;
- un fichier supprimé et un fichier modifié à la main : les deux sont signalés ;
- photo modifiée retirée : fichier effacé, trace gardée ;
- thème sombre et fenêtre de 720 px.

L’essai a montré un défaut : une photo déjà jointe était refusée avec le texte « Opération interrompue », sans la raison. Le refus donne maintenant sa raison. Après la grande vue, le clavier revient aussi sur la photo ouverte. Ces deux points ont été revus après réinstallation. Une dernière retouche limite ensuite ces refus aux phrases connues de l’application ; elle est couverte par les tests, sans nouvelle installation.

L’écran caché dispose désormais d’un pointeur virtuel. Il a permis d’enregistrer le ZIP du coupon par la vraie fenêtre système, ce qui lève une réserve du [24 décembre](../atelier-2026-12-24/README.md).

La version `6da8186`, installée pour le pilote, ouvre et réenregistre une copie de ce projet sans perdre les photos. Elle ne les affiche pas.

## Limites

- Le format HEIC des iPhone est refusé. Il faut l’exporter en JPEG.
- Les photos d’un projet copié ou restauré depuis une sauvegarde ne suivent pas un retrait fait ensuite dans l’original.
- Non essayé : vraies photos, écran réel, lecteur d’écran, macOS et Windows.
