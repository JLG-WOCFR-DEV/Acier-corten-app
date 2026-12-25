"""Several distinct answers of one reinforcement search, and the compromises between them (G4, G5)."""

import pytest
from shapely.geometry import box

from oxypanel import corrections, projects
from oxypanel import reinforcement_search as rs
from oxypanel import reinforcement_solutions as so
from oxypanel.model import InputError
from test_reinforcement_search import SETTINGS, _analyze, _fake_factory, _project, _tongue


def _bridge(length, width=12):
    return {"kind": "bridge", "points": [[0, 0], [length, 0]], "width_mm": width, "fillet_radius_mm": 0}


FILLET = {"kind": "fillet", "center": [5, 5], "radius_mm": 5, "fillet_radius_mm": 1}


def _option(name, **change):
    return {
        "name": name,
        "status": "calculated",
        "reason": None,
        "steps": [_bridge(20)],
        "deflection_mm": 0.2,
        "added_mass_g": 10.0,
        "visible_length_mm": 20.0,
        "added_cut_mm": 40.0,
        "mass_kg": 5.0,
        "new_findings": [],
        **change,
    }


def test_a_bridge_over_the_limit_is_refused_with_its_length():
    assert so.over_long(_bridge(54), 54) is None
    assert so.over_long(_bridge(54), None) is None
    assert so.over_long(FILLET, 1) is None
    assert so.over_long(_bridge(54.04), 53.5) == "Pont de 54,0 mm, plus long que la limite de 53,5 mm."
    with pytest.raises(InputError, match="au moins 4 mm"):
        so.check_limit(2)


def test_other_answers_must_be_useful_and_draw_other_metal():
    original = box(0, 0, 100, 100)
    main = {"steps": [_bridge(54)], "geometry": original.union(box(100, 0, 154, 10)), "screen_mm": 0.5}

    def item(steps, extra, screen):
        return {"steps": steps, "geometry": original.union(extra), "screen_mm": screen}

    useless = item([FILLET], box(0, 100, 1, 101), 0.95)
    twin = item([_bridge(54)], box(100, 0, 154, 10.05), 0.5)
    short = item([_bridge(20)], box(0, 100, 20, 130), 0.6)
    light = item([_bridge(30)], box(0, 100, 30, 110), 0.7)
    options = {"baseline_mm": 1.0}
    chosen, admitted = so.pick(original, main, [useless, twin, short, light], **options)
    assert admitted == 0.75 and chosen == [short, light]
    # One geometry that is both the shortest and the lightest fills one place, not two.
    chosen, _ = so.pick(original, main, [useless, twin, short], **options)
    assert chosen == [short]
    assert so.pick(original, main, [useless, twin], **options)[0] == []
    # Rounding a corner is no link: it competes on its mass, and leaves the short link its place.
    corner = item([FILLET], box(0, 100, 5, 110), 0.72)
    assert so.pick(original, main, [short, light, corner], **options)[0] == [short, corner]
    # The main answer is already the shortest link and the lightest: a neighbouring bar adds nothing.
    neighbour = item([_bridge(16)], box(0, 100, 16, 130), 0.52)
    best = {"steps": [_bridge(15)], "geometry": original.union(box(100, 0, 115, 10)), "screen_mm": 0.5}
    assert so.pick(original, best, [neighbour, light], **options)[0] == []
    # A target held by the main answer has to be held by the others.
    chosen, admitted = so.pick(original, main, [short, light], **options, target_mm=0.65)
    assert admitted == 0.65 and chosen == [short]


def test_names_follow_the_calculated_figures_and_a_failure_earns_none():
    stiff = _option("a", deflection_mm=0.1, added_mass_g=20, visible_length_mm=54)
    short = _option("b", visible_length_mm=8, added_mass_g=9)
    failed = _option("c", status="to_calculate", reason="mémoire", deflection_mm=None, added_mass_g=1)
    so.name_roles([stiff, short, failed])
    assert (stiff["roles"], short["roles"], failed["roles"]) == (["min_deflection"], ["short_link", "min_mass"], [])
    rounded = _option("d", visible_length_mm=0, added_mass_g=2, steps=[FILLET])
    so.name_roles([stiff, short, rounded])
    assert (short["roles"], rounded["roles"]) == (["short_link"], ["min_mass"])
    so.name_roles([stiff, failed])
    assert stiff["roles"] == []


