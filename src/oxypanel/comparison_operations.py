"""Operations that read two or three projects side by side."""

from .operation_registry import EXPORTS, READS, operation


@operation(writes=READS)
def project_result_choices(request):
    from . import project_comparison

    return project_comparison.choices(request.get("paths"))


@operation(writes=READS)
def compare_project_results(request):
    from . import project_comparison

    return project_comparison.compare(request.get("left"), request.get("right"), request.get("with_views", True))


@operation(writes=READS)
def compare_cuttings(request):
    from . import project_comparison

    return project_comparison.compare_cuttings(request.get("left"), request.get("right"))


@operation(writes=EXPORTS)
def export_project_comparison(request):
    from .project_comparison_package import export_package

    return export_package(request.get("left"), request.get("right"), request.get("destination"))
