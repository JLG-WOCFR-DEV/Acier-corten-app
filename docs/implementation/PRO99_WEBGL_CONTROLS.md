# PRO99 — commandes 3D en cas de panne graphique

## Défaut constaté

Dans le navigateur de contrôle dépourvu de WebGL 2, le message de panne était visible mais les boutons d’orientation, d’amplification et de coupe restaient actifs. La vue invitait encore à tourner et sonder une tôle absente.

## Correction

`Plate3D.tsx` désactive les commandes graphiques lorsque le rendu échoue, masque la légende de navigation et la sonde, et explique que les valeurs restent disponibles. Les détails de lecture et de chargement restent consultables. Une perte de contexte invalide aussi les actions de caméra et la sonde mémorisée ; les effets ne doivent plus publier un diagnostic de rendu réussi après cette perte.

## Vérification

- Fixture réelle `desktop/tests/probe3d.fixture.html`, champ synthétique explicitement identifié, aucun calcul solveur.
- Absence de WebGL réellement observée : les 19 contrôles graphiques sont désactivés ; masse 0,785 kg, poids 7,698 N et épaisseur 10 mm restent affichés.
- Les détails avancés s’ouvrent ; coupe et capture restent désactivées. Les instructions de rotation et la sonde sont absentes.
- Compilation TypeScript réussie et 10 tests d’inspection réussis.
- Preuves : `docs/verification/pro99-webgl-controls/`.

Cette recette vérifie le mode dégradé. Elle ne valide ni les images calculées par le GPU, ni une perte puis restauration réelle de contexte WebGL, ni la recette native Tauri. Ces contrôles restent ouverts.

Grok poursuit séparément sa mission PRO87 dans Ghostty ; aucune de ses modifications n’est incluse dans ce correctif.

## Livraison Linux

Construction TypeScript/Vite/Tauri réussie, reçus de sources et de binaire vérifiés. Version installée : `release-702a42344ea343a4` ; précédente conservée : `release-04b24efc20e04cb8`. Les 87 fichiers du worker correspondent au dépôt. Aucun projet utilisateur modifié. L’avertissement Vite préexistant sur le module 3D de plus de 500 ko subsiste.
