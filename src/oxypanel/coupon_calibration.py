"""Step-by-step reading analysis and dated workshop profile update proposals from a cut coupon (Roadmap J2).

An incomplete series never produces a threshold. A proposal changes nothing on disk; applying a dated update
to ``workshop-profile.json`` requires explicit validation by a named person and binds the confirmed rule to
the coupon's exact grade, thickness and process.
"""

import re

from . import coupon_record, projects, workshop_profile
from .flatness import DEFAULTS
from .model import InputError

SERIES_TO_RULE = {
    "bridges": "bridges",
    "slots": "slots",
    "radii": "inner_radius",
    "density": "cut_density",
}
RULE_LABELS = {
    "bridges": "Pont minimal",
    "slots": "Fente minimale",
    "inner_radius": "Rayon d’angle intérieur",
    "cut_density": "Densité de coupe maximale",
}
# Lower-case substrings marking a specimen that failed physically (burnt, broken, fused, warped).
_FAILURE_RE = re.compile(
    r"\b(?:cass\w*|br[uû]l\w*|fond\w*|ferm\w*|voil\w*|romp\w*|arrach\w*|refus\w*|hs|rat[eé]\w*|[eé]chec\w*|imposs\w*|d[eé]truit\w*|inutil\w*)\b"
)


def _fr(value):
    return f"{value:.2f}".rstrip("0").rstrip(".").replace(".", ",")


def _latest_readings(coupon):
    """Latest recorded entry per specimen id, preserving its date, person and instrument."""
    latest = {}
    for reading in coupon["readings"]:
        for row in reading["rows"]:
            latest[row["id"]] = {
                **row,
                "measured_on": reading["measured_on"],
                "person": reading["person"],
                "instrument": reading["instrument"],
            }
    return latest


def _specimen_failed(specimen, reading, is_max_series):
    if reading["value"] is None or reading["uncertainty"] is None:
        return True
    if reading["value"] <= 0:
        return True
    if reading["observation"] and _FAILURE_RE.search(reading["observation"].casefold()):
        return True
    if not is_max_series:
        # A width/radius that shrank by more than 25 % beyond its measurement uncertainty did not hold.
        nominal = float(specimen["nominal"])
        if reading["value"] + reading["uncertainty"] < 0.75 * nominal:
            return True
    return False


def _reference_warnings(coupon, latest):
    warnings = []
    for specimen in coupon["specimens"]:
        if specimen["piece"] != "references":
            continue
        entry = latest.get(specimen["id"])
        if entry is None or entry["value"] is None or entry["uncertainty"] is None:
            continue
        gap = abs(entry["value"] - specimen["nominal"])
        if gap > max(entry["uncertainty"], 0.2):
            warnings.append(
                f"Référence {specimen['id']} ({specimen['quantity']}) : mesuré {_fr(entry['value'])} {specimen['unit']} "
                f"pour {_fr(specimen['nominal'])} {specimen['unit']} (écart {_fr(gap)} {specimen['unit']} au-delà de l’incertitude)."
            )
    return warnings


def _density_window_mm(coupon):
    for row in coupon["specimens"]:
        if row["piece"] == "density":
            match = re.search(r"fenêtre de (\d+)\s*mm", row["quantity"])
            if match:
                return float(match.group(1))
    return float(DEFAULTS["window_mm"])


def _rule_measurement(rule_key, value, scope, window_mm):
    if rule_key == "cut_density":
        has_domain = bool(scope.get("grade")) and scope.get("process") in ("laser_fibre", "plasma", "jet_eau")
        domain = (
            {
                "grade": scope["grade"],
                "process": scope["process"],
                "thickness_mm": float(scope["thickness_mm"]),
                "window_mm": float(window_mm),
            }
            if has_domain
            else None
        )
        return {"unit": "m/m2", "value": value, **({"domain": domain} if domain else {})}
    return {"unit": "mm", "value": value}


def _rule_text(rule_key, value):
    if rule_key == "cut_density":
        return f"au plus {_fr(value)} m/m²"
    return f"au moins {_fr(value)} mm"


