"""Lot H: the kits given to people, and what their records are allowed to say."""

import csv
import json
from pathlib import Path
import sys

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import blind_reading  # noqa: E402
import pilot_report  # noqa: E402

KIT = ROOT / "benchmarks/claustras-oxymax/pilote-h"
FIELDS = (KIT / "parcours.csv").read_text().strip().split(",")


def journey(family="bambou", method="nouveau", number=1, **change):
    row = dict.fromkeys(FIELDS, "")
    row.update(date=f"2027-01-{number:02d}", famille=family, methode=method, version=method, operateur="op1")
    row.update(experience="habitue", dxf_s="300", dossier_s="600", total_s="600", cout="0", devise="EUR")
    row.update(resultat="dossier_relu", **change)
    return row


def save(path, rows, fields=FIELDS):
    with path.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fields)
        writer.writeheader()
        writer.writerows(rows)
    return path


def campaign(new="400", **change):
    rows = []
    for family in pilot_report.FAMILIES:
        for number in (1, 2, 3):
            rows.append(journey(family, "actuel", number))
            rows.append(journey(family, "nouveau", number, **{"dossier_s": new, "total_s": new, **change}))
    return rows


def judged(tmp_path, rows):
    return pilot_report.journeys(pilot_report.read_journeys([save(tmp_path / "r.csv", rows)]))


def test_the_empty_records_of_the_repository_are_not_measured(tmp_path):
    report = pilot_report.journeys(pilot_report.read_journeys([KIT / "parcours.csv"]))
    assert report["conclusion"] == "non mesuré"
    criteria = json.loads((KIT / "criteres.json").read_text())
    parts = pilot_report.pieces(KIT / "mesures.csv", criteria)
    assert parts["conclusion"] == "non mesuré" and any("Accord de l’atelier" in r for r in parts["raisons"])


def test_the_objective_waits_for_every_family_and_the_same_people(tmp_path):
    rows = campaign()
    assert judged(tmp_path, rows)["conclusion"] == "objectif atteint"
    short = judged(tmp_path, rows[:-1])
    assert short["conclusion"] == "effectif insuffisant" and "ramures, version nouveau : 2" in short["raisons"][0]
    rows[1]["experience"] = "expert"
    assert "mêmes personnes" in judged(tmp_path, rows)["raisons"][-1]


@pytest.mark.parametrize(
    ("change", "reason"),
    [
        ({"new": "500"}, "Délai médian : -16.7 %"),
        ({"blocages_contournes": "1"}, "blocage"),
        ({"cout": "", "devise": ""}, "Coût par dossier inconnu"),
    ],
)
def test_a_faster_median_does_not_hide_the_rest(tmp_path, change, reason):
    report = judged(tmp_path, campaign(**change))
    assert report["conclusion"] == "objectif non atteint" and any(reason in r for r in report["raisons"])


def test_abandons_are_shown_apart_and_paid_by_the_finished_ones(tmp_path):
    rows = [
        journey(number=1, cout="1"),
        journey(number=2, cout="1") | {"resultat": "abandon", "motif": "Bloqué", "total_s": "50", "dossier_s": ""},
    ]
    row = judged(tmp_path, rows)["ensemble"]["nouveau"]
    assert (row["reussis"], row["abandons"], row["reussite_pct"]) == (1, 1, 50.0)
    assert row["mediane_jusqu_au_dxf_s"] == 300 and row["mediane_jusqu_au_dossier_s"] == 600
    assert row["mediane_des_abandons_s"] == 50 and row["cout"] == {"par_dossier": 2.0, "devise": "EUR"}


@pytest.mark.parametrize(
    "change",
    [
        {"resultat": "abandon"},
        {"dossier_s": ""},
        {"total_s": "vite"},
        {"famille": "roses"},
        {"devise": ""},
        {"total_s": "nan"},
    ],
)
def test_a_record_that_needs_guessing_is_refused(tmp_path, change):
    with pytest.raises(pilot_report.RecordError):
        judged(tmp_path, [journey() | change])
    with pytest.raises(pilot_report.RecordError, match="deux fois"):
        judged(tmp_path, [journey(), journey()])


def measure(**change):
    row = dict.fromkeys((KIT / "mesures.csv").read_text().strip().split(","), "")
    known = json.loads(pilot_report.PIECES.read_text())[0]["dxf_sha256"]
    row.update(date="2027-02-02", dxf_sha256=known, lot="L1", piece="P1", point="pointe", montage="à plat")
    row.update(remise_en_position="1", mesure_mm="4.6", incertitude_mm="0.1", calcul_mm="4.5", **change)
    return row


def parts(tmp_path, rows, agreed="2027-02-01"):
    criteria = json.loads((KIT / "criteres.json").read_text())
    criteria["accord_atelier"] = {"date": agreed, "interlocuteur": "Référent" if agreed else None}
    return pilot_report.pieces(save(tmp_path / "m.csv", rows, list(rows[0])), criteria)


