"""Steel grades named in several places of one project: which ones contradict each other."""

import pytest

from oxypanel import workshop_profile
from oxypanel.dossier_grades import grade_notice


def notice(requested, calculation="S355J2W (nuance proposée par défaut)", brief=None, bending=()):
    profile = workshop_profile.default_profile()
    profile["rules"]["material"]["value"] = requested
    inputs = {
        "workshop": {"profile": profile},
        "mechanical": {"material": {"name": calculation}},
        "dossier": {"inputs": {"bending": [{"panel": 1, "study": {"grade": grade}} for grade in bending]}},
    }
    return grade_notice({"panels": []}, inputs, brief and {"spec": {"material": brief}})


@pytest.mark.parametrize(
    "requested,others",
    [
        ("", {}),
        ("S355J2W", {}),
        ("Acier autopatinable s355 j2w, 3 mm", {}),
        # The letter O is how Oxymax writes the figure on its site.
        ("S355JOWP", {"calculation": "S355J0WP"}),
        # No standard designation: nothing to contradict.
        ("S355J2W", {"brief": "Acier Corten — nuance à confirmer", "bending": ["", "Corten"]}),
    ],
)
def test_agreeing_or_silent_names_raise_nothing(requested, others):
    assert notice(requested, **others) is None


def test_each_place_that_names_another_steel_is_listed():
    text = notice("S355J2WP", brief="S355J0WP", bending=["S235JR"])
    assert text == (
        "Nuances différentes : S355J2WP dans le devis, S355J2W dans le calcul de tenue, S355J0WP dans le brief "
        "du dessin, S235JR dans la fiche de pliage P01. Confirmez celle à découper."
    )
    assert "S355J2W dans le calcul de tenue et le brief du dessin. " in notice("S355J2WP", brief="S355J2W")


def test_a_trade_name_alone_is_not_enough_to_order():
    assert notice("Corten").startswith("Nuance exacte à préciser : ")
