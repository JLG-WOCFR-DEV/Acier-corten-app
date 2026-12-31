"""Roadmap J2: step-by-step coupon reading evaluation and dated workshop profile update proposals."""

import pytest

from oxypanel import coupon_calibration, coupon_record, projects, workshop_profile
from oxypanel.model import InputError


def _project_with_coupon(tmp_path, series=("bridges", "slots", "radii", "density", "necks")):
    svg = tmp_path / "panel.svg"
    svg.write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" width="300mm" height="400mm" viewBox="0 0 300 400">'
        '<path fill-rule="evenodd" d="M0 0H300V400H0Z M40 40H260V360H40Z"/></svg>'
    )
    root = tmp_path / "proj"
    projects.new_project(root, svg, settings={"panel_width_mm": 300, "panel_height_mm": 400, "thickness_mm": 3})
    snap = projects.analyze_project(root)
    exported = coupon_record.export(
        root,
        str(tmp_path / "coupon.zip"),
        {"series": list(series), "step": "wide"},
        snap["project"]["active_revision"],
    )
    coupon = next(c for c in exported["project_snapshot"]["project"]["coupons"] if c["id"] == exported["coupon_id"])
    return root, coupon


def test_incomplete_series_never_produces_a_threshold_and_is_refused_on_apply(tmp_path):
    root, coupon = _project_with_coupon(tmp_path, series=("bridges", "slots"))
    before_profile = workshop_profile.load(root)
    # Record only 3 of the 5 bridge specimens: series stays incomplete.
    bridge_specimens = [s for s in coupon["specimens"] if s["id"].startswith("P")]
    coupon_record.measure(
        root,
        coupon["id"],
        coupon["archive_sha256"],
        {
            "measured_on": "2026-12-20",
            "person": "Jérôme",
            "instrument": "Pied à coulisse",
            "rows": [
                {"id": s["id"], "value": s["nominal"], "uncertainty": 0.05, "observation": "Propre"}
                for s in bridge_specimens[:3]
            ],
        },
    )
    proposed = coupon_calibration.propose(root, coupon["id"], coupon["archive_sha256"])
    assert proposed["rules_changed"] is False
    assert proposed["proposals"] == []
    bridges_status = next(s for s in proposed["series_status"] if s["key"] == "bridges")
    assert bridges_status["complete"] is False
    assert bridges_status["proposed_value"] is None
    assert bridges_status["missing_ids"] == [s["id"] for s in bridge_specimens[3:]]
    # Propose never writes the workshop profile.
    assert workshop_profile.load(root)["etag"] == before_profile["etag"]

    with pytest.raises(InputError, match="série incomplète"):
        coupon_calibration.apply(
            root,
            coupon["id"],
            coupon["archive_sha256"],
            proposed["profile_etag"],
            ["bridges"],
            "Jérôme",
        )
    assert workshop_profile.load(root)["etag"] == before_profile["etag"]