def test_measures_only_count_after_the_workshop_agreed_on_the_criteria(tmp_path):
    waiting = parts(tmp_path, [measure()], agreed=None)
    assert waiting["conclusion"] == "en attente" and waiting["comptes"]["non évaluable"] == 1
    early = parts(tmp_path, [measure() | {"date": "2027-01-31"}])
    assert early["mesures"][0]["raisons"] == ["mesure antérieure aux critères convenus"]
    good = parts(tmp_path, [measure(), measure() | {"remise_en_position": "2", "mesure_mm": "4.8"}])
    assert good["comptes"]["dans le critère"] == 2 and good["mesures"][0]["fichier"] == "feuille-fin.dxf"
    assert good["repetabilite"][0]["etendue_mm"] == 0.2 and good["repetabilite"][0]["dans_le_critere"] is False


def test_gaps_refusals_and_unknown_files_stay_visible(tmp_path):
    rows = [
        measure() | {"mesure_mm": "6"},
        measure() | {"refus": "col plié à la manutention", "mesure_mm": ""},
        measure() | {"dxf_sha256": "0" * 64},
        measure() | {"incertitude_mm": "0.5"},
    ]
    report = parts(tmp_path, rows)
    assert [row["etat"] for row in report["mesures"]] == ["écart non expliqué", *["non évaluable"] * 3]
    assert "refus : col plié à la manutention" in report["mesures"][1]["raisons"]
    assert "Aucune règle d’atelier n’est modifiée" in report["portee"]


@pytest.fixture(scope="module")
def reading(tmp_path_factory):
    folder = tmp_path_factory.mktemp("lecture") / "kit"
    return folder, blind_reading.prepare(folder, 3, seed=7)


def reply(folder, key, reader, method):
    rows = []
    for shown in key["readers"][reader]:
        letter = next((k for k, name in shown["cards"].items() if name == method), method)
        rows.append({"choix": letter, "remarque": ""})
    path = folder / f"r-{reader}-{method}.json"
    path.write_text(json.dumps({"kind": "BlindReadingAnswers", "lecteur": reader, "reponses": rows}))
    return path


def test_the_pages_do_not_say_which_version_is_which(reading):
    folder, key = reading
    pages = [(folder / f"lecteur-{n}.html").read_text() for n in (1, 2, 3)]
    for page in pages:
        lowered = page.lower()
        assert not any(w in lowered for w in ("chatgpt", "comfy", "renfort", "correction", "bambou", "http://local"))
        sheets = json.loads(page.split("SHEETS = ")[1].split(", LETTERS")[0])
        assert len(sheets) == 6 and all(len(set(cards)) == 4 for cards in sheets)
    orders = [json.dumps(key["readers"][f"lecteur-{n}"]) for n in (1, 2, 3)]
    assert len(set(orders)) == 3
    assert all(len(rows) == 4 and all(len(r["sha256"]) == 64 for r in rows.values()) for rows in key["files"].values())


def test_votes_are_joined_to_the_key_whatever_the_order(reading):
    folder, key = reading
    answers = [
        reply(folder, key, "lecteur-1", "renforts"),
        reply(folder, key, "lecteur-2", "renforts"),
        reply(folder, key, "lecteur-3", "aucune"),
    ]
    result = blind_reading.score(folder, answers)
    assert result["complete"] and result["totals"] == {"aucune": 6, "renforts": 12}
    assert result["cases"]["03-bambou"] == {
        "votes": {"aucune": 1, "renforts": 2},
        "read_by": 3,
        "agreement": "partagé",
    }
    assert result["families"]["ramures"] == {"aucune": 2, "renforts": 4}
    partial = blind_reading.score(folder, answers[:2])
    assert not partial["complete"] and "incomplète" in partial["scope"]
    with pytest.raises(SystemExit, match="déjà répondu"):
        blind_reading.score(folder, [answers[0], answers[0]])


def test_the_plan_alternates_the_version_that_starts():
    rows = list(csv.DictReader((KIT / "plan.csv").open()))
    assert len(rows) == 30
    pairs = list(zip(rows[::2], rows[1::2]))
    assert all(a["famille"] == b["famille"] and {a["methode"], b["methode"]} == {"actuel", "nouveau"} for a, b in pairs)
    first = [a["methode"] for a, _ in pairs]
    assert all(x != y for x, y in zip(first, first[1:]))
    for family in pilot_report.FAMILIES:
        starts = [a["methode"] for a, _ in pairs if a["famille"] == family]
        assert len(set(starts)) == 2, "no family always starts with the same version"
    page = (KIT / "chronometre.html").read_text()
    assert [name.strip("'") for name in page.split("FIELDS = [")[1].split("]")[0].split(",")] == FIELDS
