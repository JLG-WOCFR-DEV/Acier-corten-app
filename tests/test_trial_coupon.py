"""F2: graded trials on both sides of each threshold, and readings that never change a rule."""

import copy
import io
import json
import zipfile
from datetime import date, timedelta

import ezdxf
import pytest
from shapely.geometry import LineString, Point, box
from test_format_adaptation import _project

from oxypanel import coupon_record, projects, trial_coupon, workshop_profile
from oxypanel.dxf import write_dxf
from oxypanel.dxf_check import inspect
from oxypanel.geometry import analysis_rules, polygons
from oxypanel.model import InputError, Settings

ALL = {"series": list(trial_coupon.SERIES), "step": "wide"}


def plan(choices=ALL, radius=None, **settings):
    settings = Settings(**settings)
    return trial_coupon.build(analysis_rules(settings), settings.thickness_mm, settings.density_kg_m3, choices, radius)


def piece(value, key):
    return next(p for p in value["pieces"] if p["key"] == key)


def rows(value, code):
    return [row for row in value["specimens"] if row["id"][0] == code]


@pytest.mark.parametrize("step", ["wide", "narrow"])
@pytest.mark.parametrize("thickness", [2, 3, 6])
def test_each_series_frames_its_threshold(step, thickness):
    value = plan({**ALL, "step": step}, thickness_mm=thickness)
    for series in value["series"]:
        nominal = [row["nominal"] for row in rows(value, series["code"])]
        assert min(nominal) < series["threshold"] < max(nominal) and series["threshold"] in nominal
        assert nominal == sorted(nominal) and series["rule"]["status"] == "provisional"
    assert {s["key"] for s in value["series"]} | {o["series"] for o in value["omitted"]} >= set(trial_coupon.SERIES) - {"density"}


def test_references_are_a_separate_piece_with_nothing_near_a_limit():
    value = plan()
    assert [p["role"] for p in value["pieces"]] == ["reference", "trial", "trial", "trial"]
    assert all(row["side"] is None for row in rows(value, "M"))
    settings = Settings()
    rules = analysis_rules(settings)
    shape = piece(value, "references")["geometry"]
    # Nothing of this piece disappears when half the widest threshold is taken off each edge.
    eroded = shape.buffer(-rules["bridges"]["threshold_mm"] / 2 * 1.2)
    assert len(polygons(eroded)) == 1


def measured_width(shape, position, direction):
    x, y = position
    line = LineString([(x - 40 * direction[0], y - 40 * direction[1]), (x + 40 * direction[0], y + 40 * direction[1])])
    parts = shape.intersection(line)
    return next(p.length for p in getattr(parts, "geoms", [parts]) if p.distance(Point(x, y)) < 1e-6)


def test_the_drawing_holds_the_sizes_the_sheet_announces():
    value = plan()
    shape = piece(value, "graded")["geometry"]
    for row in rows(value, "P") + rows(value, "C"):
        assert measured_width(shape, row["position_mm"], (1, 0)) == pytest.approx(row["nominal"], abs=0.02)
    outside = box(0, 0, 1000, 1000).difference(shape)
    for row in rows(value, "F"):
        assert measured_width(outside, row["position_mm"], (1, 0)) == pytest.approx(row["nominal"], abs=1e-6)
    window = 150
    dense = piece(value, "density")["geometry"]
    for row in rows(value, "D"):
        x, y = row["position_mm"]
        cut = dense.boundary.intersection(box(x - window / 2, y - window / 2, x + window / 2, y + window / 2)).length
        assert cut / window**2 * 1000 == pytest.approx(row["nominal"], rel=1e-3)


def test_the_bamboo_attachment_is_narrowest_at_the_stem_under_trial():
    import math

    value = plan()
    shape = piece(value, "bamboo")["geometry"]
    for index, row in enumerate(rows(value, "B")):
        side = 1 if index % 2 == 0 else -1
        across = (math.sin(math.radians(35)), side * math.cos(math.radians(35)))
        assert measured_width(shape, row["position_mm"], across) == pytest.approx(row["nominal"], abs=0.05)
    # Losing 6 mm of width (the narrowest neck) sheds one leaf only: the leaves hang by their stems alone.
    assert len(polygons(shape.buffer(-3.2))) == 2


def test_every_piece_reads_back_and_carries_no_text(tmp_path):
    for p in plan()["pieces"]:
        path = tmp_path / f"{p['key']}.dxf"
        write_dxf(path, p["geometry"], p["height_mm"], arc_tolerance_mm=0.0375)
        assert inspect(path, p["geometry"], p["height_mm"], 0.15)["passed"], p["key"]
        assert {e.dxftype() for e in ezdxf.readfile(path).modelspace()} <= {"LWPOLYLINE", "CIRCLE"}


def test_a_window_that_would_confuse_density_and_bridges_is_left_out_and_said():
    settings = Settings(thickness_mm=3, ligament_alert_mm=20)
    value = trial_coupon.build(analysis_rules(settings), 3, 7850, ALL)
    assert value["omitted"] and all(row["series"] == "density" and row["reason"] for row in value["omitted"])
    assert len(rows(value, "D")) + len(value["omitted"]) == 3


def test_a_declared_inner_radius_replaces_the_assumption():
    rule = {"source": "workshop_profile", "status": "confirmed", "label": "profil atelier, confirmé", "reference": "", "date": ""}
    value = plan(radius=(2.0, rule))
    series = next(s for s in value["series"] if s["key"] == "radii")
    assert series["threshold"] == 2.0 and series["rule"]["status"] == "confirmed"
    assert "hypothèse" in next(s for s in plan()["series"] if s["key"] == "radii")["rule"]["label"]


