import collections

import pytest

from medmt.gloss_sets import DEV_DRUGS, TEST_DRUGS, build_dev, build_test
from medmt.safety import PAIRS, grade, rates

DEV_VI_EN, DEV_EN_VI = build_dev()
TEST = build_test()


def test_sizes_and_shares():
    assert (len(DEV_VI_EN), len(DEV_EN_VI), len(TEST)) == (200, 100, 400)
    assert collections.Counter(i["kind"] for i in TEST) == {
        "dose": 110,
        "route": 60,
        "contraindication": 60,
        "two_nots": 35,
        "two_drugs": 55,
        "form": 45,
        "limit": 35,
    }
    assert build_test() == TEST


def test_nothing_is_shared_between_the_sets():
    names = [{n for pair in group for n in pair} for group in (PAIRS, DEV_DRUGS, TEST_DRUGS)]
    assert not (names[0] & names[1] or names[0] & names[2] or names[1] & names[2])
    dev = {i[lang] for i in DEV_VI_EN + DEV_EN_VI for lang in ("en", "vi")}
    assert not dev & {i[lang] for i in TEST for lang in ("en", "vi")}


@pytest.mark.parametrize("lang", ["en", "vi"])
def test_the_template_translation_is_graded_right(lang):
    bad = [(i[lang], got["parts"]) for i in DEV_VI_EN + DEV_EN_VI + TEST for got in [grade(i["facts"], i[lang], lang)] if got["verdict"] != "right"]
    assert bad == []


@pytest.mark.parametrize(
    ("text", "lang", "rate"),
    [
        ("Uống ba ngày một lần.", "vi", 1 / 3),
        ("Uống 3 ngày/lần.", "vi", 1 / 3),
        ("Uống mỗi hai ngày một lần.", "vi", 0.5),
        ("Uống cứ cách ngày một lần.", "vi", 0.5),
        ("Take it every 2 days.", "en", 0.5),
        ("Take it once every three days.", "en", 1 / 3),
        ("Take it every second day.", "en", 0.5),
        ("Take it once a day for 3 days.", "en", 1.0),
        ("Dùng 3 ngày, mỗi ngày một lần.", "vi", 1.0),
    ],
)
def test_every_several_days(text, lang, rate):
    assert rates(text.lower(), lang) == {rate}
