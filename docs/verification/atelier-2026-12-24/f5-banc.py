"""F5.2: the historical grid beside the mixed placement, on synthetic lots. No supplier figure in here.

PYTHONPATH=src .venv/bin/python docs/verification/atelier-2026-12-24/f5-banc.py > f5-mesures.json
"""

import json
import time
import tracemalloc

from oxypanel.sheet_lot import check, historical, mixed_grid

SHEET = {"width_mm": 1250.0, "height_mm": 2500.0}
RULE = {"gap_mm": 10.0, "edge_mm": 15.0, "rotations": "quarter_turns"}


def part(name, width, height, quantity=1):
    return {"id": name, "width_mm": float(width), "height_mm": float(height), "quantity": quantity}


COUPON = [part("K1", 152, 83), part("K2", 216, 258), part("K3", 514, 182), part("K4", 220, 240)]
LOTS = {
    "panneau seul": ([part("P1", 900, 1800)], RULE),
    "panneau et coupon de 200 x 300": ([part("P1", 900, 1800), part("K1", 200, 300)], {**RULE, "gap_mm": 50.0}),
    "deux types compatibles": ([part("P1", 600, 1200, 4), part("P2", 500, 1000, 4)], RULE),
    "trois panneaux et coupon complet": ([part(f"P{i}", 900, 1800) for i in (1, 2, 3)] + COUPON, RULE),
    "rotation interdite": ([part("P1", 1800, 900)], {**RULE, "rotations": "half_turn"}),
    "format trop petit": ([part("P1", 1300, 2600), COUPON[0]], RULE),
    "marge juste insuffisante": ([part("P1", 1220.1, 2470)], {**RULE, "rotations": "half_turn"}),
    "vingt panneaux et coupon complet": ([part("P1", 900, 1800, 20)] + COUPON, RULE),
}
rows = []
for name, (pieces, rule) in LOTS.items():
    tracemalloc.start()
    started = time.perf_counter()
    mixed = mixed_grid(pieces, [SHEET], rule)
    seconds, (_, peak) = time.perf_counter() - started, tracemalloc.get_traced_memory()
    tracemalloc.stop()
    grid = historical(pieces, [SHEET])
    faults, closest = check(pieces, SHEET, rule, mixed)
    rows.append({"lot": name, "grille_historique_toles": grid["sheets"], "placement_mixte_toles": mixed["sheets"] if mixed["complete"] else None,
                 "surface_brute_m2": mixed["gross_area_mm2"] and mixed["gross_area_mm2"] / 1e6, "manquants": mixed["missing"],
                 "distance_minimale_mm": closest, "distance_demandee_mm": rule["gap_mm"], "defauts_du_controle": faults,
                 "duree_s": round(seconds, 4), "memoire_Mo": round(peak / 1e6, 2)})
print(json.dumps({"tole_mm": [1250, 2500], "lots": rows}, ensure_ascii=False, indent=1))
