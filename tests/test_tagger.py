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
        (data / f"{name}.jsonl").write_text("".join(json.dumps(r) + "\n" for r in [ROW] * 5 + [long] + [wrong] * 2), encoding="utf-8")
    train_tagger.main([str(data), str(tmp_path / "out"), "--model", str(tiny), "--epochs", "1", "--batch", "4", "--device", "cpu"])
    report = json.loads((tmp_path / "out/export.json").read_text())
    assert report["float32"]["max_probability_difference"] < 1e-4
    assert (tmp_path / "out/model.int8.onnx").stat().st_size > 0
