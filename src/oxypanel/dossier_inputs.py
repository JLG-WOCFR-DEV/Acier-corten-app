"""Transportable preparatory declarations, independent of manufacturing approval."""

from copy import deepcopy
from hashlib import sha256
import json
import math
import re

from . import projects
from .mechanical_case import digest, file_digest
from .model import FutureSchema, InputError

TEXT_FIELDS = (
    "grade",
    "deliveryState",
    "certificate",
    "edges",
    "curveSource",
    "cyclicSource",
    "damageSource",
    "toolSource",
    "limitSource",
)
NUMBER_FIELDS = ("dieOpeningMm", "punchRadiusMm", "minRadiusMm", "minFlangeMm")


def default():
    return {"schema_version": 1, "kind": "DossierInputs", "quantities": None, "bending": [], "imports": []}


def _error(message):
    raise InputError(message, code="dossier_inputs")


def _number(value, *, positive=False):
    try:
        return type(value) in (int, float) and math.isfinite(value) and (not positive or value > 0)
    except OverflowError:
        return False


def _text(value, maximum=2000, *, empty=True):
    return (
        isinstance(value, str)
        and len(value) <= maximum
        and (empty or bool(value.strip()))
        and all(ord(char) >= 32 and ord(char) != 127 for char in value)
    )


def _hash(value):
    return isinstance(value, str) and re.fullmatch("[a-f0-9]{64}", value) is not None


def validate_curve(value):
    if value is None:
        return
    keys = {
        "schema_version",
        "kind",
        "units",
        "stress_measure",
        "strain_measure",
        "grade",
        "delivery_state",
        "source",
        "provenance",
        "E_MPa",
        "poisson",
        "thickness_range_mm",
        "test_orientation",
        "temperature_C",
        "points",
    }
    if (
        not isinstance(value, dict)
        or set(value) != keys
        or type(value["schema_version"]) is not int
        or value["schema_version"] != 1
        or value["kind"] != "MonotonicMaterialCurve"
        or value["units"] != {"stress": "MPa", "strain": "1"}
        or value["stress_measure"] != "cauchy"
        or value["strain_measure"] != "equivalent_plastic_logarithmic"
        or value["provenance"] not in ("synthetic", "declared_external")
        or value["test_orientation"] not in ("longitudinal", "transverse", "unknown")
        or any(not _text(value[key], empty=False) for key in ("grade", "delivery_state", "source"))
        or not _number(value["E_MPa"], positive=True)
        or not _number(value["poisson"])
        or not -1 < value["poisson"] < 0.5
    ):
        _error("Courbe matière incompatible ; unités MPa et déformation sans unité requises.")
    for modulus in (value["E_MPa"] / (2 * (1 + value["poisson"])), value["E_MPa"] / (3 * (1 - 2 * value["poisson"]))):
        if not _number(modulus, positive=True):
            _error("Paramètres élastiques non exploitables.")
    thickness = value["thickness_range_mm"]
    if (
        not isinstance(thickness, list)
        or len(thickness) != 2
        or not all(_number(v, positive=True) for v in thickness)
        or thickness[1] < thickness[0]
        or (
            value["temperature_C"] is not None
            and (not _number(value["temperature_C"]) or value["temperature_C"] <= -273.15)
        )
    ):
        _error("Domaine de la courbe matière invalide.")
    points = value["points"]
    if not isinstance(points, list) or not 2 <= len(points) <= 512:
        _error("Courbe matière : de 2 à 512 points requis.")
    previous = None
    for index, point in enumerate(points):
        if (
            not isinstance(point, list)
            or len(point) != 2
            or not _number(point[0])
            or point[0] < 0
            or not _number(point[1], positive=True)
            or (index == 0 and point[0] != 0)
            or (previous is not None and (point[0] <= previous[0] or point[1] < previous[1]))
            or not _number(point[1] / value["E_MPa"])
        ):
            _error("Courbe matière : domaine monotone invalide, sans extrapolation.")
        previous = point


