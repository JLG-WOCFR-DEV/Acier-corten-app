import pytest

from oxypanel import project_comparison as comparison, projects
from oxypanel.mechanical import manifest
from oxypanel.mechanical_case import MechanicalCase, read_geometry, read_json, write_json
from oxypanel.model import InputError
from test_variant_study import prepared, write_result


def calculate(
    root,
    monkeypatch,
    thickness=3,
    pressure=None,
    material=None,
    hole=False,
    study=False,
    stress_method=None,
    numerical_status=None,
):
    root = prepared(root, hole=hole)
    p = projects.load(root)[1]
    p["settings"]["thickness_mm"] = thickness
    if pressure is not None:
        p["mechanical"]["loads"]["pressure_MPa"] = pressure
    if material is not None:
        p["mechanical"]["material"]["E_MPa"] = material
    projects.configure(root, p["settings"], p["mechanical"], p["raster"])
    projects.analyze_project(root)

    def run(case_path, solver, out):
        case, source = MechanicalCase.load(case_path)
        write_result(out, case, read_geometry(case, source), "study" if study else "run")
        result = out / ("study.json" if study else "run.json")
        value = read_json(result)
        if stress_method is not None:
            value["results"]["stress_method"] = stress_method
        if numerical_status is not None:
            value["numerical_status"] = numerical_status
        write_json(result, value)
        manifest(out)
        return value

    monkeypatch.setattr(projects, "run_study" if study else "run_case", run)
    projects.calculate_project(root, 1, "aster", study=study)
    return root


def selections(a, b):
    choices = comparison.choices([str(a), str(b)])
    return [
        {"path": p["path"], "run_id": p["runs"][0]["id"], "signature": p["runs"][0]["signature"]}
        for p in choices["projects"]
    ]


def files(*roots):
    return {str(p): p.read_bytes() for root in roots for p in root.rglob("*") if p.is_file()}


def test_thickness_results_remain_historical_and_readonly(tmp_path, monkeypatch):
    a = calculate(tmp_path / "a", monkeypatch, thickness=3)
    b = calculate(tmp_path / "b", monkeypatch, thickness=1)
    p = projects.load(b)[1]
    p["settings"]["thickness_mm"] = 2
    projects.configure(b, p["settings"], p["mechanical"], p["raster"])
    before = files(a, b)
    first, second = comparison.choices([str(a), str(b)])["projects"]
    panel = first["geometry"]["panels"][0]
    assert panel["svg"].startswith("<svg") and panel["mass_kg"] > 0
    assert 0 < panel["occlusion_percent"] <= 100 and isinstance(panel["codes"], list)
    assert not second["geometry"]["panels"] and second["geometry"]["reason"]
    left, right = selections(a, b)

    def no_solver(*args, **kwargs):
        pytest.fail("Comparison must not start a solver")

    monkeypatch.setattr(projects, "run_case", no_solver)
    result = comparison.compare(left, right, False)
    assert result["compatible"] and result["views"] is None
    assert [r["thickness_mm"] for r in result["results"]] == [3, 1]
    assert [r["current"] for r in result["results"]] == [True, False]
    assert result["delta_b_minus_a"]["mass_kg"] < 0
    assert result["delta_b_minus_a"]["max_displacement_mm"] > 0
    assert result["qualification_status"] == "not_evaluated"
    assert files(a, b) == before
    # Missing fields preserve the table but never fabricate a view.
    with_views = comparison.compare(left, right)
    assert with_views["views"] is None and with_views["view_reasons"]


@pytest.mark.parametrize(
    "change,label",
    [({"pressure": 0.008}, "Charges"), ({"material": 190000}, "Matériau"), ({"hole": True}, "Géométrie")],
)
def test_context_mismatch_prevents_deltas_and_shared_views(tmp_path, monkeypatch, change, label):
    a = calculate(tmp_path / "a", monkeypatch)
    b = calculate(tmp_path / "b", monkeypatch, **change)

    def no_view(*args):
        pytest.fail("Incompatible contexts must not load shared fields")

    monkeypatch.setattr(comparison, "project_view", no_view)
    result = comparison.compare(*selections(a, b))
    assert not result["compatible"] and result["delta_b_minus_a"] is None and result["views"] is None
    peaks = [max(abs(row["metrics"][k]) for k in ("min_uz_mm", "max_uz_mm")) for row in result["results"]]
    assert result["normal_peak_delta_mm"] == (peaks[1] - peaks[0] if change.get("hole") else None)
    assert any(label in reason for reason in result["differences"])
    assert all(row["metrics"] for row in result["results"])


