"""Fine-tune envit5 on the clean MedEV training split, both directions in one model.

The same file runs a few steps on a CPU and the full run on a GPU. It saves `last/` (weights,
optimiser, step) so a lost session resumes, and `best/` by chrF on the stop set.
"""

import argparse
import json
import math
import random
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


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", type=Path, required=True)
    ap.add_argument("--data", type=Path, required=True, help="folder with train.jsonl and dev-stop.jsonl")
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--steps", type=int, default=0, help="0 means one pass over the training set")
    ap.add_argument("--batch", type=int, default=32)
    ap.add_argument("--accumulate", type=int, default=1)
    ap.add_argument("--lr", type=float, default=5e-5)
    ap.add_argument("--max-length", type=int, default=256)
    ap.add_argument("--eval-every", type=int, default=1000)
    ap.add_argument("--eval-pairs", type=int, default=1000)
    ap.add_argument("--train-pairs", type=int, default=0, help="0 means all")
    ap.add_argument("--seed", type=int, default=0)
    args = ap.parse_args()

    import torch
    from sacrebleu.metrics import CHRF
    from transformers import AutoModelForSeq2SeqLM

    from medmt.tokenizer import load_tokenizer

    torch.manual_seed(args.seed)
    device = "cuda" if torch.cuda.is_available() else "cpu"
    last, best = args.out / "last", args.out / "best"
    args.out.mkdir(parents=True, exist_ok=True)

    rows = read(args.data / "train.jsonl")
    if args.train_pairs:
        rows = random.Random(args.seed).sample(rows, args.train_pairs)
    data = examples(rows)
    stop = read(args.data / "dev-stop.jsonl")[: args.eval_pairs]

    source_dir = last if (last / "state.pt").exists() else args.model
    tok = load_tokenizer(args.model)
    model = AutoModelForSeq2SeqLM.from_pretrained(source_dir).to(device)
    optimiser = torch.optim.AdamW(model.parameters(), lr=args.lr, weight_decay=0.01)
    plan = batches([len(s) + len(t) for s, t in data], args.batch, args.seed)
    total = args.steps or math.ceil(len(plan) / args.accumulate)
    state = {"step": 0, "best": None}
    if (last / "state.pt").exists():
        saved = torch.load(last / "state.pt", map_location=device, weights_only=True)
        optimiser.load_state_dict(saved["optimiser"])
        state = {"step": saved["step"], "best": saved["best"]}

    def log(entry: dict) -> None:
        print(json.dumps(entry), flush=True)
        with (args.out / "log.jsonl").open("a") as fh:
            fh.write(json.dumps(entry) + "\n")

    def evaluate() -> float:
        model.eval()
        scores = []
        with torch.inference_mode():
            for src, tgt in DIRECTIONS:
                texts = [f"{src}: {r[src]}" for r in stop]
                hyps = []
                for i in range(0, len(texts), args.batch):
                    enc = tok(texts[i : i + args.batch], return_tensors="pt", padding=True, truncation=True, max_length=args.max_length).to(device)
                    gen = model.generate(**enc, num_beams=1, do_sample=False, max_new_tokens=args.max_length)
                    hyps += [h.removeprefix(f"{tgt}:").strip() for h in tok.batch_decode(gen, skip_special_tokens=True)]
                scores.append(CHRF().corpus_score(hyps, [[r[tgt] for r in stop]]).score)
        model.train()
        return sum(scores) / len(scores)

    def checkpoint(score: float) -> None:
        if state["best"] is None or score > state["best"]:
            state["best"] = score
            model.save_pretrained(best)
            tok.save_pretrained(best)
        model.save_pretrained(last)
        tok.save_pretrained(last)
        # Written last and renamed into place: a half-written state is never resumed from.
        torch.save({"optimiser": optimiser.state_dict(), "step": state["step"], "best": state["best"]}, last / "state.tmp")
        (last / "state.tmp").rename(last / "state.pt")

    if state["step"] == 0:
        score = evaluate()
        state["best"] = score
        log({"step": 0, "chrf": round(score, 2)})

    model.train()
    autocast = torch.autocast(device_type=device, dtype=torch.bfloat16, enabled=device == "cuda")
    started, seen = time.time(), 0
    while state["step"] < total:
        step = state["step"]
        for group in optimiser.param_groups:
            group["lr"] = args.lr * rate(step, total, min(500, total // 10))
        optimiser.zero_grad(set_to_none=True)
        losses = []
        for micro in range(args.accumulate):
            # The batch is a function of the step, so a resumed run continues the same sequence.
            index = plan[(step * args.accumulate + micro) % len(plan)]
            enc = tok([data[i][0] for i in index], return_tensors="pt", padding=True, truncation=True, max_length=args.max_length)
            labels = tok(text_target=[data[i][1] for i in index], return_tensors="pt", padding=True, truncation=True, max_length=args.max_length).input_ids
            labels[labels == tok.pad_token_id] = -100
            with autocast:
                loss = model(input_ids=enc.input_ids.to(device), attention_mask=enc.attention_mask.to(device), labels=labels.to(device)).loss
            (loss / args.accumulate).backward()
            losses.append(loss.item())
            seen += len(index)
        norm = torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
        optimiser.step()
        state["step"] += 1
        if not math.isfinite(sum(losses)):
            raise SystemExit(f"loss is not finite at step {state['step']}")
        if state["step"] % 50 == 0 or total <= 20:
            log(
                {
                    "step": state["step"],
                    "loss": round(sum(losses) / len(losses), 4),
                    "grad_norm": round(float(norm), 3),
                    "examples_per_second": round(seen / (time.time() - started), 2),
                }
            )
        if state["step"] % args.eval_every == 0 or state["step"] == total:
            score = evaluate()
            log({"step": state["step"], "chrf": round(score, 2)})
            checkpoint(score)


if __name__ == "__main__":
    main()
