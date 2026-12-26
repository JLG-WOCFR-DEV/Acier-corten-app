"""Fixtures géométriques synthétiques, pas des motifs prêts à fabriquer."""
import json
from pathlib import Path
from PIL import Image, ImageDraw
from shapely.geometry import box, Point, LineString
from shapely import affinity
from shapely.ops import unary_union
from oxypanel.model import Settings
from oxypanel.patterns import PRIVACY_FRONDS, PRIVACY_LEAVES, PRIVACY_TRIPTYCH, privacy_panel
from oxypanel.svg import write_svg

ROOT = Path(__file__).resolve().parents[1]


def create():
    dest = ROOT / "examples"
    dest.mkdir(exist_ok=True)
    panel = box(0,0,900,1800)
    holes = [Point(x,y).buffer(70,quad_segs=12) for x in (180,450,720) for y in (250,650,1050,1450)]
    frame = panel.difference(box(35,35,865,1765))
    trunk = LineString([(430,35),(440,900),(460,1765)]).buffer(22,cap_style=2)
    branches = []
    for y in (300,650,1000,1350):
        for direction in (-1,1):
            end = (450+direction*260,y+160)
            branches.append(LineString([(450,y),end]).buffer(13))
            leaf = affinity.scale(Point(*end).buffer(1,quad_segs=12),xfact=100,yfact=45)
            branches.append(affinity.rotate(leaf,direction*30,origin=end))
    botanical = frame.union(trunk).union(unary_union(branches))
    slots = unary_union([box(45+i*45,100,65+i*45,1700) for i in range(18)])
    thin_bridge = unary_union([box(0,0,900,870),box(0,930,900,1800),box(448,870,452,930)])
    dense = panel.difference(unary_union([Point(x,y).buffer(18,quad_segs=6)
        for x in range(65,850,70) for y in range(65,1750,85)]))
    full = box(0,0,2760,1800)
    triple = full.difference(unary_union([Point(x,y).buffer(85,quad_segs=10)
        for x in range(160,2700,250) for y in range(200,1700,300)]))
    cases = [
        ("01-solid",panel,1,"checked_in_supported_scope"),
        ("02-round-holes",panel.difference(unary_union(holes)),1,"checked_in_supported_scope"),
        ("03-botanical",botanical,1,"any"),
        ("04-island",frame.union(Point(450,900).buffer(100)),1,"rejected"),
        ("05-thin-bridge",thin_bridge,1,"review_required"),
        ("06-long-slots",panel.difference(slots),1,"any"),
        ("07-dense",dense,1,"any"),
        ("08-triptych",triple,3,"any"),
    ]
    manifest = []
    for name,g,count,expected in cases:
        write_svg(dest/f"{name}.svg",g,900*count+30*(count-1),1800)
        manifest.append({"name":name,"source":f"{name}.svg","panels":count,"expected_geometry":expected})
    # One deterministic raster fixture to execute VTracer in the complete pipeline.
    image = Image.new("RGB",(600,1200),"black")
    draw = ImageDraw.Draw(image)
    for x in (150,300,450):
        for y in (250,600,950):
            draw.ellipse((x-45,y-70,x+45,y+70),fill="white")
    image.save(dest/"09-raster.png")
    manifest.append({"name":"09-raster","source":"09-raster.png","panels":1,"expected_geometry":"any"})
    screen = Settings()
    for name, parameters in (("10-privacy-leaves", PRIVACY_LEAVES), ("11-privacy-fronds", PRIVACY_FRONDS)):
        geometry, _report = privacy_panel(parameters, screen)
        write_svg(dest/f"{name}.svg", geometry, 900, 1800)
        manifest.append({"name":name,"source":f"{name}.svg","panels":1,"expected_geometry":"any",
                         "category":"privacy-screen foliage","original_geometry":True})
    pieces = []
    for index in range(3):
        panel, _report = privacy_panel(PRIVACY_TRIPTYCH, screen)
        pieces.append(affinity.translate(panel, xoff=index * (900 + 30)))
    write_svg(dest/"12-privacy-triptych.svg", unary_union(pieces), 900 * 3 + 60, 1800)
    manifest.append({"name":"12-privacy-triptych","source":"12-privacy-triptych.svg","panels":3,
                     "expected_geometry":"any","category":"privacy-screen foliage","original_geometry":True})
    from oxypanel.privacy_trials import catalog_entries, write_sources
    write_sources(dest)
    for trial in catalog_entries():
        if trial["source"] in {item["source"] for item in manifest}:
            continue
        manifest.append({"name":Path(trial["source"]).stem,"source":trial["source"],"panels":trial["panels"],
                         "expected_geometry":trial["expectedGeometry"],"category":"privacy-screen foliage",
                         "original_geometry":True})
    (dest/"manifest.json").write_text(json.dumps(manifest,indent=2))
    return manifest


if __name__ == "__main__":
    create()
