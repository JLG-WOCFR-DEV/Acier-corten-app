"""Operations that calculate how a panel holds and read what was calculated."""

from .model import InputError
from .operation_registry import CHANGES, READS, operation, required_text, required_value
from .worker_events import emit


@operation(writes=READS)
def doctor(request):
    """What this machine can mesh and calculate."""
    from .doctor import diagnose

    return diagnose()


@operation(writes=CHANGES)
def calculate(request):
    from . import projects

    if "study" in request and type(request.get("study")) is not bool:
        raise InputError("study : booléen requis", code="schema")
    return projects.calculate_project(
        required_text(request, "path"),
        required_value(request, "panel"),
        required_text(request, "solver"),
        request.get("study", True),
        lambda data: emit("progress", data),
    )


@operation(writes=READS)
def view_3d(request):
    from .view3d import project_view

    return project_view(required_text(request, "path"), required_value(request, "panel"), request.get("run_id"))


# Both stability studies solve in a temporary folder: the project keeps nothing of them.
@operation(writes=READS)
def stability_cycle(request):
    from .stability import project_cycle

    return project_cycle(
        required_text(request, "path"),
        required_value(request, "panel"),
        required_text(request, "run_id"),
        required_value(request, "imperfection_mm"),
        required_text(request, "shape"),
        on_level=_levels("stability_cycle", "Charge-décharge"),
    )


@operation(writes=READS)
def stability_modes(request):
    from .stability import project_modes

    return project_modes(
        required_text(request, "path"),
        required_value(request, "panel"),
        required_text(request, "run_id"),
        on_level=_levels("stability_modes", "Flambement"),
    )


def _levels(stage, name):
    return lambda level, total: emit("progress", {"stage": stage, "message": f"{name} · maillage {level}/{total}"})


@operation(writes=READS)
def compare_mechanical_solutions(request):
    from shapely import wkt

    from . import projects
    from .mechanical_case import strict
    from .mechanical_comparison import compare_mechanical_solutions as compare
    from .model import Settings

    path = required_text(request, "path")
    panel_index = required_value(request, "panel")
    if isinstance(panel_index, bool) or not isinstance(panel_index, int) or panel_index not in (1, 2, 3):
        raise InputError("Comparateur mécanique : numéro de panneau (1 à 3) requis.", code="schema")
    root, project = projects.load(path)
    revision, folder, report = projects.active(root, project)
    matching = [item for item in report["panels"] if item["index"] == panel_index]
    if not matching:
        raise InputError(f"Panneau {panel_index} introuvable dans la révision active.", code="schema")
    geometry = wkt.loads((folder / f"panel-{panel_index:02d}.wkt").read_text())
    settings = strict(Settings, project["settings"])
    snap = projects.snapshot(path)
    return compare(
        geometry,
        settings,
        material=(project.get("mechanical") or {}).get("material"),
        site=project.get("site"),
        thicknesses_mm=request.get("thicknesses_mm"),
        stiffener_section=request.get("stiffener_section"),
        stiffener_profile=request.get("stiffener_profile"),
        benchmark_pressure_Pa=request.get("benchmark_pressure_Pa"),
        panel_index=panel_index,
        revision_id=revision["id"],
        runs=snap.get("runs"),
    )
