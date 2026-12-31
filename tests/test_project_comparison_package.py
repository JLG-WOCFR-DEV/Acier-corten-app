import pytest

from oxypanel import project_comparison_package as package
from oxypanel.cli import main
from oxypanel.mechanical import manifest
from oxypanel.mechanical_case import read_json, write_json
from oxypanel.model import InputError
from test_project_comparison import calculate, selections, files


def test_package_reads_without_projects_and_preserves_every_file(tmp_path, monkeypatch):
    a = calculate(tmp_path / "a", monkeypatch, thickness=3)
    b = calculate(tmp_path / "b", monkeypatch, thickness=1)
    before = files(a, b)
    result = package.export_package(*selections(a, b), str(tmp_path / "package"))
    assert files(a, b) == before
    assert result["inspection"]["status"] == "verified" and result["inspection"]["compatible"]
    assert not (tmp_path / "package" / "INCOMPLETE").exists()
    a.rename(a.with_name("source-unavailable"))
    b.rename(b.with_name("source-unavailable"))
    assert package.inspect_package(tmp_path / "package")["calculations"] == 2
    assert main(["comparison-inspect", "--package", str(tmp_path / "package")]) == 0
    assert "<script" not in (tmp_path / "package" / "index.html").read_text()
    assert (tmp_path / "package" / "A" / "case.json").is_file()
    assert "http://" not in (tmp_path / "package" / "index.html").read_text()


def test_incompatible_inputs_export_individual_values_without_delta(tmp_path, monkeypatch):
    a = calculate(tmp_path / "a", monkeypatch)
    b = calculate(tmp_path / "b", monkeypatch, material=180000)
    result = package.export_package(*selections(a, b), str(tmp_path / "package"))
    assert not result["inspection"]["compatible"]
    assert "Non comparé" in (tmp_path / "package" / "index.html").read_text()
    assert read_json(tmp_path / "package" / "comparison.json")["delta_b_minus_a"] is None


def test_studies_include_final_level_and_keep_numeric_status(tmp_path, monkeypatch):
    a = calculate(tmp_path / "a", monkeypatch, study=True, numerical_status="not_converged")
    b = calculate(tmp_path / "b", monkeypatch, study=True)
    package.export_package(*selections(a, b), str(tmp_path / "package"))
    assert (tmp_path / "package" / "A" / "result" / "level-1" / "run.json").is_file()
    assert read_json(tmp_path / "package" / "comparison.json")["results"][0]["numerical_status"] == "not_converged"
    assert "Non convergée" in (tmp_path / "package" / "index.html").read_text()


def test_refuse_existing_nested_stale_and_oversize_destinations(tmp_path, monkeypatch):
    a = calculate(tmp_path / "a", monkeypatch)
    b = calculate(tmp_path / "b", monkeypatch)
    left, right = selections(a, b)
    exists = tmp_path / "existing"
    exists.mkdir()
    (exists / "note").write_text("original")
    for dest in (exists, a / "export", b / "export"):
        with pytest.raises(InputError):
            package.export_package(left, right, str(dest))
    assert (exists / "note").read_text() == "original"
    with pytest.raises(InputError):
        package.export_package({**left, "signature": "stale"}, right, str(tmp_path / "stale"))
    assert not (tmp_path / "stale").exists()
    monkeypatch.setattr(package, "MAX_TOTAL_BYTES", 1)
    with pytest.raises(InputError, match="volumineux"):
        package.export_package(left, right, str(tmp_path / "large"))
    assert not (tmp_path / "large").exists()


def test_interruption_stays_incomplete_and_preserves_sources(tmp_path, monkeypatch):
    a = calculate(tmp_path / "a", monkeypatch)
    b = calculate(tmp_path / "b", monkeypatch)
    before = files(a, b)

    def fail(*args):
        raise OSError("disque plein simulé")

    monkeypatch.setattr(package, "write_svg", fail)
    with pytest.raises(InputError, match="Fichiers conservés"):
        package.export_package(*selections(a, b), str(tmp_path / "package"))
    assert files(a, b) == before and (tmp_path / "package" / "INCOMPLETE").is_file()
    with pytest.raises(InputError, match="incomplet"):
        package.inspect_package(tmp_path / "package")


