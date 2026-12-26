"""The error finder on a made-up vocabulary and a model of a few thousand weights."""

import json
import re

import pytest

from medmt import tagger

ROW = {"lang": "en", "source": "Take 5 mg twice a day", "translation": "Uống 5 mg mỗi ngày 2 lần", "level": "correct", "spans": [], "rules": False}


def rows(levels):
    return [ROW | {"level": level} for level in levels]


def test_changed_words_are_found():
    assert tagger.changed("uống 5 mg nhé", "uống 50 mg nhé") == (5, 7)
    start, end = tagger.changed("do not take it", "do take it")
    assert "do take it"[start:end] == "take"


def test_planted_rows_are_at_most_half_and_point_at_the_change():
    made = tagger.training_rows(rows(["correct"] * 8 + ["harmful"] * 2), "real", seed=0)
    planted = [r for r in made if r["origin"].startswith("planted")]
    assert 0 < len(planted) <= len(made) / 2
    for r in planted:
        span = r["spans"][0]
        assert r["level"] == "harmful" and r["translation"][span["start"] : span["end"]] not in ("", ROW["translation"])
    only = tagger.training_rows(rows(["correct"] * 8 + ["harmful"] * 2), "planted", seed=0)
    assert all(r["level"] == "correct" or r["origin"].startswith("planted") for r in only)


def test_threshold_leaves_the_rules_their_share():
    checked = rows(["correct"] * 20 + ["harmful"] * 2)
    checked[0] = checked[0] | {"rules": True}
    got = [i / 100 for i in range(20)] + [0.9, 0.01]
    cut = tagger.threshold(checked, got)
    assert tagger.judged(checked, got, cut) == {"caught": 0.5, "harmful": 2, "false_alarms": 0.15, "correct": 20}
    assert tagger.threshold([r | {"rules": True} for r in checked], got) is None


def test_an_easy_translator_moves_neither_the_threshold_nor_the_epoch():
    pytest.importorskip("torch")
    pytest.importorskip("transformers")
    import train_tagger

    def pairs(system, levels):
        return [ROW | {"id": f"{system}:{n}", "level": level} for n, level in enumerate(levels)]

    held = pairs("hyq4", ["correct"] * 20 + ["harmful"] * 4) + pairs("hyiq3", ["correct"] * 20)
    # Two epochs: the first catches three of the four harmful Hy-MT3 pairs, the second only one.
    quiet = [i / 100 for i in range(20)]
    first = quiet + [0.9, 0.8, 0.7, 0.01] + quiet
    second = quiet + [0.9, 0.02, 0.02, 0.01] + quiet
    # The other direction has the same pairs: an epoch is chosen on both.
    held, first, second = held + [r | {"lang": "vi"} for r in held], first * 2, second * 2
    # An easy translator: hundreds of harmful pairs that the second epoch catches and the first does
    # not, and correct pairs scored high enough to lift any threshold they were counted in.
    easy = pairs("opus", ["harmful"] * 200 + ["correct"] * 40)
    easy_first, easy_second = [0.05] * 200 + [0.99] * 40, [0.95] * 200 + [0.99] * 40

    alone = [train_tagger.measure(held, s) for s in (first, second)]
    mixed = [train_tagger.measure(held + easy, a + b) for a, b in ((first, easy_first), (second, easy_second))]
    for a, m in zip(alone, mixed, strict=True):
        assert (m["en"]["threshold"], m["en"]["caught"], m["en"]["false_alarms"]) == (a["en"]["threshold"], a["en"]["caught"], a["en"]["false_alarms"])
    assert train_tagger.mean_caught(mixed[0]) == 0.75 > train_tagger.mean_caught(mixed[1]) == 0.25
    # Counted together, the second epoch would have looked far better.
    assert mixed[1]["en"]["all_systems"]["caught"] > mixed[0]["en"]["all_systems"]["caught"]
    assert set(mixed[0]["en"]["by_system"]) == {"hyq4", "hyiq3", "opus"}
    assert set(mixed[0]["vi"]["by_system"]) == {"hyq4", "hyiq3"} and mixed[0]["vi"]["caught"] == 0.75


