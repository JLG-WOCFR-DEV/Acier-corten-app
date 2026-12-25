"""Operations on thickness studies: the same panel calculated at several thicknesses."""

from .operation_registry import CHANGES, EXPORTS, READS, operation, required_text, required_value
from .worker_events import emit


@operation(writes=CHANGES)
def create_variant_study(request):
    from . import variant_study

    return variant_study.create_from_project(
        required_text(request, "path"),
        required_value(request, "panel"),
        required_text(request, "solver"),
        required_text(request, "mode"),
        request.get("thicknesses"),
    )


@operation(writes=CHANGES)
def launch_variant_study(request):
    from . import variant_study

    return variant_study.launch_from_project(
        required_text(request, "path"), required_value(request, "study"), lambda data: emit("progress", data)
    )


@operation(writes=CHANGES)
def resume_variant_study(request):
    from . import variant_study

    return variant_study.resume_from_project(
        required_text(request, "path"), required_value(request, "study"), lambda data: emit("progress", data)
    )


@operation(writes=CHANGES)
def duplicate_variant_study(request):
    from . import variant_identity

    return variant_identity.duplicate(required_text(request, "path"), required_value(request, "study"))


@operation(writes=CHANGES)
def rename_variant_study(request):
    return _edit_names(request)


@operation(writes=CHANGES)
def variant_names_history(request):
    return _edit_names(request, request.get("direction"))


def _edit_names(request, direction=None):
    from . import variant_identity

    return variant_identity.edit(
        required_text(request, "path"),
        required_value(request, "study"),
        required_value(request, "expected_version"),
        names=request.get("names"),
        direction=direction,
    )


@operation(writes=READS)
def variant_view(request):
    from . import variant_study

    return variant_study.variant_view(
        required_text(request, "path"), required_value(request, "study"), required_value(request, "index")
    )


@operation(writes=READS)
def variant_comparison(request):
    from . import variant_study

    return variant_study.comparison_from_project(
        required_text(request, "path"),
        required_value(request, "study"),
        required_value(request, "index_a"),
        required_value(request, "index_b"),
        request.get("with_views", True),
    )


@operation(writes=EXPORTS)
def export_variant_study(request):
    from . import variant_study

    return variant_study.export_from_project(
        required_text(request, "path"),
        required_value(request, "study"),
        required_text(request, "destination"),
        request.get("contents", "light"),
        request.get("capture"),
    )
