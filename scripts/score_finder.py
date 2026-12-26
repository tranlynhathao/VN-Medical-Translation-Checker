"""Judge the locked error finder on the sentences of eval/real, once.

    python scripts/score_finder.py LOCK.json SEALED OUT.json

LOCK names the model file, its SHA-256, its tokenizer folder, and a threshold for each source language,
chosen on development pairs. SEALED holds the readers' verdicts, whose SHA-256 are in eval/real/README.md.
A translation counts as marked when the page's rules flag it or the model's score reaches the threshold.
Only totals are written. The program refuses to run a second time over the same OUT.
"""

import hashlib
import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REAL = ROOT / "eval/real"
SEALED = ("real-a.jsonl", "real-b.jsonl", "real-third.jsonl")
CATCH, FALSE = 0.60, 0.15


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def wilson(hits: int, of: int) -> list[float] | None:
    if not of:
        return None
    z, p = 1.959964, hits / of
    middle, half = p + z * z / (2 * of), z * math.sqrt(p * (1 - p) / of + z * z / (4 * of * of))
    return [round((middle + s * half) / (1 + z * z / of), 4) for s in (-1, 1)]


def share(flags: list[bool]) -> dict:
    return {"marked": sum(flags), "of": len(flags), "share": sum(flags) / len(flags) if flags else None, "interval_95": wilson(sum(flags), len(flags))}


def totals(rows: list[dict]) -> dict:
    """rows: verdict, rules (bool), model (bool)."""
    out = {}
    for name, level in (("harmful", "harmful"), ("correct", "correct"), ("minor", "minor")):
        own = [r for r in rows if r["verdict"] == level]
        out[name] = {"rules": share([r["rules"] for r in own]), "rules_and_model": share([r["rules"] or r["model"] for r in own])}
    return out


def passes(report: dict) -> bool:
    """The rule of the plan: in each direction, enough harmful ones marked and few correct ones."""
    return all(d["harmful"]["rules_and_model"]["share"] >= CATCH and d["correct"]["rules_and_model"]["share"] <= FALSE for d in report["all"].values())


def judge(rows: list[dict], unseen: dict) -> dict:
    report = {"all": {}, "documents_not_learned_from": {}}
    for direction in ("en-vi", "vi-en"):
        own = [r for r in rows if r["direction"] == direction]
        report["all"][direction] = totals(own)
        report["documents_not_learned_from"][direction] = totals([r for r in own if r["line"] in unseen[direction]])
    report["passed"] = passes(report)
    return report


def final(a: dict, b: dict, third: dict) -> dict:
    return {key: a[key] if a[key] == b[key] else third[key] for key in a}


def main(argv: list[str]) -> None:
    lock_file, sealed, out = (Path(p) for p in argv)
    if out.exists():
        raise SystemExit(f"{out} is there already: the set is judged once")
    from score_real import load, verdicts

    known = (REAL / "README.md").read_text(encoding="utf-8")
    for name in SEALED:
        if f"{digest(sealed / name)}  {name}" not in known:
            raise SystemExit(f"{name} is not the sealed file")
    lock = json.loads(lock_file.read_text(encoding="utf-8"))
    model = Path(lock["model"])
    if digest(model) != lock["model_sha256"]:
        raise SystemExit("the model is not the locked one")

    from transformers import AutoTokenizer

    from medmt import tagger
    from medmt.checker import check_all

    items = load(REAL / "to-read.jsonl")
    tokenizer = AutoTokenizer.from_pretrained(lock["tokenizer"])
    encoded = [tagger.encode(tokenizer, i | {"spans": [], "level": "correct"}) for i in items]
    scores = tagger.onnx_scores(model, encoded)
    flags = check_all([(i["source"], i["translation"], i["direction"][:2]) for i in items])
    verdict = final(*(verdicts(sealed / name) for name in SEALED))
    rows = [
        {"direction": i["direction"], "line": i["line"], "verdict": verdict[i["direction"], i["line"]], "rules": bool(f), "model": s >= lock["thresholds"][i["direction"][:2]]}
        for i, f, s in zip(items, flags, scores, strict=True)
    ]  # fmt: skip
    listed = json.loads((REAL / "unseen-documents.json").read_text(encoding="utf-8"))
    unseen = {d: {row["line"] for row in listed[d]} for d in ("en-vi", "vi-en")}
    report = {"lock_sha256": digest(lock_file), "pairs": len(rows)} | judge(rows, unseen)
    out.write_text(json.dumps(report, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=1))


if __name__ == "__main__":
    main(sys.argv[1:])
