# Redresser une photo prise de biais (23 décembre 2026)

**Les 9 photos de biais du pilote sont redressées dans l’application : on place les quatre coins du panneau et sa taille réelle.** Le dessin lu ensuite est fidèle sur 6 d’entre elles. Les 3 autres restent mal lues à cause du décor, pas de l’angle. Suite du [pilote de 60 panneaux](../pilote-brise-vues-2026-12-22/README.md) (point P5) et de la [lecture par la couleur](../photos-en-situation-2026-12-23/README.md).

## Ce qui change

- **« Photo de biais : redresser »**, dans la fenêtre de placement ouverte après l’import ou par « Cadrer l’image ». Les coins se glissent ou se déplacent aux flèches. Une loupe montre le coin choisi et un aperçu montre le panneau de face.
- **La photo d’origine est conservée.** L’image redressée est une nouvelle version de la source, avec les coins et l’empreinte de la photo ([straighten.py](../../../src/oxypanel/straighten.py)). « Annuler » rend la photo, son cadrage et ses dimensions. Reprendre le redressement repart toujours de la photo.
- **La finesse annoncée est celle de la photo.** Redresser agrandit le côté éloigné sans y ajouter de détail. Les constats « repère de quatre pixels » utilisent donc le coin le moins net.
- **Des coins croisés, alignés ou hors de la photo sont refusés**, avant tout enregistrement.

## Résultats

« Écart sans redressement » : distance entre un coin du panneau et le meilleur cadre droit, donc l’erreur que « Recadrer » laisse.

| Photo | Écart sans redressement | mm par pixel, au plus loin | Dessin lu, jugé à l’œil | Critères bloquants |
|---|---:|---:|---|---|
| `6682f` | 104 mm | 5,7 | Fidèle | Rigidité |
| `4061f` | 67 mm | 6,2 | Fidèle | aucun |
| `6a80e` | 53 mm | 3,9 | Fidèle | Rigidité |
| `e74ba` | 32 mm | 2,7 | Fidèle | Découpe : deux îlots |
| `fff97` | 30 mm | 2,9 | Fidèle, une branche perdue sous un reflet | Découpe, Rigidité |
| `2fb9c` | 28 mm | 2,7 | Fidèle | Rigidité |
| `68614` | 70 mm | 5,6 | Faux : feuillage vu à travers | Découpe, Rigidité |
| `f5886` | 66 mm | 5,7 | Troncs justes, branches fines coupées | Découpe, Rigidité |
| `16a0f` | 45 mm | 2,7 | Faux : salon vu à travers | Découpe, Rigidité |

Lecture : première proposition de l’application. L’image redressée diffère de la préparation du pilote, faite hors de l’application, d’environ un niveau de gris sur 255 en moyenne. Détail : [resultats.json](resultats.json).

## Limites

- **La taille du panneau n’est pas déduite de la photo.** Une largeur ou une hauteur fausse étire le motif d’autant.
- **Un coin se place au mieux à 2 à 3,5 mm près** sur ces photos : c’est un pas de flèche, soit 0,1 % de l’image. L’analyse [mesure ce que ce pas change à la contrainte](../coins-et-rigidite-2026-12-23/README.md). La fenêtre montre la photo sur 800 pixels au plus ; le moteur redresse la photo entière.
- Un seul plan est redressé. L’épaisseur de la tôle et le mur derrière, visibles de biais dans les découpes, peuvent rétrécir ou décaler les vides.
- La courbure due à l’objectif (grand-angle de téléphone) n’est pas corrigée.
- Il faut redresser avant de corriger le dessin : une correction crée un SVG, à annuler d’abord.
- Les critères bloquants du tableau précèdent la [correction de P4](../pilote-brise-vues-2026-12-22/README.md#p4-corrigé-le-23-décembre). Elle ne lève que celui de `68614`. Pour `2fb9c`, `6a80e`, `6682f`, `f5886` et `fff97`, la contrainte calculée dépasse vraiment la limite élastique (108 à 365 %, vent et poteaux provisoires).

## Niveau de vérification

Opérations réelles du moteur sur les 9 photos, avec les coins relevés pour le pilote. Panneau dessiné dont les découpes sont connues : ajour retrouvé à 0,4 point près. Fenêtre manipulée sans écran, à la souris et au clavier, en clair et en sombre, dans Chromium. [Revu dans l’application installée](../recette-photos-2026-12-23/README.md) le 23 décembre, avec `6682f`. Rejeu : [rejouer.py](rejouer.py).
