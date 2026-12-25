import pytest
from label_pairs import pairs, parts

SOURCES = [{"id": "a", "lang": "en", "text": "one"}, {"id": "b", "lang": "vi", "text": "hai"}]


def test_a_pair_is_named_after_its_system_and_source():
    got = pairs(SOURCES, [{"id": "b", "system": "s", "translation": "two"}, {"id": "a", "system": "s", "translation": " "}])
    assert got == [{"id": "s:b", "lang": "vi", "text": "hai", "translation": "two"}]


def test_the_same_translation_twice_is_refused():
    row = {"id": "a", "system": "s", "translation": "một"}
    with pytest.raises(SystemExit):
        pairs(SOURCES, [row, row])


def test_parts_hold_every_row_once():
    assert parts(list(range(5)), 2) == [[0, 1], [2, 3], [4]]
