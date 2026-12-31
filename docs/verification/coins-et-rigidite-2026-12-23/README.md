# Tenue au vent et coins d’une photo redressée (23 décembre 2026)

**L’application mesure maintenant ce que la contrainte au vent doit au placement des coins, et demande une validation quand ce placement décide du verdict.** Suite de la [recette du même jour](../recette-photos-2026-12-23/README.md) : sur une petite photo, un pas de flèche changeait la contrainte de plusieurs points.

## Ce qui change

- **À chaque analyse d’une photo redressée, l’import est rejoué 16 fois**, chaque coin bougé de 0,1 % de la photo, soit un pas de flèche ([corner_placement.py](../../../src/oxypanel/corner_placement.py)). Le dessin retenu ne change pas.
- **La ligne « Rigidité » donne l’étendue** : « Contrainte 90 % de la limite élastique […] De 87 à 101 % si les coins de la photo bougent de 0,1 %. »
- **Si l’étendue passe par la limite élastique**, ou si certains placements laissent une bande sans métal continu, le constat « Tenue au vent incertaine » met Rigidité « À faire valider ». Un panneau déjà bloqué le reste.
- Si la mesure échoue, l’analyse se termine et la ligne dit « non mesuré ».

## Résultats

Contrainte en % de la limite élastique (355 MPa, vent et poteaux provisoires). « Contrôle » : 32 placements tirés au hasard dans le même pas, indépendants des 16 du moteur.

| Photo | Largeur | Contrainte | Étendue annoncée | Contrôle | Rigidité |
|---|---:|---:|---:|---:|---|
| `5118f` | 500 px | 90 | 87 à 101 | 86 à 95 | **À faire valider** (constat nouveau) |
| `4061f` | 500 px | 79 | 72 à 81 | 74 à 84 | Conforme |
| `68614` | 500 px | 39 | 38 à 40 | 38 à 40 | À faire valider, autres causes |
| `f5886` | 500 px | 346 | 288 à 449 | 277 à 383 | Non conforme |
| `2fb9c` | 750 px | 116 | 116 à 123 | 117 à 125 | Non conforme |
| `6a80e` | 750 px | 141 | 140 à 144 | 137 à 146 | Non conforme |
| `6682f` | 750 px | 215 | 213 à 227 | 211 à 227 | Non conforme |
| `16a0f` | 800 px | aucune | 266 à « non porté » | 21 sur 32 non portés | Non conforme |
| `fff97` | 1024 px | 109 | 105 à 111 | 105 à 112 | Non conforme |
| `e74ba` | 1024 px | 53 | 51 à 55 | 50 à 55 | Conforme |

## Limites

- **L’étendue est une estimation, pas une borne.** Vers le haut, le contrôle la dépasse de 3 points au plus. Un panneau à 98 % peut donc rester « Conforme » sans l’être pour tous les placements.
- Elle ne couvre que le placement à un pas près. Un coin mal placé, une mauvaise taille de panneau ou une mauvaise lecture de l’image n’y entrent pas.
- **Elle ne réduit pas la sensibilité, elle la montre.** Le remède est une marge de résistance, ou une photo plus grande : réduite de 1024 à 400 px, `fff97` passe de 5 à 9 points d’étendue.
- Une correction du dessin crée un SVG : le dessin est alors figé et l’étendue disparaît.
- La fenêtre de comparaison des réglages ne fait pas la mesure. L’analyse et les candidats d’import la font.
- L’analyse d’une photo redressée dure environ deux fois plus longtemps : 3 à 5 s sur ces photos, 12 s pour la plus dense (12 cœurs). La mesure seule prend 10 à 13 s pour une image de 4000 px.

## Niveau de vérification

Opérations réelles du moteur sur les dix photos, réponse de `5118f` relue par les contrats de l’interface. Constat « Tenue au vent incertaine » et plage de 87 à 101 % revus dans l’application installée le 23 décembre, avec `5118f`. Rejeu : [rejouer.py](rejouer.py), [resultats.json](resultats.json).
