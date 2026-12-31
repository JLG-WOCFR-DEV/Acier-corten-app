"""Photographs of a cut coupon, each tied to the coupon, its revision and the specimens it shows.

The file is kept as given: its digest is what tells later that it is still the same picture. It stays in the project
folder and joins no dossier sent to a workshop. Whoever adds it states who allowed it to be kept; when that permission
ends the picture is erased and only the trace of it remains. A picture proves no measure and changes no rule.
"""

import base64
import hashlib
import io
import re
from pathlib import Path
from uuid import uuid4

from . import projects
from .coupon_record import FIELD as COUPONS
from .coupon_record import _day, _text
from .model import InputError
from .review_journal import _exclusive, _safe

FIELD = "coupon_photos"
FOLDER = "coupon-photos"
MAX_PER_COUPON = 40
MAX_BYTES = 40 * 1024 * 1024
MAX_PIXELS = 80_000_000
SUFFIXES = {"JPEG": ".jpg", "PNG": ".png", "WEBP": ".webp"}
THUMBNAIL_PX, LARGE_PX = 360, 1600
GPS_IFD = 0x8825
NOTE_KEYS = {"specimens", "taken_on", "person", "permission", "caption"}
RECORD_KEYS = NOTE_KEYS | {
    "id", "added_utc", "coupon_id", "archive_sha256", "revision_id", "file", "original_name", "sha256", "pixels",
    "has_location", "withdrawn_utc",
}  # fmt: skip


def _refused(message):
    """A refusal whose sentence is what the application shows."""
    return InputError(message, code="coupon_photo")


def _read(data):
    """Format, size in pixels and whether the picture says where it was taken."""
    from PIL import Image, UnidentifiedImageError

    try:
        with Image.open(io.BytesIO(data)) as image:
            if image.format not in SUFFIXES or getattr(image, "n_frames", 1) != 1:
                raise _refused("Photo : JPEG, PNG ou WebP attendu.")
            if image.width * image.height > MAX_PIXELS:
                raise _refused(f"Photo trop grande : au plus {MAX_PIXELS // 1_000_000} millions de pixels.")
            located = bool(image.getexif().get_ifd(GPS_IFD))
            kind, size = image.format, [image.width, image.height]
            # A truncated file has a readable header: decode it once before keeping it.
            _picture(image, THUMBNAIL_PX)
            return kind, size, located
    except (UnidentifiedImageError, Image.DecompressionBombError, OSError, ValueError, SyntaxError) as error:
        if isinstance(error, InputError):
            raise
        raise _refused("Photo illisible : enregistrez-la en JPEG, PNG ou WebP.") from error


def _picture(image, edge):
    from PIL import ImageOps

    # A JPEG decodes straight to a smaller size, several times faster.
    image.draft("RGB", (edge, edge))
    picture = ImageOps.exif_transpose(image).convert("RGB")
    picture.thumbnail((edge, edge))
    return picture


def read_note(value, specimens):
    if not isinstance(value, dict) or set(value) != NOTE_KEYS:
        raise _refused("Photo du coupon : champs manquants ou inconnus.")
    shown, known = value["specimens"], [row["id"] for row in specimens]
    if (
        not isinstance(shown, list)
        or any(not isinstance(item, str) or item not in known for item in shown)
        or len(set(shown)) != len(shown)
    ):
        raise _refused("Photo du coupon : éprouvette inconnue ou en double.")
    return {
        "specimens": [item for item in known if item in shown],
        "taken_on": _day(value["taken_on"], "Date de la photo"),
        "person": _text(value["person"], "Photographe", 120),
        "permission": _text(value["permission"], "Autorisation", 200),
        "caption": _text(value["caption"], "Légende", 500, required=False),
    }


def _coupon(project, coupon_id):
    record = next((r for r in project.get(COUPONS, []) if r["id"] == coupon_id), None)
    if record is None:
        raise _refused("Ce coupon n’est pas celui du projet.")
    return record


