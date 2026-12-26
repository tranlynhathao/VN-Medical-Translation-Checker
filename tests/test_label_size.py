import importlib.util
import random
from pathlib import Path

import pytest

spec = importlib.util.spec_from_file_location("label_size", Path(__file__).resolve().parents[1] / "scripts/label_size.py")
size = importlib.util.module_from_spec(spec)
spec.loader.exec_module(size)


def made(quality: float, seed: int, rules: float = 0.0, sentences: int = 60) -> dict:
    """Two translations of each sentence, one harmful in three; harmful ones score high with chance `quality`."""
    fixed, own, rows = random.Random(1), random.Random(seed), []
    for lang in ("en", "vi"):
        for n in range(sentences):
            for system in ("hyq4", "hyiq3", "opus"):
                level = "harmful" if fixed.random() < 1 / 3 else "correct"
                flagged = level == "correct" and fixed.random() < rules
                high = level == "harmful" and own.random() < quality
                rows.append({"id": f"{system}:{lang}{n}", "lang": lang, "level": level, "rules": flagged,
                             "score": own.uniform(0.8, 1) if high else own.uniform(0, 0.5)})  # fmt: skip
    return size.by_sentence(rows)


def runs(full: float, half: float, **more) -> dict:
    return {(name, s): made(q, 10 * s + k, **more) for k, (name, q) in enumerate((("full", full), ("half", half))) for s in size.SEEDS}


def test_a_large_gain_asks_for_more_labels():
    got = size.report(runs(0.95, 0.5), draws=200)
    assert got["answer"].startswith("label more") and got["interval_95"]["low"] > 0


def test_no_gain_asks_for_none():
    got = size.report(runs(0.7, 0.7), draws=200)
    assert got["answer"].startswith("label no more") and got["interval_95"]["low"] < 0


def test_far_from_the_bar_stops_even_when_one_size_is_better():
    assert size.report(runs(0.25, 0.0), draws=50)["answer"].startswith("stop: under 40%")


def test_rules_that_flag_too_much_stop_everything():
    assert size.report(runs(0.95, 0.5, rules=0.5), draws=50)["answer"].startswith("stop: the rules alone")


def flat(full, half) -> dict:
    return {(n, s): {"en": v, "vi": v} for n, vs in (("full", full), ("half", half)) for s, v in enumerate(vs)}


@pytest.mark.parametrize(
    ("full", "half", "low", "says"),
    [
        ((0.70, 0.71, 0.72), (0.60, 0.61, 0.62), 0.01, "label more"),
        ((0.70, 0.71, 0.72), (0.60, 0.61, 0.62), 0.0, "label no more"),  # the interval holds zero
        ((0.60, 0.80, 0.80), (0.55, 0.55, 0.65), 0.01, "label no more"),  # the seeds overlap
        ((0.64, 0.64, 0.64), (0.60, 0.60, 0.60), 0.01, "label no more"),  # under five points
        ((0.35, 0.35, 0.35), (0.10, 0.10, 0.10), 0.20, "stop"),  # the stop rule comes first
    ],
)
def test_each_condition_is_needed(full, half, low, says):
    assert size.answer(flat(full, half), low).startswith(says)


def test_other_translators_do_not_count():
    assert all(r["id"].split(":")[0] != "opus" for lang in made(0.9, 0).values() for rows in lang.values() for r in rows)


def test_runs_on_different_pairs_are_refused():
    mixed = runs(0.9, 0.5) | {("half", 2): made(0.5, 3, sentences=50)}
    with pytest.raises(SystemExit):
        size.report(mixed, draws=1)
