from pathlib import Path

from oxypanel import cutting_workflow, projects, workshop_profile


def test_stock_preflight_and_project_share_discrete_options(tmp_path):
    profile = workshop_profile.upgrade(workshop_profile.default_profile())
    base = dict(
        grade="S235J2W",
        tolerance_mm=0.15,
        width_mm=1000,
        height_mm=2000,
        process="laser_fibre",
        availability="confirmed",
        source="Devis fictif",
        date="2026-11-23",
    )
    profile.update(
        name="Atelier pilote",
        schema_version=5,
        revision=7,
        stock=[dict(base, reference=f"P{t}", thickness_mm=t) for t in (2, 4)],
    )
    spec = dict(
        width_mm=400,
        height_mm=400,
        thickness_mm=3,
        bridge_mm=8,
        hole_mm=3,
        border_mm=20,
        tolerance_mm=0.15,
        process="laser",
        material=base["grade"],
        supplier=profile["name"],
    )
    svg = (Path(__file__).parents[1] / "benchmarks/claustras-oxymax/feuille-renforce.svg").read_text()
    checked = cutting_workflow.check_svg(svg, spec, profile)
    assert "STOCK_TO_CONFIRM" in [f["code"] for f in checked["findings"]]
    result = cutting_workflow.create_svg_draft(
        svg, dict(spec, thickness_mm=2), "Feuille", root=tmp_path, workshop=profile
    )
    root = result["path"]
    assert all(row["availability"] == "quote" for row in workshop_profile.load(root)["profile"]["stock"])
    assert projects.project_material(root).grade == base["grade"]
    assert "STOCK_TO_CONFIRM" in [f["code"] for f in result["panels"][0]["findings"]]
    assert not workshop_profile.stock_matches(profile, base["grade"], 2, "laser_fibre", 1100, 1500)

    for source, supplier in [(None, profile["name"]), (profile, "Autre atelier")]:
        checked = cutting_workflow.check_svg(
            svg, dict(spec, supplier=supplier, thickness_mm=2, stock_reference="P2"), source
        )
        assert "STOCK_TO_CONFIRM" in [f["code"] for f in checked["findings"]]


def test_confirmation_is_bound_to_analyzed_drawing_and_order(tmp_path):
    from oxypanel.project_variants import duplicate_project
    from oxypanel.mechanical_case import read_json

    profile = workshop_profile.upgrade(workshop_profile.default_profile())
    row = dict(
        reference="C3",
        grade="S355J2W",
        thickness_mm=3,
        tolerance_mm=0.15,
        width_mm=1000,
        height_mm=2000,
        process="laser_fibre",
        availability="confirmed",
        source="Devis pilote fictif",
        date="2026-11-23",
    )
    profile.update(schema_version=5, revision=1, name="Atelier pilote", stock=[row, dict(row, reference="D3")])
    spec = dict(
        width_mm=400,
        height_mm=400,
        thickness_mm=3,
        bridge_mm=8,
        hole_mm=3,
        border_mm=20,
        tolerance_mm=0.15,
        process="laser",
        material=row["grade"],
        supplier=profile["name"],
        stock_reference="C3",
    )
    svg = (Path(__file__).parents[1] / "benchmarks/claustras-oxymax/feuille-renforce.svg").read_text()
    opened = cutting_workflow.create_svg_draft(svg, spec, "Motif", root=tmp_path / "drafts", workshop=profile)
    root = Path(opened["path"])
    assert {"CANTILEVER", "STOCK_TO_CONFIRM"} <= {f["code"] for f in opened["panels"][0]["findings"]}
    stored = workshop_profile.load(root)
    stored["profile"]["stock"][0]["availability"] = "confirmed"
    workshop_profile.save(root, stored["etag"], stored["profile"])
    changed = workshop_profile.load(root)
    changed["profile"]["rules"]["material"]["source"] = "Autre référence de document"
    workshop_profile.save(root, changed["etag"], changed["profile"])
    confirmed = projects.analyze_project(root)
    assert "STOCK_TO_CONFIRM" not in {f["code"] for f in confirmed["panels"][0]["findings"]}
    assert "BRIEF_SETTINGS_CHANGED" in {f["code"] for f in confirmed["panels"][0]["findings"]}
    copy = duplicate_project(root, confirmed["project"]["updated_utc"], root=tmp_path / "variants")
    assert copy["project"]["dirty"]
    variant_report = projects.analyze_project(copy["path"])
    assert "BRIEF_SETTINGS_CHANGED" in {f["code"] for f in variant_report["panels"][0]["findings"]}
    assert workshop_profile.load(copy["path"])["profile"]["stock"][0]["availability"] == "quote"
    assert read_json(root / "cutting-brief.json")["spec"]["stock_reference"] == "C3"

    # An unrelated save on a clean, newly analyzed drawing cannot rebind an old order.
    project = confirmed["project"]
    projects.configure(
        root,
        dict(project["settings"], panel_width_mm=390, panel_height_mm=390),
        project["mechanical"],
        project["raster"],
    )
    resized = projects.analyze_project(root)
    assert "STOCK_TO_CONFIRM" in {f["code"] for f in resized["panels"][0]["findings"]}
    stored = workshop_profile.load(root)
    stored["profile"]["rules"]["handling"]["source"] = "Manutention, révision 2"
    stored["profile"]["stock"][1]["availability"] = "confirmed"
    workshop_profile.save(root, stored["etag"], stored["profile"])
    changed = projects.analyze_project(root)
    assert {"STOCK_TO_CONFIRM", "BRIEF_SETTINGS_CHANGED"} <= {f["code"] for f in changed["panels"][0]["findings"]}
    bindings = changed["project"]["stock_geometry"]
    assert bindings["C3"] != bindings["D3"]
    variant = duplicate_project(root, changed["project"]["updated_utc"], root=tmp_path / "more-variants")
    analyzed = projects.analyze_project(variant["path"])
    assert "BRIEF_SETTINGS_CHANGED" in {f["code"] for f in analyzed["panels"][0]["findings"]}
