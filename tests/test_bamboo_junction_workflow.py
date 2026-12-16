"""Recette P0 · 2 : rejouer le renfort du raccord central du bambou via l'app, sans script spécifique."""
from pathlib import Path
from shapely import wkt
from shapely.geometry import box

import pytest

from oxypanel import corrections, dxf, projects
from oxypanel.desktop_worker import dispatch
from oxypanel.mechanical_case import write_json
from oxypanel.model import InputError

ROOT = Path(__file__).resolve().parents[1]
BAMBOO_DIR = ROOT / "benchmarks/claustras-oxymax/raster/bambou-gabarit-2026-12-02"
BAMBOO_BEFORE = BAMBOO_DIR / "raccord-superieur-droit/bambou-sup-droit.svg"
BAMBOO_EXPECTED = BAMBOO_DIR / "raccord-inferieur-central/bambou-central.svg"


def _make_bamboo_project(tmp_path):
    project_dir = tmp_path / "bambou-ui"
    projects.new_project(
        project_dir,
        BAMBOO_BEFORE,
        {"panel_width_mm": 400.0, "panel_height_mm": 400.0, "thickness_mm": 3.0, "ligament_alert_mm": 8.0,
         "hole_alert_mm": 3.0, "tolerance_mm": 0.15},
    )
    projects.analyze_project(project_dir)
    return project_dir


def test_bamboo_central_junction_replayed_in_app_with_protected_leaves_and_reversible_undo(tmp_path):
    project_dir = _make_bamboo_project(tmp_path)
    _, project = projects.load(project_dir)
    _, folder, _ = projects.active(project_dir, project)
    initial_geom = wkt.loads((folder / "panel-01.wkt").read_text())

    # Zones de dessin protégées couvrant le feuillage supérieur et central (doivent rester intactes).
    leaf_zones = [
        [80.0, 20.0, 290.0, 220.0],
        [185.0, 240.0, 195.0, 110.0],
    ]
    zone_mm = [133.8, 349.85, 18.2, 20.15]
    fill_mm = [132.0, 356.0, 20.0, 14.0]

    # 1. Comparer 3 variantes via le dispatcher worker (exactement comme l'UI).
    comparison = dispatch({
        "operation": "propose_junction_variants",
        "path": str(project_dir),
        "panel": 1,
        "zone_mm": zone_mm,
        "fill_mm": fill_mm,
        "radii_mm": [3.0, 4.5, 6.0],
        "preserved_zones": leaf_zones,
    })
    assert comparison["purpose"] == "junction_variants_comparison"
    assert len(comparison["variants"]) == 3
    by_radius = {row["fillet_radius_mm"]: row for row in comparison["variants"]}
    assert by_radius[4.5]["status"] == "proposed"
    # The label is read in French: decimal comma (recette 2.4).
    assert by_radius[4.5]["label"] == "Congé R 4,5 mm + fond relevé"

    proposal = by_radius[4.5]["proposal"]
    summary = proposal["junction_summary"]
    # L'ajout reproduit le renfort du banc (~135.20 mm²), sans retrait et sans altérer les feuilles.
    assert proposal["added_metal_mm2"] == pytest.approx(135.20, abs=0.2)
    assert proposal["removed_metal_mm2"] <= 1e-6
    assert summary["outside_zone_change_mm2"] <= 1e-6
    assert summary["preserved_change_mm2"] <= 1e-6
    assert summary["preserved_zones_intact"] is True
    assert summary["mass_delta_g"] == pytest.approx(3.19, abs=0.05)
    # La nouvelle alerte CANTILEVER est explicitement signalée.
    assert summary["new_findings"].get("CANTILEVER") == 1

    # 2. Appliquer la variante retenue puis relire la géométrie et le DXF nominal.
    applied = dispatch({"operation": "apply_correction", "path": str(project_dir), "proposal": proposal["id"]})
    assert applied["panels"][0]["metrics"]["metal_components"] == 1
    _, project_after = projects.load(project_dir)
    _, folder_after, _ = projects.active(project_dir, project_after)
    after_geom = wkt.loads((folder_after / "panel-01.wkt").read_text())

    # Différence symétrique sur les feuilles protégées <= 1e-6 mm² et hors masque <= 1e-6 mm².
    for x, y, w, h in leaf_zones:
        assert after_geom.symmetric_difference(initial_geom).intersection(box(x, y, x + w, y + h)).area <= 1e-6
    assert after_geom.difference(initial_geom).difference(box(133.8, 349.85, 152.0, 370.0)).area <= 1e-6

    # Contrôle DXF nominal après export.
    dxf_path = tmp_path / "bambou-central.dxf"
    dxf.write_dxf(dxf_path, after_geom, 400.0)
    roundtrip = dxf.compare(after_geom, dxf.read_dxf(dxf_path, 400.0, 0.15), 0.15)
    assert roundtrip["passed"] is True
    assert tuple(roundtrip["topology_after"]) == (1, 2)

    # 3. Annuler doit restituer la géométrie initiale exactement.
    dispatch({"operation": "undo", "path": str(project_dir)})
    _, project_undone = projects.load(project_dir)
    _, folder_undone, _ = projects.active(project_dir, project_undone)
    undone_geom = wkt.loads((folder_undone / "panel-01.wkt").read_text())
    assert undone_geom.symmetric_difference(initial_geom).area <= 1e-9


