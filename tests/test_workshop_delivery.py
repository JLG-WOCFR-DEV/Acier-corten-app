"""A download or copied summary is not a declaration or connector receipt."""

from copy import deepcopy
import pytest
from oxypanel import workshop_delivery as delivery, workshop_exports as exports, projects, dossier_inputs
from oxypanel.desktop_worker import dispatch
from oxypanel.model import InputError, FutureSchema
from oxypanel.worker_commands import run
from test_frozen_pieces import root as root
from test_workshop_exports import preparation, first


def downloaded(root, tmp_path):
    prepared = dispatch(preparation(root))
    row = first(prepared)
    return exports.publish(root, row["id"], row["record_sha256"], str(tmp_path / "download.zip"))


def payload(root, snapshot):
    row = first(snapshot)
    return {
        "operation": "declare_workshop_sent",
        "path": str(root),
        "export_id": row["id"],
        "expected_record_sha256": row["record_sha256"],
        "expected_archive_sha256": row["archive_sha256"],
        "recipient": "Atelier de recette",
        "channel": "email",
    }


def test_prepared_downloaded_and_summary_copied_do_not_declare_or_confirm_transmission(root, tmp_path):
    prepared = dispatch(preparation(root))
    row = first(prepared)
    before = (root / "project.json").read_bytes()
    summary = delivery.summary(root, row["id"], row["archive_sha256"])
    assert "200 × 310 mm" in summary["text"] and "Quantités : 2, 2, 2" in summary["text"]
    assert (root / "project.json").read_bytes() == before
    assert prepared["workshop_delivery"]["entries"][0]["state"] == "prepared"
    with pytest.raises(InputError):
        dispatch(payload(root, prepared))
    downloaded = exports.publish(root, row["id"], row["record_sha256"], str(tmp_path / "download.zip"))
    state = downloaded["workshop_delivery"]["entries"][0]
    assert state["state"] == "prepared" and state["declaration"] is None and state["connector_receipt"] is None
    assert state["received"] == state["accepted"] == "not_confirmed"
    assert not downloaded["project"].get("workshop_transmissions")


def test_explicit_manual_declaration_is_persisted_with_exact_archive_and_native_receipt(root, tmp_path):
    snapshot = downloaded(root, tmp_path)
    request = payload(root, snapshot)
    result = run(request, "owned-manual-declaration", snapshot["journal_context_sha256"], dispatch)
    state = result["workshop_delivery"]["entries"][0]
    record = state["declaration"]
    assert state["state"] == "sent_declared" and record["source"] == "local_declaration"
    assert (
        record["recipient"] == "Atelier de recette" and record["archive_sha256"] == request["expected_archive_sha256"]
    )
    assert state["current"] and state["connector_receipt"] is None
    assert state["received"] == state["accepted"] == "not_confirmed"
    before = (root / "project.json").read_bytes()
    assert run(request, "owned-manual-declaration", snapshot["journal_context_sha256"], dispatch) == result
    assert (root / "project.json").read_bytes() == before


@pytest.mark.parametrize("change", ["archive", "record", "recipient", "channel", "confirmed", "receipt"])
def test_invalid_or_spoofed_declaration_preserves_the_project(root, tmp_path, change):
    snapshot = downloaded(root, tmp_path)
    request = payload(root, snapshot)
    if change == "archive":
        request["expected_archive_sha256"] = "0" * 64
    if change == "record":
        request["expected_record_sha256"] = "0" * 64
    if change == "recipient":
        request["recipient"] = "Contact\nInjected"
    if change == "channel":
        request["channel"] = "connector"
    if change == "confirmed":
        request["state"] = "sent_confirmed"
    if change == "receipt":
        request["connector_receipt"] = {"receipt_id": "untrusted"}
    before = (root / "project.json").read_bytes()
    with pytest.raises(InputError):
        dispatch(request)
    assert (root / "project.json").read_bytes() == before


def test_changed_quantity_makes_old_declaration_historical_and_blocks_new_one(root, tmp_path):
    snapshot = downloaded(root, tmp_path)
    request = payload(root, snapshot)
    declared = dispatch(request)
    current = dossier_inputs.describe(root)
    v = deepcopy(current["inputs"])
    v["quantities"]["values"][0] = 7
    dossier_inputs.save(root, current["etag"], v)
    after = projects.snapshot(root)
    row = after["workshop_delivery"]["entries"][0]
    assert (
        row["state"] == "sent_declared"
        and not row["current"]
        and row["declaration"] == declared["workshop_delivery"]["entries"][0]["declaration"]
    )
    with pytest.raises(InputError):
        dispatch(request)
    with pytest.raises(InputError):
        delivery.summary(root, request["export_id"], request["expected_archive_sha256"])


def test_replaced_download_and_future_receipt_are_never_accepted_as_local_confirmation(root, tmp_path):
    snapshot = downloaded(root, tmp_path)
    request = payload(root, snapshot)
    (tmp_path / "download.zip").write_bytes(b"replaced")
    with pytest.raises(InputError):
        dispatch(request)
    project = deepcopy(snapshot["project"])
    project["workshop_transmissions"] = [{"schema_version": 2, "state": "sent_confirmed"}]
    with pytest.raises(FutureSchema):
        delivery.validate(project)


def test_older_native_receipt_without_delivery_projection_remains_replayable(root):
    request = preparation(root)
    context = projects.snapshot(root)["journal_context_sha256"]

    def older_dispatch(payload):
        result = dispatch(payload)
        result.pop("workshop_delivery", None)
        return result

    older = run(request, "before-delivery-projection", context, older_dispatch)
    assert "workshop_delivery" not in older
    assert run(request, "before-delivery-projection", context, dispatch) == older