def pair(system, n, lang="en", level="correct", rules=False):
    return ROW | {"id": f"{system}:{n}", "lang": lang, "level": level, "rules": rules}


def test_the_drawn_pairs_are_all_there_or_the_reason_is_recorded():
    pytest.importorskip("torch")
    import train_tagger

    made = [pair(system, n) for n in (1, 2, 12) for system in train_tagger.SYSTEMS]
    assert len(train_tagger.drawn(made, [1, 12], {})) == 8
    short = [r for r in made if r["id"] != "opus:12"]
    assert len(train_tagger.drawn(short, [1, 12], {"opus:12": "level not readable"})) == 7
    with pytest.raises(SystemExit, match="opus:12"):
        train_tagger.drawn(short, [1, 12], {})


def test_nothing_is_learned_when_a_direction_cannot_be_measured():
    pytest.importorskip("torch")
    import train_tagger

    good = [pair("hyq4", n, lang, level) for lang in ("en", "vi") for n, level in enumerate(["harmful"] * 30 + ["correct"] * 20)]
    assert train_tagger.not_ready(good) == []
    # OPUS pairs do not count, and 29 are not 30.
    few = [r for r in good if not (r["lang"] == "vi" and r["id"] == "hyq4:0")] + [pair("opus", 1, "vi", "harmful")]
    assert train_tagger.not_ready(few) == ["vi: 29 harmful deciding pairs, 30 needed"]
    flagged = [r | {"rules": r["level"] == "correct" and r["lang"] == "en"} for r in good]
    assert train_tagger.not_ready(flagged) == ["en: the rules alone flag 20 of 20 correct pairs"]
    with pytest.raises(SystemExit, match="one direction"):
        train_tagger.mean_caught({"en": {"caught": 1.0}, "vi": {"threshold": None}})


def test_the_threshold_keeps_a_score_just_above_the_last_allowed_one():
    checked = rows(["correct"] * 20 + ["harmful"])
    got = [i / 100 for i in range(20)] + [0.16 + 1e-9]  # 0.16 is the highest correct score left unflagged
    cut = tagger.threshold(checked, got)
    assert tagger.judged(checked, got, cut)["caught"] == 1.0 and tagger.judged(checked, got, cut)["false_alarms"] == 0.15


def test_the_schedule_waits_when_an_update_is_thrown_away():
    pytest.importorskip("torch")
    import train_tagger

    class Scaler:
        def __init__(self, drops):
            self.scale, self.drops = 1024.0, drops

        def get_scale(self):
            return self.scale

        def step(self, optimizer):
            pass

        def update(self):
            self.scale /= 2 if self.drops else 1

    class Schedule:
        steps = 0

        def step(self):
            self.steps += 1

    for drops, want in ((False, 1), (True, 0)):
        schedule = Schedule()
        train_tagger.advance(Scaler(drops), None, schedule)
        assert schedule.steps == want


def test_the_data_checks_find_a_shared_sentence_and_a_cut_off_mistake():
    pytest.importorskip("torch")
    import check_data

    def source(n, part, text, document, name="openFDA"):
        return {"id": n, "part": part, "text": text, "document": document, "source": name}

    sources = {1: source(1, "train", "Take it", "a"), 2: source(2, "check", "take  it", "b")}
    problems, seen = check_data.split_problems([pair("hyq4", 1)], [pair("hyq4", 2)], sources)
    assert problems == ["1 sentences are on both sides"] and seen["shared_documents"] == 0
    ministry = {1: source(1, "train", "x", "m", "Ministry of Health"), 2: source(2, "check", "y", "m", "Ministry of Health")}
    problems, seen = check_data.split_problems([pair("hyq4", 1)], [pair("hyq4", 2)], ministry)
    assert problems == [] and seen["shared_ministry_documents"] == 1

    class Words:
        def __call__(self, a, b, truncation=False, max_length=None, return_offsets_mapping=False):
            spots = [(side, m.start(), m.end()) for side, text in enumerate((a, b)) for m in re.finditer(r"\S+", text)]
            spots = spots[:max_length] if truncation else spots

            class Encoded(dict):
                def sequence_ids(self):
                    return [side for side, _, _ in spots]

            return Encoded(input_ids=list(range(len(spots))), offset_mapping=[(x, y) for _, x, y in spots])

    row = {"lang": "en", "source": "a b c", "translation": "d e f", "spans": [{"side": "translation", "start": 4, "end": 5, "level": "harmful"}]}
    assert check_data.cut_off(Words(), row, 6) == (False, 1, 0)
    assert check_data.cut_off(Words(), row, 4) == (True, 1, 1)
    problems, out = check_data.truncation(Words(), {"train": [row]}, 4)
    assert problems == ["train en: 1 of 1 harmful spans are cut off"] and out["train en"]["over"] == 1


