"""Portable preindustrial ZIP from verified frozen pieces, without live-project claims."""

import hashlib
import html
import io
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat
import tempfile
import zipfile

from . import cutting_plan, dossier_findings, dossier_grades, frozen_pieces as frozen, quotation
from .cutting_package import encoded
from .dossier_findings import EDITION
from .mechanical_case import digest, file_digest
from .model import InputError, FutureSchema

KIND = "CuttingReviewPackage"
MAX_FILES = 120
MAX_BYTES = 120_000_000
HEADER = {
    "schema_version",
    "kind",
    "purpose",
    "revision",
    "frozen_manifest_sha256",
    "approval_sha256",
    "panels",
    "quantities_by_panel",
    "plan",
    "bending",
    "files",
    "authorizes_export",
}


def sha(value):
    return hashlib.sha256(value).hexdigest()


def load_json(value):
    def pairs(rows):
        result = {}
        for key, item in rows:
            if key in result:
                raise ValueError("Champ JSON dupliqué")
            result[key] = item
        return result

    def invalid_constant(value):
        raise ValueError("Nombre JSON non fini")

    try:
        return json.loads(value, object_pairs_hook=pairs, parse_constant=invalid_constant)
    except (ValueError, TypeError) as error:
        raise InputError("Déclaration JSON du dossier incompatible.", code="review_context") from error


def safe_name(name):
    return (
        isinstance(name, str)
        and bool(name)
        and name == str(PurePosixPath(name))
        and not PurePosixPath(name).is_absolute()
        and ".." not in PurePosixPath(name).parts
        and "\\" not in name
        and ":" not in name
        and all(ord(c) >= 32 and ord(c) != 127 for c in name)
    )


def check_inventory(files):
    if (
        not isinstance(files, dict)
        or not 1 <= len(files) <= MAX_FILES
        or "manifest.json" in files
        or any(
            not safe_name(n)
            or not isinstance(v, dict)
            or set(v) != {"bytes", "sha256"}
            or type(v["bytes"]) is not int
            or not 0 <= v["bytes"] <= frozen.MAX_FILE_BYTES
            or not isinstance(v["sha256"], str)
            or not re.fullmatch("[a-f0-9]{64}", v["sha256"])
            for n, v in files.items()
        )
        or sum(v["bytes"] for v in files.values()) > MAX_BYTES
    ):
        raise InputError("Inventaire du dossier incompatible.", code="review_context")


def capture(directory, expected):
    if not isinstance(expected, str) or not re.fullmatch("[a-f0-9]{64}", expected):
        raise InputError("Empreinte des pièces approuvées requise.", code="review_context")
    frozen.inspect(directory, expected)
    directory = Path(directory)
    raw = frozen._read(frozen._path(directory, "manifest.json"))
    if sha(raw) != expected:
        raise InputError("Pièces remplacées pendant la préparation.", code="review_context_conflict")
    manifest = load_json(raw)
    files = {}
    for name, item in manifest["files"].items():
        value = frozen._read(frozen._path(directory, name))
        if len(value) != item["bytes"] or sha(value) != item["sha256"]:
            raise InputError("Pièce remplacée pendant la préparation.", code="review_context_conflict")
        files[name] = value
    # Inspect the captured bytes, even if a live file changes after its read.
    inspect_frozen_bytes(raw, files, expected)
    return raw, manifest, files


def inspect_frozen_bytes(raw, files, expected):
    with tempfile.TemporaryDirectory(prefix="acier-package-inspection-") as directory:
        directory = Path(directory)
        for name, value in {**files, "manifest.json": raw}.items():
            if not safe_name(name):
                raise InputError("Chemin du dossier refusé.", code="review_context")
            target = directory / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(value)
        return frozen.inspect(directory, expected)


