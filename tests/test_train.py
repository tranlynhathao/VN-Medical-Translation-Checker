import pytest

from medmt.train import batches, examples, rate, replace_dir, saved_dir, within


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


def test_long_pairs_are_left_out_whole():
    assert within([(3, 4), (600, 4), (4, 600), (512, 512)], 512) == [0, 3]


def test_a_folder_is_replaced_whole_and_survives_a_broken_write(tmp_path):
    target = tmp_path / "last"
    replace_dir(target, lambda d: (d / "a").write_text("1"))

    def broken(folder):
        (folder / "a").write_text("half")
        raise OSError("disk gone")

    with pytest.raises(OSError):
        replace_dir(target, broken)
    assert (saved_dir(target) / "a").read_text() == "1"
    replace_dir(target, lambda d: (d / "a").write_text("2"))
    assert (saved_dir(target) / "a").read_text() == "2" and [p.name for p in tmp_path.iterdir()] == ["last"]
