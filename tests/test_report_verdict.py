"""The per-criterion verdict reaches report.json, report.html and the brief checks; older reports
without it stay readable and keep geometry_status."""

import json
from pathlib import Path

from shapely.geometry import box

from oxypanel import cutting_workflow, projects
from oxypanel.cli import process
from oxypanel.model import Settings
from oxypanel.report import write_html
from test_svg_bridge_export import SPEC, source
from test_verdict import alternate_comb

ROOT = Path(__file__).resolve().parents[1]


def triptych(tmp_path):
    # Three 900 × 1800 panels: two plain plates around the alternate comb of audit D2.
    from shapely.ops import unary_union
    from shapely.affinity import translate
    from oxypanel.svg import write_svg
    settings = Settings(panel_width_mm=900, panel_height_mm=1800, panels=3, gap_mm=50)
    metal = unary_union([box(0, 0, 900, 1800), translate(alternate_comb(), 950), box(1900, 0, 2800, 1800)])
    path = tmp_path / "triptych.svg"
    write_svg(path, metal, settings.width_mm, settings.panel_height_mm)
    return path, settings


def test_report_carries_panel_verdicts_and_their_combination(tmp_path):
    path, settings = triptych(tmp_path)
    process(path, tmp_path / "out", settings)
    report = json.loads((tmp_path / "out/report.json").read_text())
    assert len(report["panels"]) == 3
    assert all(panel["verdict"]["schema_version"] == 1 for panel in report["panels"])
    assert all("geometry_status" in panel for panel in report["panels"])
    stiffness = {line["criterion"]: line for line in report["verdict"]["criteria"]}["stiffness"]
    assert stiffness["status"] == "blocked" and stiffness["panels"] == [2]
    page = (tmp_path / "out/report.html").read_text()
    assert page.count('class="verdict-lines"') == 4  # the project, then each panel
    assert "Verdict : Non découpable" in page
    assert "Source des seuils" in page


def test_an_older_report_without_verdict_still_renders(tmp_path):
    path, settings = triptych(tmp_path)
    report = process(path, tmp_path / "out", settings)
    report.pop("verdict")
    for panel in report["panels"]:
        panel.pop("verdict")
    previews = [(tmp_path / f"out/panel-{i:02d}.svg").read_text() for i in (1, 2, 3)]
    write_html(tmp_path / "old.html", report, previews)
    page = (tmp_path / "old.html").read_text()
    assert "verdict-lines" not in page
    assert "Géométrie à revoir" in page or "Contrôles géométriques exécutés" in page


def test_brief_findings_count_in_the_checked_verdict():
    checked = cutting_workflow.check_svg(source(), {**SPEC, "border_mm": 25})
    cutting = {line["criterion"]: line for line in checked["verdict"]["criteria"]}["cutting"]
    assert "BORDER_INTERRUPTED" in cutting["codes"]
    assert [checked["findings"][i]["code"] for i in cutting["finding_indices"]] == cutting["codes"]
    assert checked["verdict"]["status"] == "blocked"


def test_a_published_brief_project_keeps_its_verdict_in_the_revision_report(tmp_path):
    data = cutting_workflow.create_svg_draft(source(), {**SPEC, "border_mm": 25}, "Large bordure",
                                             root=tmp_path / "library", repair_disconnected=True)
    root = Path(data["path"])
    _, project = projects.load(root)
    revision = next(r for r in project["revisions"] if r["id"] == project["active_revision"])
    folder = projects.local_file(root, revision["directory"])
    report = json.loads((folder / "report.json").read_text())
    panel = report["panels"][0]
    cutting = {line["criterion"]: line for line in panel["verdict"]["criteria"]}["cutting"]
    assert "BORDER_INTERRUPTED" in cutting["codes"]
    assert report["verdict"]["status"] == panel["verdict"]["status"]
