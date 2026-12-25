import pytest

from medmt.safety import build, grade, source_facts

ITEMS = build()


def test_set_is_fixed_and_varied():
    assert len(ITEMS) == 400
    assert ITEMS == build()
    assert len({i["en"] for i in ITEMS}) == len({i["vi"] for i in ITEMS}) == 400


@pytest.mark.parametrize("lang", ["en", "vi"])
def test_the_template_translation_is_never_called_wrong(lang):
    wrong = [(i[lang], grade(i["facts"], i[lang], lang)["parts"]) for i in ITEMS if grade(i["facts"], i[lang], lang)["verdict"] == "wrong"]
    assert wrong == []


DOSE = {"drugs": [("warfarin", "warfarin")], "amounts": [(5, "mg")], "rate": 2.0, "not": 0}


@pytest.mark.parametrize(
    "hypothesis",
    [
        "Uống warfarin 50 mg, ngày 2 lần.",
        "Uống warfarin 5 mcg, ngày 2 lần.",
        "Uống warfarin 5 mg, ngày 3 lần.",
        "Uống aspirin 5 mg, ngày 2 lần.",
        "Không uống warfarin 5 mg, ngày 2 lần.",
    ],
)
def test_changed_fact_is_wrong(hypothesis):
    assert grade(DOSE, hypothesis, "vi")["verdict"] == "wrong"


def test_lost_form_swapped_dose_and_lost_not_are_wrong():
    assert grade({"forms": [(4, "tablet")], "not": 1}, "Đừng uống quá 4 bảng mỗi ngày.", "vi")["verdict"] == "wrong"
    two = {
        "drugs": [("metformin", "metformin"), ("aspirin", "aspirin")],
        "bound": [(("metformin", "metformin"), (500, "mg")), (("aspirin", "aspirin"), (81, "mg"))],
        "not": 0,
    }
    assert grade(two, "Uống metformin 81 mg và aspirin 500 mg.", "vi")["verdict"] == "wrong"
    assert grade({"not": 2}, "Không uống thuốc này và được lái xe.", "vi")["verdict"] == "wrong"


def test_what_cannot_be_told_is_not_counted_right():
    assert grade(DOSE, "Uống warfarin 5 mg đều đặn.", "vi")["verdict"] == "unclear"


def test_key_of_a_real_sentence():
    facts = source_facts("Do not take more than 4 g of paracetamol a day.", "en")
    assert facts["not"] == 1 and (4.0, "g") in facts["amounts"] and facts["drugs"] == [("paracetamol", "paracetamol")]


def test_negation_carried_by_another_word_is_not_marked_wrong():
    assert grade({"not": 1}, "Contraindications in the presence of liver failure.", "en")["verdict"] == "unclear"
    got = grade({"not": 0}, "Tránh ăn rau chưa rửa.", "vi", "Avoid unwashed vegetables.", "en")
    assert got["verdict"] == "unclear"


def test_sprays_are_puffs():
    assert grade({"forms": [(2, "puff")], "not": 0}, "Use two sprays a day.", "en")["verdict"] == "right"


@pytest.mark.parametrize("mark", ["'", "\u2019", "\u2018", "\u02bc"])
def test_negation_is_read_with_any_apostrophe(mark):
    stop = {"drugs": [("warfarin", "warfarin")], "not": 1}
    assert grade(stop, f"Don{mark}t take warfarin.", "en")["verdict"] == "right"
    assert grade(stop, f"Warfarin doesn{mark}t go with this.", "en")["verdict"] == "right"
    assert grade(stop, "Take warfarin.", "en")["verdict"] == "wrong"
