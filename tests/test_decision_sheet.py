"""Tests for the unified 5-question project decision sheet."""

from oxypanel import projects
from oxypanel.decision_sheet import QUESTION_IDS, build_decision_sheet


def _svg_panel():
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" width="300mm" height="400mm" viewBox="0 0 300 400">'
        '<path fill-rule="evenodd" d="M0 0H300V400H0Z M40 40H260V360H40Z"/>'
        "</svg>"
    )


def test_decision_sheet_attached_to_snapshot_with_five_questions_and_no_average_score(tmp_path):
    svg = tmp_path / "panel.svg"
    svg.write_text(_svg_panel())
    project_dir = tmp_path / "proj"
    snap = projects.new_project(project_dir, svg, settings={"panel_width_mm": 300, "panel_height_mm": 400})
    assert "decision_sheet" in snap
    sheet = snap["decision_sheet"]
    assert sheet["schema_version"] == 1
    assert sheet["purpose"] == "project_decision_sheet"
    assert sheet["no_average_score"] is True
    assert [q["id"] for q in sheet["questions"]] == list(QUESTION_IDS)
    # Before analysis, drawing fidelity / usage / cutting / behavior / supplier all need proof
    assert sheet["overall_status"] == "missing"

    analyzed = projects.analyze_project(project_dir)
    sheet2 = analyzed["decision_sheet"]
    assert sheet2["revision_id"] == analyzed["project"]["active_revision"]
    assert sheet2["technical_verdict"] is not None
    assert len(sheet2["technical_verdict"]["criteria"]) == 6
    by_id = {q["id"]: q for q in sheet2["questions"]}
    # Drawing analyzed, waiting for author review
    assert by_id["drawing_fidelity"]["status"] == "review"
    # Usage has occlusion bands measured, sightlines still to verify
    assert by_id["usage_fit"]["status"] == "review"
    # Supplier has no transmission yet
    assert by_id["supplier_acceptance"]["status"] == "missing"


def test_single_blocked_criterion_surfaces_as_overall_blocked_never_averaged():
    fake_snapshot = {
        "project": {
            "active_revision": "rev-0001",
            "dirty": False,
            "site": {"supports": "two_posts", "wind_pressure_kN_m2": 0.6},
        },
        "cutting_review": {"status": "accepted"},
        "dossier_review": {"status": "accepted"},
        "workshop_delivery": {
            "entries": [
                {"current": True, "declaration": {"recipient": "Oxymax", "declared_utc": "2026-12-14T10:00:00Z"}}
            ]
        },
        "panels": [
            {
                "index": 1,
                "findings": [{"code": "SHEET_FORMAT", "severity": "error", "message": "Trop grand"}],
                "metrics": {
                    "open_area_percent": 30.0,
                    "occlusion": {"height_bands": [{"bottom_mm": 0, "top_mm": 400, "occluded_0_deg": 0.7, "occluded_45_deg": 0.8}]},
                },
                "verdict": {
                    "schema_version": 1,
                    "status": "blocked",
                    "label": "Non découpable selon les seuils provisoires",
                    "source": "confirmed",
                    "criteria": [
                        {"criterion": "cutting", "label": "Découpe", "status": "ok", "status_label": "Découpable", "source": "confirmed", "source_text": "profil atelier confirmé", "finding_indices": [], "codes": [], "detail": ""},
                        {"criterion": "stiffness", "label": "Rigidité", "status": "ok", "status_label": "Conforme", "source": "declared", "source_text": "valeurs déclarées", "finding_indices": [], "codes": [], "detail": ""},
                        {"criterion": "flatness", "label": "Planéité", "status": "ok", "status_label": "Conforme", "source": "confirmed", "source_text": "profil atelier confirmé", "finding_indices": [], "codes": [], "detail": ""},
                        {"criterion": "format", "label": "Format", "status": "blocked", "status_label": "Non conforme", "source": "confirmed", "source_text": "profil atelier confirmé", "finding_indices": [0], "codes": ["SHEET_FORMAT"], "detail": ""},
                        {"criterion": "thickness", "label": "Épaisseur", "status": "ok", "status_label": "Conforme", "source": "confirmed", "source_text": "profil atelier confirmé", "finding_indices": [], "codes": [], "detail": ""},
                        {"criterion": "handling", "label": "Manutention", "status": "ok", "status_label": "Conforme", "source": "confirmed", "source_text": "profil atelier confirmé", "finding_indices": [], "codes": [], "detail": ""},
                    ],
                },
            }
        ],
        "runs": [
            {
                "id": "r1",
                "solver": "aster",
                "current": True,
                "execution_status": "completed",
                "results": {
                    "max_displacement_mm": 2.1,
                    "max_von_mises_MPa": 80.0,
                    "numerical_status": "satisfactory",
                    "model_assessment": {"status": "no_limit_detected"},
                },
            }
        ],
    }
    sheet = build_decision_sheet(
        fake_snapshot,
        privacy_measurement={"verdict": "met", "least_favourable": 0, "situations": [{
            "name": "Voisin debout", "verdict": "met", "visible_fraction": 0.25, "breakdown": {"through_gap": 0.0},
            "limit": {"sense": "at_most", "visible_percent": 30, "tolerance_points": 0}}]},
    )
    by_id = {q["id"]: q for q in sheet["questions"]}
    assert by_id["drawing_fidelity"]["status"] == "ready"
    assert by_id["usage_fit"]["status"] == "ready"
    assert by_id["installed_behavior"]["status"] == "ready"
    assert by_id["supplier_acceptance"]["status"] == "review"
    assert by_id["cutting_readiness"]["status"] == "blocked"
    # Even with 3 ready and 1 review, 1 blocked makes overall_status == "blocked"!
    assert sheet["overall_status"] == "blocked"
    assert sheet["counts"]["blocked"] == 1
    assert sheet["counts"]["ready"] == 3
    # Evidence lines use French decimal commas and French wording (no English status or support codes).
    assert "Ajour global mesuré : 30,0 %" in by_id["usage_fit"]["evidence"]
    behavior_evidence = "\n".join(by_id["installed_behavior"]["evidence"])
    assert "deux poteaux (bords verticaux)" in behavior_evidence
    assert "0,6 kN/m²" in behavior_evidence
    assert "2,10 mm" in behavior_evidence
    assert "80,0 MPa" in behavior_evidence
    assert "convergence : critères enregistrés satisfaits" in behavior_evidence
    assert "satisfactory" not in behavior_evidence
    assert "two_posts" not in behavior_evidence


def test_stale_transmission_never_transfers_approval_to_new_revision():
    snap = {
        "project": {"active_revision": "rev-0002", "dirty": False},
        "panels": [],
        "runs": [],
        "workshop_delivery": {
            "entries": [
                {"current": False, "declaration": {"recipient": "Oxymax", "declared_utc": "2026-12-10T09:00:00Z"}}
            ]
        },
    }
    sheet = build_decision_sheet(snap)
    sup = next(q for q in sheet["questions"] if q["id"] == "supplier_acceptance")
    assert sup["status"] == "review"
    assert "aucun accord ne se transfère" in sup["summary"] and sup["next_action"] == "transmit"