def tiny_model(tmp_path):
    """A tokenizer of the words of ROW and an encoder of a few thousand weights, saved as a model folder."""
    import torch
    from tokenizers import Tokenizer, models, pre_tokenizers, processors
    from transformers import ModernBertConfig, ModernBertModel, PreTrainedTokenizerFast

    words = ["[PAD]", "[UNK]", "[CLS]", "[SEP]", *sorted(set((ROW["source"] + " " + ROW["translation"]).split()))]
    core = Tokenizer(models.WordLevel({w: i for i, w in enumerate(words)}, unk_token="[UNK]"))
    core.pre_tokenizer = pre_tokenizers.WhitespaceSplit()
    core.post_processor = processors.TemplateProcessing(
        single="[CLS] $A [SEP]", pair="[CLS] $A [SEP] $B:1 [SEP]:1", special_tokens=[("[CLS]", 2), ("[SEP]", 3)]
    )
    tiny = tmp_path / "tiny"
    PreTrainedTokenizerFast(tokenizer_object=core, pad_token="[PAD]", unk_token="[UNK]", cls_token="[CLS]", sep_token="[SEP]").save_pretrained(tiny)
    torch.manual_seed(0)
    config = ModernBertConfig(
        vocab_size=len(words),
        hidden_size=16,
        intermediate_size=32,
        num_hidden_layers=1,
        num_attention_heads=2,
        pad_token_id=0,
        bos_token_id=2,
        eos_token_id=3,
        cls_token_id=2,
        sep_token_id=3,
    )
    ModernBertModel(config).save_pretrained(tiny)

    return tiny


def checking_data(tmp_path, wrong_text, wrong_rules):
    """train.jsonl and check.jsonl: in each direction six correct pairs and two harmful ones."""
    data = tmp_path / "data"
    data.mkdir()
    wrong = ROW | {
        "level": "harmful",
        "rules": wrong_rules,
        "translation": wrong_text,
        "spans": [{"side": "translation", "start": 0, "end": 4, "level": "harmful"}],
    }
    long = ROW | {"source": ROW["source"] + (" Take 5 mg" * 60), "translation": ROW["translation"] + (" Uống 5 mg" * 60)}
    made = [r | {"id": f"hyq4:{n}", "lang": lang} for lang in ("en", "vi") for n, r in enumerate([ROW] * 5 + [long] + [wrong] * 2)]
    for name in ("train", "check"):
        (data / f"{name}.jsonl").write_text("".join(json.dumps(r) + "\n" for r in made), encoding="utf-8")
    return data


