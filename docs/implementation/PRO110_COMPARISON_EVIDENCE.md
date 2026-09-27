# PRO110 — silhouettes et inventaire des comparaisons

La relecture d’un paquet de comparaison pouvait déclarer `verified` une silhouette SVG remplacée, vide ou masquée si l’inventaire était recalculé. Elle acceptait également un inventaire externe omettant une preuve du calcul, tant que ce fichier restait présent et couvert par le manifeste interne. Un transport fondé sur cet inventaire incomplet aurait perdu des preuves.

## Correction

- Reconstituer la silhouette depuis la géométrie WKT vérifiée et les dimensions du cas. Le rendu SVG v1 est figé, y compris l’arrondi historique à neuf décimales ; le générateur général peut évoluer sans réinterpréter les anciens exports. Un SVG retouché est refusé même si sa forme semble équivalente : le paquet conserve la représentation produite lors de l’export.
- Exiger que chaque fichier déclaré par les manifestes de résultats consultés figure aussi dans l’inventaire externe. Contrôler les chemins et les empreintes avant lecture, y compris le dernier niveau d’une étude.
- Conserver le diagnostic précis `InputError` au lieu de le remplacer par une erreur générique de structure.

## Preuves

- Cinq régressions reproduites avant correction : deux omissions d’inventaire (calcul isolé/étude), trois silhouettes incohérentes.
- Première passe après correction : les cinq refus fonctionnaient, mais leurs messages étaient masqués par le traitement de `ValueError`. Correction du diagnostic, sans relâcher les assertions.
- **50 tests ciblés réussis** : export, comparaison, présentation HTML/CSV, silhouettes avec/sans ajourage, déplacement sans sources, interruption et revue. Fixtures mécaniques synthétiques ; aucun solveur exécuté.
- Paquet historique PRO87 relu : **76 fichiers inchangés**, inspection favorable, qualification toujours non évaluée.
- Installation **`release-506cc00163844ed2`**, précédente `release-d159e7583b1f481e` conservée. Vérification depuis le Python installé avec `-I`, hors dépôt : paquet historique accepté, copies à silhouette fausse ou inventaire incomplet refusées avec code 2. Source historique inchangée.

Journaux et recette reproductible : [preuves PRO110](../verification/pro110-comparison-evidence/). Interface inchangée, aucune nouvelle compilation frontend nécessaire. La validation native/GPU et les limites mécaniques restent ouvertes. Le refus d’une altération n’est pas une signature cryptographique ni une qualification de fabrication.

Travail local Codex : aucune transmission à Grok/xAI dans ce lot ; PRO109 attend l’autorisation demandée.