def add(root, coupon_id, archive_sha256, source, note):
    """Copy one picture into the project, tied to a coupon by digest."""
    with projects.project_writer(root) as root:
        root, project = projects.load(root)
        coupon = _coupon(project, coupon_id)
        if coupon["archive_sha256"] != archive_sha256:
            raise _refused("Ce coupon n’est pas celui du projet.")
        try:
            note = read_note(note, coupon["specimens"])
        except InputError as error:
            raise _refused(str(error)) from error
        records = project.setdefault(FIELD, [])
        kept = [r for r in records if r["coupon_id"] == coupon_id]
        if len(kept) >= MAX_PER_COUPON:
            raise _refused(f"Ce coupon garde déjà {MAX_PER_COUPON} photos.")
        source = Path(source).expanduser()
        try:
            if not source.is_file():
                raise _refused("Photo introuvable.")
            with source.open("rb") as stream:
                data = stream.read(MAX_BYTES + 1)
        except OSError as error:
            raise _refused("Photo illisible : vérifiez l’accès au fichier.") from error
        if len(data) > MAX_BYTES:
            raise _refused(f"Photo trop lourde : au plus {MAX_BYTES // 1024**2} Mio.")
        kind, pixels, located = _read(data)
        sha256 = hashlib.sha256(data).hexdigest()
        if any(r["sha256"] == sha256 and r["withdrawn_utc"] is None for r in kept):
            raise _refused("Cette photo est déjà jointe à ce coupon.")
        identifier = "photo-" + uuid4().hex
        relative = f"{FOLDER}/{identifier}{SUFFIXES[kind]}"
        target = _safe(root, relative)
        target.parent.mkdir(exist_ok=True)
        try:
            _exclusive(target, data)
            records.append({
                "id": identifier, "added_utc": projects.stamp(), "coupon_id": coupon_id, "archive_sha256": archive_sha256,
                "revision_id": coupon["revision_id"], "file": relative, "original_name": source.name[:200],
                "sha256": sha256, "pixels": pixels, "has_location": located, "withdrawn_utc": None, **note,
            })  # fmt: skip
            projects.save(root, project)
        except BaseException:
            # Nothing refers to the picture unless the project was saved.
            if all(r["id"] != identifier for r in projects.load(root)[1].get(FIELD, [])):
                target.unlink(missing_ok=True)
            raise
    return {"photo_id": identifier, "project_snapshot": projects.snapshot(root)}


def withdraw(root, photo_id):
    """Erase the picture and keep the trace that it existed."""
    with projects.project_writer(root) as root:
        root, project = projects.load(root)
        record = next((r for r in project.get(FIELD, []) if r["id"] == photo_id), None)
        if record is None or record["withdrawn_utc"] is not None:
            raise _refused("Cette photo n’est plus jointe au projet.")
        record["withdrawn_utc"] = projects.stamp()
        projects.save(root, project)
        try:
            _safe(root, record["file"]).unlink(missing_ok=True)
        except OSError as error:
            raise _refused(
                f"Photo retirée du relevé, mais son fichier reste à supprimer : {record['file']}."
            ) from error
    return {"photo_id": photo_id, "project_snapshot": projects.snapshot(root)}


def view(root, coupon_id, photo_id=None):
    """Every picture of a coupon, small, or one of them, large. A lost or changed file says so and shows nothing."""
    from PIL import Image

    root, project = projects.load(root)
    _coupon(project, coupon_id)
    rows = []
    for record in project.get(FIELD, []):
        if record["coupon_id"] != coupon_id or record["withdrawn_utc"] or photo_id not in (None, record["id"]):
            continue
        state, image = "ok", None
        try:
            path = _safe(root, record["file"])
            with path.open("rb") as stream:
                data = stream.read(MAX_BYTES + 1)
        except (OSError, InputError):
            state = "missing"
        else:
            if hashlib.sha256(data).hexdigest() != record["sha256"]:
                state = "changed"
            else:
                buffer = io.BytesIO()
                with Image.open(io.BytesIO(data)) as raw:
                    _picture(raw, LARGE_PX if photo_id else THUMBNAIL_PX).save(buffer, format="JPEG", quality=82)
                image = "data:image/jpeg;base64," + base64.b64encode(buffer.getvalue()).decode()
        rows.append({"id": record["id"], "state": state, "image": image})
    if photo_id is not None and not rows:
        raise _refused("Cette photo n’est plus jointe au projet.")
    return {"schema_version": 1, "kind": "CouponPhotos", "coupon_id": coupon_id, "photos": rows}


def validate(project):
    error = InputError("Photo de coupon enregistrée illisible.", code="schema")
    records = project.get(FIELD, [])
    coupons = {r["id"]: r for r in project.get(COUPONS, [])}
    if not isinstance(records, list) or len(records) > MAX_PER_COUPON * max(1, len(coupons)):
        raise error
    seen = set()
    for record in records:
        if (
            not isinstance(record, dict)
            or set(record) != RECORD_KEYS
            or not isinstance(record["id"], str)
            or not re.fullmatch("photo-[a-f0-9]{32}", record["id"])
            or record["id"] in seen
            or record["coupon_id"] not in coupons
            or record["archive_sha256"] != coupons[record["coupon_id"]]["archive_sha256"]
            or record["file"] not in {f"{FOLDER}/{record['id']}{suffix}" for suffix in SUFFIXES.values()}
            or not isinstance(record["sha256"], str)
            or not re.fullmatch("[a-f0-9]{64}", record["sha256"])
            or type(record["has_location"]) is not bool
            or not isinstance(record["withdrawn_utc"], (str, type(None)))
        ):
            raise error
        seen.add(record["id"])
        try:
            read_note({key: record[key] for key in NOTE_KEYS}, coupons[record["coupon_id"]]["specimens"])
        except InputError as refusal:
            raise error from refusal