def bending_html(row):
    bend = row["input"]

    def esc(value):
        return html.escape(str(value), quote=True)

    spec, study = bend["spec"], bend["study"]
    labels = (
        ("axis", "Axe"),
        ("positionMm", "Position (mm)"),
        ("angleDeg", "Angle déclaré (degrés)"),
        ("radiusMm", "Rayon déclaré (mm)"),
    )
    axis_label = {"vertical": "Vertical", "horizontal": "Horizontal"}
    rows = "".join(
        f"<tr><th>{label}</th><td>{esc(axis_label[spec[key]] if key == 'axis' else spec[key])}</td></tr>"
        for key, label in labels
    )
    study_labels = {
        "grade": "Nuance",
        "deliveryState": "État de livraison",
        "certificate": "Certificat",
        "rolling": "Sens de laminage",
        "method": "Méthode",
        "dieOpeningMm": "Ouverture de matrice (mm)",
        "punchRadiusMm": "Rayon du poinçon (mm)",
        "toolSource": "Source outillage",
        "minRadiusMm": "Rayon minimal déclaré (mm)",
        "minFlangeMm": "Retour minimal déclaré (mm)",
        "limitSource": "Source des limites",
        "curveSource": "Source courbe matière",
        "cyclicSource": "Source cyclique",
        "damageSource": "Source endommagement",
        "edges": "Bords",
    }

    def display_study(key):
        value = study[key]
        if value in (None, "") or (key in ("rolling", "method") and value == "unknown"):
            return "À renseigner"
        if key == "method":
            value = {"air": "Pliage en l’air", "bottoming": "Pliage en fond de matrice", "coining": "Matriçage"}[value]
        return esc(value)

    rows += "".join(f"<tr><th>{label}</th><td>{display_study(key)}</td></tr>" for key, label in study_labels.items())
    return (
        '<!doctype html><html lang="fr"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
        f"<title>Pliage P{row['panel']:02d}</title>{style()}<h1>Pliage P{row['panel']:02d}</h1>"
        f"<p>Révision : {esc(bend['revision_id'])}</p><table>{rows}</table>"
        f"<p>Pli répété déclaré : {'oui' if bend['repeat'] else 'non'}. Limites applicables déclarées : {'oui' if study['limitsApplicable'] else 'non'}.</p>"
        "<p>Fiche préparatoire à confirmer avec l’atelier. La vue 3D ne constitue pas un développé ; "
        "aucun développé, angle machine, facteur K ou compensation de retour élastique n’est ajouté.</p>"
        "<p>Les données originales et leur provenance figurent dans les déclarations du dossier.</p></html>"
    ).encode()


def style():
    return "<style>body{font:16px system-ui;line-height:1.5;max-width:960px;margin:2rem auto;padding:1rem;color:#171717;background:#fff}table{border-collapse:collapse;width:100%}th,td{border:1px solid #888;padding:.5rem;text-align:left}code,td{overflow-wrap:anywhere}</style>"


def findings_html(report, inputs, edition, notice):
    """What the drawing does not meet and what the workshop has not confirmed, on the first page."""

    def rows(lines):
        return "".join(f"<li>{html.escape(line)}</li>" for line in lines)

    panels = "".join(
        f"<h3>P{panel['index']:02d}</h3><ul>{rows(dossier_findings.sentences(dossier_findings.summary(panel, edition), edition))}</ul>"
        for panel in report["panels"]
    )
    missing, provisional = dossier_findings.to_confirm(inputs["workshop"]["profile"])
    gaps = [notice] if notice else []
    gaps += [f"Non renseigné : {', '.join(missing)}."] if missing else []
    gaps += [f"Renseigné mais non confirmé : {', '.join(provisional)}."] if provisional else []
    return (
        f"<h2>Constats sur le dessin</h2>{panels}"
        "<p>Ces constats ont été examinés, pas corrigés. L’atelier décide s’ils sont acceptables.</p>"
        + (f"<h2>À voir avec l’atelier avant de découper</h2><ul>{rows(gaps)}</ul>" if gaps else "")
    )


