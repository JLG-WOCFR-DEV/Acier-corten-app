"""Roadmap B6: local library of retained compositions with full provenance and independent project copies.

Never copies raw client source files into the shared library without explicit consent.
Every stored entry keeps source, rights, provider, generator version, validated parameters,
duration, known cost (nullable), attempt count, normalized geometry SHA-256 and standalone SVG.
"""
from __future__ import annotations

from datetime import datetime, timezone
import os
from pathlib import Path
import re
import shutil
import sys
import tempfile
import uuid

from . import projects, recipe
from .composition_recipe import generate_composition, validate_composition
from .mechanical_case import file_digest, number, read_json, strict, write_json
from .model import InputError, Settings
from .svg import write_svg

RIGHTS_VALUES = ("internal_project", "reusable_library", "client_restricted")
_ENTRY_ID_RE = re.compile(r"^comp-[a-f0-9]{12}$")
_ABS_PATH_RE = re.compile(r"(?:^|[\s'\"])(?:/[A-Za-z0-9_.-]+/|[A-Za-z]:\\)")


def library_root(override=None):
    if override is not None:
        return Path(override).expanduser().resolve()
    if sys.platform == "darwin":
        base = Path.home() / "Library" / "Application Support"
    elif sys.platform == "win32":
        base = Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local")
    else:
        configured = os.environ.get("XDG_DATA_HOME", "")
        base = Path(configured) if configured and Path(configured).is_absolute() else Path.home() / ".local" / "share"
    return base / "acier-corten-app" / "composition-library"


def _validate_provenance(provenance, spec):
    if not isinstance(provenance, dict):
        raise InputError("Provenance de composition requise.")
    source = provenance.get("source")
    if not isinstance(source, str) or not 1 <= len(source.strip()) <= 200:
        raise InputError("Provenance : source requise (1 à 200 caractères).")
    source = source.strip()
    if _ABS_PATH_RE.search(source):
        raise InputError(
            "Provenance : aucun chemin de fichier client ne peut être enregistré dans la bibliothèque partagée."
        )
    rights = provenance.get("rights", "internal_project")
    if rights not in RIGHTS_VALUES:
        raise InputError(f"Provenance : droits inconnus ({rights}).")
    consent = provenance.get("client_asset_consent", False)
    if type(consent) is not bool:
        raise InputError("Provenance : client_asset_consent booléen requis.")
    provider = provenance.get("provider", "oxypanel.composition")
    if not isinstance(provider, str) or not 1 <= len(provider.strip()) <= 120:
        raise InputError("Provenance : fournisseur requis (1 à 120 caractères).")
    duration_ms = number(provenance.get("duration_ms", 0.0), "durée de génération", 0.0, 3_600_000.0)
    known_cost = provenance.get("known_cost_eur")
    if known_cost is not None:
        known_cost = float(number(known_cost, "coût connu (€)", 0.0, 100_000.0))
    attempts = provenance.get("attempts", 1)
    if type(attempts) is not int or not 1 <= attempts <= 10_000:
        raise InputError("Provenance : nombre d’essais entier entre 1 et 10 000 requis.")
    return {
        "source": source,
        "rights": rights,
        "client_asset_consent": consent,
        "client_file_excluded": True,
        "provider": provider.strip(),
        "generator_version": int(spec["generator_version"]),
        "duration_ms": round(float(duration_ms), 2),
        "known_cost_eur": known_cost,
        "attempts": attempts,
    }