def validate_study(study):
    if (
        not isinstance(study, dict)
        or set(study) != set(TEXT_FIELDS + NUMBER_FIELDS + ("rolling", "method", "limitsApplicable", "materialCurve"))
        or any(not _text(study[key]) for key in TEXT_FIELDS)
        or study["rolling"] not in ("unknown", "X", "Y")
        or study["method"] not in ("unknown", "air", "bottoming", "coining")
        or type(study["limitsApplicable"]) is not bool
    ):
        _error("Saisies de pliage incompatibles.")
    for key in NUMBER_FIELDS:
        value = study[key]
        if value is not None and (not _number(value) or value < 0 or (key != "punchRadiusMm" and value == 0)):
            _error("Valeurs de pliage invalides ; dimensions en mm requises.")
    if study["limitsApplicable"] and (
        not study["limitSource"].strip() or (study["minRadiusMm"] is None and study["minFlangeMm"] is None)
    ):
        _error("Une portée de limites exige des valeurs et une source déclarées.")
    validate_curve(study["materialCurve"])


def validate(value):
    if isinstance(value, dict) and type(value.get("schema_version")) is int and value["schema_version"] > 1:
        raise FutureSchema("Version de dossier future conservée")
    if (
        not isinstance(value, dict)
        or set(value) != {"schema_version", "kind", "quantities", "bending", "imports"}
        or type(value["schema_version"]) is not int
        or value["schema_version"] != 1
        or value["kind"] != "DossierInputs"
    ):
        _error("Dossier enregistré incompatible ; copie conservée.")
    quantities = value["quantities"]
    if quantities is not None and (
        not isinstance(quantities, dict)
        or set(quantities) != {"panel_count", "values", "unit"}
        or type(quantities["panel_count"]) is not int
        or not 1 <= quantities["panel_count"] <= 3
        or quantities["unit"] != "piece"
        or not isinstance(quantities["values"], list)
        or len(quantities["values"]) != quantities["panel_count"]
        or any(type(q) is not int or not 1 <= q <= 10000 for q in quantities["values"])
    ):
        _error("Quantités entières de 1 à 10 000 requises pour chaque panneau.")
    bending = value["bending"]
    if not isinstance(bending, list) or len(bending) > 100:
        _error("Historique de pliage trop volumineux.")
    identities = set()
    for row in bending:
        if (
            not isinstance(row, dict)
            or set(row) != {"panel", "revision_id", "geometry_sha256", "dimensions", "spec", "repeat", "study"}
            or type(row["panel"]) is not int
            or not 1 <= row["panel"] <= 3
            or not _text(row["revision_id"], 120, empty=False)
            or not _hash(row["geometry_sha256"])
            or type(row["repeat"]) is not bool
        ):
            _error("Liaison du dossier de pliage incompatible.")
        key = (row["revision_id"], row["panel"])
        if key in identities:
            _error("Dossier de pliage dupliqué.")
        identities.add(key)
        dims = row["dimensions"]
        spec = row["spec"]
        if (
            not isinstance(dims, dict)
            or set(dims) != {"width_mm", "height_mm", "thickness_mm", "unit"}
            or dims["unit"] != "mm"
            or not all(_number(dims[k], positive=True) for k in ("width_mm", "height_mm", "thickness_mm"))
            or not isinstance(spec, dict)
            or set(spec) != {"axis", "positionMm", "angleDeg", "radiusMm"}
            or spec["axis"] not in ("vertical", "horizontal")
            or not _number(spec["positionMm"], positive=True)
            or not _number(spec["angleDeg"])
            or abs(spec["angleDeg"]) > 150
            or not _number(spec["radiusMm"], positive=True)
        ):
            _error("Implantation de pliage incompatible ; mm et degrés requis.")
        extent = dims["width_mm" if spec["axis"] == "vertical" else "height_mm"]
        length = (spec["radiusMm"] + dims["thickness_mm"] / 2) * abs(spec["angleDeg"]) * math.pi / 180
        if (
            not math.isfinite(length)
            or not 0 < spec["positionMm"] < extent
            or spec["positionMm"] - length / 2 < 0
            or spec["positionMm"] + length / 2 > extent
        ):
            _error("La zone de pliage dépasse le panneau.")
        validate_study(row["study"])
    imports = value["imports"]
    if not isinstance(imports, list) or len(imports) > 32:
        _error("Copies locales conservées trop volumineuses.")
    for row in imports:
        if (
            not isinstance(row, dict)
            or set(row) != {"kind", "key", "raw", "raw_sha256"}
            or row["kind"] not in ("quantity", "bending")
            or not _text(row["key"], 2048, empty=False)
            or not isinstance(row["raw"], str)
            or len(row["raw"].encode("utf8")) > 100000
            or not _hash(row["raw_sha256"])
            or sha256(row["raw"].encode("utf8")).hexdigest() != row["raw_sha256"]
        ):
            _error("Copie locale conservée incompatible.")
    if len(json.dumps(value, ensure_ascii=False, allow_nan=False).encode("utf8")) > 4 * 1024**2:
        _error("Dossier enregistré trop volumineux.")
    return value


