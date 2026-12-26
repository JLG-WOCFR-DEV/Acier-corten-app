"""Operations of the workshop: frozen pieces, exports, coupons, supplier answers, profile and thresholds."""

from .model import InputError
from .operation_registry import CHANGES, EXPORTS, READS, operation, required_text, required_value


@operation(writes=READS)
def inspect_workshop_preparation(request):
    from .frozen_pieces import preparation

    return preparation(required_text(request, "path"))


@operation(writes=CHANGES)
def freeze_workshop_pieces(request):
    from .frozen_pieces import freeze

    return freeze(
        required_text(request, "path"),
        required_text(request, "expected_revision"),
        required_text(request, "expected_approval_sha256"),
    )


@operation(writes=READS)
def inspect_frozen_pieces(request):
    from .frozen_pieces import inspect

    return inspect(required_text(request, "directory"), request.get("expected_manifest_sha256"))


@operation(writes=EXPORTS)
def export_frozen_plan(request):
    from .cutting_plan import export

    return export(
        required_text(request, "directory"),
        required_text(request, "expected_manifest_sha256"),
        required_text(request, "destination"),
    )


@operation(writes=EXPORTS)
def export_frozen_package(request):
    from .workshop_package import export

    return export(
        required_text(request, "directory"),
        required_text(request, "expected_manifest_sha256"),
        required_text(request, "destination"),
    )


@operation(writes=CHANGES)
def prepare_workshop_export(request):
    from .workshop_exports import prepare

    return prepare(
        required_text(request, "path"),
        required_text(request, "frozen_id"),
        required_text(request, "expected_manifest_sha256"),
    )


@operation(writes=CHANGES)
def publish_workshop_export(request):
    from .workshop_exports import publish

    return publish(
        required_text(request, "path"),
        required_text(request, "export_id"),
        required_text(request, "expected_record_sha256"),
        required_text(request, "destination"),
    )


@operation(writes=CHANGES)
def cancel_workshop_export(request):
    from .workshop_exports import cancel

    return cancel(
        required_text(request, "path"),
        required_text(request, "export_id"),
        required_text(request, "expected_record_sha256"),
    )


@operation(writes=READS)
def inspect_workshop_exports(request):
    from .workshop_exports import describe

    return describe(required_text(request, "path"))


@operation(writes=CHANGES)
def resume_workshop_export(request):
    from .workshop_exports import resume

    return resume(
        required_text(request, "path"),
        required_text(request, "export_id"),
        required_text(request, "expected_record_sha256"),
    )


@operation(writes=CHANGES)
def declare_workshop_sent(request):
    from .workshop_delivery import declare

    if set(request) != {
        "operation",
        "path",
        "export_id",
        "expected_record_sha256",
        "expected_archive_sha256",
        "recipient",
        "channel",
    }:
        raise InputError("Déclaration manuelle incompatible ; aucun envoi confirmé déduit.")
    return declare(
        required_text(request, "path"),
        required_text(request, "export_id"),
        required_text(request, "expected_record_sha256"),
        required_text(request, "expected_archive_sha256"),
        required_text(request, "recipient"),
        required_text(request, "channel"),
    )


@operation(writes=READS)
def workshop_delivery_summary(request):
    from .workshop_delivery import summary

    return summary(
        required_text(request, "path"),
        required_text(request, "export_id"),
        required_text(request, "expected_archive_sha256"),
    )


@operation(writes=READS)
def inspect_workshop_package(request):
    from .workshop_package import inspect

    return inspect(required_text(request, "file"), request.get("expected_archive_sha256"))


@operation(writes=CHANGES)
def record_supplier_response(request):
    from .supplier_response import record

    fields = {"response_date", "reference", "quantity", "decision", "reservations", "confirmed_rules"}
    if set(request) != {"operation", "path", "transmission_id", "expected_archive_sha256"} | fields:
        raise InputError("Réponse fournisseur incompatible ; rien enregistré.")
    return record(
        required_text(request, "path"),
        required_text(request, "transmission_id"),
        required_text(request, "expected_archive_sha256"),
        {k: request[k] for k in fields},
    )


