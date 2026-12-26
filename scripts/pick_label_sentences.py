"""Draw the source sentences to label first, by seed, from every source in proportion.

    python scripts/pick_label_sentences.py SOURCES.jsonl PICKED.json

750 training sentences (375 each direction) in two halves, so that a model can learn from half of
them and from all, and 100 checking sentences kept apart. English is drawn equally from the two
sources; Vietnamese in proportion to each guideline document.
"""

import json
import random
import sys
from collections import defaultdict
from pathlib import Path

SEED = 20261225
WANTED = {("train", "en"): 375, ("train", "vi"): 375, ("check", "en"): 50, ("check", "vi"): 50}


def stratum(row: dict) -> str:
    return row["source"] if row["lang"] == "en" else row["document"]


def shares(sizes: dict[str, int], total: int) -> dict[str, int]:
    """English evenly; otherwise in proportion, the largest remainders rounded up."""
    exact = {k: total * n / sum(sizes.values()) for k, n in sizes.items()}
    out = {k: int(v) for k, v in exact.items()}
    for k in sorted(exact, key=lambda k: (out[k] - exact[k], k))[: total - sum(out.values())]:
        out[k] += 1
    return out


def pick(rows: list[dict], wanted: dict = WANTED, seed: int = SEED) -> dict[str, list[str]]:
    groups = defaultdict(lambda: defaultdict(list))
    for r in rows:
        groups[r["part"], r["lang"]][stratum(r)].append(r["id"])
    out = {"train_half": [], "train_rest": [], "dev": []}
    rng = random.Random(seed)
    turn = 0
    for (part, lang), total in sorted(wanted.items()):
        held = groups[part, lang]
        sizes = {k: 1 for k in held} if lang == "en" else {k: len(v) for k, v in held.items()}
        for name, n in sorted(shares(sizes, total).items()):
            drawn = rng.sample(sorted(held[name]), n)
            if part == "check":
                out["dev"] += drawn
                continue
            # Halves alternate, so both hold each source in the same proportion.
            for one in drawn:
                out["train_half" if turn % 2 == 0 else "train_rest"].append(one)
                turn += 1
    return out


def main(argv: list[str]) -> None:
    rows = [json.loads(line) for line in Path(argv[0]).open(encoding="utf-8")]
    out = {"seed": SEED} | pick(rows)
    Path(argv[1]).parent.mkdir(parents=True, exist_ok=True)
    Path(argv[1]).write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8")
    held = {r["id"]: r for r in rows}
    for key in ("train_half", "train_rest", "dev"):
        count = defaultdict(int)
        for i in out[key]:
            count[f"{held[i]['lang']}:{stratum(held[i])}"] += 1
        print(key, len(out[key]), dict(sorted(count.items())))


if __name__ == "__main__":
    main(sys.argv[1:])
