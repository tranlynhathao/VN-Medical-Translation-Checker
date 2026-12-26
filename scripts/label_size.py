"""Whether 3,000 labelled pairs teach the error finder more than 1,500: one of three answers, from
rules written before any run.

    python scripts/label_size.py RUNS

RUNS holds real-full-S/ and real-half-S/ for S = 0, 1, 2, each with the check_scores.jsonl of
train_tagger.py. Only the pairs of the deciding translator count. A share caught is taken at the
lowest threshold that flags at most 15% of the correct pairs, rules and model together.

The interval resamples source sentences inside each direction, the same draw for all six runs, and
finds every threshold again on each draw. The epoch of each run stays the one that was kept, so the
interval leaves out the luck of that choice.
"""

import argparse
import json
import random
from pathlib import Path

from medmt import tagger

DECIDING = ("hyq4", "hyiq3")
SEEDS, SIZES, LANGS = (0, 1, 2), ("full", "half"), ("en", "vi")
FAR, GAIN, DRAWS = 0.40, 0.05, 2000


def by_sentence(rows: list[dict]) -> dict:
    """{lang: {source sentence: its deciding rows}}"""
    out = {lang: {} for lang in LANGS}
    for row in rows:
        system, sentence = row["id"].split(":", 1)
        if system in DECIDING:
            out[row["lang"]].setdefault(sentence, []).append(row)
    return out


def caught(rows: list[dict]) -> float | None:
    """Share of the harmful rows caught, or None where it cannot be measured."""
    scores = [r["score"] for r in rows]
    cut = tagger.threshold(rows, scores)
    return None if cut is None else tagger.judged(rows, scores, cut)["caught"]


def shares(runs: dict, picks: dict) -> dict:
    """{(size, seed): {lang: share caught}} on the picked sentences."""
    return {key: {lang: caught([r for s in picks[lang] for r in run[lang][s]]) for lang in LANGS} for key, run in runs.items()}


def mean(values) -> float:
    values = list(values)
    return sum(values) / len(values)


def difference(got: dict) -> float:
    return mean(got["full", s][lang] - got["half", s][lang] for s in SEEDS for lang in LANGS)


def interval(runs: dict, draws: int = DRAWS, seed: int = 0) -> dict:
    rng = random.Random(seed)
    names = {lang: sorted(runs["full", 0][lang]) for lang in LANGS}
    values, unusable = [], 0
    for _ in range(draws):
        got = shares(runs, {lang: rng.choices(names[lang], k=len(names[lang])) for lang in LANGS})
        if any(v is None for run in got.values() for v in run.values()):
            unusable += 1
        else:
            values.append(difference(got))
    values.sort()
    if not values:
        return {"low": None, "high": None, "unusable_draws": unusable}
    return {"low": values[int(0.025 * len(values))], "high": values[min(len(values) - 1, int(0.975 * len(values)))], "unusable_draws": unusable}


def answer(got: dict, low: float | None) -> str:
    if any(v is None for run in got.values() for v in run.values()):
        return "stop: the rules alone flag too many correct pairs, or a direction has no harmful pair"
    for lang in LANGS:
        if all(mean(got[size, s][lang] for s in SEEDS) < FAR for size in SIZES):
            return f"stop: under {FAR:.0%} caught at both sizes, sentences in {lang}"
    each = {size: [mean(got[size, s].values()) for s in SEEDS] for size in SIZES}
    apart = min(each["full"]) > max(each["half"])
    if difference(got) >= GAIN - 1e-12 and apart and low is not None and low > 0:
        return "label more: 3,000 pairs are clearly better than 1,500"
    return "label no more: report the numbers of 3,000 pairs"


def report(runs: dict, draws: int = DRAWS) -> dict:
    first = runs["full", 0]
    facts = lambda run: [[(r["id"], r["level"], r["rules"]) for s in sorted(run[lang]) for r in sorted(run[lang][s], key=lambda r: r["id"])] for lang in LANGS]
    for key, run in runs.items():
        if facts(run) != facts(first):
            raise SystemExit(f"the pairs of {key} are not those of the first run")
    got = shares(runs, {lang: sorted(first[lang]) for lang in LANGS})
    measured = all(v is not None for run in got.values() for v in run.values())
    span = interval(runs, draws) if measured else {"low": None, "high": None, "unusable_draws": None}
    return {
        "caught": {f"{size}-{s}": got[size, s] for size in SIZES for s in SEEDS},
        "difference": difference(got) if measured else None,
        "interval_95": span,
        "sentences": {lang: len(first[lang]) for lang in LANGS},
        "answer": answer(got, span["low"]),
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("runs", type=Path)
    folder = ap.parse_args().runs
    read = lambda path: [json.loads(line) for line in path.open(encoding="utf-8")]
    runs = {(size, s): by_sentence(read(folder / f"real-{size}-{s}" / "check_scores.jsonl")) for size in SIZES for s in SEEDS}
    print(json.dumps(report(runs), indent=1))


if __name__ == "__main__":
    main()
