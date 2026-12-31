# Origine des seuils · 25 décembre 2026

Travail de la ligne J3 de la [feuille de route](../../product/ROADMAP_CLAUSTRAS_2026-12-20.md#suite).

## Ce qui est fait

Sous le verdict, « Origine des seuils » liste chaque seuil appliqué, avec sa valeur et sa source : profil atelier, brief, matière, site et pose, réglages du projet, capacité publiée par Oxymax ou repère provisoire de l’application.

- **Confirmation.** Seule une règle du profil atelier peut être affichée « confirmé ». Si elle a été confirmée pour une autre tôle, ou si la nuance ou le procédé manque au projet, la ligne le dit et la règle reste provisoire.
- **Valeur écartée.** Quand le facteur d’épaisseur demande plus que la valeur de l’atelier, la ligne donne les deux valeurs.
- **Règle remplacée.** Une saisie qui a remplacé une règle confirmée par le même atelier apparaît en tête, avec les deux valeurs.
- **Retour.** « Revenir à la règle de l’atelier » reprend la règle de l’historique du profil, avec sa source, sa date, sa personne et sa portée d’origine, puis refait l’analyse. « Annuler ce retour » remet l’autre valeur et refait l’analyse.
- **Contrôle.** Un fichier d’historique modifié ou illisible est signalé et n’est pas utilisé. Les confirmations d’un autre atelier ne sont pas proposées.

Aucune règle de calcul ne change. La liste lit les mêmes règles que l’analyse, et des tests comparent les valeurs affichées à celles du rapport.

## Dans l’application installée

Essai sur un affichage caché, avec un profil **fictif** et le panneau « Ramures » de 400 × 400 mm. Aucune de ces valeurs ne vient d’Oxymax.

| Étape | Pont minimal | Observations |
|---|---:|---:|
| Règle confirmée | 12 mm | 22 |
| Saisie de 4 mm dans le profil | 4 mm | 1 |
| Retour à la règle de l’atelier | 12 mm | 22 |
| Annulation du retour | 4 mm | 1 |

L’essai a montré un défaut : la valeur saisie gardait la source de l’ancienne règle, et la liste l’attribuait à la mauvaise fiche. Cette source n’est plus affichée pour une valeur remplacée.

## Limites

- Le retour porte sur les règles du profil atelier. Un conflit entre le brief et le profil est signalé, mais se règle dans le brief ou le profil.
- Quand le facteur d’épaisseur provisoire dépasse la valeur de l’atelier, l’application garde la plus stricte. Pour l’alléger, l’atelier doit donner ses propres facteurs dans le profil.
- L’annulation du retour reste proposée jusqu’à la prochaine modification du profil.
- Non essayé : écran réel, lecteur d’écran, macOS et Windows.