def index_html(manifest, inputs, report, edition=EDITION, notice=None):
    def esc(value):
        return html.escape(str(value), quote=True)

    def size(panel):
        """What a reader needs before opening any file."""
        if edition < 3:
            return ""
        width, height, thickness = (cutting_plan.number(panel[k]) for k in ("width_mm", "height_mm", "thickness_mm"))
        return f"{width} × {height} mm, épaisseur {thickness} mm · "

    links = "".join(
        f'<li>P{p["panel"]:02d} : {size(p)}<a href="frozen/geometry/panel-{p["panel"]:02d}.svg">SVG</a> · '
        f'<a href="frozen/geometry/panel-{p["panel"]:02d}.dxf">DXF</a> · Quantité {p["quantity"]}</li>'
        for p in manifest["panels"]
    )
    links += "".join(
        f'<li><a href="{b["file"]}">Fiche de pliage P{b["panel"]:02d}</a></li>' for b in manifest["bending"]
    )
    origin, decisions = ("Provenance", "Décisions locales") if edition < 3 else ("Origine du dessin", "Relectures")
    scope = (
        "Copie des pièces approuvées localement au moment du gel. "
        "Les noms et décisions sont des déclarations locales, sans signature ni vérification indépendante. "
        if edition < 3
        else "Pièces telles que leur auteur les a relues et approuvées. "
        "Les noms des relecteurs sont déclarés, sans signature ni vérification. "
    )
    grade = (
        ""
        if edition < 3
        else "<p>Nuance demandée : "
        f"{esc(quotation.grade_text(dossier_grades.requested(report, inputs['workshop']['profile'])))}</p>"
    )
    beam = "de kerf ajoutée" if edition < 3 else "du trait de coupe"
    return (
        '<!doctype html><html lang="fr"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
        f"<title>Dossier atelier</title>{style()}<h1>Dossier atelier</h1><p>Révision : <code>{esc(manifest['revision'])}</code></p>"
        f"<p>Atelier déclaré : {esc(inputs['workshop']['profile']['name'])}</p>{grade}"
        '<p><a href="plan.pdf">Plan coté PDF</a> · <a href="workshop-profile.json">Profil atelier</a> · '
        '<a href="demande-de-devis.pdf">Demande de devis (PDF)</a> · '
        '<a href="demande-de-devis.json">Demande de devis (JSON)</a> · '
        f'<a href="provenance.json">{origin}</a> · <a href="reviews.json">{decisions}</a></p>'
        f"<ul>{links}</ul>{findings_html(report, inputs, edition, notice) if edition >= 2 else ''}<p>{scope}"
        "Ce dossier ne constitue pas une autorisation de fabrication ni une qualification mécanique.</p>"
        f"<p>SVG : métal conservé en noir. DXF : contours fermés, mm, sans compensation {beam}. "
        "Imprimer le plan à 100 % sans ajustement. Une vue 3D n’est pas un développé de pliage.</p>"
        '<p><a href="manifest.json">Inventaire et empreintes</a> · <a href="frozen/geometry/report.json">Rapport géométrique</a></p></html>'
    ).encode()


