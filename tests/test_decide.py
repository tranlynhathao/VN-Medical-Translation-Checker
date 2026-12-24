import importlib.util
from pathlib import Path

spec = importlib.util.spec_from_file_location("decide", Path(__file__).resolve().parents[1] / "scripts/decide.py")
decide = importlib.util.module_from_spec(spec)
spec.loader.exec_module(decide)


def score(value, low):
    return {d: {"t": {"chrf_minus_b": {"value": value, "low": low}}} for d in ("en-vi", "vi-en")}


def safety(high, escapes):
    return {"models": {"t": {d: {"not_right_change": {"high": high}, "all": {"escapes": escapes}} for d in ("en-vi", "vi-en")}}}


def act(s, f):
    return decide.decide([score(*s)], safety(*f), "b", "t")


def test_each_outcome_has_one_action():
    assert act((3, 2), (0.03, 0)).startswith("drop")
    assert act((0.5, 0.2), (0.0, 0)).startswith("keep")
    assert act((3, -1), (0.0, 0)).startswith("keep")
    assert act((3, 2), (0.02, 0)).endswith("is met")
    assert "do not release" in act((3, 2), (0.0, 1))
