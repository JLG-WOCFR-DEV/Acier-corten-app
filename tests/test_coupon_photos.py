"""J1: pictures of a coupon stay on this machine, tied to it by digest, and say when they are lost or changed."""

import hashlib
import io
import json
import zipfile
from pathlib import Path

import pytest
from PIL import Image
from test_trial_coupon import exported, project  # noqa: F401

from oxypanel import coupon_photos, coupon_record, project_backup, projects
from oxypanel.model import InputError


def note(**changes):
    return {
        "specimens": ["P3", "P1"], "taken_on": "2026-12-20", "person": "Recette",
        "permission": "Accord fictif de recette", "caption": "", **changes,
    }  # fmt: skip


def picture(path, size=(900, 600), colour=(130, 70, 40), gps=False, orientation=None, **options):
    image, exif = Image.new("RGB", size, colour), Image.Exif()
    if gps:
        exif.get_ifd(0x8825)[1] = "N"
        exif.get_ifd(0x8825)[2] = (45.0, 30.0, 0.0)
    if orientation:
        exif[0x0112] = orientation
    image.save(path, exif=exif, **options)
    return path


@pytest.fixture
def kept(project, tmp_path):  # noqa: F811
    _, record = exported(project, tmp_path)
    return project, record, picture(tmp_path / "vue.jpg")


def add(kept, **changes):
    root, record, source = kept
    return coupon_photos.add(root, record["id"], record["archive_sha256"], str(source), note(**changes))


def photos(root):
    return projects.load(root)[1].get("coupon_photos", [])


def stored(root):
    folder = Path(root) / "coupon-photos"
    return sorted(p.name for p in folder.iterdir()) if folder.exists() else []


def test_a_picture_is_kept_as_given_and_tied_to_coupon_revision_and_specimens(kept):
    root, record, source = kept
    answer = add(kept)
    (row,) = photos(root)
    assert row["id"] == answer["photo_id"] and answer["project_snapshot"]["project"]["coupon_photos"] == [row]
    assert (row["coupon_id"], row["archive_sha256"], row["revision_id"]) == (
        record["id"], record["archive_sha256"], record["revision_id"],
    )  # fmt: skip
    assert row["specimens"] == ["P1", "P3"] and row["pixels"] == [900, 600] and row["has_location"] is False
    assert (Path(root) / row["file"]).read_bytes() == source.read_bytes()
    assert row["sha256"] == hashlib.sha256(source.read_bytes()).hexdigest()
    (seen,) = coupon_photos.view(root, record["id"])["photos"]
    assert seen["state"] == "ok" and seen["image"].startswith("data:image/jpeg;base64,")


@pytest.mark.parametrize("harm, state", [
    (lambda path: path.unlink(), "missing"),
    (lambda path: path.write_bytes(path.read_bytes() + b"x"), "changed"),
])  # fmt: skip
def test_a_lost_or_changed_picture_is_told_and_blocks_nothing(kept, harm, state):
    root, record, _ = kept
    identifier = add(kept)["photo_id"]
    harm(Path(root) / photos(root)[0]["file"])
    assert projects.snapshot(root)["project"]["coupon_photos"]
    for one in (None, identifier):
        assert coupon_photos.view(root, record["id"], one)["photos"] == [
            {"id": identifier, "state": state, "image": None}
        ]
    coupon_photos.withdraw(root, identifier)
    assert stored(root) == []


def test_the_large_view_is_upright_and_carries_no_metadata(kept, tmp_path):
    import base64

    root, record, _ = kept
    source = picture(tmp_path / "couchee.jpg", size=(3000, 2000), gps=True, orientation=6)
    identifier = add((root, record, source))["photo_id"]
    assert photos(root)[0]["has_location"] is True
    (seen,) = coupon_photos.view(root, record["id"], identifier)["photos"]
    shown = Image.open(io.BytesIO(base64.b64decode(seen["image"].split(",")[1])))
    assert shown.height == 1600 and shown.width < shown.height and not dict(shown.getexif())


@pytest.mark.parametrize("change, message", [
    ({"permission": "  "}, "Autorisation"),
    ({"person": ""}, "Photographe"),
    ({"taken_on": "2999-01-01"}, "Date de la photo"),
    ({"specimens": ["Z9"]}, "éprouvette inconnue"),
    ({"specimens": ["P1", "P1"]}, "en double"),
])  # fmt: skip
def test_a_picture_without_permission_or_with_a_wrong_note_leaves_nothing(kept, change, message):
    with pytest.raises(InputError, match=message) as refusal:
        add(kept, **change)
    assert refusal.value.code == "coupon_photo"
    assert photos(kept[0]) == [] and stored(kept[0]) == []


