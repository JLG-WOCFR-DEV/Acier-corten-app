"""Operations on the drawing: corrections, their proposals, reinforcements, AI retouch and the recipe."""

from .operation_registry import CHANGES, DERIVES, READS, operation, required_text, required_value
from .worker_events import emit


@operation(writes=DERIVES)
def propose_correction(request):
    from . import corrections

    return corrections.propose(
        required_text(request, "path"),
        required_value(request, "panel"),
        required_text(request, "correction"),
        required_value(request, "parameters"),
        preserved_zones=request.get("preserved_zones"),
    )


@operation(writes=READS)
def preview_correction(request):
    from . import corrections

    return corrections.preview(
        required_text(request, "path"),
        required_value(request, "panel"),
        required_text(request, "correction"),
        required_value(request, "parameters"),
        preserved_zones=request.get("preserved_zones"),
    )


@operation(writes=READS)
def inspect_metal_width_map(request):
    from .metal_width_map import inspect_project

    return inspect_project(
        required_text(request, "path"),
        required_value(request, "panel"),
        request.get("expected_revision"),
    )


@operation(writes=DERIVES)
def propose_junction_variants(request):
    from . import corrections

    return corrections.propose_junction_variants(
        required_text(request, "path"),
        required_value(request, "panel"),
        required_value(request, "zone_mm"),
        fill_mm=request.get("fill_mm"),
        radii_mm=request.get("radii_mm", (3.0, 4.5, 6.0)),
        preserved_zones=request.get("preserved_zones"),
        reject_if_aggravated=bool(request.get("reject_if_aggravated", False)),
    )


def _suggest_bridge(request, *, all_islands):
    from .corrections import suggest_bridge as suggest

    return suggest(
        required_text(request, "path"),
        required_value(request, "panel"),
        center=request.get("center"),
        width_mm=request.get("width_mm"),
        expected_revision=request.get("expected_revision"),
        all_islands=all_islands,
        preserved_zones=request.get("preserved_zones"),
    )


@operation(writes=DERIVES)
def suggest_bridge(request):
    return _suggest_bridge(request, all_islands=False)


@operation(writes=DERIVES)
def suggest_bridges(request):
    return _suggest_bridge(request, all_islands=True)


@operation(writes=CHANGES)
def apply_correction(request):
    from . import corrections

    return corrections.apply(
        required_text(request, "path"),
        required_text(request, "proposal"),
        preserved_zones=request.get("preserved_zones"),
    )


def _history(request, step):
    from . import corrections

    return corrections.history(
        required_text(request, "path"),
        step,
        panel=request.get("panel"),
        preserved_zones=request.get("preserved_zones"),
    )


@operation(writes=CHANGES)
def undo(request):
    return _history(request, -1)


@operation(writes=CHANGES)
def redo(request):
    return _history(request, 1)


@operation(writes=DERIVES)
def repair_finding(request):
    from . import finding_repair

    return finding_repair.repair_project(
        required_text(request, "path"),
        required_value(request, "panel"),
        required_text(request, "code"),
        position_mm=request.get("position_mm"),
        preserved_zones=request.get("preserved_zones"),
    )


@operation(writes=DERIVES)
def search_reinforcements(request):
    from . import reinforcement_search

    return reinforcement_search.search_project(
        required_text(request, "path"),
        required_value(request, "panel"),
        target_mm=request.get("target_mm"),
        max_rounds=request.get("max_rounds", 3),
        candidates_per_round=request.get("candidates_per_round", 6),
        screen_mesh_mm=request.get("screen_mesh_mm", 6.0),
        verify_mesh_mm=request.get("verify_mesh_mm", 3.0),
        confirm_mesh_mm=request.get("confirm_mesh_mm"),
        preserved_zones=request.get("preserved_zones"),
        max_added_mass_g=request.get("max_added_mass_g"),
        max_bridge_length_mm=request.get("max_bridge_length_mm"),
        solver=request.get("solver", "calculix"),
        repair_findings=request.get("repair_findings", True),
        emit=lambda data: emit("progress", data),
    )


@operation(writes=READS)
def prepare_ai_retouch_handoff(request):
    from . import ai_retouch

    return ai_retouch.prepare_ai_retouch_handoff(
        required_text(request, "path"),
        required_value(request, "panel"),
        required_value(request, "zone_mm"),
        provider=request.get("provider", "chatgpt_image"),
        prompt=request.get("prompt", ""),
        preserved_zones=request.get("preserved_zones"),
        black_is_metal=request.get("black_is_metal", True),
    )


@operation(writes=DERIVES)
def reinsert_ai_retouch(request):
    from . import ai_retouch

    return ai_retouch.propose_ai_retouch(
        required_text(request, "path"),
        required_value(request, "panel"),
        required_text(request, "image_path"),
        required_value(request, "zone_mm"),
        prompt=request.get("prompt", ""),
        provider=request.get("provider", "manual"),
        threshold=request.get("threshold"),
        black_is_metal=request.get("black_is_metal", True),
        preserved_zones=request.get("preserved_zones"),
        enforce_nominal_metal=request.get("enforce_nominal_metal", True),
        reject_if_aggravated=request.get("reject_if_aggravated", False),
    )


@operation(writes=DERIVES)
def evaluate_recipe(request):
    from . import projects, recipe

    root, project = projects.load(required_text(request, "path"))
    recipe.evaluate(root, project.get("recipe_id"))
    return projects.snapshot(root)


@operation(writes=CHANGES)
def recover_recipe(request):
    from . import recipe

    return recipe.recover(required_text(request, "path"))


@operation(writes=CHANGES)
def adopt_recipe(request):
    from . import recipe

    return recipe.adopt(required_text(request, "path"))


@operation(writes=CHANGES)
def add_recipe_step(request):
    from . import recipe

    return recipe.add_step(
        required_text(request, "path"),
        required_text(request, "correction"),
        required_value(request, "panel"),
        required_value(request, "parameters"),
        request.get("after"),
    )


@operation(writes=CHANGES)
def update_recipe_step(request):
    from . import recipe

    return recipe.update_step(
        required_text(request, "path"),
        required_text(request, "step"),
        request.get("parameters"),
        request.get("enabled"),
    )


@operation(writes=CHANGES)
def duplicate_recipe_step(request):
    from . import recipe

    return recipe.duplicate_step(required_text(request, "path"), required_text(request, "step"))


@operation(writes=READS)
def preview_recipe_step(request):
    from . import recipe

    return recipe.select_preview(required_text(request, "path"), required_text(request, "step"))


@operation(writes=CHANGES)
def designate_output(request):
    from . import recipe

    return recipe.designate_output(required_text(request, "path"), required_text(request, "step"))


@operation(writes=CHANGES)
def undo_recipe(request):
    from . import recipe

    return recipe.undo(required_text(request, "path"), required_value(request, "direction"))


@operation(writes=CHANGES)
def apply_recipe(request):
    from . import recipe

    return recipe.apply_output(
        required_text(request, "path"), panel=request.get("panel"), preserved_zones=request.get("preserved_zones")
    )
