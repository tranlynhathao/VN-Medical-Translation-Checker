"""Train the error finder and export it.

    python scripts/train_tagger.py DATA OUT --arm real|planted --seed 0 [--steps 200] [--model FOLDER]

DATA holds train.jsonl and check.jsonl from prepare_tagger_data.py. The best epoch is the one that,
with the rules, catches most harmful checking pairs while flagging at most 15% of the correct ones,
the two directions counted apart and averaged. Threshold and epoch are decided on the pairs of the
translator the sealed set was made with (both its quantisations); the same threshold on each
translator and on all of them is reported and decides nothing.
"""

import argparse
import json
import math
import random
import time
from pathlib import Path

import torch
from transformers import AutoTokenizer

from medmt import tagger

ROOT = Path(__file__).resolve().parents[1]
DECIDING = ("hyq4", "hyiq3")


def load(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.open(encoding="utf-8")]


def scores(model, items: list[dict], pad: int, device: str, size: int = 32) -> list[float]:
    model.eval()
    out = []
    with torch.no_grad():
        for at in range(0, len(items), size):
            ids, mask, _, _ = tagger.batch(items[at : at + size], pad)
            out += model(ids.to(device), mask.to(device))[1].float().softmax(-1)[:, 2].tolist()
    return out


def measure(rows: list[dict], got: list[float]) -> dict:
    out = {}
    for lang in ("en", "vi"):
        own = [(r, s) for r, s in zip(rows, got, strict=True) if r["lang"] == lang]
        by_system = {}
        for row, score in own:
            by_system.setdefault(row["id"].split(":", 1)[0], []).append((row, score))
        deciding = [pair for name in DECIDING for pair in by_system.get(name, [])]
        cut = tagger.threshold([r for r, _ in deciding], [s for _, s in deciding]) if deciding else None
        out[lang] = {"threshold": cut}
        if cut is not None:

            def at(pairs, cut=cut):
                return tagger.judged([r for r, _ in pairs], [s for _, s in pairs], cut)

            out[lang] |= at(deciding) | {"all_systems": at(own), "by_system": {name: at(pairs) for name, pairs in sorted(by_system.items())}}
    return out


def mean_caught(got: dict) -> float:
    """What an epoch is chosen by."""
    caught = [v["caught"] for v in got.values() if v.get("caught") is not None]
    return sum(caught) / len(caught) if caught else 0.0


def half(rows: list[dict], picked: dict) -> list[dict]:
    """The rows made from the sentences of train_half, whatever type their ids have in either file."""
    kept = {str(i) for i in picked["train_half"]}
    out = [r for r in rows if r["id"].split(":", 1)[1] in kept]
    if not out:
        raise SystemExit("no training row is from a sentence of train_half")
    return out


def per_pair(path: Path, rows: list[dict], got: list[float]) -> None:
    keys = ("id", "lang", "level", "rules")
    path.write_text("".join(json.dumps({k: r[k] for k in keys} | {"score": s}) + "\n" for r, s in zip(rows, got, strict=True)), encoding="utf-8")


def main(argv=None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("data", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("--arm", choices=["real", "planted"], default="real")
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--epochs", type=int, default=4)
    ap.add_argument("--batch", type=int, default=32)
    ap.add_argument("--lr", type=float, default=3e-5)
    ap.add_argument("--half", type=Path, help="picked.json: learn only from the sentences of its train_half")
    ap.add_argument("--steps", type=int, help="timing or smoke test: stop each epoch after this many steps")
    ap.add_argument("--model", type=Path, help="a local folder in place of the pinned model")
    ap.add_argument("--device", default="cuda" if torch.cuda.is_available() else "cpu")
    args = ap.parse_args(argv)

    torch.manual_seed(args.seed)
    rng = random.Random(args.seed)
    pin = json.loads((ROOT / "scripts/errfind_pins.json").read_text())["tagger"]
    source, at = (str(args.model), {}) if args.model else (pin["repo"], {"revision": pin["revision"]})
    tokenizer = AutoTokenizer.from_pretrained(source, **at)
    model = tagger.build(source, **at).to(args.device)
    learned = load(args.data / "train.jsonl")
    if args.half:
        learned = half(learned, json.loads(args.half.read_text(encoding="utf-8")))
    train = [tagger.encode(tokenizer, r) for r in tagger.training_rows(learned, args.arm, args.seed)]
    check = load(args.data / "check.jsonl")
    check_items = [tagger.encode(tokenizer, r) for r in check]
    pad = tokenizer.pad_token_id

    total = math.ceil(len(train) / args.batch) * args.epochs
    warmup = max(1, total // 10)
    optimizer = torch.optim.AdamW(model.parameters(), lr=args.lr, weight_decay=0.01)
    schedule = torch.optim.lr_scheduler.LambdaLR(optimizer, lambda s: min((s + 1) / warmup, max(0.0, (total - s) / max(1, total - warmup))))
    scaler = torch.amp.GradScaler(enabled=args.device == "cuda")
    loss_of = torch.nn.functional.cross_entropy
    args.out.mkdir(parents=True, exist_ok=True)
    history, best = [], -1.0
    for epoch in range(args.epochs):
        rng.shuffle(train)
        model.train()
        began, losses = time.time(), []
        for step, at_ in enumerate(range(0, len(train), args.batch)):
            if args.steps and step >= args.steps:
                break
            ids, mask, tags, levels = (x.to(args.device) for x in tagger.batch(train[at_ : at_ + args.batch], pad))
            with torch.autocast(args.device, enabled=args.device == "cuda"):
                token, pair = model(ids, mask)
                loss = loss_of(token.flatten(0, 1), tags.flatten(), ignore_index=-100) + loss_of(pair, levels)
            scaler.scale(loss).backward()
            scaler.unscale_(optimizer)
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            scaler.step(optimizer)
            scaler.update()
            schedule.step()
            optimizer.zero_grad(set_to_none=True)
            losses.append(loss.item())
            if not math.isfinite(losses[-1]):
                raise FloatingPointError(f"loss is {losses[-1]} at epoch {epoch}, step {step}")
        seconds = (time.time() - began) / len(losses)
        raw = scores(model, check_items, pad, args.device)
        got = measure(check, raw)
        history.append({"epoch": epoch, "loss": sum(losses) / len(losses), "steps": len(losses), "step_seconds": seconds, "check": got})
        print(json.dumps(history[-1]))
        (args.out / "history.json").write_text(json.dumps({"arm": args.arm, "seed": args.seed, "train_rows": len(train), "epochs": history}, indent=1) + "\n")
        mean = mean_caught(got)
        if mean > best:
            best = mean
            torch.save(model.state_dict(), args.out / "best.pt")
            tokenizer.save_pretrained(args.out)
            per_pair(args.out / "check_scores.jsonl", check, raw)
    if args.seed != 0:  # the card fixes seed 0 as the model that is graded and shipped
        return
    model.load_state_dict(torch.load(args.out / "best.pt", map_location=args.device, weights_only=True))
    report = tagger.export(model.to("cpu"), args.out, check_items[0], max(check_items, key=lambda i: len(i["input_ids"])))
    (args.out / "export.json").write_text(json.dumps(report, indent=1) + "\n")
    print(json.dumps(report))
    # The shipped file answers a little differently, so its threshold is read from its own scores.
    small = tagger.onnx_scores(args.out / "model.int8.onnx", check_items)
    per_pair(args.out / "check_scores_int8.jsonl", check, small)
    (args.out / "check_int8.json").write_text(json.dumps(measure(check, small), indent=1) + "\n")


if __name__ == "__main__":
    main()