def test_train_and_export_end_to_end(tmp_path):
    torch = pytest.importorskip("torch")
    pytest.importorskip("onnxruntime")
    pytest.importorskip("onnx")
    import train_tagger

    tiny = tiny_model(tmp_path)
    data = checking_data(tmp_path, ROW["translation"], True)
    train_tagger.main(
        [str(data), str(tmp_path / "out"), "--model", str(tiny), "--epochs", "1", "--batch", "4", "--device", "cpu", "--min-harmful", "2", "--export"]
    )
    report = json.loads((tmp_path / "out/export.json").read_text())
    assert report["float32"]["max_probability_difference"] < 1e-4
    assert (tmp_path / "out/model.int8.onnx").stat().st_size > 0
    for name in ("check_scores.jsonl", "check_scores_int8.jsonl"):
        assert len((tmp_path / "out" / name).read_text().splitlines()) == 16
    lock = json.loads((tmp_path / "out/lock.json").read_text())
    assert lock["weights"] == "float16" and lock["largest_score_change_in_float16"] <= 0.001
    assert {"best.pt", "tokenizer.json", "model.int8.onnx", "planted.jsonl"} <= set(lock["sha256"]) and set(lock["int8_thresholds"]) == {"en", "vi"}
    state = torch.load(tmp_path / "out/best.pt", weights_only=True)
    assert {v.dtype for v in state.values() if v.is_floating_point()} == {torch.float16}


def test_a_run_that_catches_nothing_is_still_a_result(tmp_path):
    pytest.importorskip("torch")
    pytest.importorskip("transformers")
    import train_tagger

    # The harmful pairs read exactly like correct ones and no rule flags them: nothing can be caught.
    tiny = tiny_model(tmp_path)
    data = checking_data(tmp_path, ROW["translation"], False)
    out = tmp_path / "out"
    train_tagger.main([str(data), str(out), "--model", str(tiny), "--epochs", "3", "--batch", "4", "--device", "cpu", "--min-harmful", "2", "--seed", "1"])
    history = json.loads((out / "history.json").read_text())["epochs"]
    assert [train_tagger.mean_caught(e["check"]) for e in history] == [0.0, 0.0, 0.0]
    assert (out / "best.pt").is_file() and len((out / "check_scores.jsonl").read_text().splitlines()) == 16
    lock = json.loads((out / "lock.json").read_text())
    # Kept from the first epoch: a later one replaces it only by catching more.
    assert lock["thresholds"] == {lang: history[0]["check"][lang]["threshold"] for lang in ("en", "vi")}


def test_a_failed_export_leaves_the_lock_of_the_float_model(tmp_path, monkeypatch):
    pytest.importorskip("torch")
    pytest.importorskip("transformers")
    import train_tagger

    def broken(*args):
        raise RuntimeError("no export")

    monkeypatch.setattr(train_tagger.tagger, "export", broken)
    tiny = tiny_model(tmp_path)
    data = checking_data(tmp_path, ROW["translation"], True)
    out = tmp_path / "out"
    with pytest.raises(RuntimeError, match="no export"):
        train_tagger.main([str(data), str(out), "--model", str(tiny), "--epochs", "1", "--batch", "4", "--device", "cpu", "--min-harmful", "2", "--export"])
    lock = json.loads((out / "lock.json").read_text())
    assert set(lock["thresholds"]) == {"en", "vi"} and "int8_thresholds" not in lock
    assert lock["sha256"]["best.pt"] == train_tagger.digest(out / "best.pt") and "check_scores.jsonl" in lock["sha256"]


def test_the_compressed_file_answers_like_the_float_model(tmp_path):
    torch = pytest.importorskip("torch")
    pytest.importorskip("onnxruntime")
    pytest.importorskip("onnx")

    torch.manual_seed(0)
    finder = tagger.build(str(tiny_model(tmp_path))).eval()
    items = [{"input_ids": [2] + [4 + (n * k) % 5 for k in range(n)] + [3]} for n in (3, 8, 17, 40, 90)]
    report = tagger.export(finder, tmp_path, items[0], items[-1])
    assert report["int8"]["max_probability_difference"] <= 0.05
    with torch.no_grad():
        want = [finder(x, torch.ones_like(x))[1].softmax(-1)[0, 2].item() for x in (torch.tensor([i["input_ids"]]) for i in items)]
    got = tagger.onnx_scores(tmp_path / "model.int8.onnx", items)
    assert sum(abs(a - b) for a, b in zip(got, want, strict=True)) / len(items) <= 0.05
