"""Operations that compose a drawing, keep it in the local library and check what it hides."""

from .operation_registry import CHANGES, CREATES, KEEPS, READS, operation, required_text, required_value


@operation(writes=READS)
def propose_composition_variants(request):
    from . import composition_variants

    return composition_variants.propose_composition_variants(
        required_text(request, "path"),
        required_value(request, "panel"),
        family=request.get("family", "bamboo"),
        base_seed=request.get("base_seed", 1),
        dense_zones=request.get("dense_zones", "none"),
        opening_zone=request.get("opening_zone"),
        opening_mode=request.get("opening_mode", "leafless"),
        locked_zones=request.get("locked_zones"),
        preserved_zones=request.get("preserved_zones"),
        cane_count=request.get("cane_count", 4),
        border_mm=request.get("border_mm"),
        binding_heights_ratio=request.get("binding_heights_ratio"),
    )


@operation(writes=READS)
def derive_composition_variant(request):
    from . import composition_variants

    return composition_variants.derive_composition_variant(
        required_text(request, "path"),
        required_value(request, "panel"),
        action=required_text(request, "action"),
        source_parameters=required_value(request, "source_parameters"),
        partner_parameters=request.get("partner_parameters"),
        keep_band=request.get("keep_band", "bottom"),
        split_y_ratio=request.get("split_y_ratio", 0.5),
        rhythm_step=request.get("rhythm_step", 1),
        preserved_zones=request.get("preserved_zones"),
    )


@operation(writes=KEEPS)
def save_composition_library_entry(request):
    from . import composition_library

    return composition_library.save_entry(
        required_text(request, "path"),
        required_value(request, "panel"),
        title=required_text(request, "title"),
        parameters=required_value(request, "parameters"),
        provenance=required_value(request, "provenance"),
        library_dir=request.get("library_dir"),
    )


@operation(writes=READS)
def list_composition_library(request):
    from . import composition_library

    return composition_library.list_entries(library_dir=request.get("library_dir"))


@operation(writes=CREATES)
def create_project_from_composition(request):
    from . import composition_library

    return composition_library.create_independent_project(
        required_text(request, "entry_id"),
        required_text(request, "destination"),
        title=request.get("title"),
        thickness_mm=request.get("thickness_mm"),
        library_dir=request.get("library_dir"),
    )


@operation(writes=CHANGES)
def measure_privacy(request):
    from . import privacy_record

    return privacy_record.measure(required_text(request, "path"), required_value(request, "need"))


@operation(writes=READS)
def propose_privacy_variants(request):
    from . import privacy_variants

    return privacy_variants.propose(
        required_text(request, "path"), panel=request.get("panel", 1), preserved_zones=request.get("preserved_zones")
    )


@operation(writes=CHANGES)
def apply_privacy_variant(request):
    from . import privacy_variants

    return privacy_variants.apply(
        required_text(request, "path"),
        required_text(request, "kind"),
        required_text(request, "expected_revision"),
        panel=request.get("panel", 1),
        preserved_zones=request.get("preserved_zones"),
    )