def test_a_better_deflection_hides_neither_overload_nor_new_finding():
    heavy = _option("heavy", deflection_mm=0.01, mass_kg=26, added_mass_g=1)
    risky = _option("risky", deflection_mm=0.02, new_findings=["CUT_DENSITY"], added_mass_g=1)
    plain = _option("plain")
    so.rank([heavy, risky, plain], handling_limit_kg=25.0, base_mass_kg=24.9)
    assert "26,00 kg" in heavy["excluded"][0] and "25 kg" in heavy["excluded"][0]
    assert risky["excluded"] == ["Ajoute des constats de découpe que le dessin actuel n’a pas."]
    # The excluded ones are better on every count, and still decide nothing.
    assert plain["excluded"] == [] and plain["beaten_by"] == []
    # Already over the limit as drawn: every option says it, none is set aside for it.
    so.rank([heavy, plain], handling_limit_kg=25.0, base_mass_kg=25.5)
    assert heavy["excluded"] == [] and heavy["two_people"] is True


def test_only_beaten_options_leave_the_compromises():
    stiff = _option("stiff", deflection_mm=0.1, added_mass_g=30, visible_length_mm=50, added_cut_mm=90)
    light = _option("light", deflection_mm=0.3, added_mass_g=5, visible_length_mm=10, added_cut_mm=20)
    worse = _option("worse", deflection_mm=0.301, added_mass_g=9, visible_length_mm=10, added_cut_mm=20)
    missed = _option("missed", status="to_calculate", reason="mémoire", deflection_mm=None)
    so.rank([stiff, light, worse, missed], target_mm=None)
    assert stiff["beaten_by"] == light["beaten_by"] == []
    assert worse["beaten_by"] == ["light"]
    assert missed["excluded"] == ["mémoire"] and missed["beaten_by"] == []
    so.rank([stiff, light], target_mm=0.2, max_bridge_length_mm=15)
    assert light["excluded"][0] == "Flèche visée non tenue."
    assert stiff["excluded"] == ["Pont de 20,0 mm, plus long que la limite de 15 mm."]


def _search(solve=None, **options):
    solve = solve or _fake_factory()(None, None, "calculix")
    base = dict(analyze=_analyze, max_rounds=2, candidates_per_round=6, verify_meshes_mm=(4.0,))
    return rs.search(_tongue(), SETTINGS, solve, **{**base, **options})


def test_each_other_answer_is_calculated_on_the_verification_mesh():
    calls = []
    found = _search(_fake_factory(calls)(None, None, "calculix"))
    assert 1 <= len(found["others"]) <= 2
    labels = [label for label, mesh in calls if mesh == 4.0]
    assert labels == ["verification-4-reference", "verification-4-renforce"] + [
        f"verification-4-solution-{n + 2}" for n in range(len(found["others"]))
    ]
    shapes = [found["geometry"], *(item["geometry"] for item in found["others"])]
    for index, first in enumerate(shapes):
        assert not any(so.same_metal(first, second, _tongue()) for second in shapes[index + 1 :])
    for item in found["others"]:
        assert item["verification"][0]["final_mm"] <= found["report"]["alternatives_admitted_mm"] * 1.05
    assert _search(alternatives=False)["others"] == []


def _too_open(margin_mm2):
    """OPEN_AREA until the panel has gained this much metal."""
    needed = _tongue().area + margin_mm2

    def analyze(geometry):
        if geometry.area >= needed:
            return {"findings": []}
        evidence = {
            "open_area_percent": 100 * (1 - geometry.area / 60000),
            "threshold_percent": 100 * (1 - needed / 60000),
        }
        return {
            "findings": [{"code": "OPEN_AREA", "severity": "warning", "position_mm": [100, 150], "evidence": evidence}]
        }

    return analyze


def test_each_other_answer_gets_the_cutting_repairs_of_the_main_one():
    analyze, calls = _too_open(1200), []
    raw = _search(analyze=analyze, repair=False)
    assert raw["others"] and all(rs.finding_codes(analyze(item["geometry"])) for item in raw["others"])
    solve = _fake_factory(calls)(None, None, "calculix")
    found = _search(solve, analyze=analyze)
    assert len(found["others"]) == len(raw["others"])
    for before, item in zip(raw["others"], found["others"]):
        assert not rs.finding_codes(analyze(item["geometry"]))
        # The option stays the one that was picked, with its repairs behind.
        assert item["steps"][: len(before["steps"])] == before["steps"] and len(item["steps"]) > len(before["steps"])
        assert item["repair"]["findings_before"] == ["OPEN_AREA"] and item["repair"]["findings_after"] == []
        assert item["screen_mm"] <= item["repair"]["allowed_mm"]
    shapes = [found["geometry"], *(item["geometry"] for item in found["others"])]
    for index, first in enumerate(shapes):
        assert not any(so.same_metal(first, second, _tongue()) for second in shapes[index + 1 :])
    # One folder per run: two answers never write under the same label.
    screened = [label for label, mesh in calls if mesh != 4.0]
    assert len(screened) == len(set(screened)) and any(
        label.startswith("solution-2-correction-1") for label in screened
    )


