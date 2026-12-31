#!/usr/bin/env python3
"""H3: six panels, four versions each, shown to readers without saying which is which.

    python scripts/blind_reading.py prepare FOLDER [--readers 3] [--seed 20261224]
    python scripts/blind_reading.py score FOLDER ANSWERS.json...

`prepare` writes one standalone page per reader and the key, apart. `score` joins them. Nothing leaves the machine.
"""

from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import random
import re

from oxypanel.svg import read_svg

ROOT = Path(__file__).resolve().parents[1]
BENCH = ROOT / "benchmarks/claustras-oxymax/raster"
TEMPLATE = ROOT / "benchmarks/claustras-oxymax/pilote-h/lecture.html"
CASES = ("02-bambou", "02-feuillage", "02-ramures", "03-bambou", "03-feuillage", "03-ramures")
METHODS = {
    "original": "dessin de départ",
    "renforts": "correction déterministe",
    "chatgpt": "retouche ChatGPT Image",
    "comfy": "retouche ComfyUI",
}
KEY_NAME = "cle-ne-pas-ouvrir.json"
NONE, SAME = "aucune", "identiques"
SIZE_MM = 400
MIN_READERS = 3


def sources(case):
    """The four versions of a case. The AI ones are the last round played, whether the bench accepted it or not."""
    search = "ramures/ramures" if case == "02-ramures" else f"reprises/{case}/{case}"
    found = {
        "original": BENCH / f"comparatif-hybride/chatgpt-{case[:2]}/{case[3:]}.svg",
        "renforts": BENCH / f"recherche-renforts-2026-12-16/{search}-renforce.svg",
    }
    for engine in ("chatgpt", "comfy"):
        rounds = sorted((BENCH / "reinsertion-vectorielle-2026-12-15/svg").glob(f"{case}-{engine}-*.svg"))
        found[engine] = rounds[-1]
    return found


def outline(path):
    """Same writing for every version: neither the order of the contours nor their precision tells where it comes from."""
    shape = read_svg(path, SIZE_MM, SIZE_MM, 0.15)
    shape = shape[0] if isinstance(shape, tuple) else shape
    rings = []
    for piece in getattr(shape, "geoms", [shape]):
        rings += [piece.exterior, *piece.interiors]
    written = sorted("M" + "L".join(f"{x:.2f} {y:.2f}" for x, y in ring.coords[:-1]) + "Z" for ring in rings)
    return "".join(written)


def prepare(folder, readers=MIN_READERS, seed=20261224):
    if readers < MIN_READERS:
        raise SystemExit(f"Il faut au moins {MIN_READERS} lecteurs.")
    folder = Path(folder)
    folder.mkdir(parents=True)
    files = {case: sources(case) for case in CASES}
    drawings = {case: {name: outline(path) for name, path in rows.items()} for case, rows in files.items()}
    rng = random.Random(seed)
    template = TEMPLATE.read_text(encoding="utf-8")
    key = {"schema_version": 1, "kind": "BlindReadingKey", "seed": seed, "methods": METHODS, "readers": {}}
    key["files"] = {
        case: {
            name: {"path": str(path.relative_to(ROOT)), "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
            for name, path in rows.items()
        }
        for case, rows in files.items()
    }
    for number in range(1, readers + 1):
        reader = f"lecteur-{number}"
        order = rng.sample(CASES, len(CASES))
        pages, answers = [], []
        for case in order:
            names = rng.sample(list(METHODS), len(METHODS))
            pages.append([drawings[case][name] for name in names])
            answers.append({"case": case, "cards": dict(zip("ABCD", names))})
        key["readers"][reader] = answers
        page = template.replace("__LECTEUR__", reader).replace("__PLANCHES__", json.dumps(pages))
        (folder / f"{reader}.html").write_text(page, encoding="utf-8")
    (folder / KEY_NAME).write_text(json.dumps(key, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return key


def score(folder, answers):
    """Votes per case and per method. An unread case stays unread: it is neither « aucune » nor dropped in silence."""
    key = json.loads((Path(folder) / KEY_NAME).read_text(encoding="utf-8"))
    votes, seen, comments = {case: {} for case in CASES}, set(), []
    for path in answers:
        value = json.loads(Path(path).read_text(encoding="utf-8"))
        reader = value.get("lecteur")
        if value.get("kind") != "BlindReadingAnswers" or reader not in key["readers"]:
            raise SystemExit(f"{path} : réponses inconnues de cette clé.")
        if reader in seen:
            raise SystemExit(f"{path} : {reader} a déjà répondu.")
        seen.add(reader)
        rows = value["reponses"]
        if len(rows) != len(key["readers"][reader]):
            raise SystemExit(f"{path} : nombre de planches inattendu.")
        for row, shown in zip(rows, key["readers"][reader]):
            choice = row.get("choix")
            if choice in shown["cards"]:
                votes[shown["case"]][reader] = shown["cards"][choice]
            elif choice in (NONE, SAME):
                votes[shown["case"]][reader] = choice
            elif choice is not None:
                raise SystemExit(f"{path} : choix illisible « {choice} ».")
            if note := re.sub(r"\s+", " ", str(row.get("remarque") or "")).strip()[:500]:
                comments.append({"case": shown["case"], "reader": reader, "text": note})
    cases = {}
    for case, rows in votes.items():
        counts = Counter(rows.values())
        first = counts.most_common(1)[0][1] if counts else 0
        cases[case] = {
            "votes": dict(sorted(counts.items())),
            "read_by": len(rows),
            "agreement": "non lu" if not rows else "unanime" if first == len(rows) else "partagé",
        }
    totals = Counter(vote for rows in votes.values() for vote in rows.values())
    enough = len(seen) >= MIN_READERS and all(row["read_by"] >= MIN_READERS for row in cases.values())
    return {
        "schema_version": 1,
        "kind": "BlindReadingResult",
        "readers": len(seen),
        "complete": enough,
        "cases": cases,
        "families": {
            family: dict(
                sorted(Counter(v for case, rows in votes.items() if case[3:] == family for v in rows.values()).items())
            )
            for family in sorted({case[3:] for case in CASES})
        },
        "totals": dict(sorted(totals.items())),
        "comments": comments,
        "scope": "Six dessins d’un seul banc : ce résultat ne se généralise pas."
        if enough
        else f"Lecture incomplète : au moins {MIN_READERS} lecteurs par planche avant de conclure.",
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    making = commands.add_parser("prepare")
    making.add_argument("folder", type=Path)
    making.add_argument("--readers", type=int, default=MIN_READERS)
    making.add_argument("--seed", type=int, default=20261224)
    reading = commands.add_parser("score")
    reading.add_argument("folder", type=Path)
    reading.add_argument("answers", type=Path, nargs="+")
    args = parser.parse_args(argv)
    if args.command == "prepare":
        prepare(args.folder, args.readers, args.seed)
        print(f"{args.readers} pages prêtes dans {args.folder}. La clé reste fermée jusqu’au dépouillement.")
    else:
        print(json.dumps(score(args.folder, args.answers), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
