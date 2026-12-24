import random
import shutil

import pytest

from medmt.checker import check_all
from medmt.inject import plant
from medmt.stats import ratio_ci

needs_node = pytest.mark.skipif(shutil.which("node") is None, reason="needs node")


@needs_node
def test_python_runs_the_pages_checker():
    same, wrong = check_all([("Take 5 mg.", "Uống 5 mg.", "en"), ("Take 5 mg.", "Uống 50 mg.", "en")])
    assert same == [] and [f["kind"] for f in wrong] == ["number"]


@pytest.mark.parametrize(
    "kind,source,target,lang",
    [
        ("number", "Take 5 mg.", "Uống 5 mg.", "vi"),
        ("unit", "Take 5 mg.", "Uống 5 mg.", "vi"),
        ("frequency", "Twice a day.", "Ngày 2 lần.", "vi"),
        ("negation", "Do not drive.", "Không lái xe.", "vi"),
        ("drug", "Take metformin.", "Uống metformin.", "vi"),
    ],
)
def test_every_planted_mistake_changes_the_text(kind, source, target, lang):
    assert plant(kind, source, target, lang, random.Random(0)) not in (None, target)


def test_greek_mu_is_a_unit_too():
    assert plant("unit", "5 μg", "5 μg", "vi", random.Random(0)) == "5 mg"


def test_interval_is_around_the_ratio():
    got = ratio_ci([1, 0, 1, 1], [1, 1, 1, 1], [0, 0, 1, 2])
    assert got["low"] <= got["value"] == 0.75 <= got["high"]
