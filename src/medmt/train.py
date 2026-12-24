"""Fine-tune envit5 on the clean MedEV training split, both directions in one model.

The same file runs a few steps on a CPU and the full run on a GPU. `last/` (weights, optimiser,
step) lets a lost session resume and `best/` is the best by chrF on the stop set, step 0 included.
Each folder is written beside its old copy and renamed whole. A run resumes only with the settings
and data files it started with.
"""

import argparse
import hashlib
import json
import math
import random
import shutil
import time
from pathlib import Path

DIRECTIONS = (("en", "vi"), ("vi", "en"))


def examples(rows) -> list[tuple[str, str]]:
    """envit5 reads "en: text" and writes "vi: text", and the other way round."""
    return [(f"{s}: {r[s]}", f"{t}: {r[t]}") for r in rows for s, t in DIRECTIONS]


def batches(sizes: list[int], batch: int, seed: int, pool: int = 50):
    """Index batches of similar length, in random order, so little time goes into padding."""
    rng = random.Random(seed)
    order = list(range(len(sizes)))
    rng.shuffle(order)
    out = []
    for start in range(0, len(order), batch * pool):
        chunk = sorted(order[start : start + batch * pool], key=sizes.__getitem__)
        out += [chunk[i : i + batch] for i in range(0, len(chunk), batch)]
    rng.shuffle(out)
    return out


def rate(step: int, total: int, warmup: int) -> float:
    """Linear warm-up, then linear decay to zero."""
    if step < warmup:
        return (step + 1) / max(1, warmup)
    return max(0.0, (total - step) / max(1, total - warmup))


def read(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.open(encoding="utf-8")]


SETTINGS = ("steps", "batch", "accumulate", "lr", "max_length", "eval_every", "eval_pairs", "train_pairs", "seed")


def signature(args) -> dict:
    """What a resumed run must share with the run that wrote the state."""
    files = {n: hashlib.sha256((args.data / n).read_bytes()).hexdigest() for n in ("train.jsonl", "dev-stop.jsonl")}
    return {k: getattr(args, k) for k in SETTINGS} | files


def replace_dir(target: Path, write) -> None:
    """Fill a new folder, then rename it over the old one, so the folder is never half written."""
    new, old = target.with_name(target.name + ".new"), target.with_name(target.name + ".old")
    for leftover in (new, old) if target.exists() else (new,):
        shutil.rmtree(leftover, ignore_errors=True)
    new.mkdir(parents=True)
    write(new)
    if target.exists():
        target.rename(old)
    new.rename(target)
    shutil.rmtree(old, ignore_errors=True)


def saved_dir(target: Path) -> Path | None:
    """The complete copy of a folder written by replace_dir, or None."""
    old = target.with_name(target.name + ".old")
    return target if target.exists() else old if old.exists() else None


