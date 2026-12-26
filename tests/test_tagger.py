"""The error finder on a made-up vocabulary and a model of a few thousand weights."""

import json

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
    assert mixed[0]["vi"] == {"threshold": None}


def test_half_takes_the_drawn_sentences_though_the_files_type_ids_differently():
    pytest.importorskip("torch")
    pytest.importorskip("transformers")
    import train_tagger

    made = [ROW | {"id": f"{system}:{n}"} for n in (1, 2, 12) for system in ("hyq4", "opus")]
    assert [r["id"] for r in train_tagger.half(made, {"train_half": [1, 12]})] == ["hyq4:1", "opus:1", "hyq4:12", "opus:12"]
    with pytest.raises(SystemExit):
        train_tagger.half(made, {"train_half": [7]})


def test_train_and_export_end_to_end(tmp_path):
    torch = pytest.importorskip("torch")
    pytest.importorskip("onnxruntime")
    pytest.importorskip("onnx")
    import train_tagger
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

    data = tmp_path / "data"
    data.mkdir()
    wrong = ROW | {"level": "harmful", "spans": [{"side": "translation", "start": 0, "end": 4, "level": "harmful"}]}
    for name in ("train", "check"):
        long = ROW | {"source": ROW["source"] + (" Take 5 mg" * 60), "translation": ROW["translation"] + (" Uống 5 mg" * 60)}
        made = [r | {"id": f"hyq4:{n}"} for n, r in enumerate([ROW] * 5 + [long] + [wrong] * 2)]
        (data / f"{name}.jsonl").write_text("".join(json.dumps(r) + "\n" for r in made), encoding="utf-8")
    train_tagger.main([str(data), str(tmp_path / "out"), "--model", str(tiny), "--epochs", "1", "--batch", "4", "--device", "cpu"])
    report = json.loads((tmp_path / "out/export.json").read_text())
    assert report["float32"]["max_probability_difference"] < 1e-4
    assert (tmp_path / "out/model.int8.onnx").stat().st_size > 0
    for name in ("check_scores.jsonl", "check_scores_int8.jsonl"):
        assert len((tmp_path / "out" / name).read_text().splitlines()) == 8
