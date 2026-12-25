"""Operations on what a drawing comes from: described ideas, generated SVG, images and their framing."""

from .operation_registry import CHANGES, CREATES, DERIVES, READS, operation, required_text, required_value


@operation(writes=READS)
def generate_local_svg(request):
    from .local_generation import generate

    return generate(
        request.get("prompt"),
        request.get("spec"),
        request.get("workshop"),
        request.get("target"),
        request.get("tolerance"),
        request.get("mode", "parametric"),
    )


@operation(writes=READS)
def check_generated_svg(request):
    from .cutting_workflow import check_svg

    return check_svg(request.get("svg"), request.get("spec"), request.get("workshop"))


@operation(writes=CREATES)
def create_generated_svg_draft(request):
    from .cutting_workflow import create_svg_draft

    return create_svg_draft(
        request.get("svg"),
        request.get("spec"),
        request.get("prompt"),
        repair_disconnected=request.get("repair_disconnected", False),
        description=request.get("description", ""),
        generation=request.get("generation"),
        workshop=request.get("workshop"),
        arbitration=request.get("arbitration"),
    )


@operation(writes=READS)
def resume_cutting_workflow(request):
    from .cutting_workflow import resume_workflow

    return resume_workflow(required_text(request, "path"))


@operation(writes=READS)
def preview_import(request):
    from .import_preview import preview

    return preview(
        required_text(request, "path"),
        required_text(request, "expected_updated_utc"),
        required_text(request, "expected_source_sha256"),
        required_value(request, "expected_revision"),
        required_value(request, "settings"),
        required_value(request, "raster"),
        required_value(request, "panel"),
    )


@operation(writes=READS)
def suggest_readings(request):
    from .image_reading import project_candidates

    return project_candidates(
        required_text(request, "path"),
        required_text(request, "expected_source_sha256"),
        required_value(request, "settings"),
    )


@operation(writes=DERIVES)
def prepare_import_candidate(request):
    from .import_candidates import prepare

    return prepare(
        required_text(request, "path"),
        required_text(request, "expected_updated_utc"),
        required_text(request, "expected_source_sha256"),
        required_value(request, "expected_revision"),
        required_value(request, "settings"),
        required_value(request, "mechanical"),
        required_value(request, "raster"),
        required_value(request, "normalize_svg"),
        request.get("svg_strokes", "refuse"),
    )


@operation(writes=CHANGES)
def apply_import_candidate(request):
    from .import_candidates import apply

    return apply(
        required_text(request, "path"),
        required_text(request, "candidate"),
        required_text(request, "candidate_sha256"),
        required_text(request, "expected_updated_utc"),
        required_text(request, "expected_source_sha256"),
        required_value(request, "expected_revision"),
    )


@operation(writes=CHANGES)
def set_import_framing(request):
    from .import_framing import set_framing

    return set_framing(
        required_text(request, "path"),
        required_text(request, "expected_updated_utc"),
        required_text(request, "expected_source_sha256"),
        required_value(request, "options"),
        required_value(request, "dimensions"),
    )


@operation(writes=CHANGES)
def straighten_photo(request):
    from .straighten import straighten_photo

    return straighten_photo(
        required_text(request, "path"),
        required_text(request, "expected_updated_utc"),
        required_text(request, "expected_source_sha256"),
        required_value(request, "corners"),
        required_value(request, "dimensions"),
    )


@operation(writes=READS)
def motif_gaps(request):
    from .motif_gaps import project_table

    return project_table(
        required_text(request, "path"), required_text(request, "motif"), required_value(request, "reach")
    )