def describe(root, project=None):
    if project is None:
        root, project = projects.load(root)
    inputs = deepcopy(validate(project.get("dossier", default())))
    quantities = inputs["quantities"]
    return {
        "inputs": inputs,
        "etag": digest(inputs),
        "quantity_state": "missing"
        if quantities is None
        else "current"
        if quantities["panel_count"] == project["settings"]["panels"]
        else "stale",
        "qualification_status": "not_evaluated",
    }


def _legacy_bending(raw):
    try:
        envelope = json.loads(raw)
    except (ValueError, TypeError):
        _error("Dossier local illisible ; original conservé.")
    if (
        not isinstance(envelope, dict)
        or type(envelope.get("schema_version")) is not int
        or envelope["schema_version"] not in (1, 2)
        or envelope.get("kind") != "BendingStudyDraft"
        or not isinstance(envelope.get("study"), dict)
    ):
        _error("Version du dossier local incompatible ; original conservé.")
    study = envelope["study"]
    if envelope["schema_version"] == 1 and "materialCurve" not in study:
        study = {**study, "materialCurve": None}
    keys = TEXT_FIELDS + NUMBER_FIELDS + ("rolling", "method", "limitsApplicable", "materialCurve")
    if any(key not in study for key in keys):
        _error("Dossier local incomplet ; original conservé.")
    study = {key: deepcopy(study[key]) for key in keys}
    # Old drafts never bind their applicability to the bend or sequence.
    if type(study["limitsApplicable"]) is not bool:
        _error("Portée du dossier local incompatible ; original conservé.")
    study["limitsApplicable"] = False
    validate_study(study)
    for key in TEXT_FIELDS:
        study[key] = study[key].strip()
    if study["materialCurve"] is not None:
        for key in ("grade", "delivery_state", "source"):
            study["materialCurve"][key] = study["materialCurve"][key].strip()
    return study


def _import_bending(project, inputs, local_copy):
    if (
        set(local_copy) != {"kind", "key", "raw", "panel"}
        or type(local_copy["panel"]) is not int
        or not 1 <= local_copy["panel"] <= project["settings"]["panels"]
    ):
        _error("Liaison de copie locale incompatible ; original conservé.")
    prefix = "oxypanel:bending-study:v1:"
    try:
        key = json.loads(local_copy["key"][len(prefix) :]) if local_copy["key"].startswith(prefix) else None
    except ValueError:
        key = None
    settings = project["settings"]
    expected = [
        project["active_revision"],
        local_copy["panel"],
        settings["panel_width_mm"],
        settings["panel_height_mm"],
        settings["thickness_mm"],
    ]
    if (
        not isinstance(key, list)
        or len(key) != 5
        or type(key[1]) is not int
        or not all(_number(v, positive=True) for v in key[2:])
        or key != expected
    ):
        _error("La copie locale concerne un autre panneau ; original conservé.")
    study = _legacy_bending(local_copy["raw"])
    rows = [
        row
        for row in inputs["bending"]
        if row["revision_id"] == project["active_revision"] and row["panel"] == local_copy["panel"]
    ]
    if len(rows) != 1 or rows[0]["study"] != study:
        _error("La reprise locale ne correspond pas au dossier demandé.")


