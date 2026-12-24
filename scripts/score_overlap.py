"""chrF on the dev sample, apart for pairs seen and not seen in MTet, one of envit5's training corpora.

python scripts/score_overlap.py DEV_SAMPLE.jsonl OUTPUTS eval/mtet-overlap.json eval/overlap-score.json MODEL [MODEL ...]
"""

import json
import sys
from pathlib import Path

from medmt.metrics import compare


def main() -> None:
    split, outputs, overlap, out, *models = sys.argv[1:]
    rows = [json.loads(line) for line in Path(split).open(encoding="utf-8")]
    seen = set(json.loads(Path(overlap).read_text())["sets"][Path(split).stem]["lines_seen"])
    report = {}
    for part, keep in (("not_seen", [r["line"] not in seen for r in rows]), ("seen", [r["line"] in seen for r in rows])):
        chosen = [r for r, k in zip(rows, keep, strict=True) if k]
        blocks = [r["block"] for r in chosen]
        report[part] = {"pairs": len(chosen), "blocks": len(set(blocks))}
        for src, tgt in (("en", "vi"), ("vi", "en")):
            systems = {}
            for model in models:
                file = Path(outputs) / f"{model}.{Path(split).stem}.{src}-{tgt}.jsonl"
                if file.exists():
                    got = [json.loads(line) for line in file.open(encoding="utf-8")]
                    if len(got) == len(rows):
                        systems[model] = [g["hyp"] for g, k in zip(got, keep, strict=True) if k]
            report[part][f"{src}-{tgt}"] = compare([r[tgt] for r in chosen], systems, blocks, base=models[0])
    Path(out).write_text(json.dumps(report, indent=1) + "\n")
    for part, entry in report.items():
        for d in ("en-vi", "vi-en"):
            for name, row in entry[d].items():
                diff = row.get(f"chrf_minus_{models[0]}", {})
                print(part, entry["pairs"], d, name, row["chrf"], diff and (diff["value"], diff["low"], diff["high"]))


if __name__ == "__main__":
    main()
