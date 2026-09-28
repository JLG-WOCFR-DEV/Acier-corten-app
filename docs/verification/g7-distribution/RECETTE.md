# G7 — paquet Linux et recette d’un second poste

Contrôle du 28 septembre 2026 sur cette machine, Linux x86_64. Ce n’est pas un second poste, ni un essai SSH, ni une CI GitHub.

## Paquet traçable

Préfixe `/home/legoussejerome/.local/opt/acier-corten`.

| Rôle | Identifiant | Créé (UTC) |
|---|---|---|
| `current` | `release-a815ed6fceb140f7` | 2026-09-27T19:19:16Z |
| `previous` | `release-506cc00163844ed2` | 2026-09-27T18:30:13Z |

Version annoncée 0.1.0. Python du paquet 3.14.7, empreinte `d78f9cf7178ecff09963551399855543c297f37ac207e626228bfe43cb26a70c`. Les cinq fichiers listés dans `release.json` ont été relus : les SHA-256 coïncident, dont `bin/acier-corten-desktop.bin` (`0e3ada9c…6929a3`, 203 572 216 octets). Ce sont des empreintes de fichiers, pas une signature d’éditeur. Aucune méthode de signature n’est configurée.

Le diagnostic installé répond `verified` pour ce release. Gmsh 4.15.2, Docker `linux/x86_64`, Code_Aster `simvia/code_aster@sha256:4629a21a1093…` et CalculiX `oxypanel-calculix:2.20` sont présents. La qualification reste `not_evaluated`. Dépendances Python du manifeste : acier-corten-app 0.1.0, defusedxml 0.7.1, ezdxf 1.4.4, fonttools 4.65.0, gmsh 4.15.2, numpy 2.5.3, pillow 12.3.0, pip 26.2.1, pyparsing 3.3.2, scipy 1.18.1, shapely 2.1.2, svgpathtools 1.8.0, svgwrite 1.4.3, typing_extensions 4.16.0, vtracer 0.6.15.

Ce release est antérieur aux commits G4 et G6. Il ne contient pas la vue Résultats agrandie ni le test d’annulation simulée.

## Recette à exécuter sur un autre ordinateur

1. Copier le dossier `release-a815ed6fceb140f7` et vérifier les empreintes de `release.json` avant de créer les liens `current` et `previous`.
2. Lancer `bin/acier-corten doctor`. Attendre Python 3.14, l’identité `release-a815ed6fceb140f7` et l’état `verified`.
3. Ouvrir `bin/acier-corten-desktop`, puis un projet copié, pas l’original de cette machine. Fermer et rouvrir.
4. Revenir à `release-506cc00163844ed2` avec l’outil d’installation déjà prévu, puis relancer le diagnostic. Les projets ne sont pas migrés : conserver la sauvegarde.
5. Couper le réseau au milieu d’une commande SSH, puis reprendre, seulement si la cible est un hôte distinct déjà configuré.

## Non fait

Aucun second poste n’est accessible. `ss` n’écoute pas le port 22 et il n’y a pas de `~/.ssh/config`. Aucun service SSH n’a été démarré pour simuler une cible. Les sélecteurs `current` et `previous` de cette machine n’ont pas été basculés. La CI distante n’a pas été relancée. Mac exclu.
