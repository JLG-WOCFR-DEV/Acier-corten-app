"""Operations on whole projects: create, open, save, analyse, keep, copy and hand over."""

from .model import InputError
from .operation_registry import CHANGES, COPIES, CREATES, EXPORTS, READS, operation, required_text, required_value
from .worker_events import emit


def _new_project_from_mask(request):
    from pathlib import Path

    from .conformance import describe_mask_repair, describe_repair, describe_specks
    from .cutting_workflow import create_mask_project, load_project_brief

    if request.get("settings") is not None:
        raise InputError("Les dimensions du projet PNG proviennent du brief image.")
    created = create_mask_project(
        required_text(request, "path"), required_text(request, "source"), request["image_brief"]
    )
    mask = (load_project_brief(Path(created["path"])) or {}).get("image_mask", {})
    said = []
    if "mask_repair" in mask.get("vectorization", {}):
        scale = max(mask["placement"]["scale_mm_per_px"])
        said.append(describe_mask_repair(mask["vectorization"]["mask_repair"], scale))
    if mask.get("specks_removed"):
        said.append(describe_specks(mask["specks_removed"]))
    if mask.get("repair"):
        said.append(describe_repair(mask["repair"]))
    if said:
        emit("progress", {"stage": "new_project", "message": " ".join(said)})
    return created


@operation(writes=CREATES)
def new_project(request):
    from . import projects

    if "image_brief" in request:
        return _new_project_from_mask(request)
    return projects.new_project(
        required_text(request, "path"), required_text(request, "source"), request.get("settings")
    )


@operation(writes=CREATES)
def new_project_from_motif(request):
    from .motif_catalog import open_motif

    return open_motif(required_text(request, "path"), required_text(request, "motif"))


@operation(writes=CREATES)
def new_project_from_trial(request):
    from .privacy_trials import open_trial

    return open_trial(required_text(request, "path"), required_text(request, "trial"))


@operation(writes=CREATES)
def new_project_from_preset(request):
    from .motif_presets import open_preset

    return open_preset(required_text(request, "path"), required_text(request, "preset"))


@operation(writes=CREATES)
def create_motif_draft(request):
    from .drafts import create_draft

    return create_draft(required_text(request, "motif"), options=request.get("options"))


@operation(writes=COPIES)
def duplicate_project(request):
    from .project_variants import duplicate_project

    return duplicate_project(
        required_text(request, "path"),
        required_text(request, "expected_updated_utc"),
        name=request.get("name"),
        adaptation=request.get("adaptation"),
    )


@operation(writes=READS)
def preview_format(request):
    from .format_adaptation import preview

    return preview(required_text(request, "path"), required_value(request, "adaptation"))


@operation(writes=READS)
def motif_catalog(request):
    from .motif_catalog import read_catalog

    return read_catalog()


@operation(writes=READS)
def list_drafts(request):
    from .drafts import list_drafts

    folders = request.get("folders", [])
    if not isinstance(folders, list) or len(folders) > 4 or not all(isinstance(f, str) and f.strip() for f in folders):
        raise InputError("folders : liste de chemins attendue", code="schema")
    return list_drafts(folders=folders)


@operation(writes=READS)
def project_drawing(request):
    from .drafts import project_drawing

    return project_drawing(required_text(request, "path"))


@operation(writes=READS)
def open_project(request):
    from . import projects

    return projects.snapshot(required_text(request, "path"))


@operation(writes=CHANGES)
def configure(request):
    from . import projects

    return projects.configure(
        required_text(request, "path"),
        required_value(request, "settings"),
        required_value(request, "mechanical"),
        required_value(request, "raster"),
        request.get("site"),
        request.get("draft"),
    )


@operation(writes=CHANGES)
def analyze(request):
    from . import projects

    return projects.analyze_project(required_text(request, "path"))


@operation(writes=CHANGES)
def save_settings_draft(request):
    from .settings_drafts import save_draft

    return save_draft(
        required_text(request, "path"),
        required_text(request, "id"),
        required_value(request, "sequence"),
        required_text(request, "base_sha256"),
        required_value(request, "values"),
    )


@operation(writes=CHANGES)
def dismiss_settings_draft(request):
    from .settings_drafts import dismiss

    return dismiss(required_text(request, "path"), required_text(request, "id"))


@operation(writes=EXPORTS)
def backup_project(request):
    from . import project_backup

    return project_backup.backup_project(required_text(request, "path"), required_text(request, "destination"))


@operation(writes=CREATES)
def restore_project(request):
    from . import project_backup

    return project_backup.restore_project(required_text(request, "archive"), required_text(request, "destination"))


@operation(writes=EXPORTS)
def export_review(request):
    from . import projects

    return projects.export_review(required_text(request, "path"), required_text(request, "destination"))


@operation(writes=EXPORTS)
def export_cutting_package(request):
    from .cutting_package import export_package

    return export_package(
        required_text(request, "path"),
        required_text(request, "destination"),
        request.get("expected_revision"),
        request.get("quantity", 1),
        request.get("quantities"),
    )


@operation(writes=EXPORTS)
def export_panel_dxf(request):
    from .panel_export import export_dxf

    return export_dxf(
        required_text(request, "path"),
        required_value(request, "panel"),
        required_text(request, "destination"),
        request.get("expected_revision"),
    )


@operation(writes=EXPORTS)
def export_panel_svg(request):
    from .panel_export import export_svg

    return export_svg(
        required_text(request, "path"),
        required_value(request, "panel"),
        required_text(request, "destination"),
        request.get("expected_revision"),
    )


@operation(writes=EXPORTS)
def export_panel_step(request):
    from .panel_export import export_step

    return export_step(
        required_text(request, "path"),
        required_value(request, "panel"),
        required_text(request, "destination"),
        request.get("expected_revision"),
    )