def assemble(raw, frozen_manifest, files, edition=EDITION):
    inputs = load_json(files["inputs.json"])
    report = load_json(files["geometry/report.json"])
    quotation.require_verdicts(report)
    proof = load_json(files["reviews.json"])
    pieces = proof["approval"]["dossier"]["context"]["bindings"]["pieces"]
    bends = frozen.bending_bindings(inputs, pieces, frozen_manifest["revision"])
    stream = io.BytesIO()
    pages, denominators = cutting_plan.render(stream, files, frozen_manifest, edition)
    pdf = stream.getvalue()
    result = {"frozen/" + name: value for name, value in files.items()}
    result["frozen/manifest.json"] = raw
    result["plan.pdf"] = pdf
    result["reviews.json"] = files["reviews.json"]
    result["workshop-profile.json"] = encoded(inputs["workshop"])
    result["provenance.json"] = encoded(
        {
            "source_sha256": inputs["source_sha256"],
            "source_import": json.loads(files["geometry/report.json"])["source_import"],
            "framing": inputs["framing"],
            "brief_sha256": inputs["brief_sha256"],
            "material": inputs["mechanical"]["material"],
            "reports": inputs["reports"],
        }
    )
    sheets = []
    for row in bends:
        name = f"bending/panel-{row['panel']:02d}.html"
        result[name] = bending_html(row)
        sheets.append({"panel": row["panel"], "file": name, "input_sha256": digest(row["input"])})
    manifest = {
        "schema_version": 2,
        "kind": KIND,
        "purpose": frozen.PURPOSE,
        "revision": frozen_manifest["revision"],
        "frozen_manifest_sha256": sha(raw),
        "approval_sha256": frozen_manifest["approval_sha256"],
        "panels": pieces,
        "quantities_by_panel": [p["quantity"] for p in pieces],
        "plan": {
            "file": "plan.pdf",
            "sha256": sha(pdf),
            "source_manifest_sha256": sha(raw),
            "pages": pages,
            "views_per_panel": 2,
            "unit": "mm",
            "paper": "A4_landscape",
            "scale_denominators": denominators,
        },
        "bending": sheets,
        "authorizes_export": False,
    }
    notice = None
    if edition >= 3:
        brief = load_json(files["cutting-brief.json"]) if "cutting-brief.json" in files else None
        notice = dossier_grades.grade_notice(report, inputs, brief)
    result["index.html"] = index_html(manifest, inputs, report, edition, notice)
    result.update(
        quotation.documents(
            report, inputs["workshop"]["profile"], pieces, result, edition=edition, grade_notice=notice
        )
    )
    manifest["files"] = {n: {"bytes": len(v), "sha256": sha(v)} for n, v in sorted(result.items())}
    check_inventory(manifest["files"])
    return manifest, result


def _inspect_manifest(path, expected_archive=None):
    """Verify a self-contained ZIP and every derived artifact without a source project."""
    try:
        with Path(path).open("rb") as stream:
            raw_archive = stream.read(MAX_BYTES + frozen.MAX_FILE_BYTES + 1)
        if len(raw_archive) > MAX_BYTES + frozen.MAX_FILE_BYTES:
            raise InputError("Dossier ZIP trop volumineux.", code="review_context")
        actual_sha = sha(raw_archive)
        if expected_archive is not None and (
            not isinstance(expected_archive, str)
            or not re.fullmatch("[a-f0-9]{64}", expected_archive)
            or actual_sha != expected_archive
        ):
            raise InputError("Le dossier ne correspond plus à son empreinte.", code="review_context_conflict")
        with zipfile.ZipFile(io.BytesIO(raw_archive)) as archive:
            infos = archive.infolist()
            names = [i.filename for i in infos]
            if (
                not 1 <= len(infos) <= MAX_FILES + 1
                or len(names) != len(set(names))
                or "manifest.json" not in names
                or sum(i.file_size for i in infos) > MAX_BYTES
                or any(
                    not safe_name(i.filename)
                    or i.is_dir()
                    or i.flag_bits & 1
                    or i.file_size > frozen.MAX_FILE_BYTES
                    or stat.S_IFMT(i.external_attr >> 16) not in (0, stat.S_IFREG)
                    for i in infos
                )
            ):
                raise InputError("Inventaire ZIP incompatible.", code="review_context")
            values = {}
            for info in infos:
                with archive.open(info) as stream:
                    value = stream.read(frozen.MAX_FILE_BYTES + 1)
                if len(value) != info.file_size or len(value) > frozen.MAX_FILE_BYTES:
                    raise InputError("Fichier ZIP incompatible.", code="review_context")
                values[info.filename] = value
        for name, value in values.items():
            if name.endswith(".json"):
                load_json(value)
        manifest = load_json(values.pop("manifest.json"))
        if (
            isinstance(manifest, dict)
            and type(manifest.get("schema_version")) is int
            and manifest["schema_version"] > 2
        ):
            raise FutureSchema("Version future de dossier conservée")
        if (
            not isinstance(manifest, dict)
            or set(manifest) != HEADER
            or type(manifest["schema_version"]) is not int
            or manifest["schema_version"] != 2
            or manifest["kind"] != KIND
            or manifest["purpose"] != frozen.PURPOSE
            or manifest["authorizes_export"] is not False
        ):
            raise InputError("Objet de dossier non pris en charge.", code="review_context")
        check_inventory(manifest["files"])
        if set(values) != set(manifest["files"]):
            raise InputError("Dossier incomplet.", code="review_context")
        for name, expected in manifest["files"].items():
            if len(values[name]) != expected["bytes"] or sha(values[name]) != expected["sha256"]:
                raise InputError("Fichier du dossier modifié.", code="review_context")
        raw = values["frozen/manifest.json"]
        inner = json.loads(raw)
        files = {n[7:]: v for n, v in values.items() if n.startswith("frozen/") and n != "frozen/manifest.json"}
        inspect_frozen_bytes(raw, files, manifest["frozen_manifest_sha256"])
        # A dossier published with a former wording stays valid in that wording.
        if not any(
            encoded(manifest) == encoded(again) and values == documents
            for again, documents in (assemble(raw, inner, files, edition) for edition in range(EDITION, 0, -1))
        ):
            raise InputError(
                "Plan, devis, pliage ou déclarations différents des pièces approuvées.", code="review_context"
            )
        return manifest, actual_sha
    except InputError:
        raise
    except (OSError, ValueError, KeyError, TypeError, AttributeError, zipfile.BadZipFile, RuntimeError) as error:
        raise InputError("Dossier atelier illisible, modifié ou incompatible.", code="review_context") from error


