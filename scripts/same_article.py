"""Is a held-out block from an article that the training file also holds, without any line repeating?

    python scripts/same_article.py DATA_CLEAN [--blocks 200] [--show 50]

MedEV has no document ids, so for random blocks of the validation set the nearest training block is
found by TF-IDF over rare English words. The nearest pairs are then read and judged.
"""

import argparse
import json
import random
from collections import defaultdict
from pathlib import Path

from medmt.data import BLOCK, similar_blocks


def texts(path: Path) -> dict:
    blocks = defaultdict(list)
    for line in path.open(encoding="utf-8"):
        row = json.loads(line)
        blocks[row["line"] // BLOCK].append(row["en"])
    return {b: " ".join(t) for b, t in blocks.items()}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("data", type=Path)
    ap.add_argument("--blocks", type=int, default=200)
    ap.add_argument("--show", type=int, default=0)
    args = ap.parse_args()
    train, dev = texts(args.data / "train.jsonl"), texts(args.data / "dev.jsonl")
    chosen = {b: dev[b] for b in random.Random(1).sample(sorted(dev), args.blocks)}
    ranked = sorted(((max(s.values(), default=0.0), h, max(s, key=s.get, default=None)) for h, s in similar_blocks(chosen, train)), reverse=True)
    print("similarity quantiles:", [round(ranked[int(q * (len(ranked) - 1))][0], 3) for q in (0, 0.1, 0.25, 0.5, 0.75, 1)])
    print("held-out blocks with a training block at 0.45 or more:", sum(r[0] >= 0.45 for r in ranked), "of", len(ranked))
    for i, (s, h, b) in enumerate(ranked[: args.show]):
        print(f"#{i} {s:.3f}\n D {chosen[h][:260]}\n T {train[b][:260]}")


if __name__ == "__main__":
    main()
