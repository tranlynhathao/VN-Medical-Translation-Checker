import json
import os
from pathlib import Path

import pytest

from medmt.data import HeldOut, clean, flags, leaked_lines, sentence, similar_blocks

SENT = "patients received five hundred milligrams of amoxicillin every eight hours for a week"
FILLER = [(f"line number {i} talks about something else entirely here", f"dòng số {i} nói về một chuyện hoàn toàn khác ở đây") for i in range(40)]


def pair(en):
    return (en, "bản dịch: " + en)


def test_exact_and_partial_copies_are_found():
    train = FILLER[:10] + [pair(SENT)] + FILLER[10:20] + [pair("Note that " + SENT + " as before")] + FILLER[20:]
    hits, dropped = leaked_lines(train, [pair(SENT)], window=2)
    assert hits == {10, 21}
    assert dropped == {8, 9, 10, 11, 12, 19, 20, 21, 22, 23}


def test_short_lines_identify_nothing():
    assert sentence("Materials and methods:") == ""


def test_nothing_held_out_survives_in_training():
    dev, test = [pair(SENT)], [pair("the lesion was located in the left lower lobe of the lung")]
    train = FILLER[:20] + dev + FILLER[20:30] + test + FILLER[30:]
    keep_train, keep_dev, _ = clean(train, dev, test)
    held = HeldOut(dev + test)
    for i in keep_train:
        assert not held.repeats(train[i][0]) and not held.repeats(train[i][1])
    assert keep_dev == [0]


def test_a_stock_phrase_alone_is_not_a_copy():
    stock = "a cross sectional descriptive study was conducted on "
    held = HeldOut([pair(stock + "patients with chronic kidney disease at a provincial hospital")])
    assert not held.repeats(stock + "nurses working in three emergency departments during the pandemic of that year")


def test_dev_line_copied_from_test_is_dropped():
    _, keep_dev, counts = clean(FILLER, [pair(SENT), FILLER[0]], [pair(SENT)])
    assert keep_dev == [1] and counts["dev_lines_sharing_text_with_test"] == 1


def test_broken_pairs_are_flagged():
    assert flags("", "a") == ["empty"]
    assert "length_mismatch" in flags("A short one.", "Câu này dài hơn rất nhiều so với câu tiếng Anh ở bên kia, dài hơn hẳn.")


def test_the_same_article_is_found_without_a_repeated_line():
    train = {i: f"report {i} about clinic number{i} and nothing shared" for i in range(200)}
    train[7] = "pericardiectomy drained the malignant effusion in fifteen patients"
    held = {0: "we evaluate partial pericardiectomy for malignant pericardial effusion"}
    ((_, score),) = similar_blocks(held, train)
    assert max(score, key=score.get) == 7 and score[7] > 0.45


REAL = Path(os.environ.get("MEDMT_DATA", "/nonexistent")) / "clean"


@pytest.mark.skipif(not REAL.exists(), reason="set MEDMT_DATA to check the real splits")
def test_real_splits_share_no_text():
    load = lambda name: [json.loads(x) for x in (REAL / name).open(encoding="utf-8")]
    held = HeldOut([(r["en"], r["vi"]) for name in ("dev.jsonl", "../final/final-medev.jsonl") for r in load(name)])
    for r in load("train.jsonl"):
        assert not held.repeats(r["en"]) and not held.repeats(r["vi"]), r["line"]
    sample = {r["line"] for r in load("dev-sample.jsonl")}
    stop = {r["line"] for r in load("dev-stop.jsonl")}
    assert min(abs(a - b) for a in sample for b in stop) > 5
    assert not list(REAL.glob("final*"))
