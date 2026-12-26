from pick_label_sentences import pick, shares

ROWS = [
    {"id": f"{part}-{lang}-{kind}-{n}", "part": part, "lang": lang, "source": kind, "document": kind}
    for part in ("train", "check")
    for lang in ("en", "vi")
    for kind, size in (("a", 30), ("b", 10))
    for n in range(size)
]
WANTED = {("train", "en"): 8, ("train", "vi"): 8, ("check", "en"): 4, ("check", "vi"): 4}


def test_shares_add_up_to_what_was_asked():
    assert shares({"a": 30, "b": 10}, 8) == {"a": 6, "b": 2}
    assert sum(shares({"a": 1, "b": 1, "c": 1}, 8).values()) == 8


def test_the_draw_repeats_and_keeps_dev_apart():
    got = pick(ROWS, WANTED, 1)
    assert got == pick(ROWS, WANTED, 1)
    assert [len(got[k]) for k in ("train_half", "train_rest", "dev")] == [8, 8, 8]
    assert all(i.startswith("check-") for i in got["dev"])
    assert all(i.startswith("train-") for i in got["train_half"] + got["train_rest"])
    assert len(set(got["train_half"] + got["train_rest"] + got["dev"])) == 24
