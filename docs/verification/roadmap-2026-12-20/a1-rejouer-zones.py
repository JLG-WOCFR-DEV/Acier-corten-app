import hashlib, json, subprocess, sys
from pathlib import Path
from shapely import box, wkt

root, bench, python = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3]
draw = next(d for d in json.loads(bench.read_text())["draws"] if d["draw"] == "chatgpt-02-bambou")
point = next(f["position_mm"] for f in draw["findings"] if f["code"] == "CUTOUT_NECK")
project = json.loads((root / "project.json").read_text())
before = wkt.loads((root / "revisions" / project["active_revision"] / "panel-01.wkt").read_text())
digest = lambda: hashlib.sha256((root / "project.json").read_bytes()).hexdigest()[:12]
start = digest()
leaf, far = [115, 110, 25, 25], [300, 300, 25, 25]
print("constat CUTOUT_NECK en", point, "| project.json", start)
for label, zones in (("sans zone", None), ("zone sur le col", [leaf]), ("zone éloignée", [far])):
    request = {"operation": "repair_finding", "path": str(root), "panel": 1, "code": "CUTOUT_NECK", "position_mm": point,
               **({"preserved_zones": zones} if zones else {})}
    out = subprocess.run([python, "-I", "-m", "oxypanel.desktop_worker"], input=json.dumps(request) + "\n",
                         capture_output=True, text=True).stdout.strip().splitlines()[-1]
    message = json.loads(out)
    if message["event"] == "error":
        print(f"{label}: REFUS [{message['data'].get('code')}] {message['data']['message']}")
    else:
        data = message["data"]
        after = wkt.loads((root / "proposals" / data["id"] / "geometry.wkt").read_text())
        changed = after.symmetric_difference(before)
        print(f"{label}: {data['finding_repair']['chosen']} | changé dans la feuille {changed.intersection(box(115,110,140,135)).area:.2f} mm²"
              f" | dans la zone éloignée {changed.intersection(box(300,300,325,325)).area:.2f} mm² | zones notées {data['parameters'].get('preserved_zones')}")
    assert digest() == start, "project.json a changé"
    assert json.loads((root / "project.json").read_text())["active_revision"] == project["active_revision"]
print("project.json inchangé :", digest())
