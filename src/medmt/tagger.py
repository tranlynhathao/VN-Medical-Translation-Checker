"""The error finder: a small encoder that reads a sentence and its translation together, marks the
tokens of either side that are wrong, and grades the pair.

Torch and transformers are imported only where they are needed.
"""

import difflib
import math
import random
import re

from medmt.errors import LEVELS
from medmt.inject import plant

MAX_TOKENS = 256
KINDS = ("number", "unit", "negation", "drug", "frequency", "route", "form", "opposite", "disease")


def encode(tokenizer, row: dict) -> dict:
    """Ids of (source, translation), and for each token the worst level of the spans it touches."""
    enc = tokenizer(row["source"], row["translation"], truncation=True, max_length=MAX_TOKENS, return_offsets_mapping=True)
    tags = []
    for side, (start, end) in zip(enc.sequence_ids(), enc["offset_mapping"], strict=True):
        if side is None or start == end:
            tags.append(-100)
            continue
        name = ("source", "translation")[side]
        hit = [LEVELS.index(s["level"]) for s in row["spans"] if s["side"] == name and s["start"] < end and start < s["end"]]
        tags.append(max(hit, default=0))
    return {"input_ids": enc["input_ids"], "tags": tags, "level": LEVELS.index(row["level"])}


def changed(before: str, after: str) -> tuple[int, int]:
    """The words of `after` that differ from `before`; after a removal, the word that follows it."""
    a, b = re.findall(r"\S+|\s+", before), re.findall(r"\S+|\s+", after)
    moved = [op for op in difflib.SequenceMatcher(a=a, b=b, autojunk=False).get_opcodes() if op[0] != "equal"]
    first, last = moved[0][3], moved[-1][4]
    while first < len(b) - 1 and (last <= first or b[first].isspace()):
        first, last = first + 1, max(last, first + 2)
    start = len("".join(b[:first]))
    return start, start + len("".join(b[first:last]).rstrip())


def injected(rows: list[dict], how_many: int, seed: int) -> list[dict]:
    """Rows judged correct, each with one planted mistake. The kinds take turns."""
    rng = random.Random(seed)
    clean = [r for r in rows if r["level"] == "correct"]
    rng.shuffle(clean)
    out = []
    for n, row in enumerate(clean):
        if len(out) >= how_many:
            break
        target = "en" if row["lang"] == "vi" else "vi"
        for kind in KINDS[n % len(KINDS) :] + KINDS[: n % len(KINDS)]:
            damaged = plant(kind, row["source"], row["translation"], target, rng)
            if damaged is None or damaged == row["translation"]:
                continue
            start, end = changed(row["translation"], damaged)
            out.append(row | {"translation": damaged, "level": "harmful", "origin": f"planted:{kind}",
                              "spans": [{"side": "translation", "start": start, "end": end, "level": "harmful"}]})  # fmt: skip
            break
    return out


def training_rows(rows: list[dict], arm: str, seed: int) -> list[dict]:
    """ "real": the labelled rows plus planted ones, never more than half of the whole.
    "planted": the same size, and the only mistakes are planted ones."""
    rows = [{"origin": "real"} | r for r in rows]
    wrong = sum(r["level"] != "correct" for r in rows)
    if arm == "real":
        return rows + injected(rows, len(rows) - wrong, seed)
    right = [r for r in rows if r["level"] == "correct"]
    extra = injected(rows, len(right), seed)
    return right + extra


def threshold(rows: list[dict], scores: list[float], allowed: float = 0.15):
    """The lowest score of "harmful" at which the rules and the model together still flag at most
    `allowed` of the correct rows; None when the rules alone flag more."""
    correct = [(r["rules"], s) for r, s in zip(rows, scores, strict=True) if r["level"] == "correct"]
    room = int(allowed * len(correct)) - sum(rules for rules, _ in correct)
    if room < 0:
        return None
    others = sorted((s for rules, s in correct if not rules), reverse=True)
    return 0.0 if room >= len(others) else math.nextafter(others[room], math.inf)


def judged(rows: list[dict], scores: list[float], cut: float) -> dict:
    """Shares of harmful rows caught and of correct rows flagged, rules and model together."""
    out = {}
    for name, level in (("caught", "harmful"), ("false_alarms", "correct")):
        flags = [r["rules"] or s >= cut for r, s in zip(rows, scores, strict=True) if r["level"] == level]
        out[name] = sum(flags) / len(flags) if flags else None
        out[level] = len(flags)
    return out