def test_what_is_not_a_picture_is_refused(kept, tmp_path, monkeypatch):
    root, record, source = kept
    (tmp_path / "notes.jpg").write_text("pas une photo")
    whole = source.read_bytes()
    (tmp_path / "coupee.jpg").write_bytes(whole[: len(whole) // 2])
    picture(tmp_path / "image.gif")
    for name, message in (
        ("notes.jpg", "illisible"),
        ("coupee.jpg", "illisible"),
        ("image.gif", "JPEG, PNG ou WebP"),
        ("rien.jpg", "introuvable"),
    ):
        with pytest.raises(InputError, match=message):
            add((root, record, tmp_path / name))
    monkeypatch.setattr(coupon_photos, "MAX_PIXELS", 1000)
    with pytest.raises(InputError, match="trop grande"):
        add(kept)
    monkeypatch.setattr(coupon_photos, "MAX_BYTES", 100)
    with pytest.raises(InputError, match="trop lourde"):
        add(kept)
    assert photos(root) == [] and stored(root) == []


def test_the_same_picture_twice_another_coupon_and_the_limit_are_refused(kept, tmp_path, monkeypatch):
    root, record, source = kept
    identifier = add(kept)["photo_id"]
    with pytest.raises(InputError, match="déjà jointe") as refusal:
        add(kept)
    assert refusal.value.code == "coupon_photo"
    with pytest.raises(InputError, match="n’est pas celui"):
        coupon_photos.add(root, record["id"], "0" * 64, str(source), note())
    monkeypatch.setattr(coupon_photos, "MAX_PER_COUPON", 1)
    with pytest.raises(InputError, match="garde déjà 1"):
        add((root, record, picture(tmp_path / "autre.png")))
    monkeypatch.undo()
    coupon_photos.withdraw(root, identifier)
    add(kept)
    assert len(photos(root)) == 2 and len(stored(root)) == 1


def test_a_failed_save_leaves_no_orphan_file(kept, monkeypatch):
    def refuse(*_):
        raise OSError("disque plein")

    monkeypatch.setattr(projects, "save", refuse)
    with pytest.raises(OSError, match="disque plein"):
        add(kept)
    monkeypatch.undo()
    assert photos(kept[0]) == [] and stored(kept[0]) == []


def test_withdrawal_erases_the_file_and_keeps_its_trace(kept):
    root, record, _ = kept
    identifier = add(kept)["photo_id"]
    coupon_photos.withdraw(root, identifier)
    (row,) = photos(root)
    assert row["withdrawn_utc"] and row["permission"] and stored(root) == []
    assert coupon_photos.view(root, record["id"])["photos"] == []
    with pytest.raises(InputError, match="n’est plus jointe"):
        coupon_photos.withdraw(root, identifier)
    with pytest.raises(InputError, match="n’est plus jointe"):
        coupon_photos.view(root, record["id"], identifier)


def test_a_picture_joins_no_dossier_but_follows_a_backup(kept, tmp_path):
    root, record, source = kept
    add(kept)
    digest = hashlib.sha256(source.read_bytes()).hexdigest()
    directory = Path(projects.export_review(root, str(tmp_path / "revue"))["directory"])
    assert digest not in {hashlib.sha256(p.read_bytes()).hexdigest() for p in directory.rglob("*") if p.is_file()}
    again = coupon_record.export(root, str(tmp_path / "second.zip"), record["choices"], record["revision_id"])
    with zipfile.ZipFile(again["file"]) as archive:
        assert digest not in {hashlib.sha256(archive.read(name)).hexdigest() for name in archive.namelist()}
    project_backup.backup_project(root, str(tmp_path / "copie.zip"))
    with zipfile.ZipFile(tmp_path / "copie.zip") as archive:
        assert digest in {hashlib.sha256(archive.read(name)).hexdigest() for name in archive.namelist()}


@pytest.mark.parametrize("change", [
    {"file": "../ailleurs.jpg"}, {"file": "coupon-photos/autre.jpg"}, {"sha256": "x"}, {"coupon_id": "coupon-" + "0" * 32},
    {"id": "photo-1"}, {"has_location": 1}, {"extra": 1}, {"withdrawn_utc": 3},
])  # fmt: skip
def test_a_tampered_record_is_refused(kept, change):
    root, _, _ = kept
    add(kept)
    path = Path(root) / "project.json"
    value = json.loads(path.read_text())
    value["coupon_photos"][0].update(change)
    path.write_text(json.dumps(value))
    with pytest.raises(InputError):
        projects.load(root)
