# Baseline avant exécution du plan — 6 octobre 2026

## C0.01 — inventaire et conservation

Point de départ : branche `codex/professional-workbench`, commit `a1143dc`.
L’[inventaire explicite](inventory.json) enregistre les chemins, tailles et empreintes de 214 fichiers modifiés/non suivis (6 788 390 octets). Les [versions des outils](tools.json) sont relevées sur cette machine. Aucun fichier AGENTS.md trouvé dans le dépôt ou ses ancêtres.

Les travaux antérieurs comprennent les prompts SVG pour découpe laser, ponts et exports relus, matériaux 3D, dossier de pliage et banc de section, transfert JSON, icônes et thèmes, tests et preuves historiques. Leur origine est l’arbre de travail existant ; les dates et auteurs déclarés des journaux historiques sont conservés, sans les réattribuer à cette exécution.

Le journal utilisateur `docs/implementation/grok-worklog.jsonl` est conservé octet pour octet : SHA-256 `2f035dc31ed6adf9616090b5a04fa271d01a06eb52db7b256d201ee28a1a53a0`.

Chemins retenus : chaque entrée de l’inventaire, regroupée en sources/tests/fixtures puis documentation/preuves. Les nouveaux fichiers de cette vérification sont ajoutés séparément. Chemins exclus : environnements, node_modules, cibles Rust, caches et sorties de compilation ignorés par Git. Aucun fichier de l’inventaire ne dépasse 5 Mio. Le contrôle ciblé de marqueurs de clés privées et jetons usuels n’a émis aucune alerte ; il ne constitue pas un audit exhaustif de secrets.

Aucune suppression, réinitialisation, modification de solveur ou campagne lourde effectuée. Les modifications déjà présentes dans `tests/test_edge_refinement.py` sont conservées et vérifiées avec le corpus Python. L’inventaire n’est pas une revue exhaustive du code ; les défauts confirmés et suspectés restent traités séparément dans le plan.

Modèle réellement utilisé : `gpt-6.1-sol`, effort `high`. Aucun sous-agent, aucun push.

## C0.02 — vérification

Q0 : tests Python hors marqueurs mesh/docker/campaign, tests Node et build TypeScript/Vite. Les logs sont conservés dans ce dossier. Le build conserve l’avertissement existant sur la taille du chunk 3D. Ces vérifications locales ne prouvent pas le résultat de la CI distante ni les plateformes non testées.

Résultat Q0 courant : **927 passed, 1 skipped, 16 deselected** (51,36 s), **236 tests Node réussis**, build réussi. `git diff --check` des fichiers suivis réussi. Le contrôle indexé des nouveaux fichiers a détecté une ligne vide terminale dans `tokens.css` ; elle a été retirée avant commit (unique modification de la baseline, sans effet CSS). Les empreintes des 214 entrées sont restées identiques pendant les vérifications.

Les journaux bruts historiques sont conservés, y compris les échecs datés du dossier `pro87-grok-tests` et les espaces générés par Vite/pytest. Le contrôle indexé sans les `*.log` passe ; les espaces des logs ne sont pas corrigés pour préserver ces preuves. Sources versionnées dans `9ddc8b8` ; la documentation et les preuves constituent le commit de baseline suivant.

## C0.03 — livraison native

Build et reçu concordants, worker doctor/list_drafts réussis. [Résultats natifs](native-checks.json), [JSON exporté synthétique](native-export.json), [reçu](native-receipt.json) et [build](native-build.log). La recette a réellement utilisé le dialogue Tauri et le sélecteur GTK sous X11 : aperçu, remplacement, fermeture/réouverture, incompatibilité 4 mm et annulation vérifiés. La capture montre l’aperçu partiellement visible dans le dialogue défilable ; elle ne constitue pas un audit exhaustif du responsive. Aucun dossier utilisateur modifié ; projet synthétique temporaire et téléchargements de recette uniquement.
