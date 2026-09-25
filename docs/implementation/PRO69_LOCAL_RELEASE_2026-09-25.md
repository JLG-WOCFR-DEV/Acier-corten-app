# Vérification locale du code publié bda3ee9

## État de GitHub Actions

Le [workflow 36139447807](https://github.com/JLG-WOCFR-DEV/Acier-corten-app/actions/runs/36139447807) ne démarre aucune étape de test : une condition externe du compte GitHub empêche l’allocation des runners. Le détail est dans les annotations du workflow. Aucun succès ni nouvel échec logiciel ne peut en être déduit. Ne pas relancer automatiquement avant résolution de cette condition.

Les essais ci-dessous complètent la vérification **locale Linux x86**. Ils ne remplacent pas la nouvelle recette ARM. Le dernier workflow ayant réellement exécuté Docker sur les deux architectures est celui du code `c868337` ; la conservation des sources de démonstration, ajoutée dans `bda3ee9`, attend encore sa vérification distante.

## Paquet installé hors dépôt

`check_installed_motif_library.py` est exécuté par Python en mode isolé dans un conteneur sans réseau. Le module vient de `/usr/local/lib/python3.12/site-packages/oxypanel`, hors de `/app` : les 27 motifs sont copiés puis rouverts, avec leurs sources et provenances contrôlées. Les anciennes commandes, le catalogue du worker et les brouillons gérés restent utilisables.

La création du triptyque avec épaisseur 1,5 mm et masse volumique 8 000 kg/m³ conserve ces valeurs après redémarrage du worker. L’analyse retrouve **13,11672755530644 kg**, concordant avec la surface du catalogue. Aucun calcul mécanique n’est lancé par cette ouverture.

Ce test réutilise l’image PRO68 : les corrections suivantes ne changent ni le paquet worker ni le script de contrôle installé. La suite finale est exécutée dans une nouvelle image construite au code `bda3ee9` : **386 tests réussis, 12 ignorés**, sans montage ni réseau (41,21 s).

## Référence CalculiX locale

Trois nouvelles exécutions indépendantes de la bande historique, avec le parcours exact prévu en CI : 30 × 300 × 3 mm, pression expérimentale 0,00001 MPa, encastrement inférieur. Image amd64 identifiée par son empreinte, 2 CPU, 3 072 Mio et délai maximal 360 s par calcul.

| Taille de maillage | Déplacement absolu maximal | Écart au niveau précédent | Écart du bilan de force normal |
|---|---:|---:|---:|
| 15 mm | 0,02099873 mm | — | 0,515600 % |
| 7,5 mm | 0,02108434 mm | 0,406036 % | 0,328002 % |
| 3,75 mm | 0,02112752 mm | 0,204378 % | 0,175133 % |

Les trois exécutions se terminent sans erreur solveur. L’écart final à l’approximation de poutre utilisée par ce script est de 1,404907 %. Ce script historique rapporte des observations : il n’applique pas le protocole complet de contrôle des champs et des moments du moteur récent. Les sorties conservent `numerical_status: not_evaluated` et `qualification_status: not_evaluated`. Aucune qualification de panneau décoratif, de montage, de plasticité ou de fatigue n’en découle.

Les [preuves légères](../verification/pro69-local-release-2026-09-25/verification.json) identifient le code, l’image, les résultats et leurs empreintes. Les fichiers complets de calcul restent dans le dossier local `artifacts/pro69-local-release-2026-09-25/`.

## Reprise

1. Résoudre la condition de compte GitHub, puis relancer le workflow du même commit pour obtenir la preuve distante x86/ARM. Aucun changement des paramètres du compte effectué par l’agent.
2. Poursuivre la recette graphique native et les tâches produit de la roadmap ; les preuves worker/navigateur restent distinctes de la recette Tauri.
3. Conserver les limites numériques Ramures et les prérequis matériels/données de Mac ARM, SSH et qualification physique.

Affectation prévue : Sol `medium` pour cette intégration, sans escalade Astra. Modèle/effort effectifs et coût non mesurés. Trois calculs CalculiX, aucun calcul Code_Aster dans cette étape.