def test_repairs_that_would_draw_a_kept_answer_leave_the_option_as_screened(monkeypatch):
    raw = _search(analyze=_too_open(1200), repair=False)
    main = raw["geometry"]
    monkeypatch.setattr(rs, "_repair", lambda *_: ({}, main, [], {"max_displacement_mm": 0.1}))
    context = {"original": _tongue(), "progress": lambda message: None}
    kept = [(item["geometry"], item["steps"]) for item in raw["others"]]
    others = rs._repair_others(context, main, raw["others"], 0.3, 0.02, 3, None)
    assert [(item["geometry"], item["steps"]) for item in others] == kept
    assert not any("repair" in item for item in others)


def test_the_bridge_limit_is_searched_for_and_explained():
    free = _search()
    lengths = [so.visible_length([step]) for step in free["steps"] if step["kind"] == "bridge"]
    limit = max(lengths) - 1
    held = _search(max_bridge_length_mm=limit)
    assert held["report"]["max_bridge_length_mm"] == limit
    kept = [*held["steps"], *(step for item in held["others"] for step in item["steps"])]
    assert all(so.over_long(step, limit) is None for step in kept)
    reasons = [entry["reason"] or "" for entry in held["report"]["rounds"][0]["candidates"]]
    assert any("plus long que la limite" in reason for reason in reasons)


def _failing(only):
    def factory(case, work, solver):
        solve = _fake_factory()(case, work, solver)

        def run(geometry, mesh_mm, label):
            if only in label:
                raise InputError("Mémoire insuffisante")
            return solve(geometry, mesh_mm, label)

        return run

    return factory


def _project_search(root, factory, **options):
    base = dict(max_rounds=2, verify_mesh_mm=4.0, repair_findings=False, solver_factory=factory)
    return rs.search_project(root, 1, **{**base, **options})


def metal_area(root):
    return projects.snapshot(root)["panels"][0]["metrics"]["metal_area_mm2"]


def test_project_answers_are_ordinary_proposals_that_apply_undo_and_redo(tmp_path):
    root = _project(tmp_path)
    answer = _project_search(root, _fake_factory())
    solutions = answer["reinforcement_search"]["solutions"]
    others = answer["alternatives"]
    assert [item["proposal_id"] for item in solutions] == [None, *(item["id"] for item in others)]
    assert all(item["status"] == "calculated" and item["mesh_mm"] == 4.0 for item in solutions)
    chosen = others[0]
    assert chosen["reinforcement_search"]["added_mass_g"] == solutions[1]["added_mass_g"]
    before = projects.snapshot(root)["project"]["active_revision"]
    applied = corrections.apply(root, chosen["id"])["project"]["active_revision"]
    assert applied != before
    kept = metal_area(root)
    assert kept == pytest.approx(chosen["after"]["metrics"]["metal_area_mm2"])
    assert corrections.history(root, -1)["project"]["active_revision"] != applied
    assert metal_area(root) == pytest.approx(chosen["before"]["metrics"]["metal_area_mm2"])
    corrections.history(root, 1)
    assert metal_area(root) == pytest.approx(kept)


def test_an_answer_that_could_not_be_calculated_says_so_without_a_proposal(tmp_path):
    root = _project(tmp_path)
    answer = _project_search(root, _failing("solution-2"))
    failed = answer["reinforcement_search"]["solutions"][1]
    assert failed["status"] == "to_calculate" and failed["proposal_id"] is None and failed["deflection_mm"] is None
    assert failed["excluded"] == ["Mémoire insuffisante"] and failed["roles"] == []
    assert len(list((root / "proposals").iterdir())) == 1 + len(answer.get("alternatives", []))


def test_an_interrupted_search_leaves_no_proposal_at_all(tmp_path, monkeypatch):
    root = _project(tmp_path)
    original, count = corrections._propose, []

    def stop_at_the_last(*args, **kwargs):
        count.append(1)
        if "solutions" in kwargs["extra"]["reinforcement_search"]:
            raise KeyboardInterrupt
        return original(*args, **kwargs)

    monkeypatch.setattr(corrections, "_propose", stop_at_the_last)
    with pytest.raises(KeyboardInterrupt):
        _project_search(root, _fake_factory())
    assert len(count) > 1
    assert not list((root / "proposals").glob("proposal-*"))
