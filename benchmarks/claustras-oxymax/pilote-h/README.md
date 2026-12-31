# Pilote du lot H : mesurer le gain réel

Ce dossier contient tout ce qu'il faut pour les étapes qui demandent des personnes. Tant qu'elles n'ont pas eu lieu, le bilan écrit « non mesuré ». Le temps du moteur, mesuré à part, ne remplace jamais le temps d'une personne.

## 1. Comparer les deux versions (H2)

Il faut une personne habituée à l'application, les deux versions installées et [`plan.csv`](plan.csv).

Installez `f0eb4b6` (actuel) puis `6da8186` (nouveau) dans un même préfixe avec `scripts/install-pilot.sh`. Pour passer de l'une à l'autre : `acier-corten installation-activate --prefix PREFIXE`. Faites chaque séance dans un nouveau projet.

Pour construire `f0eb4b6` depuis une copie neuve, créez d'abord les dossiers vides `desktop/public/browser-mechanics` et `desktop/public/browser-nonlinear`.

1. Ouvrez [`chronometre.html`](chronometre.html) dans un navigateur, à côté de l'application. La page n'envoie rien et garde ses temps si vous la fermez.
2. Suivez les 30 séances du plan, dans l'ordre. Chaque famille passe trois fois par version et l'ordre des versions alterne.
3. Partez de la même image pour les deux versions : `../raster/chatgpt-2026-11-25/<famille>.png`.
4. Dites à la page ce que vous faites : saisir, corriger, relire, attendre. Marquez « Le DXF est relu », puis « Le dossier est relu ».
5. Si vous abandonnez, écrivez pourquoi. Un abandon compte autant qu'une réussite.
6. À la fin, enregistrez le relevé, puis lancez :

```bash
PYTHONPATH=src .venv/bin/python scripts/pilot_report.py parcours parcours.csv
```

L'objectif est de réduire de 25 % le délai médian des parcours réussis, avec un taux de réussite au moins égal et aucun blocage contourné. Le coût par dossier est publié. Il faut au moins trois parcours par famille et par version pour conclure.

Gardez [`briefs-inedits.md`](briefs-inedits.md) pour la fin. Ne les essayez pas avant.

## 2. Lecture à l'aveugle (H3)

Il faut au moins trois personnes. Chacune prend une dizaine de minutes, seule, sans discuter avec les autres.

```bash
PYTHONPATH=src .venv/bin/python scripts/blind_reading.py prepare DOSSIER
```

La commande écrit une page par personne et un fichier `cle-ne-pas-ouvrir.json`, qui dit quelle version est derrière chaque lettre. Donnez à chaque personne sa page seulement. Elle choisit une version par planche, ou « aucune », puis vous rend son fichier de réponses.

```bash
PYTHONPATH=src .venv/bin/python scripts/blind_reading.py score DOSSIER reponses-1.json reponses-2.json reponses-3.json
```

Le résultat donne les choix par famille et les désaccords. Six dessins ne suffisent pas à généraliser. Si la retouche par IA n'est ni préférée ni plus rapide, elle reste facultative.

## 3. Mesures sur pièces (H4)

Rien ne commence sans l'accord de l'atelier.

1. Relisez avec lui [`criteres.json`](criteres.json). Les seuils inscrits sont une proposition. Remplissez l'accord (nom, date) **avant** de mesurer.
2. Notez chaque mesure dans [`mesures.csv`](mesures.csv) avec son fichier, son lot, sa pièce et son incertitude.
3. Lancez :

```bash
PYTHONPATH=src .venv/bin/python scripts/pilot_report.py pieces mesures.csv criteres.json
```

Le bilan liste les écarts, les refus et ce qui reste inexpliqué. Il ne transforme jamais une valeur provisoire en règle confirmée.

## Temps du moteur seul (H1)

```bash
PYTHONPATH=src .venv/bin/python scripts/benchmark_journeys.py sortie.json --repeats 3
```

Le script rejoue les cinq familles sans personne ni écran : import, îlots reliés, trois corrections en un clic au plus, DXF relu, dossier, relecture cochée, archive. Il coche les points à la place d'une personne : c'est une mesure de temps, pas une validation.