def save_entry(root, panel, *, title, parameters, provenance, library_dir=None):
    """Save a retained composition into the local library without copying any client source files."""
    if not isinstance(title, str) or not 1 <= len(title.strip()) <= 120:
        raise InputError("Titre de composition requis (1 à 120 caractères).")
    clean_title = title.strip()

    root, project = projects.load(root)
    _, _, report = projects.active(root, project)
    if type(panel) is not int or not 1 <= panel <= len(report["panels"]):
        raise InputError("Panneau inconnu.")
    settings = strict(Settings, project["settings"])

    spec = validate_composition(parameters, settings)
    clean_prov = _validate_provenance(provenance, spec)
    geometry, gen_report = generate_composition(settings, spec)

    lib = library_root(library_dir)
    lib.mkdir(parents=True, exist_ok=True)
    entry_id = "comp-" + uuid.uuid4().hex[:12]
    staging = Path(tempfile.mkdtemp(prefix=f".staging-{entry_id}-", dir=lib))
    try:
        svg_path = staging / "composition.svg"
        svg_text = write_svg(svg_path, geometry, settings.panel_width_mm, settings.panel_height_mm)
        svg_sha = file_digest(svg_path)
        payload = {
            "schema_version": 1,
            "kind": "CompositionLibraryEntry",
            "id": entry_id,
            "title": clean_title,
            "saved_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "family": spec["family"],
            "layout": spec["layout"],
            "parameters": spec,
            "dimensions_mm": [float(settings.panel_width_mm), float(settings.panel_height_mm)],
            "thickness_mm": float(settings.thickness_mm),
            "metal_ratio": gen_report["metal_ratio"],
            "open_area_percent": gen_report["open_area_percent"],
            "normalized_sha256": gen_report["normalized_sha256"],
            "svg_sha256": svg_sha,
            "provenance": clean_prov,
        }
        write_json(staging / "entry.json", payload)
        dest = lib / entry_id
        if dest.exists():
            raise InputError("Entrée de bibliothèque déjà présente.")
        staging.rename(dest)
        return {**payload, "integrity": "verified", "preview_svg": svg_text}
    except Exception:
        shutil.rmtree(staging, ignore_errors=True)
        raise


def _read_entry(entry_dir):
    entry_file = entry_dir / "entry.json"
    svg_file = entry_dir / "composition.svg"
    payload = read_json(entry_file)
    if payload.get("kind") != "CompositionLibraryEntry" or payload.get("schema_version") != 1:
        raise InputError("Entrée de bibliothèque de compositions illisible.")
    if not svg_file.is_file():
        return {**payload, "integrity": "missing", "preview_svg": None}
    actual_sha = file_digest(svg_file)
    integrity = "verified" if actual_sha == payload.get("svg_sha256") else "mismatch"
    preview_svg = svg_file.read_text(encoding="utf8") if integrity == "verified" else None
    return {**payload, "integrity": integrity, "preview_svg": preview_svg}


def list_entries(*, library_dir=None):
    """List local retained compositions and verify every SVG SHA-256 offline."""
    lib = library_root(library_dir)
    entries = []
    if lib.is_dir():
        for child in sorted(lib.iterdir()):
            if not child.is_dir() or child.name.startswith(".") or not _ENTRY_ID_RE.fullmatch(child.name):
                continue
            if not (child / "entry.json").is_file():
                continue
            try:
                entries.append(_read_entry(child))
            except (InputError, OSError, ValueError):
                continue
    entries.sort(key=lambda row: row.get("saved_utc", ""), reverse=True)
    return {
        "schema_version": 1,
        "kind": "CompositionLibrary",
        "directory": str(lib),
        "entries": entries,
    }


def create_independent_project(entry_id, destination, *, title=None, thickness_mm=None, library_dir=None):
    """Create a fully independent offline project copy from a verified library entry."""
    if not isinstance(entry_id, str) or not _ENTRY_ID_RE.fullmatch(entry_id):
        raise InputError("Identifiant d’entrée de bibliothèque invalide.")
    lib = library_root(library_dir)
    entry_dir = (lib / entry_id).resolve()
    if entry_dir.parent != lib.resolve() or not entry_dir.is_dir():
        raise InputError("Composition introuvable dans la bibliothèque locale.")
    entry = _read_entry(entry_dir)
    if entry["integrity"] != "verified":
        raise InputError(
            f"Composition refusée ({entry['integrity']}) : l’empreinte SHA-256 de composition.svg ne correspond pas."
        )

    dest = Path(destination).expanduser().resolve()
    if dest.exists():
        raise InputError("Le dossier de destination existe déjà ; aucune donnée remplacée.")

    width_mm, height_mm = entry["dimensions_mm"]
    eff_thickness = (
        float(number(thickness_mm, "épaisseur (mm)", 0.5, 50.0))
        if thickness_mm is not None
        else float(entry["thickness_mm"])
    )
    svg_src = entry_dir / "composition.svg"
    projects.new_project(
        dest,
        svg_src,
        {
            "panel_width_mm": float(width_mm),
            "panel_height_mm": float(height_mm),
            "thickness_mm": eff_thickness,
        },
    )
    _, project = projects.load(dest)
    project["name"] = title.strip()[:120] if isinstance(title, str) and title.strip() else entry["title"]
    projects.save(dest, project)
    projects.analyze_project(dest)

    # Adopt recipe and store the deterministic composition step so the copy replays and edits offline.
    recipe.adopt(dest)
    recipe.add_step(dest, "composition", 1, entry["parameters"])
    return projects.snapshot(dest)
