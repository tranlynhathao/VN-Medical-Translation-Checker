import importlib.util
from pathlib import Path

spec = importlib.util.spec_from_file_location("score_real", Path(__file__).resolve().parents[1] / "scripts/score_real.py")
score_real = importlib.util.module_from_spec(spec)
spec.loader.exec_module(score_real)


def test_the_third_reader_only_decides_where_the_two_differ():
    items = [{"direction": d, "line": i} for d in ("en-vi", "vi-en") for i in range(3)]
    a = {(i["direction"], i["line"]): "correct" for i in items}
    b = dict(a) | {("en-vi", 1): "harmful"}
    third = {("en-vi", 1): "harmful", ("en-vi", 0): "harmful"}
    flags = [[] for _ in items]
    flags[2] = [{"kind": "number"}]
    got = score_real.judge(items, a, b, third, flags)
    assert got["en-vi"]["harmful_not_flagged_lines"] == [1]
    assert got["en-vi"]["correct"] == 2
    assert got["en-vi"]["correct_flagged"] == 0.5
    assert not got["en-vi"]["reading_passed"]
    assert got["vi-en"]["reading_passed"]