def test_complete_series_proposes_conservative_dated_thresholds_and_applies_only_selected_rules(tmp_path):
    root, coupon = _project_with_coupon(tmp_path, series=("bridges", "slots", "density", "necks"))
    bridge_specimens = sorted([s for s in coupon["specimens"] if s["id"].startswith("P")], key=lambda s: s["nominal"])
    slot_specimens = sorted([s for s in coupon["specimens"] if s["id"].startswith("F")], key=lambda s: s["nominal"])
    density_specimens = sorted([s for s in coupon["specimens"] if s["id"].startswith("D")], key=lambda s: s["nominal"])
    neck_specimens = sorted([s for s in coupon["specimens"] if s["id"].startswith("C")], key=lambda s: s["nominal"])
    ref_m1 = next(s for s in coupon["specimens"] if s["id"] == "M1")

    rows = [
        # Reference M1 off by 0.6 mm (> uncertainty 0.05) -> must emit a reference warning.
        {"id": ref_m1["id"], "value": ref_m1["nominal"] - 0.6, "uncertainty": 0.05, "observation": "Écart d'échelle"},
        # Bridges: smallest burnt away, second damaged, third..fifth intact -> threshold must be third nominal.
        {"id": bridge_specimens[0]["id"], "value": 0.0, "uncertainty": 0.05, "observation": "Pont brûlé"},
        {"id": bridge_specimens[1]["id"], "value": bridge_specimens[1]["nominal"], "uncertainty": 0.05, "observation": "Bord cassé"},
        *[
            {"id": s["id"], "value": s["nominal"] - 0.02, "uncertainty": 0.05, "observation": "Net"}
            for s in bridge_specimens[2:]
        ],
        # Slots: all intact -> threshold is smallest nominal.
        *[
            {"id": s["id"], "value": s["nominal"], "uncertainty": 0.05, "observation": "Ouvert"}
            for s in slot_specimens
        ],
        # Density: highest warped -> threshold is second highest intact nominal.
        *[
            {"id": s["id"], "value": s["nominal"], "uncertainty": 0.5, "observation": "Plat"}
            for s in density_specimens[:-1]
        ],
        {"id": density_specimens[-1]["id"], "value": density_specimens[-1]["nominal"], "uncertainty": 0.5, "observation": "Tôle voilée"},
        # Necks: complete, kept as observation only (no direct profile rule).
        *[
            {"id": s["id"], "value": s["nominal"], "uncertainty": 0.05, "observation": "Net"}
            for s in neck_specimens
        ],
    ]
    coupon_record.measure(
        root,
        coupon["id"],
        coupon["archive_sha256"],
        {"measured_on": "2026-12-21", "person": "Jérôme", "instrument": "Pied à coulisse Mitutoyo", "rows": rows},
    )

    proposed = coupon_calibration.propose(root, coupon["id"], coupon["archive_sha256"])
    assert len(proposed["reference_warnings"]) == 1 and "M1" in proposed["reference_warnings"][0]
    by_rule = {item["rule_key"]: item for item in proposed["proposals"]}
    assert set(by_rule) == {"bridges", "slots", "cut_density"}
    assert by_rule["bridges"]["value"] == round(bridge_specimens[2]["nominal"], 2)
    assert by_rule["slots"]["value"] == round(slot_specimens[0]["nominal"], 2)
    assert by_rule["cut_density"]["value"] == round(density_specimens[-2]["nominal"], 2)
    assert by_rule["bridges"]["measured_on"] == "2026-12-21"
    necks_status = next(s for s in proposed["series_status"] if s["key"] == "necks")
    assert necks_status["complete"] is True and necks_status["rule_key"] is None

    # Unnamed workshop profile refuses anonymous confirmation.
    with pytest.raises(InputError, match="Nommez d’abord l’atelier"):
        coupon_calibration.apply(
            root,
            coupon["id"],
            coupon["archive_sha256"],
            proposed["profile_etag"],
            ["bridges"],
            "Référent Oxymax",
        )

    # Name the workshop first, then re-propose and apply ONLY bridges (leaving slots & cut_density untouched).
    loaded_profile = workshop_profile.load(root)
    named = {**workshop_profile.upgrade_v7(loaded_profile["profile"]), "name": "Oxymax"}
    workshop_profile.save(root, loaded_profile["etag"], named)
    proposed = coupon_calibration.propose(root, coupon["id"], coupon["archive_sha256"])

    applied = coupon_calibration.apply(
        root,
        coupon["id"],
        coupon["archive_sha256"],
        proposed["profile_etag"],
        ["bridges"],
        "Référent Oxymax",
    )
    assert applied["applied_rules"] == ["bridges"]
    profile = workshop_profile.load(root)["profile"]
    assert profile["rules"]["bridges"]["status"] == "confirmed"
    assert profile["rules"]["bridges"]["confirmed_by"] == "Référent Oxymax"
    assert profile["rules"]["bridges"]["date"] == "2026-12-21"
    assert profile["rules"]["bridges"]["measurement"] == {"unit": "mm", "value": round(bridge_specimens[2]["nominal"], 2)}
    assert profile["rules"]["bridges"]["domain"] == coupon["scope"]
    assert profile["rules"]["slots"]["status"] != "confirmed"

    # Stale profile etag is rejected with workshop_conflict.
    with pytest.raises(InputError, match="profil atelier a changé"):
        coupon_calibration.apply(
            root,
            coupon["id"],
            coupon["archive_sha256"],
            proposed["profile_etag"],
            ["slots"],
            "Référent Oxymax",
        )