def inspect_manifest(path, expected_archive=None):
    return _inspect_manifest(path, expected_archive)[0]


def inspect(path, expected_archive=None):
    manifest, actual_sha = _inspect_manifest(path, expected_archive)
    return {
        "schema_version": 2,
        "kind": KIND,
        "purpose": frozen.PURPOSE,
        "file": str(Path(path).resolve()),
        "sha256": actual_sha,
        "revision": manifest["revision"],
        "panels": len(manifest["panels"]),
        "quantities_by_panel": manifest["quantities_by_panel"],
        "pages": manifest["plan"]["pages"],
        "bending_panels": [p["panel"] for p in manifest["bending"]],
        "frozen_manifest_sha256": manifest["frozen_manifest_sha256"],
        "approval_sha256": manifest["approval_sha256"],
        "archive_verified": True,
        "authorizes_export": False,
    }


def export(directory, expected_manifest, destination):
    raw, inner, files = capture(directory, expected_manifest)
    manifest, files = assemble(raw, inner, files)
    if not isinstance(destination, str) or not destination.strip():
        raise InputError("Destination ZIP requise.")
    requested = Path(destination).expanduser()
    if requested.is_symlink():
        raise InputError("Destination déjà présente ; lien conservé.")
    target = requested.resolve()
    if target.suffix.lower() != ".zip" or target.is_relative_to(Path(directory).resolve()):
        raise InputError("Enregistrez le ZIP hors des pièces approuvées.")
    if target.exists() or not target.parent.is_dir():
        raise InputError("Destination déjà présente ou dossier absent.")
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(
            prefix=".acier-package-", suffix=".zip", dir=target.parent, delete=False
        ) as stream:
            temporary = Path(stream.name)
            with zipfile.ZipFile(stream, "w", compression=zipfile.ZIP_DEFLATED) as archive:
                for name, value in sorted({**files, "manifest.json": encoded(manifest)}.items()):
                    info = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
                    info.compress_type = zipfile.ZIP_DEFLATED
                    info.external_attr = (stat.S_IFREG | 0o644) << 16
                    archive.writestr(info, value)
            stream.flush()
            os.fsync(stream.fileno())
        expected = file_digest(temporary)
        result = inspect(temporary, expected)
        os.link(temporary, target)
        handle = os.open(target.parent, os.O_RDONLY)
        try:
            os.fsync(handle)
        finally:
            os.close(handle)
        return {**result, "file": str(target)}
    except OSError as error:
        raise InputError("Enregistrement du dossier interrompu ; aucun fichier existant remplacé.") from error
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
