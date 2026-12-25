"""The checker on the watched split: planted mistakes caught, and flags raised on the reference pairs.

A flag on a reference pair is not always a false alarm: the two published sides sometimes do
differ. eval/check-flags-judged.json holds a random sample of those flags judged in one pass.
"""

import argparse
import json
import random
from pathlib import Path

from medmt.checker import check_all
from medmt.inject import plant
from medmt.stats import ratio_ci

ROOT = Path(__file__).resolve().parents[1]
KINDS = ["number", "unit", "frequency", "negation", "drug", "route", "form", "script", "opposite", "per-time", "disease"]


def measure(rows, seed: int = 0):
    directions = [("en", "vi"), ("vi", "en")]
    report = {}
    for src, tgt in directions:
        rng = random.Random(seed)
        clean = check_all([(r[src], r[tgt], src) for r in rows])
        blocks = [r["block"] for r in rows]
        ones = [1] * len(rows)
        entry = {"pairs": len(rows), "reference_flagged": {"any": ratio_ci([bool(f) for f in clean], ones, blocks)}}
        for kind in KINDS:
            entry["reference_flagged"][kind] = ratio_ci([any(x["kind"] == kind for x in f) for f in clean], ones, blocks)
        entry["planted_caught"] = {}
        for kind in KINDS:
            cases = []
            for r, before in zip(rows, clean, strict=True):
                bad = plant(kind, r[src], r[tgt], tgt, rng)
                if bad is not None:
                    cases.append((r, bad, any(x["kind"] == kind for x in before)))
            after = check_all([(r[src], bad, src) for r, bad, _ in cases])
            hit = [any(x["kind"] == kind for x in f) for f in after]
            ids = [r["block"] for r, _, _ in cases]
            entry["planted_caught"][kind] = {
                "caught": ratio_ci(hit, [1] * len(cases), ids),
                # A pair already flagged before the damage proves nothing; this leaves those out.
                "caught_where_reference_was_quiet": ratio_ci([h and not q for h, (_, _, q) in zip(hit, cases, strict=True)], [not q for *_, q in cases], ids),
                "any_flag": ratio_ci([bool(f) for f in after], [1] * len(cases), ids),
            }
        report[f"{src}-{tgt}"] = entry
    return report


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("split", type=Path)
    ap.add_argument("--out", type=Path, default=ROOT / "eval/check.json")
    ap.add_argument("--show-flags", type=int, default=0, help="print this many random flagged reference pairs, for judging")
    args = ap.parse_args()
    rows = [json.loads(line) for line in args.split.open(encoding="utf-8")]
    if args.show_flags:
        found = check_all([(r["en"], r["vi"], "en") for r in rows])
        flagged = [(r, f) for r, f in zip(rows, found, strict=True) if f]
        for i, (r, f) in enumerate(random.Random(0).sample(flagged, min(args.show_flags, len(flagged)))):
            print(i, r["line"], [x["kind"] for x in f], "|", " ; ".join(x["message"] for x in f)[:200], "\n  EN", r["en"][:300], "\n  VI", r["vi"][:300])
        return
    args.out.write_text(json.dumps(measure(rows), indent=1) + "\n")
    print(args.out.read_text())


if __name__ == "__main__":
    main()
