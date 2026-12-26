"""Check the training and checking rows before anything is learned from them.

    python scripts/check_data.py DATA SOURCES.jsonl PICKED.json [--extra PICKED_CHECK.json]

DATA holds train.jsonl, check.jsonl, labels.jsonl and left_out.json. PICKED names the drawn
sentences; --extra names the further checking sentences labelled for the deciding translator only.
Writes DATA/ready.json, which make_kaggle.py requires, and fails when any condition does.
"""

import argparse
import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path

import train_tagger

from medmt import tagger

ROOT = Path(__file__).resolve().parents[1]
# Guidance of the health ministry exists as eight files only; see the card for what it may be shared with.
MINISTRY = "Ministry of Health"
ALLOWED_LOST = 0.01


def number(row: dict) -> int:
    return int(row["id"].split(":", 1)[1])


def split_problems(train: list[dict], check: list[dict], sources: dict) -> tuple[list[str], dict]:
    """A source sentence, its id and (but for the ministry files) its document stay on one side."""
    sides = {name: [sources[n] for n in {number(r) for r in rows}] for name, rows in (("train", train), ("check", check))}
    problems, seen = [], {}
    for what, value in (("id", lambda s: s["id"]), ("sentence", lambda s: " ".join(s["text"].lower().split())), ("document", lambda s: s["document"])):
        shared = {value(s) for s in sides["train"]} & {value(s) for s in sides["check"]}
        if what == "document":
            ministry = {s["document"] for s in sides["train"] if s["source"].startswith(MINISTRY)}
            seen["shared_ministry_documents"] = len(shared & ministry)
            shared -= ministry
        seen[f"shared_{what}s"] = len(shared)
        if shared:
            problems.append(f"{len(shared)} {what}s are on both sides")
    wrong = sorted(s["id"] for name, own in sides.items() for s in own if s["part"] != name)
    if wrong:
        problems.append(f"{len(wrong)} sentences sit in a file their part does not name")
    return problems, seen


def drawn_problems(train: list[dict], check: list[dict], picked: dict, extra: dict | None, excluded: dict) -> tuple[list[str], dict]:
    problems, counts = [], {}
    wanted = [("real-full", train, picked["train_half"] + picked["train_rest"]), ("real-half", train, picked["train_half"]), ("dev", check, picked["dev"])]
    for name, rows, sentences in wanted:
        try:
            counts[name] = {"drawn": len(sentences) * len(train_tagger.SYSTEMS), "used": len(train_tagger.drawn(rows, sentences, excluded))}
        except SystemExit as e:
            problems.append(f"{name}: {e}")
    if extra:
        want = {f"{system}:{n}" for n in extra["dev"] for system in train_tagger.DECIDING}
        lost = sorted(want - {r["id"] for r in check} - set(excluded))
        counts["dev-extra"] = {"drawn": len(want), "used": len(want & {r["id"] for r in check})}
        if lost:
            problems.append(f"dev-extra: {len(lost)} pairs missing with no recorded reason: {lost[:10]}")
    return problems, counts


def cut_off(tokenizer, row: dict, limit: int) -> tuple[bool, int, int]:
    """Whether the pair is longer than `limit`, its harmful spans, and those the cut removes whole."""
    enc = tokenizer(row["source"], row["translation"], return_offsets_mapping=True)
    if len(enc["input_ids"]) <= limit:
        return False, sum(s["level"] == "harmful" for s in row["spans"]), 0
    short = tokenizer(row["source"], row["translation"], truncation=True, max_length=limit, return_offsets_mapping=True)
    kept = [
        (("source", "translation")[side], a, b)
        for side, (a, b) in zip(short.sequence_ids(), short["offset_mapping"], strict=True)
        if side is not None and a != b
    ]
    harmful = [s for s in row["spans"] if s["level"] == "harmful"]
    lost = sum(not any(side == s["side"] and a < s["end"] and s["start"] < b for side, a, b in kept) for s in harmful)
    return True, len(harmful), lost


def truncation(tokenizer, sets: dict, limit: int) -> tuple[list[str], dict]:
    """Per set and direction: pairs over the limit, harmful spans, harmful spans lost."""
    out = defaultdict(Counter)
    for name, rows in sets.items():
        for row in rows:
            over, spans, lost = cut_off(tokenizer, row, limit)
            out[f"{name} {row['lang']}"].update(pairs=1, over=int(over), harmful_spans=spans, lost=lost)
    out = {name: dict(c) for name, c in sorted(out.items())}
    problems = [
        f"{name}: {c['lost']} of {c['harmful_spans']} harmful spans are cut off" for name, c in out.items() if c["lost"] > ALLOWED_LOST * c["harmful_spans"]
    ]
    return problems, out


def main(argv=None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("data", type=Path)
    ap.add_argument("sources", type=Path)
    ap.add_argument("picked", type=Path)
    ap.add_argument("--extra", type=Path)
    args = ap.parse_args(argv)
    from transformers import AutoTokenizer

    train, check = train_tagger.load(args.data / "train.jsonl"), train_tagger.load(args.data / "check.jsonl")
    sources = {r["id"]: r for r in train_tagger.load(args.sources)}
    picked = json.loads(args.picked.read_text(encoding="utf-8"))
    extra = json.loads(args.extra.read_text(encoding="utf-8")) if args.extra else None
    excluded = json.loads((args.data / "left_out.json").read_text(encoding="utf-8"))

    problems = train_tagger.not_ready(check)
    split, shared = split_problems(train, check, sources)
    short, counts = drawn_problems(train, check, picked, extra, excluded)
    problems += split + short
    pin = json.loads((ROOT / "scripts/errfind_pins.json").read_text())["tagger"]
    tokenizer = AutoTokenizer.from_pretrained(pin["repo"], revision=pin["revision"])
    sets = {"train": [{"origin": "real"} | r for r in train], "check": check}
    for seed in (0, 1, 2):  # the planted copies differ by seed and by the half that is learned from
        for name, rows in (("full", train), ("half", [r for r in train if number(r) in set(picked["train_half"])])):
            sets[f"planted-{name}-{seed}"] = [r for r in tagger.training_rows(rows, "real", seed) if r["origin"] != "real"]
    cut, lengths = truncation(tokenizer, sets, tagger.MAX_TOKENS)
    problems += cut

    files = {name: args.data / name for name in ("train.jsonl", "check.jsonl", "labels.jsonl", "left_out.json")} | {"picked.json": args.picked}
    deciding = Counter(f"{r['lang']}:{r['level']}" for r in check if r["id"].split(":", 1)[0] in train_tagger.DECIDING)
    rules = {lang: [sum(r["rules"] for r in own), len(own)] for lang in ("en", "vi")
             for own in [[r for r in check if r["lang"] == lang and r["level"] == "correct" and r["id"].split(":", 1)[0] in train_tagger.DECIDING]]}  # fmt: skip
    ready = {"problems": problems, "deciding_pairs": dict(sorted(deciding.items())), "rules_flag_correct": rules, "split": shared, "pairs": counts,
             "excluded": excluded, "max_tokens": tagger.MAX_TOKENS, "lengths": lengths,
             "sha256": {name: hashlib.sha256(path.read_bytes()).hexdigest() for name, path in files.items()}}  # fmt: skip
    (args.data / "ready.json").write_text(json.dumps(ready, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({k: v for k, v in ready.items() if k != "sha256"}, indent=1))
    if problems:
        raise SystemExit("not ready: " + "; ".join(problems))


if __name__ == "__main__":
    main()