def test_preserved_zone_conflict_and_aggravation_rejection_keep_original(tmp_path):
    project_dir = _make_bamboo_project(tmp_path)
    # Conflit direct : une zone de dessin protégée recouvre le remplissage demandé (qui contient du vide).
    with pytest.raises(InputError, match="zone de dessin protégée"):
        corrections.propose(
            project_dir,
            1,
            "reinforce_junction",
            {
                "zone_mm": [133.8, 349.85, 18.2, 20.15],
                "fill_mm": [132.0, 356.0, 20.0, 14.0],
                "fillet_radius_mm": 4.5,
                "preserved_zones": [[135.0, 358.0, 10.0, 8.0]],
            },
        )

    # Conflit entre « Protéger le dessin » (contour + vides figés) et « Réserver du métal » (brief).
    spec = {
        "width_mm": 400.0,
        "height_mm": 400.0,
        "thickness_mm": 3.0,
        "bridge_mm": 8.0,
        "hole_mm": 3.0,
        "border_mm": 20.0,
        "tolerance_mm": 0.15,
        "process": "laser",
        "material": "Acier Corten",
        "supplier": "Oxymax",
        "protected_zones": [[135.0, 358.0, 10.0, 8.0]],
    }
    write_json(
        project_dir / "cutting-brief.json",
        {
            "schema_version": 1,
            "kind": "CuttingBrief",
            "spec": spec,
            "prompt": "Brief test",
            "description": "Test conflit zones",
        },
    )
    with pytest.raises(InputError, match="Réserver du métal"):
        corrections.propose(
            project_dir,
            1,
            "reinforce_junction",
            {
                "zone_mm": [372.0, 19.0, 11.0, 5.0],
                "fillet_radius_mm": 4.5,
                "preserved_zones": [[135.0, 358.0, 10.0, 8.0]],
            },
        )


def test_generic_junction_fillet_works_on_non_bamboo_trellis_motif(tmp_path):
    # Preuve de généralité : même outil sur un motif géométrique de treillis simple, sans script spécifique.
    svg = tmp_path / "treillis.svg"
    svg.write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" width="200mm" height="200mm" viewBox="0 0 200 200">'
        '<path fill="black" fill-rule="evenodd" d="M0 0H200V200H0Z M25 25H90V175H25Z M110 25H175V175H110Z"/>'
        "</svg>"
    )
    project_dir = tmp_path / "treillis-proj"
    projects.new_project(project_dir, svg, {"panel_width_mm": 200.0, "panel_height_mm": 200.0, "thickness_mm": 3.0})
    projects.analyze_project(project_dir)
    result = corrections.propose_junction_variants(
        project_dir,
        1,
        zone_mm=[85.0, 165.0, 30.0, 15.0],
        radii_mm=[3.0, 6.0],
        preserved_zones=[[20.0, 20.0, 160.0, 130.0]],
    )
    assert all(row["status"] == "proposed" for row in result["variants"])
    r3, r6 = result["variants"]
    assert r6["proposal"]["added_metal_mm2"] > r3["proposal"]["added_metal_mm2"] > 0
    assert r6["proposal"]["junction_summary"]["preserved_zones_intact"] is True


def test_a_junction_covered_by_protection_or_already_rounded_is_refused_with_its_reason(tmp_path):
    svg = tmp_path / "treillis.svg"
    svg.write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" width="200mm" height="200mm" viewBox="0 0 200 200">'
        '<path fill="black" fill-rule="evenodd" d="M0 0H200V200H0Z M25 25H90V175H25Z M110 25H175V175H110Z"/>'
        "</svg>"
    )
    project_dir = tmp_path / "treillis-proj"
    projects.new_project(project_dir, svg, {"panel_width_mm": 200.0, "panel_height_mm": 200.0, "thickness_mm": 3.0})
    projects.analyze_project(project_dir)
    before = (project_dir / "project.json").read_bytes()
    zone = [85.0, 165.0, 30.0, 15.0]
    covered = corrections.propose_junction_variants(
        project_dir, 1, zone_mm=zone, radii_mm=[3.0, 6.0], preserved_zones=[[80.0, 160.0, 40.0, 25.0]]
    )
    assert all(row["status"] == "rejected" for row in covered["variants"])
    assert all("zones protégées couvrent tout le raccord" in row["error"] for row in covered["variants"])
    # A zone with no inside corner says so rather than "ne change pas le motif".
    empty = corrections.propose_junction_variants(project_dir, 1, zone_mm=[50.0, 5.0, 20.0, 10.0], radii_mm=[3.0])
    assert empty["variants"][0]["status"] == "rejected"
    assert "Aucun angle rentrant" in empty["variants"][0]["error"]
    # Nothing was applied silently.
    assert (project_dir / "project.json").read_bytes() == before
