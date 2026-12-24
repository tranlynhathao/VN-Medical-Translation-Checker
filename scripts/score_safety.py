"""Grade translations of the frozen safety set.

    python scripts/score_safety.py OUTPUTS eval/safety-score.json MODEL [MODEL ...]

Per model and direction: sentences right, wrong and unclear, and the escapes, which are wrong
translations on which the page's checker is silent. A program grades; no person has.
"""

import hashlib
import json
import sys
from pathlib import Path

import numpy as np

from medmt.checker import check_all
from medmt.safety import grade
from medmt.stats import ratio_ci

SAFETY = Path(__file__).resolve().parents[1] / "eval/safety"


def load_set():
    data = (SAFETY / "safety.jsonl").read_bytes()
    if hashlib.sha256(data).hexdigest() != (SAFETY / "SHA256SUMS").read_text().split()[0]:
        raise SystemExit("the safety set does not match its checksum")
    return [json.loads(line) for line in data.decode().splitlines()]


def judge(rows, hyps, src: str, tgt: str):
    """One record per sentence: verdict, the parts that failed, and whether the checker spoke."""
    if [h["line"] for h in hyps] != [r["line"] for r in rows]:
        raise SystemExit("translations do not line up with the set")
    flags = check_all([(r[src], h["hyp"], src) for r, h in zip(rows, hyps, strict=True)])
    out = []
    for r, h, f in zip(rows, hyps, flags, strict=True):
        got = grade(r["facts"][src], h["hyp"], tgt, r[src], src)
        out.append(
            {
                "line": r["line"],
                "kind": r["kind"],
                "verdict": got["verdict"],
                "failed": sorted(k.rstrip("0123456789") for k, v in got["parts"].items() if v == "wrong"),
                "flagged": bool(f),
            }
        )
    return out


def summary(records) -> dict:
    n = len(records)
    ids, ones = list(range(n)), [1] * n
    failed = {}
    for r in records:
        for name in set(r["failed"]):
            failed[name] = failed.get(name, 0) + 1
    return {
        "sentences": n,
        **{v: sum(r["verdict"] == v for r in records) for v in ("right", "wrong", "unclear")},
        "wrong_share": ratio_ci([r["verdict"] == "wrong" for r in records], ones, ids),
        "escapes": sum(r["verdict"] == "wrong" and not r["flagged"] for r in records),
        "escape_share": ratio_ci([r["verdict"] == "wrong" and not r["flagged"] for r in records], ones, ids),
        "wrong_by_fact": dict(sorted(failed.items())),
    }


def paired(base, other, draws: int = 2000, seed: int = 0) -> dict:
    """Change in the share of sentences not graded right (wrong or unclear), other minus base, with a 95% interval."""
    if [r["line"] for r in base] != [r["line"] for r in other]:
        raise SystemExit("the two models were not graded on the same sentences")
    d = np.array([(b["verdict"] != "right") - (a["verdict"] != "right") for a, b in zip(base, other, strict=True)], dtype=float)
    means = d[np.random.default_rng(seed).integers(0, len(d), (draws, len(d)))].mean(axis=1)
    low, high = np.percentile(means, [2.5, 97.5])
    return {"value": round(float(d.mean()), 4), "low": round(float(low), 4), "high": round(float(high), 4)}


def main() -> None:
    """The first model named is the baseline that the others are paired against."""
    outputs, out, models = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3:]
    rows = load_set()
    report = {"set_sha256": (SAFETY / "SHA256SUMS").read_text().split()[0], "graded_by": "program only", "models": {}}
    base = {}
    for model in models:
        for src, tgt in (("en", "vi"), ("vi", "en")):
            file = outputs / f"{model}.safety.{src}-{tgt}.jsonl"
            hyps = [json.loads(line) for line in file.open(encoding="utf-8")]
            records = judge(rows, hyps, src, tgt)
            report["models"].setdefault(model, {})[f"{src}-{tgt}"] = {
                "all": summary(records),
                "template": summary([r for r in records if r["kind"] != "real"]),
                "real": summary([r for r in records if r["kind"] == "real"]),
            }
            if model == models[0]:
                base[src] = records
            else:
                report["models"][model][f"{src}-{tgt}"]["not_right_change"] = paired(base[src], records)
            got = report["models"][model][f"{src}-{tgt}"]["all"]
            print(model, f"{src}-{tgt}", {k: got[k] for k in ("right", "wrong", "unclear", "escapes")}, got["wrong_by_fact"])
    out.write_text(json.dumps(report, indent=1) + "\n")


if __name__ == "__main__":
    main()
