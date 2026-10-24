"""HTML output escapes declarations and keeps old and rejected reports readable."""

from copy import deepcopy
import html
from html.parser import HTMLParser
import json

import pytest

from oxypanel.cli import process
from oxypanel.model import Settings
from oxypanel.report import write_html

UNTRUSTED = '<script data-name="steel">A & B \'quoted\'</script>'


class Page(HTMLParser):
    def __init__(self, text):
        super().__init__(convert_charrefs=True)
        self.tags = []
        self.data = []
        self.feed(text)

    def handle_starttag(self, tag, attrs):
        self.tags.append((tag, dict(attrs)))

    def handle_data(self, data):
        self.data.append(data)


@pytest.fixture
def report(tmp_path):
    source = tmp_path / 'Steel & "provisional".svg'
    source.write_text('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 200 310"><rect width="200" height="310"/></svg>')
    return process(source, tmp_path / "output", Settings(panel_width_mm=200, panel_height_mm=310))


def render(tmp_path, report):
    path = tmp_path / "review.html"
    previews = ['<svg xmlns="http://www.w3.org/2000/svg"><path d="M0 0H1V1Z"/></svg>'] * len(report["panels"])
    write_html(path, report, previews)
    return path.read_text()


def test_names_and_finding_messages_are_escaped_in_text_and_embedded_json(tmp_path, report):
    report["source"]["name"] = UNTRUSTED
    report["project"] = {"name": UNTRUSTED}
    report["panels"][0]["findings"] = [{"code": UNTRUSTED, "message": UNTRUSTED, "severity": "warning"}]
    page = render(tmp_path, report)
    parsed = Page(page)
    assert UNTRUSTED not in page and html.escape(UNTRUSTED) in page
    assert not any(tag == "script" for tag, _ in parsed.tags)
    assert UNTRUSTED in "".join(parsed.data)


def test_rejected_panel_shows_reason_and_never_offers_a_dxf_link(tmp_path, report):
    panel = report["panels"][0]
    panel.update(geometry_status="rejected", dxf_file=None, findings=[{"code": "EMPTY", "message": "No retained metal"}])
    page = render(tmp_path, report)
    assert "Géométrie rejetée" in page and "No retained metal" in page
    assert "DXF non exporté : géométrie rejetée" in page
    assert not any(tag == "a" and attrs.get("href", "").endswith(".dxf") for tag, attrs in Page(page).tags)


def test_grouped_findings_render_once_and_preserve_count_and_bounds(tmp_path, report):
    finding = {
        "code": "THIN_METAL", "message": "3 provisional narrow bridges & tips", "severity": "warning",
        "count": 3, "cluster_bounds_mm": [20, 30, 80, 90],
    }
    report["panels"][0]["findings"] = [finding]
    page = render(tmp_path, report)
    assert len([tag for tag, _ in Page(page).tags if tag == "li"]) == 1
    embedded = page.split("<pre>", 1)[1].split("</pre>", 1)[0]
    assert json.loads(html.unescape(embedded))["panels"][0]["findings"] == [finding]


def test_combined_and_panel_verdicts_escape_every_display_field(tmp_path, report):
    report["panels"].append(deepcopy(report["panels"][0]))
    report["panels"][1]["index"] = 2
    for verdict in [report["verdict"], *(p["verdict"] for p in report["panels"])]:
        verdict["label"] = UNTRUSTED
        for line in verdict["criteria"]:
            for field in ("label", "status_label", "source_text", "detail"):
                line[field] = UNTRUSTED
    page = render(tmp_path, report)
    parsed = Page(page)
    tables = [attrs for tag, attrs in parsed.tags if tag == "table" and attrs.get("class") == "verdict-lines"]
    assert len(tables) == 3
    assert UNTRUSTED not in page and not any(tag == "script" for tag, _ in parsed.tags)
    assert "".join(parsed.data).count(UNTRUSTED) >= 3 * (1 + 4 * len(report["verdict"]["criteria"]))


def test_legacy_report_without_verdict_preserves_geometry_and_relative_links(tmp_path, report):
    report.pop("verdict")
    report["panels"][0].pop("verdict")
    page = render(tmp_path, report)
    assert "verdict-lines" not in page
    assert "Contrôles géométriques exécutés" in page
    assert 'href="panel-01.svg"' in page
    assert 'href="panel-01.dxf"' in page
    assert str(tmp_path) not in page and "file://" not in page


def test_real_report_does_not_leak_absolute_source_or_output_paths(tmp_path, report):
    page = render(tmp_path, report)
    assert str(tmp_path) not in page and "file://" not in page
    assert html.escape(report["source"]["name"]) in page