def within(lengths: list[tuple[int, int]], limit: int) -> list[int]:
    """Indices of pairs whose two sides both fit. Longer ones are left out, never cut short."""
    return [i for i, (a, b) in enumerate(lengths) if a <= limit and b <= limit]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", type=Path, required=True)
    ap.add_argument("--data", type=Path, required=True, help="folder with train.jsonl and dev-stop.jsonl")
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--steps", type=int, default=0, help="0 means one pass over the training set")
    ap.add_argument("--batch", type=int, default=32)
    ap.add_argument("--accumulate", type=int, default=1)
    ap.add_argument("--lr", type=float, default=5e-5)
    ap.add_argument("--max-length", type=int, default=512, help="same limit as the translation scripts")
    ap.add_argument("--eval-every", type=int, default=2000)
    ap.add_argument("--eval-pairs", type=int, default=1000)
    ap.add_argument("--train-pairs", type=int, default=0, help="0 means all")
    ap.add_argument("--seed", type=int, default=0)
    args = ap.parse_args()

    import torch
    from sacrebleu.metrics import CHRF
    from transformers import AutoModelForSeq2SeqLM

    from .tokenizer import load_tokenizer

    torch.manual_seed(args.seed)
    device = "cuda" if torch.cuda.is_available() else "cpu"
    # bf16 needs hardware support (Ampere and later). Older cards use fp16 with a loss scaler.
    bf16 = device == "cuda" and torch.cuda.get_device_capability()[0] >= 8
    precision = torch.bfloat16 if bf16 else torch.float16
    autocast = torch.autocast(device_type=device, dtype=precision, enabled=device == "cuda")
    scaler = torch.amp.GradScaler(device, enabled=device == "cuda" and not bf16)
    last, best = args.out / "last", args.out / "best"
    args.out.mkdir(parents=True, exist_ok=True)

    def log(entry: dict) -> None:
        print(json.dumps(entry), flush=True)
        with (args.out / "log.jsonl").open("a") as fh:
            fh.write(json.dumps(entry) + "\n")

    same = signature(args)
    resume = saved_dir(last)
    state = {"step": 0, "best": None}
    saved = None
    if resume:
        saved = torch.load(resume / "state.pt", map_location="cpu", weights_only=True)
        changed = sorted(k for k in same if saved["signature"].get(k) != same[k])
        if changed:
            raise SystemExit(f"{args.out} was started with other settings or data: {changed}. Use another --out.")
        state = {"step": saved["step"], "best": saved["best"]}

    tok = load_tokenizer(args.model)
    rows = read(args.data / "train.jsonl")
    if args.train_pairs:
        rows = random.Random(args.seed).sample(rows, args.train_pairs)
    data = examples(rows)
    lengths = []
    for i in range(0, len(data), 1000):
        part = data[i : i + 1000]
        lengths += zip(map(len, tok([s for s, _ in part]).input_ids), map(len, tok(text_target=[t for _, t in part]).input_ids), strict=True)
    keep = within(lengths, args.max_length)
    log({"examples": len(data), "too_long_left_out": len(data) - len(keep)})
    stop = read(args.data / "dev-stop.jsonl")[: args.eval_pairs]

    model = AutoModelForSeq2SeqLM.from_pretrained(resume or args.model, dtype=torch.float32).to(device)
    optimiser = torch.optim.AdamW(model.parameters(), lr=args.lr, weight_decay=0.01)
    if saved:
        optimiser.load_state_dict(saved["optimiser"])
        scaler.load_state_dict(saved["scaler"])
    plan = [[keep[i] for i in b] for b in batches([sum(lengths[i]) for i in keep], args.batch, args.seed)]
    total = args.steps or math.ceil(len(plan) / args.accumulate)

    def evaluate() -> float:
        model.eval()
        scores = []
        with torch.inference_mode(), autocast:
            for src, tgt in DIRECTIONS:
                texts = [f"{src}: {r[src]}" for r in stop]
                order = sorted(range(len(texts)), key=lambda i: len(texts[i]))
                hyps = [""] * len(texts)
                for i in range(0, len(order), args.batch):
                    ids = order[i : i + args.batch]
                    enc = tok([texts[j] for j in ids], return_tensors="pt", padding=True, truncation=True, max_length=args.max_length).to(device)
                    gen = model.generate(**enc, num_beams=1, do_sample=False, max_new_tokens=min(args.max_length, 2 * enc["input_ids"].shape[1] + 20))
                    for j, h in zip(ids, tok.batch_decode(gen, skip_special_tokens=True), strict=True):
                        hyps[j] = h.removeprefix(f"{tgt}:").strip()
                scores.append(CHRF().corpus_score(hyps, [[r[tgt] for r in stop]]).score)
        model.train()
        return sum(scores) / len(scores)

    def write_model(folder: Path) -> None:
        model.save_pretrained(folder)
        tok.save_pretrained(folder)
        # The tokenizer is recognised by this file, so a saved folder must carry it.
        if (args.model / "spiece.model").exists():
            shutil.copy(args.model / "spiece.model", folder)

    def write_state(folder: Path) -> None:
        write_model(folder)
        torch.save(
            {"optimiser": optimiser.state_dict(), "scaler": scaler.state_dict(), "step": state["step"], "best": state["best"], "signature": same},
            folder / "state.pt",
        )

    def checkpoint(train_seconds: float) -> None:
        started = time.time()
        score = evaluate()
        log({"step": state["step"], "chrf": round(score, 2), "train_seconds": round(train_seconds), "eval_seconds": round(time.time() - started)})
        if state["best"] is None or score > state["best"]:
            state["best"] = score
            replace_dir(best, write_model)
        replace_dir(last, write_state)

    if not saved:
        checkpoint(0.0)

    model.train()
    seconds, seen = 0.0, 0
    while state["step"] < total:
        started = time.time()
        step = state["step"]
        for group in optimiser.param_groups:
            group["lr"] = args.lr * rate(step, total, min(500, total // 10))
        optimiser.zero_grad(set_to_none=True)
        losses = []
        for micro in range(args.accumulate):
            # The batch is a function of the step, so a resumed run continues the same sequence.
            index = plan[(step * args.accumulate + micro) % len(plan)]
            enc = tok([data[i][0] for i in index], return_tensors="pt", padding=True)
            labels = tok(text_target=[data[i][1] for i in index], return_tensors="pt", padding=True).input_ids
            labels[labels == tok.pad_token_id] = -100
            with autocast:
                loss = model(input_ids=enc.input_ids.to(device), attention_mask=enc.attention_mask.to(device), labels=labels.to(device)).loss
            if not math.isfinite(loss.item()):
                raise SystemExit(f"loss is not finite at step {step + 1}; weights were not updated")
            scaler.scale(loss / args.accumulate).backward()
            losses.append(loss.item())
            seen += len(index)
        scaler.unscale_(optimiser)
        norm = torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
        # With the fp16 scaler an overflow is expected now and then and the scaler skips that step.
        if not scaler.is_enabled() and not math.isfinite(float(norm)):
            raise SystemExit(f"gradient is not finite at step {step + 1}; weights were not updated")
        scaler.step(optimiser)
        scaler.update()
        state["step"] += 1
        seconds += time.time() - started
        if state["step"] % 50 == 0 or total <= 20:
            log(
                {
                    "step": state["step"],
                    "loss": round(sum(losses) / len(losses), 4),
                    "grad_norm": round(float(norm), 3),
                    "examples_per_second": round(seen / seconds, 2),
                }
            )
        if state["step"] % args.eval_every == 0 or state["step"] == total:
            checkpoint(seconds)


if __name__ == "__main__":
    main()
