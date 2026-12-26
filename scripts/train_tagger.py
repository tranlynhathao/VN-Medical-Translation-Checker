"""Train the error finder and export it.

    python scripts/train_tagger.py DATA OUT --arm real|planted --seed 0 [--picked PICKED.json [--half]] [--export] [--steps 200] [--model FOLDER]

DATA holds train.jsonl and check.jsonl from prepare_tagger_data.py. The best epoch is the one that,
with the rules, catches most harmful checking pairs while flagging at most 15% of the correct ones,
the two directions counted apart and averaged. Threshold and epoch are decided on the pairs of the
translator the sealed set was made with (both its quantisations); the same threshold on each
translator and on all of them is reported and decides nothing.

Nothing is learned unless both directions can be measured: enough harmful deciding pairs, and rules
that alone leave the model room. The kept weights are stored in 16 bits when that moves no checking
score by more than 0.001; lock.json names each kept file by its SHA-256, with the thresholds.
"""

import argparse
import hashlib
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
SYSTEMS = ("hyq4", "hyiq3", "opus", "qwen4b")
MIN_HARMFUL, ALLOWED, FP16_DRIFT = 30, 0.15, 0.001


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


def not_ready(check: list[dict], min_harmful: int = MIN_HARMFUL) -> list[str]:
    """Why the checking pairs cannot decide anything; nothing when they can."""
    problems = []
    for lang in ("en", "vi"):
        own = [r for r in check if r["lang"] == lang and r["id"].split(":", 1)[0] in DECIDING]
        harmful = sum(r["level"] == "harmful" for r in own)
        correct = [r["rules"] for r in own if r["level"] == "correct"]
        if harmful < min_harmful:
            problems.append(f"{lang}: {harmful} harmful deciding pairs, {min_harmful} needed")
        if not correct:
            problems.append(f"{lang}: no correct deciding pair")
        elif sum(correct) > int(ALLOWED * len(correct)):
            problems.append(f"{lang}: the rules alone flag {sum(correct)} of {len(correct)} correct pairs")
    return problems


def mean_caught(got: dict) -> float:
    """What an epoch is chosen by: both directions, or nothing."""
    missing = [lang for lang in ("en", "vi") if got[lang].get("caught") is None]
    if missing:
        raise SystemExit(f"no share of harmful pairs caught for {missing}; an epoch is not chosen on one direction")
    return (got["en"]["caught"] + got["vi"]["caught"]) / 2


def drawn(rows: list[dict], sentences: list, excluded: dict) -> list[dict]:
    """The rows of exactly these sentences, one per translator, less the recorded exclusions."""
    want = {f"{system}:{n}" for n in sentences for system in SYSTEMS}
    out = [r for r in rows if r["id"] in want]
    have = {r["id"] for r in out}
    lost = sorted(want - have - set(excluded))
    if lost or len(have) != len(out) or not out:
        raise SystemExit(f"{len(want)} pairs drawn, {len(out)} rows, {len(lost)} missing with no recorded reason: {lost[:10]}")
    return out


def advance(scaler, optimizer, schedule) -> None:
    """One update. The schedule waits when the scaler threw the update away."""
    before = scaler.get_scale()
    scaler.step(optimizer)
    scaler.update()
    if scaler.get_scale() >= before:
        schedule.step()


