"""Operations that look at what an interruption or a damaged file left, and put it back in order.

Most are not announced: they answer about work already started instead of starting some.
"""

from .operation_registry import READS, RECOVERS, operation, required_text


@operation(writes=READS, announced=False)
def inspect_project_creation(request):
    from .project_creation import inspect

    return inspect(required_text(request, "path"))


@operation(writes=RECOVERS, announced=False)
def resolve_project_creation(request):
    from .project_creation import resolve

    return resolve(
        required_text(request, "path"),
        required_text(request, "expected_creation_context"),
        required_text(request, "mode"),
    )


@operation(writes=READS, announced=False)
def inspect_project_creation_repair(request):
    from .creation_receipt_recovery import describe

    path = required_text(request, "path")
    return {"path": path, "repair": describe(path)}


@operation(writes=RECOVERS, announced=False)
def resolve_project_creation_repair(request):
    from .creation_receipt_recovery import resolve

    return resolve(
        required_text(request, "path"),
        required_text(request, "expected_repair_context"),
        required_text(request, "mode"),
        request.get("project_copy"),
    )


@operation(writes=READS, announced=False)
def inspect_journal_recovery(request):
    from pathlib import Path

    from .journal_recovery import describe

    path = Path(required_text(request, "path")).resolve()
    return {"path": str(path), "recovery": describe(path)}


@operation(writes=RECOVERS, announced=False)
def repair_journal(request):
    from .journal_recovery import repair

    return repair(
        required_text(request, "path"),
        required_text(request, "expected_repair_context"),
        request.get("project_copy", "current"),
    )


@operation(writes=RECOVERS, announced=False)
def resolve_command(request):
    from .worker_commands import resolve

    return resolve(required_text(request, "path"), required_text(request, "command_id"), required_text(request, "mode"))


@operation(writes=RECOVERS)
def recover_project(request):
    from . import projects

    return projects.recover_project(required_text(request, "path"))


@operation(writes=RECOVERS)
def resume_pending_project(request):
    from . import projects

    return projects.resume_pending(required_text(request, "path"))
