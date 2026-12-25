"""Operations on what the workshop file says: quantities, bending and the choices made for each piece."""

from .operation_registry import CHANGES, READS, operation, required_text, required_value


@operation(writes=READS)
def load_dossier_inputs(request):
    from .dossier_inputs import describe

    return describe(required_text(request, "path"))


@operation(writes=CHANGES)
def save_dossier_inputs(request):
    from .dossier_inputs import save

    return save(
        required_text(request, "path"),
        required_text(request, "expected_dossier_sha256"),
        required_value(request, "inputs"),
        request.get("local_copy"),
    )


@operation(writes=CHANGES)
def save_dossier_choices(request):
    from .dossier_choices import save

    return save(
        required_text(request, "path"),
        required_text(request, "expected_choices_sha256"),
        required_value(request, "choices"),
    )