@pytest.mark.parametrize("mutation", ["value", "case", "delta", "missing", "escape", "case_source", "geometry_hash"])
def test_integrity_and_semantic_mismatches_are_rejected(tmp_path, monkeypatch, mutation):
    a = calculate(tmp_path / "a", monkeypatch)
    b = calculate(tmp_path / "b", monkeypatch)
    dest = tmp_path / "package"
    package.export_package(*selections(a, b), str(dest))
    if mutation in ("value", "case", "delta"):
        data = read_json(dest / "comparison.json")
        if mutation == "value":
            data["results"][0]["metrics"]["mass_kg"] *= 2
        if mutation == "case":
            data["results"][0]["case"]["thickness_mm"] *= 2
        if mutation == "delta":
            data["delta_b_minus_a"]["mass_kg"] = 123
        write_json(dest / "comparison.json", data)
        manifest(dest)  # Even a renewed outer manifest cannot hide a semantic mismatch.
    elif mutation == "case_source":
        data = read_json(dest / "A" / "case.json")
        data["source"] = "../../outside.svg"
        write_json(dest / "A" / "case.json", data)
        manifest(dest)
    elif mutation == "geometry_hash":
        data = read_json(dest / "comparison.json")
        data["results"][0]["case"]["source_sha256"] = "0" * 64
        write_json(dest / "comparison.json", data)
        manifest(dest)
    elif mutation == "missing":
        (dest / "A" / "result" / "run.json").unlink()
    else:
        data = read_json(dest / "manifest.json")
        data["files"]["../outside"] = "0" * 64
        write_json(dest / "manifest.json", data)
    with pytest.raises((InputError, OSError)):
        package.inspect_package(dest)


def test_html_escapes_project_labels(tmp_path, monkeypatch):
    from oxypanel import projects

    a = calculate(tmp_path / "a", monkeypatch)
    b = calculate(tmp_path / "b", monkeypatch)
    p = projects.load(a)[1]
    p["name"] = "<img src=x onerror=alert(1)>"
    projects.save(a, p)
    package.export_package(*selections(a, b), str(tmp_path / "package"))
    page = (tmp_path / "package" / "index.html").read_text()
    assert "&lt;img src=x onerror=alert(1)&gt;" in page and "<img src=x" not in page


def test_refreshed_manifest_cannot_publish_panel_markup(tmp_path, monkeypatch):
    payload = "<img src=x onerror=alert(1)>"
    a = calculate(tmp_path / "a", monkeypatch)
    b = calculate(tmp_path / "b", monkeypatch)
    dest = tmp_path / "package"
    package.export_package(*selections(a, b), str(dest))
    data = read_json(dest / "comparison.json")
    data["results"][0]["panel"] = payload
    page = package._render_index_v1(data)
    assert payload not in page and "&lt;img src=x onerror=alert(1)&gt;" in page
    (dest / "index.html").write_text(page, encoding="utf-8")
    write_json(dest / "comparison.json", data)
    manifest(dest)
    with pytest.raises(InputError, match="panneau"):
        package.inspect_package(dest)


def test_external_geometry_link_is_refused(tmp_path, monkeypatch):
    a = calculate(tmp_path / "a", monkeypatch)
    b = calculate(tmp_path / "b", monkeypatch)
    dest = tmp_path / "package"
    package.export_package(*selections(a, b), str(dest))
    copied = (dest / "A" / "geometry.wkt").read_bytes()
    outside = tmp_path / "outside.wkt"
    outside.write_bytes(copied)
    link = dest / "A" / "geometry.wkt"
    link.unlink()
    link.symlink_to(outside)
    a.rename(a.with_name("source-unavailable"))
    b.rename(b.with_name("source-unavailable"))
    with pytest.raises(InputError, match="Lien ou fichier hors"):
        package.inspect_package(dest)


def test_selection_changed_during_export_is_not_published(tmp_path, monkeypatch):
    from oxypanel import projects

    a = calculate(tmp_path / "a", monkeypatch)
    b = calculate(tmp_path / "b", monkeypatch)
    original = package.write_svg

    def change_then_write(path, geometry, width, height):
        project = projects.load(a)[1]
        project["name"] += " modifié pendant l’export"
        projects.save(a, project)
        return original(path, geometry, width, height)

    monkeypatch.setattr(package, "write_svg", change_then_write)
    dest = tmp_path / "package"
    with pytest.raises(InputError, match="Projet ou résultat modifié"):
        package.export_package(*selections(a, b), str(dest))
    assert "modifié pendant l’export" in projects.load(a)[1]["name"]
    assert (dest / "INCOMPLETE").is_file() and not (dest / "comparison.json").exists()
    with pytest.raises(InputError, match="incomplet"):
        package.inspect_package(dest)
    monkeypatch.setattr(package, "write_svg", original)
    with pytest.raises(InputError, match="existe déjà"):
        package.export_package(*selections(a, b), str(dest))
    assert (dest / "INCOMPLETE").is_file() and not (dest / "comparison.json").exists()