@operation(writes=CHANGES)
def apply_supplier_rules(request):
    from . import projects
    from .supplier_response import apply_rules

    result = apply_rules(
        required_text(request, "path"),
        required_text(request, "response_id"),
        required_text(request, "expected_profile_sha256"),
        required_value(request, "confirmed_by"),
    )
    return {**result, "project_snapshot": projects.snapshot(required_text(request, "path"))}


@operation(writes=READS)
def inspect_laser_zones(request):
    from .laser_zones import inspect_project

    return inspect_project(
        required_text(request, "path"), required_value(request, "panel"), request.get("expected_revision")
    )


@operation(writes=READS)
def prepare_trial_coupon(request):
    from .coupon_record import describe

    return describe(
        required_text(request, "path"), required_value(request, "choices"), request.get("expected_revision")
    )


@operation(writes=CHANGES)
def export_trial_coupon(request):
    from .coupon_record import export

    return export(
        required_text(request, "path"),
        required_text(request, "destination"),
        required_value(request, "choices"),
        required_text(request, "expected_revision"),
    )


@operation(writes=CHANGES)
def record_coupon_reading(request):
    from .coupon_record import measure

    return measure(
        required_text(request, "path"),
        required_text(request, "coupon_id"),
        required_text(request, "expected_archive_sha256"),
        required_value(request, "reading"),
    )


@operation(writes=READS)
def propose_coupon_profile_update(request):
    from .coupon_calibration import propose

    return propose(
        required_text(request, "path"),
        required_text(request, "coupon_id"),
        required_text(request, "expected_archive_sha256"),
    )


@operation(writes=CHANGES)
def apply_coupon_profile_update(request):
    from .coupon_calibration import apply

    return apply(
        required_text(request, "path"),
        required_text(request, "coupon_id"),
        required_text(request, "expected_archive_sha256"),
        required_text(request, "expected_profile_etag"),
        required_value(request, "rule_keys"),
        required_text(request, "confirmed_by"),
    )


@operation(writes=CHANGES)
def add_coupon_photo(request):
    from .coupon_photos import add

    return add(
        required_text(request, "path"),
        required_text(request, "coupon_id"),
        required_text(request, "expected_archive_sha256"),
        required_text(request, "source"),
        required_value(request, "photo"),
    )


@operation(writes=CHANGES)
def withdraw_coupon_photo(request):
    from .coupon_photos import withdraw

    return withdraw(required_text(request, "path"), required_text(request, "photo_id"))


@operation(writes=READS)
def view_coupon_photos(request):
    from .coupon_photos import view

    return view(required_text(request, "path"), required_text(request, "coupon_id"), request.get("photo_id"))


@operation(writes=READS)
def describe_sheet_lot(request):
    from .sheet_lot import describe

    return describe(required_text(request, "path"), request.get("coupon_id"))


@operation(writes=CHANGES)
def record_supplier_quote(request):
    from .supplier_quotes import record

    return record(
        required_text(request, "path"),
        request.get("coupon_id"),
        required_text(request, "expected_lot_sha256"),
        required_value(request, "quote"),
    )


@operation(writes=READS)
def supplier_questions(request):
    from .supplier_questions import describe

    return describe(required_text(request, "path"))


@operation(writes=READS)
def load_workshop_profile(request):
    from . import projects, workshop_profile

    projects.load(required_text(request, "path"))
    return workshop_profile.with_scope(request["path"], workshop_profile.load(request["path"]))


@operation(writes=CHANGES)
def save_workshop_profile(request):
    from . import projects, workshop_profile

    path = required_text(request, "path")
    projects.load(path)
    result = workshop_profile.save(path, required_value(request, "expected"), required_value(request, "profile"))
    result = workshop_profile.with_scope(path, result)
    return {**result, "project_snapshot": projects.snapshot(path)}


@operation(writes=READS)
def threshold_origins(request):
    from .threshold_origins import describe

    return describe(required_text(request, "path"))


@operation(writes=CHANGES)
def restore_workshop_rule(request):
    from .threshold_origins import restore

    return restore(
        required_text(request, "path"),
        required_text(request, "expected"),
        required_text(request, "rule"),
        required_text(request, "history"),
    )
