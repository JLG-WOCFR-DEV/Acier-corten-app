"""Grok PRO87 regression proposal, isolated by Codex while its session is active."""

import pytest
from oxypanel import project_comparison_package as package
from oxypanel.mechanical import manifest
from oxypanel.model import InputError
from test_project_comparison import calculate, selections


@pytest.mark.parametrize("legacy", [False, True])
@pytest.mark.parametrize("channel", ["html", "csv"])
def test_refreshed_manifest_cannot_hide_displayed_lies(tmp_path, monkeypatch, channel, legacy):
    a = calculate(tmp_path / "a", monkeypatch)
    b = calculate(tmp_path / "b", monkeypatch)
    dest = tmp_path / "package"
    package.export_package(*selections(a, b), str(dest))
    if legacy:
        from oxypanel.mechanical_case import read_json

        (dest / "index.html").write_text(package._render_index_v1(read_json(dest / "comparison.json"), legacy=True))
        manifest(dest)
        assert package.inspect_package(dest)["status"] == "verified"
    if channel == "html":
        page = dest / "index.html"
        text = page.read_text()
        original = "satisfactory" if legacy else "Critères enregistrés satisfaits"
        assert original in text
        page.write_text(text.replace(original, "Non convergée", 1))
        assert "Non convergée" in page.read_text()
    else:
        rows = (dest / "metrics.csv").read_text().splitlines()
        cells = rows[1].split(",")
        assert cells[1] != "999999"
        cells[1] = "999999"
        rows[1] = ",".join(cells)
        (dest / "metrics.csv").write_text("\n".join(rows) + "\n")
    manifest(dest)  # A renewed inventory must not hide a lie in the page or the CSV.
    with pytest.raises(InputError):
        package.inspect_package(dest)