def test_modified_selection_and_tampered_results_are_refused(tmp_path, monkeypatch):
    a = calculate(tmp_path / "a", monkeypatch)
    b = calculate(tmp_path / "b", monkeypatch)
    left, right = selections(a, b)
    p = projects.load(b)[1]
    p["settings"]["thickness_mm"] = 2
    projects.configure(b, p["settings"], p["mechanical"], p["raster"])
    with pytest.raises(InputError, match="actualisez"):
        comparison.compare(left, right, False)
    left, right = selections(a, b)
    result = next(b.glob("calculations/*/result/run.json"))
    result.write_text("{}")
    listed = comparison.choices([str(a), str(b)])
    row = listed["projects"][1]["runs"][0]
    assert not row["usable"] and row["metrics"] is None and row["reason"]
    with pytest.raises(InputError):
        comparison.compare(left, right, False)


def test_result_changes_while_loading_views_invalidate_table_too(tmp_path, monkeypatch):
    a = calculate(tmp_path / "a", monkeypatch)
    b = calculate(tmp_path / "b", monkeypatch)

    def changed(root, *args):
        p = projects.load(root)[1]
        p["name"] += " changed"
        projects.save(root, p)
        return {"stress": {"max_MPa": 4}}

    monkeypatch.setattr(comparison, "project_view", changed)
    with pytest.raises(InputError, match="actualisez"):
        comparison.compare(*selections(a, b))


@pytest.mark.parametrize("value", [None, True, -1])
def test_invalid_amplitude_never_leaks_as_a_success(tmp_path, monkeypatch, value):
    a = calculate(tmp_path / "a", monkeypatch)
    b = calculate(tmp_path / "b", monkeypatch)
    result = next(b.glob("calculations/*/result/run.json"))
    data = read_json(result)
    data["results"]["max_displacement_mm"] = value
    write_json(result, data)
    manifest(result.parent)
    row = comparison.choices([str(a), str(b)])["projects"][1]["runs"][0]
    assert not row["usable"] and row["metrics"] is None and row["signature"] is None


def test_same_project_and_invalid_selection_are_refused(tmp_path, monkeypatch):
    a = calculate(tmp_path / "a", monkeypatch)
    for paths in (None, [], [str(a)], [str(a), str(a / ".." / "project")]):
        with pytest.raises(InputError):
            comparison.choices(paths)
    with pytest.raises(InputError):
        comparison.compare({}, {}, False)


def test_changed_proof_manifest_is_refused_even_with_a_new_selection(tmp_path, monkeypatch):
    a = calculate(tmp_path / "a", monkeypatch)
    b = calculate(tmp_path / "b", monkeypatch)
    left, right = selections(a, b)
    folder = next(b.glob("calculations/*/result"))
    (folder / "extra.txt").write_text("additional recorded evidence")
    manifest(folder)
    row = comparison.choices([str(a), str(b)])["projects"][1]["runs"][0]
    assert not row["usable"] and row["signature"] is None
    with pytest.raises(InputError):
        comparison.compare(left, right, False)


def test_stress_method_change_blocks_automatic_deltas(tmp_path, monkeypatch):
    a = calculate(tmp_path / "a", monkeypatch)
    b = calculate(tmp_path / "b", monkeypatch, stress_method="different extraction")
    compared = comparison.compare(*selections(a, b), with_views=False)
    assert not compared["compatible"] and compared["delta_b_minus_a"] is None
    assert any("Méthodes" in reason for reason in compared["differences"])


def test_nonconverged_study_stays_nonconverged_in_comparison(tmp_path, monkeypatch):
    a = calculate(tmp_path / "a", monkeypatch, study=True, numerical_status="not_converged")
    b = calculate(tmp_path / "b", monkeypatch, study=True, numerical_status="not_converged")
    compared = comparison.compare(*selections(a, b), with_views=False)
    assert compared["compatible"]
    assert [row["numerical_status"] for row in compared["results"]] == ["not_converged", "not_converged"]
    assert all(row["study"] for row in compared["results"])
    assert "numerical_status" not in compared


