import pytest

from pipeline.normalize import GROUNDS_BY_ALIAS, franchise, ground


def test_renamed_franchises_merge():
    assert franchise("Delhi Daredevils") == franchise("Delhi Capitals")
    assert franchise("Royal Challengers Bangalore") == "Royal Challengers Bengaluru"


def test_separate_franchises_stay_separate():
    assert franchise("Deccan Chargers") != franchise("Sunrisers Hyderabad")
    assert franchise("Pune Warriors") != franchise("Rising Pune Supergiant")


def test_ground_aliases():
    assert ground("Feroz Shah Kotla, Delhi") == ground("Arun Jaitley Stadium")
    assert len(set(GROUNDS_BY_ALIAS.values())) == 36


@pytest.mark.parametrize("function", [franchise, ground])
def test_unknown_names_are_rejected(function):
    with pytest.raises(ValueError):
        function("Somewhere New")
