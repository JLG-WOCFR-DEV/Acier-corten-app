"""Operations on the reviews a person makes: cutting, workshop file, second reading and withdrawal."""

from .operation_registry import CHANGES, READS, operation, required_text, required_value


@operation(writes=READS)
def inspect_cutting_review(request):
    from .cutting_review import describe

    return {"review": describe(required_text(request, "path"))}


@operation(writes=CHANGES)
def examine_cutting_item(request):
    from .cutting_review import examine

    return examine(
        *_review(request),
        required_value(request, "item_ids") if "item_ids" in request else required_text(request, "item_id"),
        required_value(request, "examined"),
    )


@operation(writes=CHANGES)
def accept_cutting_review(request):
    from .cutting_review import accept

    return accept(*_review(request), request.get("expected_identity_sha256"))


@operation(writes=READS)
def inspect_dossier_review(request):
    from .dossier_review import describe

    return {"review": describe(required_text(request, "path"))}


@operation(writes=CHANGES)
def examine_dossier_item(request):
    from .dossier_review import examine

    return examine(*_review(request), required_text(request, "item_id"), required_value(request, "examined"))


@operation(writes=CHANGES)
def accept_dossier_review(request):
    from .dossier_review import accept

    return accept(*_review(request), request.get("expected_identity_sha256"))


def _review(request):
    """The review the person had on screen."""
    return (
        required_text(request, "path"),
        required_text(request, "review_context_sha256"),
        required_value(request, "review_epoch"),
        required_text(request, "journal_id"),
    )


@operation(writes=READS)
def inspect_review_history(request):
    from .review_actions import inspect_history

    return inspect_history(required_text(request, "path"), required_text(request, "scope"))


@operation(writes=CHANGES)
def second_review(request):
    return _act(request, "second_review")


@operation(writes=CHANGES)
def revoke_review(request):
    return _act(request, "revoke")


def _act(request, action):
    from .review_actions import act

    return act(
        required_text(request, "path"),
        required_text(request, "scope"),
        action,
        required_text(request, "review_context_sha256"),
        required_value(request, "review_epoch"),
        required_text(request, "journal_id"),
        required_text(request, "record_sha256"),
        required_text(request, "expected_identity_sha256"),
    )


@operation(writes=CHANGES)
def update_review_people(request):
    from .review_people import update

    return update(
        required_text(request, "path"),
        required_text(request, "expected_identity_sha256"),
        required_value(request, "change"),
    )