def _evaluate_series(series, specimens, latest, profile_rules, coupon):
    code = series["code"]
    members = [s for s in specimens if s["id"].startswith(code)]
    measured = []
    missing = []
    for specimen in members:
        entry = latest.get(specimen["id"])
        if entry is None or entry["value"] is None or entry["uncertainty"] is None:
            missing.append(specimen["id"])
        else:
            measured.append((specimen, entry))
    complete = bool(members) and not missing
    rule_key = SERIES_TO_RULE.get(series["key"])
    max_uncertainty = round(max((e["uncertainty"] for _, e in measured), default=0.0), 4) if measured else None
    base = {
        "key": series["key"],
        "code": code,
        "title": series["title"],
        "unit": series["unit"],
        "measured_count": len(measured),
        "total_count": len(members),
        "complete": complete,
        "missing_ids": missing,
        "rule_key": rule_key,
        "proposed_value": None,
        "max_uncertainty": max_uncertainty,
        "reason": "",
    }
    if not complete:
        base["reason"] = f"Série incomplète : manque {', '.join(missing)}. Aucun seuil proposé."
        return base, None
    if rule_key is None:
        base["reason"] = "Série complète conservée comme observation d’essai (aucune règle directe dans le profil)."
        return base, None

    is_max = series["key"] == "density"
    ordered = sorted(measured, key=lambda pair: float(pair[0]["nominal"]))
    flags = [not _specimen_failed(spec, entry, is_max) for spec, entry in ordered]
    chosen = None
    if is_max:
        # Largest nominal such that this specimen and every lower density stayed intact.
        for idx in range(len(ordered) - 1, -1, -1):
            if all(flags[: idx + 1]):
                chosen = ordered[idx][0]
                break
    else:
        # Smallest nominal such that this specimen and every wider specimen stayed intact.
        for idx in range(len(ordered)):
            if all(flags[idx:]):
                chosen = ordered[idx][0]
                break
    if chosen is None:
        base["reason"] = "Aucune éprouvette intacte exploitable dans cette série : aucun seuil proposé."
        return base, None

    proposed_value = round(float(chosen["nominal"]), 2)
    latest_entry = max((e for _, e in measured), key=lambda e: e["measured_on"])
    current_row = profile_rules.get(rule_key) or {}
    source_preview = f"Coupon d’essai {coupon['archive_name']} du {latest_entry['measured_on']} ({latest_entry['person']})"
    base["proposed_value"] = proposed_value
    base["reason"] = f"Seuil proposé : {_rule_text(rule_key, proposed_value)} (± {_fr(max_uncertainty)} {series['unit']})."
    proposal = {
        "rule_key": rule_key,
        "rule_label": RULE_LABELS[rule_key],
        "series_key": series["key"],
        "series_title": series["title"],
        "value": proposed_value,
        "unit": series["unit"],
        "uncertainty": max_uncertainty,
        "measured_on": latest_entry["measured_on"],
        "person": latest_entry["person"],
        "current_value": current_row.get("value", ""),
        "current_status": current_row.get("status", "provisional"),
        "source_preview": source_preview,
    }
    return base, proposal


def _load_coupon(root, coupon_id, expected_archive_sha256):
    root, project = projects.load(root)
    record = next((r for r in project.get(coupon_record.FIELD, []) if r["id"] == coupon_id), None)
    if record is None or record["archive_sha256"] != expected_archive_sha256:
        raise InputError("Ce coupon n’est pas celui du projet.")
    return root, project, record


def propose(root, coupon_id, expected_archive_sha256):
    """Evaluate recorded coupon readings series by series and propose dated profile updates without writing."""
    root, _project, coupon = _load_coupon(root, coupon_id, expected_archive_sha256)
    loaded = workshop_profile.load(root)
    profile = workshop_profile.upgrade_v7(loaded["profile"])
    latest = _latest_readings(coupon)
    series_status = []
    proposals = []
    for series in coupon["series"]:
        status, proposal = _evaluate_series(series, coupon["specimens"], latest, profile["rules"], coupon)
        series_status.append(status)
        if proposal is not None:
            proposals.append(proposal)
    latest_day = max((r["measured_on"] for r in coupon["readings"]), default=None)
    return {
        "schema_version": 1,
        "kind": "CouponProfileProposal",
        "coupon_id": coupon["id"],
        "archive_sha256": coupon["archive_sha256"],
        "revision_id": coupon["revision_id"],
        "scope": coupon["scope"],
        "profile_etag": loaded["etag"],
        "measured_on": latest_day,
        "reference_warnings": _reference_warnings(coupon, latest),
        "series_status": series_status,
        "proposals": proposals,
        "rules_changed": False,
    }


def apply(root, coupon_id, expected_archive_sha256, expected_profile_etag, rule_keys, confirmed_by):
    """Apply explicitly validated rule proposals from a coupon to the workshop profile."""
    confirmed_by = coupon_record._text(confirmed_by, "Personne qui valide", 120)
    if (
        not isinstance(rule_keys, list)
        or not rule_keys
        or any(not isinstance(k, str) for k in rule_keys)
        or len(set(rule_keys)) != len(rule_keys)
    ):
        raise InputError("Choisissez au moins une règle proposée à valider, sans doublon.")
    root, _project, coupon = _load_coupon(root, coupon_id, expected_archive_sha256)
    current = propose(root, coupon_id, expected_archive_sha256)
    if expected_profile_etag != current["profile_etag"]:
        raise InputError(
            "Le profil atelier a changé. Actualisez la proposition avant de valider.",
            code="workshop_conflict",
        )
    by_key = {item["rule_key"]: item for item in current["proposals"]}
    missing = [key for key in rule_keys if key not in by_key]
    if missing:
        raise InputError(
            f"Règle non proposée ou issue d’une série incomplète : {', '.join(missing)}. Aucune règle modifiée."
        )
    loaded = workshop_profile.load(root)
    profile = workshop_profile.upgrade_v7(loaded["profile"])
    if not (profile.get("name") or "").strip():
        raise InputError(
            "Nommez d’abord l’atelier dans le profil atelier avant de confirmer une règle issue du coupon."
        )
    rules = dict(profile["rules"])
    window_mm = _density_window_mm(coupon)
    for key in rule_keys:
        item = by_key[key]
        rules[key] = {
            "value": _rule_text(key, item["value"]),
            "source": item["source_preview"],
            "date": item["measured_on"],
            "status": "confirmed",
            "confirmed_by": confirmed_by,
            "measurement": _rule_measurement(key, item["value"], coupon["scope"], window_mm),
            "domain": None,
        }
    updated = {**profile, "rules": rules}
    saved = workshop_profile.save(root, expected_profile_etag, updated, scope=coupon["scope"])
    return {
        "coupon_id": coupon_id,
        "applied_rules": list(rule_keys),
        "profile_etag": saved["etag"],
        "project_snapshot": projects.snapshot(root),
    }
