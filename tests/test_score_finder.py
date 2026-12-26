import pytest
from score_finder import final, judge, main, wilson


def made(caught: int, flagged: int, direction: str) -> list[dict]:
    """20 harmful and 20 correct translations; the rules mark the first harmful one."""
    rows = [{"direction": direction, "line": n, "verdict": "harmful", "rules": n == 0, "model": n < caught} for n in range(20)]
    return rows + [{"direction": direction, "line": 20 + n, "verdict": "correct", "rules": False, "model": n < flagged} for n in range(20)]


UNSEEN = {"en-vi": {0, 1, 20}, "vi-en": set()}


@pytest.mark.parametrize(("other", "passed"), [((12, 3), True), ((11, 3), False), ((12, 4), False)])
def test_both_directions_must_pass(other, passed):
    assert judge(made(20, 0, "en-vi") + made(*other, "vi-en"), UNSEEN)["passed"] is passed


def test_totals_keep_the_rules_apart_and_the_unseen_documents():
    got = judge(made(12, 3, "en-vi") + made(12, 3, "vi-en"), UNSEEN)
    harmful = got["all"]["en-vi"]["harmful"]
    assert (harmful["rules"]["marked"], harmful["rules_and_model"]["marked"], harmful["rules"]["of"]) == (1, 12, 20)
    assert got["documents_not_learned_from"]["en-vi"]["harmful"]["rules"]["of"] == 2
    assert got["documents_not_learned_from"]["vi-en"]["harmful"]["rules"]["share"] is None


def test_no_line_numbers_are_reported():
    assert "line" not in str(judge(made(12, 3, "en-vi") + made(12, 3, "vi-en"), UNSEEN))


def test_the_third_reader_decides_only_where_two_differ():
    a, b = {1: "correct", 2: "harmful"}, {1: "correct", 2: "minor"}
    assert final(a, b, {2: "minor"}) == {1: "correct", 2: "minor"}


def test_wilson_interval():
    assert wilson(10, 20) == [0.2993, 0.7007]
    assert wilson(0, 0) is None


def test_a_second_judging_is_refused(tmp_path):
    out = tmp_path / "score.json"
    out.write_text("{}")
    with pytest.raises(SystemExit, match="once"):
        main([str(tmp_path / "lock.json"), str(tmp_path), str(out)])