@pytest.mark.parametrize("choices", [
    {"series": [], "step": "wide"}, {"series": ["bridges", "bridges"], "step": "wide"}, {"series": ["kerf"], "step": "wide"},
    {"series": ["bridges"], "step": "huge"}, {"series": ["bridges"]}, None,
])
def test_unknown_choices_are_refused(choices):
    with pytest.raises(InputError, match="coupon"):
        trial_coupon.read_choices(choices)


@pytest.fixture
def project(tmp_path):
    return _project(tmp_path)


def exported(project, tmp_path, choices=ALL, name="coupon.zip"):
    revision = projects.load(project)[1]["active_revision"]
    result = coupon_record.export(project, str(tmp_path / name), choices, revision)
    return result, projects.load(project)[1]["coupons"][-1]


def test_the_archive_joins_files_sheet_blank_table_and_revision(project, tmp_path):
    result, record = exported(project, tmp_path)
    with zipfile.ZipFile(result["file"]) as archive:
        names = set(archive.namelist())
        manifest = json.loads(archive.read("coupon.json"))
        table = archive.read("releve.csv").decode("utf-8-sig")
        sheet = archive.read("planche.svg").decode()
        dxf = ezdxf.read(io.StringIO(archive.read("coupon-2-series.dxf").decode()))
    assert names == {"coupon-1-references.dxf", "coupon-2-series.dxf", "coupon-3-densite.dxf", "coupon-4-bambou.dxf",
                     "planche.svg", "releve.csv", "LISEZMOI.txt", "coupon.json"}
    assert manifest["revision"] == record["revision_id"] == projects.load(project)[1]["active_revision"]
    assert manifest["authorizes_production"] is False and set(manifest["sha256"]) == names - {"coupon.json"}
    assert len(table.splitlines()) == 1 + len(record["specimens"]) and "P1 · 4" in sheet
    assert not dxf.modelspace().query("TEXT MTEXT")
    assert result["project_snapshot"]["project"]["coupons"][-1]["id"] == record["id"]


def test_preparing_writes_nothing_and_an_export_never_replaces_a_file(project, tmp_path):
    before = (project / "project.json").read_bytes()
    value = coupon_record.describe(project, ALL)
    json.dumps(value)
    assert (project / "project.json").read_bytes() == before
    (tmp_path / "taken.zip").write_bytes(b"mine")
    for destination in (tmp_path / "taken.zip", project / "inside.zip", tmp_path / "x.pdf"):
        with pytest.raises(InputError):
            coupon_record.export(project, str(destination), ALL, value["revision"])
    with pytest.raises(InputError, match="révision"):
        coupon_record.export(project, str(tmp_path / "old.zip"), ALL, "obsolete")
    assert (tmp_path / "taken.zip").read_bytes() == b"mine" and (project / "project.json").read_bytes() == before


def reading(**change):
    value = {"measured_on": "2026-12-20", "person": "A. Martin", "instrument": "Pied à coulisse",
             "rows": [{"id": "P1", "value": 3.7, "uncertainty": 0.05, "observation": ""},
                      {"id": "F1", "value": None, "uncertainty": None, "observation": "Fente non débouchée"}]}
    return {**value, **change}


def test_readings_accumulate_and_change_no_rule(project, tmp_path):
    result, record = exported(project, tmp_path)
    profile = workshop_profile.load(project)
    first = coupon_record.measure(project, record["id"], result["sha256"], reading())
    coupon_record.measure(project, record["id"], result["sha256"], reading(measured_on="2026-12-21"))
    kept = projects.load(project)[1]["coupons"][0]["readings"]
    assert [r["measured_on"] for r in kept] == ["2026-12-20", "2026-12-21"] and kept[0]["rows"][0]["value"] == 3.7
    assert first["rules_changed"] is False and workshop_profile.load(project) == profile


@pytest.mark.parametrize("change, match", [
    ({"rows": []}, "éprouvette"),
    ({"rows": [{"id": "Z9", "value": 1, "uncertainty": 1, "observation": ""}]}, "inconnue"),
    ({"rows": [{"id": "P1", "value": 4, "uncertainty": None, "observation": ""}]}, "incertitude"),
    ({"rows": [{"id": "P1", "value": 4, "uncertainty": 0, "observation": ""}]}, "incertitude"),
    ({"rows": [{"id": "P1", "value": None, "uncertainty": None, "observation": " "}]}, "observation"),
    ({"rows": [{"id": "P1", "value": float("nan"), "uncertainty": 1, "observation": ""}]}, "fini"),
    ({"person": " "}, "Personne"),
    ({"measured_on": (date.today() + timedelta(days=1)).isoformat()}, "Date"),
    ({"measured_on": "20/12/2026"}, "Date"),
])
def test_an_unusable_reading_is_refused_whole(project, tmp_path, change, match):
    result, record = exported(project, tmp_path, {"series": ["bridges", "slots"], "step": "narrow"})
    with pytest.raises(InputError, match=match):
        coupon_record.measure(project, record["id"], result["sha256"], reading(**change))
    with pytest.raises(InputError, match="n’est pas celui"):
        coupon_record.measure(project, record["id"], "0" * 64, reading())
    assert projects.load(project)[1]["coupons"][0]["readings"] == []


def test_a_damaged_record_is_refused(project, tmp_path):
    exported(project, tmp_path)
    value = projects.load(project)[1]
    for damage in (lambda r: r.pop("readings"), lambda r: r.update(id="coupon-x"), lambda r: r["choices"].update(step="x")):
        damaged = copy.deepcopy(value)
        damage(damaged["coupons"][0])
        with pytest.raises(InputError):
            coupon_record.validate(damaged)