def digest(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def write_lock(out: Path, lock: dict) -> None:
    """lock.json: the thresholds, and the SHA-256 of each kept file that is there by now."""
    kept = ("best.pt", "tokenizer.json", "model.int8.onnx", "planted.jsonl", "history.json", "check_scores.jsonl")
    lock = lock | {"sha256": {name: digest(out / name) for name in kept if (out / name).exists()}}
    (out / "lock.json").write_text(json.dumps(lock, indent=1) + "\n")


def keep_small(model, state: dict, check_items: list[dict], pad: int, device: str, out: Path) -> dict:
    """Write best.pt in 16 bits if the checking scores stay put, else in 32 bits."""
    model.load_state_dict(state)
    full = scores(model, check_items, pad, device)
    half = {k: v.half() if v.is_floating_point() else v for k, v in state.items()}
    model.load_state_dict(half)
    drift = max(abs(a - b) for a, b in zip(full, scores(model, check_items, pad, device), strict=True))
    torch.save(half if drift <= FP16_DRIFT else state, out / "best.pt")
    model.load_state_dict(state)
    return {"weights": "float16" if drift <= FP16_DRIFT else "float32", "largest_score_change_in_float16": drift}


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
    ap.add_argument("--picked", type=Path, help="picked.json: require exactly the pairs of its drawn sentences")
    ap.add_argument("--half", action="store_true", help="learn only from the sentences of train_half")
    ap.add_argument("--export", action="store_true", help="also write the 8-bit ONNX file that would ship")
    ap.add_argument("--min-harmful", type=int, default=MIN_HARMFUL, help="smoke tests only")
    ap.add_argument("--steps", type=int, help="timing or smoke test: stop each epoch after this many steps")
    ap.add_argument("--model", type=Path, help="a local folder in place of the pinned model")
    ap.add_argument("--device", default="cuda" if torch.cuda.is_available() else "cpu")
    args = ap.parse_args(argv)
    if args.half and not args.picked:
        ap.error("--half needs --picked")

    check = load(args.data / "check.jsonl")
    if problems := not_ready(check, args.min_harmful):
        raise SystemExit("not trained: " + "; ".join(problems))
    learned = load(args.data / "train.jsonl")
    if args.picked:
        picked = json.loads(args.picked.read_text(encoding="utf-8"))
        excluded = json.loads((args.data / "left_out.json").read_text(encoding="utf-8"))
        learned = drawn(learned, picked["train_half"] + ([] if args.half else picked["train_rest"]), excluded)

    torch.manual_seed(args.seed)
    rng = random.Random(args.seed)
    pin = json.loads((ROOT / "scripts/errfind_pins.json").read_text())["tagger"]
    source, at = (str(args.model), {}) if args.model else (pin["repo"], {"revision": pin["revision"]})
    tokenizer = AutoTokenizer.from_pretrained(source, **at)
    model = tagger.build(source, **at).to(args.device)
    made = tagger.training_rows(learned, args.arm, args.seed)
    args.out.mkdir(parents=True, exist_ok=True)
    planted = [
        {"id": r["id"], "kind": r["origin"].split(":", 1)[1], "translation": r["translation"], "spans": r["spans"]} for r in made if r["origin"] != "real"
    ]
    (args.out / "planted.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in planted), encoding="utf-8")
    train = [tagger.encode(tokenizer, r) for r in made]
    check_items = [tagger.encode(tokenizer, r) for r in check]
    pad = tokenizer.pad_token_id

    total = math.ceil(len(train) / args.batch) * args.epochs
    warmup = max(1, total // 10)
    optimizer = torch.optim.AdamW(model.parameters(), lr=args.lr, weight_decay=0.01)
    schedule = torch.optim.lr_scheduler.LambdaLR(optimizer, lambda s: min((s + 1) / warmup, max(0.0, (total - s) / max(1, total - warmup))))
    scaler = torch.amp.GradScaler(enabled=args.device == "cuda")
    loss_of = torch.nn.functional.cross_entropy
    history, best = [], None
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
            advance(scaler, optimizer, schedule)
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
        mean = mean_caught(got)  # fails only where a direction cannot be measured; nought is a result
        if best is None or mean > best:
            best, chosen = mean, got
            torch.save(model.state_dict(), args.out / "best.pt")
            tokenizer.save_pretrained(args.out)
            per_pair(args.out / "check_scores.jsonl", check, raw)
    state = torch.load(args.out / "best.pt", map_location=args.device, weights_only=True)
    lock = {"arm": args.arm, "seed": args.seed, "half": args.half, "thresholds": {lang: chosen[lang]["threshold"] for lang in chosen}}
    lock |= keep_small(model, state, check_items, pad, args.device, args.out)
    # Written before the export, so that a failure there does not lose what the run has already decided.
    write_lock(args.out, lock)
    if args.export:
        report = tagger.export(model.to("cpu"), args.out, check_items[0], max(check_items, key=lambda i: len(i["input_ids"])))
        (args.out / "export.json").write_text(json.dumps(report, indent=1) + "\n")
        print(json.dumps(report))
        # The shipped file answers a little differently, so its threshold is read from its own scores.
        small = tagger.onnx_scores(args.out / "model.int8.onnx", check_items)
        per_pair(args.out / "check_scores_int8.jsonl", check, small)
        measured = measure(check, small)
        (args.out / "check_int8.json").write_text(json.dumps(measured, indent=1) + "\n")
        write_lock(args.out, lock | {"int8_thresholds": {lang: measured[lang]["threshold"] for lang in measured}})


if __name__ == "__main__":
    main()
