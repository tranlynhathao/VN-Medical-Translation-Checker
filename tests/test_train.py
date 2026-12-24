from medmt.train import batches, examples, rate


def test_each_pair_is_learned_in_both_directions():
    assert examples([{"en": "a", "vi": "b"}]) == [("en: a", "vi: b"), ("vi: b", "en: a")]


def test_batches_cover_every_example_once_and_repeat_with_the_seed():
    sizes = [(i * 37) % 101 for i in range(1000)]
    plan = batches(sizes, 16, seed=3)
    assert sorted(i for b in plan for i in b) == list(range(1000))
    assert plan == batches(sizes, 16, seed=3) != batches(sizes, 16, seed=4)
    assert sum(max(sizes[i] for i in b) - min(sizes[i] for i in b) for b in plan) / len(plan) < 10


def test_rate_warms_up_then_reaches_zero():
    assert rate(0, 100, 10) == 0.1 and rate(10, 100, 10) == 1.0 and rate(100, 100, 10) == 0.0
