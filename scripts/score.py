"""Score the translations of one split: quality, and what the checker flags in them."""

import argparse
import json
from pathlib import Path

from medmt.checker import check_all
from medmt.metrics import compare
from medmt.stats import ratio_ci

ROOT = Path(__file__).resolve().parents[1]
KINDS = ["number", "unit", "frequency", "negation", "drug"]
MODELS = ["page", "opus", "envit5", "hymt"]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("split", type=Path)
    ap.add_argument("outputs", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("--models", nargs="+", default=MODELS, help="file name prefixes to score")
    ap.add_argument("--base", default="envit5", help="the model the chrF and BLEU differences are against")
    args = ap.parse_args()
    rows = [json.loads(line) for line in args.split.open(encoding="utf-8")]
    blocks = [r["block"] for r in rows]
    report = {"pairs": len(rows), "blocks": len(set(blocks))}
    for src, tgt in (("en", "vi"), ("vi", "en")):
        refs = [r[tgt] for r in rows]
        systems = {}
        # A model that has not been run on this split is left out, and the report says which were scored.
        for model in [m for m in args.models if (args.outputs / f"{m}.{args.split.stem}.{src}-{tgt}.jsonl").exists()]:
            got = [json.loads(line) for line in (args.outputs / f"{model}.{args.split.stem}.{src}-{tgt}.jsonl").open(encoding="utf-8")]
            assert [g["line"] for g in got] == [r["line"] for r in rows]
            systems[model] = [g["hyp"] for g in got]
        entry = compare(refs, systems, blocks, base=args.base)
        flagged = {}
        for name, texts in {**systems, "reference": refs}.items():
            found = check_all([(r[src], text, src) for r, text in zip(rows, texts, strict=True)])
            flagged[name] = {"any": [bool(f) for f in found]} | {k: [any(x["kind"] == k for x in f) for f in found] for k in KINDS}
            row = entry.setdefault(name, {})
            row["flagged"] = {k: ratio_ci(v, [1] * len(rows), blocks) for k, v in flagged[name].items()}
            row["flagged_count"] = {k: int(sum(v)) for k, v in flagged[name].items()}
        report[f"{src}-{tgt}"] = entry
    args.out.write_text(json.dumps(report, indent=1) + "\n")
    for direction in ("en-vi", "vi-en"):
        print(direction)
        for name, row in report[direction].items():
            chrf, bleu = row.get("chrf", {}), row.get("bleu", {})
            diff = row.get(f"chrf_minus_{args.base}", "")
            print(
                f"  {name:9} chrF {chrf.get('value')} [{chrf.get('low')}, {chrf.get('high')}] BLEU {bleu.get('value')} diff {diff and (diff['value'], diff['low'], diff['high'])} flags {row['flagged_count']}"
            )


if __name__ == "__main__":
    main()
