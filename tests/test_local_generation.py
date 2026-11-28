from pathlib import Path

import pytest
from oxypanel import local_generation as ai
from oxypanel.cutting_workflow import create_svg_draft
from oxypanel.mechanical_case import read_json
from oxypanel.model import InputError


SPEC = dict(
    width_mm=400,
    height_mm=400,
    thickness_mm=3,
    bridge_mm=8,
    hole_mm=3,
    border_mm=20,
    tolerance_mm=0.15,
    process="laser",
    supplier="Atelier pilote",
    material="S235J2W",
)
SVG = (Path(__file__).parents[1] / "benchmarks/claustras-oxymax/feuille-renforce.svg").read_text()


def test_two_variants_strict_read_and_archive(tmp_path, monkeypatch):
    model = iter(["<svg/>", SVG, SVG])
    monkeypatch.setattr(ai, "_complete", lambda *args: ("modèle d’essai", next(model)))
    data = ai.generate("Feuillage", SPEC, None, 30, 5)
    rows = data["candidates"]
    assert [row["check"] is not None for row in rows] == [False, True, True]
    archive = dict(
        selected=1,
        target=30,
        tolerance=5,
        candidates=[{k: r[k] for k in ("variant", "attempt", "raw", "seconds", "model")} for r in rows],
    )
    draft = create_svg_draft(rows[1]["raw"], SPEC, "Feuillage", generation=archive, root=tmp_path)
    assert draft["project"]["import_origin"]["provenance"]["kind"] == "generated_local"
    assert read_json(Path(draft["path"]) / "cutting-brief.json")["generation"] == archive
    with pytest.raises(InputError, match="diffère"):
        ai.validate_archive(archive, "autre")


def test_refused_response_preserves_previous_candidate(monkeypatch):
    def responses(messages, *args):
        if "Variante 1" in messages[0]["content"]:
            return "test", SVG
        raise InputError("Serveur indisponible")

    monkeypatch.setattr(ai, "_complete", responses)
    result = ai.generate("Feuilles", SPEC, None, 30, 5)
    assert result["failure"] and result["candidates"][0]["check"]


def test_model_parameters_reach_feedback_and_edited_archive(tmp_path, monkeypatch):
    import json

    params = json.dumps(dict(opening="bamboo", rows=8, columns=8, fill=90, alternate=True))
    messages = []

    def complete(prompt, *args):
        messages.append(list(prompt))
        return "local pilot", params

    monkeypatch.setattr(ai, "_complete", complete)
    response = ai.generate("Bambou", SPEC, None, 10, 1)
    assert any(len(m) > 1 and m[1]["content"] == params for m in messages)
    candidates = [
        {k: row[k] for k in ("model", "raw", "variant", "attempt", "seconds", "model_output")}
        for row in response["candidates"]
    ]
    assert candidates[0]["model_output"] == params
    archive = dict(candidates=candidates, selected=0, target=10, tolerance=1, edited=True, prompt="Bambou")
    draft = create_svg_draft(SVG, SPEC, "Retouche manuelle", generation=archive, root=tmp_path)
    assert "retouché" in draft["project"]["import_origin"]["provenance"]["reference"]


def test_protected_zone_checked_in_both_design_paths(tmp_path, monkeypatch):
    import json
    from oxypanel.cutting_workflow import check_svg

    spec = dict(SPEC, protected_zones=[[150, 30, 20, 20]])
    assert "PROTECTED_ZONE_CUT" in {f["code"] for f in check_svg(SVG, spec)["findings"]}
    params = json.dumps(dict(opening="leaf", rows=4, columns=4, fill=80, alternate=True))
    monkeypatch.setattr(ai, "_complete", lambda *args: ("pilot", params))
    generated = ai.generate("Feuille", spec, None, 30, 5)
    assert all("PROTECTED_ZONE_CUT" not in {f["code"] for f in c["check"]["findings"]} for c in generated["candidates"])
    # Protected zones must not pull occlusion off target: active cells scale up to compensate.
    assert abs((100 - generated["candidates"][0]["check"]["metrics"]["open_area_percent"]) - 30) <= 5
    monkeypatch.setattr(ai, "_complete", lambda *args: ("pilot", SVG))
    free = ai.generate("Feuille", spec, None, 30, 5, "svg")
    assert free["candidates"][0]["check"]["geometry_status"] == "rejected"


def test_parametric_retry_asks_for_json_parameters(monkeypatch):
    import json

    params = json.dumps(dict(opening="bamboo", rows=8, columns=8, fill=90, alternate=True))
    seen = []

    def complete(messages, *args):
        seen.append(list(messages))
        return "local pilot", params

    monkeypatch.setattr(ai, "_complete", complete)
    ai.generate("Bambou", SPEC, None, 10, 1, "parametric")
    retry = next(m[-1]["content"] for m in seen if len(m) > 1)
    assert "paramètres JSON" in retry and "SVG complet" not in retry
