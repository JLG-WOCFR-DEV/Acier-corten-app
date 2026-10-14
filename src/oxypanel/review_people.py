"""Project-local declared people; names are labels, never authenticated identities."""

from copy import deepcopy
import re
import uuid
from . import projects
from .mechanical_case import digest
from .model import FutureSchema, InputError

FIELD = "review_people"
MAX_PEOPLE = 32


def default():
    return {
        "schema_version": 1,
        "kind": "ReviewPeople",
        "people": [],
        "active_id": None,
        "require_second_reviewer": False,
    }


def name(value):
    if (
        not isinstance(value, str)
        or not value.strip()
        or value != value.strip()
        or len(value) > 120
        or any(ord(c) < 32 or ord(c) == 127 for c in value)
    ):
        raise InputError("Saisissez un nom de 1 à 120 caractères.", code="review_identity")
    return value


def person_id(value):
    if not isinstance(value, str) or not re.fullmatch(r"person-[a-f0-9]{32}", value):
        raise InputError("Identité locale incompatible.", code="review_identity")
    return value


def validate(value):
    if isinstance(value, dict) and type(value.get("schema_version")) is int and value["schema_version"] > 1:
        raise FutureSchema("Identités futures conservées")
    if (
        not isinstance(value, dict)
        or set(value) != set(default())
        or type(value["schema_version"]) is not int
        or value["schema_version"] != 1
        or value["kind"] != "ReviewPeople"
        or type(value["require_second_reviewer"]) is not bool
        or not isinstance(value["people"], list)
        or len(value["people"]) > MAX_PEOPLE
    ):
        raise InputError("Identités locales incompatibles ; copie conservée.", code="review_identity")
    ids = []
    for person in value["people"]:
        if not isinstance(person, dict) or set(person) != {"id", "name", "created_utc"}:
            raise InputError("Identité locale incomplète.", code="review_identity")
        ids.append(person_id(person["id"]))
        name(person["name"])
        if not isinstance(person["created_utc"], str) or not person["created_utc"]:
            raise InputError("Date d’identité absente.", code="review_identity")
    if len(set(ids)) != len(ids) or (value["active_id"] is not None and value["active_id"] not in ids):
        raise InputError("Sélection d’identité incompatible.", code="review_identity")
    if bool(ids) != (value["active_id"] is not None):
        raise InputError("Choisissez votre identité locale.", code="review_identity")
    return value


def describe(project):
    value = deepcopy(validate(project.get(FIELD, default())))
    return {"value": value, "etag": digest(value)}


def active(project, expected=None):
    state = describe(project)
    if expected is not None and expected != state["etag"]:
        raise InputError("L’identité choisie a changé. Rouvrez la revue.", code="review_identity_conflict")
    person = next((p for p in state["value"]["people"] if p["id"] == state["value"]["active_id"]), None)
    if person is None:
        raise InputError("Renseignez votre nom avant de confirmer la revue.", code="review_identity")
    return deepcopy(person)


def update(root, expected, change):
    with projects.project_writer(root) as root:
        _, project = projects.load(root)
        state = describe(project)
        if expected != state["etag"]:
            raise InputError("Les identités ont changé. Votre saisie reste affichée.", code="review_identity_conflict")
        if not isinstance(change, dict):
            raise InputError("Modification d’identité incompatible.", code="review_identity")
        action = change.get("action")
        keys = {
            "create": {"action", "name"},
            "rename": {"action", "id", "name"},
            "select": {"action", "id"},
            "policy": {"action", "required"},
        }
        if action not in keys or set(change) != keys[action]:
            raise InputError("Modification d’identité incompatible.", code="review_identity")
        value = state["value"]
        if action == "create":
            if len(value["people"]) >= MAX_PEOPLE:
                raise InputError("Liste d’identités pleine ; noms conservés.", code="review_identity")
            person = {"id": "person-" + uuid.uuid4().hex, "name": name(change["name"]), "created_utc": projects.stamp()}
            value["people"].append(person)
            value["active_id"] = person["id"]
        elif action in ("rename", "select"):
            chosen = next((p for p in value["people"] if p["id"] == person_id(change["id"])), None)
            if chosen is None:
                raise InputError("Identité absente de ce projet.", code="review_identity")
            if action == "rename":
                chosen["name"] = name(change["name"])
            else:
                value["active_id"] = chosen["id"]
        else:
            if type(change["required"]) is not bool:
                raise InputError("Politique de relecture incompatible.", code="review_identity")
            value["require_second_reviewer"] = change["required"]
        project[FIELD] = validate(value)
        if digest(value) != state["etag"]:
            projects.save(root, project)
        return projects.snapshot(root)
