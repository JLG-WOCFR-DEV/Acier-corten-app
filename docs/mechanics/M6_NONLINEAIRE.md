# M6.3–M6.5 — protocole et blocages au 22 septembre 2026

Aucune loi d'écrouissage réelle, aucune courbe contrainte-déformation, aucun spectre de fatigue et aucun détail de fixation ne sont disponibles. Au 22 septembre 2026, aucun calcul élastoplastique n'avait été lancé. Les alertes du modèle élastique linéaire ne remplacent pas ces calculs.

Le 24 septembre 2026, une barre uniaxiale en matière fictive a été calculée à part, sans modifier les coques DKT ni S6 du panneau. Le compte rendu et les limites sont dans [G8_NONLINEAIRE.md](G8_NONLINEAIRE.md). Ce calcul ne qualifie pas la tôle de l'utilisateur.

## M6.3 — charge, décharge, déformation permanente

Donnée manquante : nuance réelle, E, ν, fy selon l'épaisseur, loi d'écrouissage et source. Une matière fictive pourrait servir plus tard à un test, à condition d'être nommée fictive dans le cas et les rapports. Elle n'a pas été introduite ici.

La formulation non linéaire officielle de Code_Aster et de CalculiX n'a pas été vérifiée dans cette session. Les jeux DKT et S6 linéaires actuels n'ont pas reçu de drapeau supplémentaire. Aucun cycle charge-décharge n'est donc revendiqué.

## M6.4 — grands déplacements et instabilité

Non commencé. Il faudra d'abord séparer grand déplacement, instabilité et plasticité, puis fixer la convention de charge sur la géométrie déformée. Une divergence numérique ne sera pas présentée comme un flambement.

## M6.5 — fatigue

Bloqué. Amplitude, signe, cycles ou spectre, détail de fixation ou de soudure, état de surface et données matière applicables manquent. Le nombre de cycles éventuellement saisi reste une information, pas une durée de vie. La qualification du montage réel reste Q1.