def save(root, expected, inputs, local_copy=None):
    with projects.project_writer(root) as root:
        _, project = projects.load(root)
        previous = describe(root, project)
        if expected != previous["etag"]:
            raise InputError("Le dossier a changé. Rechargez-le avant d’enregistrer.", code="dossier_conflict")
        inputs = deepcopy(validate(inputs))
        old = previous["inputs"]
        if local_copy is not None:
            if (
                not isinstance(local_copy, dict)
                or local_copy.get("kind") not in ("quantity", "bending")
                or not _text(local_copy.get("key"), 2048, empty=False)
                or not isinstance(local_copy.get("raw"), str)
                or len(local_copy["raw"].encode("utf8")) > (256 if local_copy["kind"] == "quantity" else 100000)
            ):
                _error("Copie locale incompatible ; original conservé.")
            if local_copy["kind"] == "bending":
                _import_bending(project, inputs, local_copy)
            else:
                _import_quantity(root, project, inputs, local_copy)
            preserved = {key: local_copy[key] for key in ("kind", "key", "raw")}
            preserved["raw_sha256"] = sha256(local_copy["raw"].encode("utf8")).hexdigest()
            if preserved not in inputs["imports"]:
                inputs["imports"].append(preserved)
            validate(inputs)
        if (
            inputs["quantities"] != old["quantities"]
            and inputs["quantities"] is not None
            and inputs["quantities"]["panel_count"] != project["settings"]["panels"]
        ):
            _error("Les quantités concernent un autre nombre de panneaux.")
        changed = [row for row in inputs["bending"] if row not in old["bending"]]
        if changed:
            from .review_context import _cutting

            _, _, _, report = _cutting(root)
            revision, folder, _ = projects.active(root, project)
            settings = project["settings"]
            for row in changed:
                expected_dims = {
                    "width_mm": settings["panel_width_mm"],
                    "height_mm": settings["panel_height_mm"],
                    "thickness_mm": settings["thickness_mm"],
                    "unit": "mm",
                }
                if (
                    row["revision_id"] != revision["id"]
                    or row["panel"] > len(report["panels"])
                    or row["dimensions"] != expected_dims
                    or row["geometry_sha256"] != file_digest(folder / f"panel-{row['panel']:02d}.wkt")
                ):
                    raise InputError(
                        "Le panneau a changé. Reprenez le dossier de pliage courant.", code="dossier_conflict"
                    )
        if inputs != old:
            project["dossier"] = inputs
            projects.save(root, project)
        return {**describe(root), "project_snapshot": projects.snapshot(root)}


def _import_quantity(root, project, inputs, local_copy):
    if set(local_copy) != {"kind", "key", "raw"} or local_copy["key"] != "oxypanel.dossier-quantity:" + str(root):
        _error("Copie de quantité locale incompatible ; original conservé.")
    try:
        legacy = json.loads(local_copy["raw"])
    except (ValueError, TypeError):
        _error("Copie de quantité locale illisible ; original conservé.")
    if (
        not isinstance(legacy, dict)
        or type(legacy.get("schema_version")) is not int
        or legacy["schema_version"] != 1
        or not _number(legacy.get("quantity"))
        or not 1 <= legacy["quantity"] <= 10000
        or int(legacy["quantity"]) != legacy["quantity"]
    ):
        _error("Quantité locale invalide ; original conservé.")
    wanted = {
        "panel_count": project["settings"]["panels"],
        "values": [int(legacy["quantity"])] * project["settings"]["panels"],
        "unit": "piece",
    }
    if inputs["quantities"] != wanted:
        _error("La reprise locale ne correspond pas aux quantités demandées.")