def cuttings(a, b):
    return [{"path": str(root), "panel": 1, "revision": projects.load(root)[1]["active_revision"]} for root in (a, b)]


def test_cuttings_of_one_size_give_the_metal_added_and_removed(tmp_path):
    a, b = prepared(tmp_path / "a"), prepared(tmp_path / "b", hole=True)
    before = files(a, b)
    result = comparison.compare_cuttings(*cuttings(a, b))
    plain, holed = result["sides"]
    difference = result["difference"]
    assert difference["added_metal_mm2"] == 0 and difference["removed_metal_mm2"] > 0
    assert "<path" in difference["removed_svg"]
    removed = difference["removed_metal_mm2"] * holed["thickness_mm"] * holed["density_kg_m3"] * 1e-9
    assert plain["mass_kg"] - holed["mass_kg"] == pytest.approx(removed)
    assert result["same_rules"] and result["limits"] == []
    assert files(a, b) == before
    left, right = cuttings(a, b)
    back = comparison.compare_cuttings(right, left)["difference"]
    assert back["added_metal_mm2"] == pytest.approx(removed / holed["thickness_mm"] / holed["density_kg_m3"] * 1e9)


def test_a_photograph_and_its_corrected_outline_count_findings_under_the_same_rules(tmp_path, monkeypatch):
    a, b = prepared(tmp_path / "a"), prepared(tmp_path / "b")
    read = comparison._cutting

    def photographed(selection):
        *side, rules = read(selection)
        return (*side, {**rules, "source_mm_per_pixel": 5.7} if selection["path"] == str(a) else rules)

    monkeypatch.setattr(comparison, "_cutting", photographed)
    assert comparison.compare_cuttings(*cuttings(a, b))["same_rules"]


def test_cuttings_of_two_sizes_or_limits_say_what_cannot_be_compared(tmp_path):
    a, b = prepared(tmp_path / "a"), prepared(tmp_path / "b")
    p = projects.load(b)[1]
    p["settings"].update(
        panel_width_mm=p["settings"]["panel_width_mm"] * 2,
        panel_height_mm=p["settings"]["panel_height_mm"] * 2,
        ligament_alert_mm=10,
    )
    projects.configure(b, p["settings"], p["mechanical"], p["raster"])
    with pytest.raises(InputError):
        comparison.compare_cuttings(*cuttings(a, b))
    projects.analyze_project(b)
    result = comparison.compare_cuttings(*cuttings(a, b))
    assert result["difference"] is None and not result["same_rules"]
    assert {"key": "bridges", "a": 8, "b": 10} in result["limits"]
    stale = cuttings(a, b)
    stale[1]["revision"] = stale[0]["revision"]
    with pytest.raises(InputError, match="actualisez"):
        comparison.compare_cuttings(*stale)
    for bad in ({}, {**stale[0], "panel": 2}, {**stale[0], "panel": True}):
        with pytest.raises(InputError):
            comparison.compare_cuttings(bad, cuttings(a, b)[1])


def test_conflicts_give_both_values_of_each_refused_condition(tmp_path, monkeypatch):
    a = calculate(tmp_path / "a", monkeypatch)
    b = calculate(tmp_path / "b", monkeypatch, pressure=0.008, material=190000)
    result = comparison.compare(*selections(a, b))
    rows = {row["key"]: (row["a"], row["b"]) for row in result["conflicts"]}
    assert set(rows) == {"loads.pressure_MPa", "material.E_MPa"}
    assert rows["loads.pressure_MPa"][1] == 0.008 and rows["material.E_MPa"][1] == 190000
    same = comparison.compare(*selections(a, calculate(tmp_path / "c", monkeypatch)))
    assert same["compatible"] and same["conflicts"] == []


def test_slivers_of_the_overlay_are_neither_metal_added_nor_removed():
    from shapely.geometry import box
    from oxypanel.corrections import difference_layers, metal_change
    from oxypanel.model import Settings

    before = box(0, 0, 100, 80)
    after = box(1e-10, 0, 100, 80).union(box(100, 20, 110, 30))
    added, removed = metal_change(before, after)
    assert added.area == pytest.approx(100) and removed.is_empty
    layers = difference_layers(before, after, Settings(panel_width_mm=120, panel_height_mm=80))
    assert "<path" in layers["added_svg"] and "<path" not in layers["removed_svg"]