def build(source, **pin):
    """The encoder with two heads: a level for each token and one for the pair."""
    import torch
    from transformers import AutoModel

    class Finder(torch.nn.Module):
        def __init__(self):
            super().__init__()
            self.encoder = AutoModel.from_pretrained(source, attn_implementation="eager", dtype=torch.float32, **pin)
            size = self.encoder.config.hidden_size
            self.token = torch.nn.Linear(size, len(LEVELS))
            self.pair = torch.nn.Linear(size, len(LEVELS))

        def forward(self, input_ids, attention_mask):
            hidden = self.encoder(input_ids=input_ids, attention_mask=attention_mask).last_hidden_state
            return self.token(hidden), self.pair(hidden[:, 0])

    return Finder()


def batch(items: list[dict], pad: int):
    import torch

    width = max(len(i["input_ids"]) for i in items)
    ids = torch.tensor([i["input_ids"] + [pad] * (width - len(i["input_ids"])) for i in items])
    mask = torch.tensor([[1] * len(i["input_ids"]) + [0] * (width - len(i["input_ids"])) for i in items])
    tags = torch.tensor([i["tags"] + [-100] * (width - len(i["tags"])) for i in items])
    return ids, mask, tags, torch.tensor([i["level"] for i in items])


def onnx_scores(path, items: list[dict]) -> list[float]:
    """The share the exported model gives "harmful", one pair at a time as the page would ask."""
    import numpy as np
    import onnxruntime as ort

    session = ort.InferenceSession(str(path), providers=["CPUExecutionProvider"])
    out = []
    for item in items:
        ids = np.array([item["input_ids"]])
        logits = session.run(["pair"], {"input_ids": ids, "attention_mask": np.ones_like(ids)})[0][0]
        shares = np.exp(logits - logits.max())
        out.append(float(shares[LEVELS.index("harmful")] / shares.sum()))
    return out


def compress(full, small) -> None:
    """The word table in 8 bits and every matrix product on 8-bit weights, its activations left in float.
    Dynamic quantization of the whole network broke the error finder: its answers were near chance."""
    import tempfile
    from pathlib import Path

    import onnx
    from onnxruntime.quantization import QuantType, quantize_dynamic
    from onnxruntime.quantization.matmul_nbits_quantizer import DefaultWeightOnlyQuantConfig, MatMulNBitsQuantizer

    with tempfile.TemporaryDirectory(dir=Path(small).parent) as folder:
        table = Path(folder) / "table.onnx"
        quantize_dynamic(str(full), str(table), weight_type=QuantType.QInt8, op_types_to_quantize=["Gather"])
        config = DefaultWeightOnlyQuantConfig(block_size=32, is_symmetric=False, bits=8, accuracy_level=4)
        products = MatMulNBitsQuantizer(onnx.load(str(table)), algo_config=config)
        products.process()
        products.model.save_model_to_file(str(small), use_external_data_format=False)


def export(model, out, sample: dict, other: dict) -> dict:
    """ONNX with 8-bit weights (see compress), traced on `sample` and compared with the float model on `other`, which
    should be of another length: says how large each file is and how far its answers are."""
    import numpy as np
    import onnxruntime as ort
    import torch

    model.eval()
    ids = torch.tensor([sample["input_ids"]])
    mask = torch.ones_like(ids)
    full, small = out / "model.full.onnx", out / "model.int8.onnx"
    axes = {n: {0: "batch", 1: "length"} for n in ("input_ids", "attention_mask", "tokens")} | {"pair": {0: "batch"}}
    torch.onnx.export(model, (ids, mask), str(full), dynamo=False, opset_version=17,
                      input_names=["input_ids", "attention_mask"], output_names=["tokens", "pair"], dynamic_axes=axes)  # fmt: skip
    compress(full, small)
    with torch.no_grad():
        longer = torch.tensor([other["input_ids"]])
        want = model(longer, torch.ones_like(longer))[1].softmax(-1).numpy()
    feed = {"input_ids": longer.numpy(), "attention_mask": np.ones_like(longer.numpy())}
    report = {}
    for name, path in (("float32", full), ("int8", small)):
        got = ort.InferenceSession(str(path), providers=["CPUExecutionProvider"]).run(["pair"], feed)[0]
        shares = np.exp(got) / np.exp(got).sum(-1, keepdims=True)
        report[name] = {"megabytes": round(path.stat().st_size / 1e6, 1), "max_probability_difference": float(np.abs(shares - want).max())}
    return report
