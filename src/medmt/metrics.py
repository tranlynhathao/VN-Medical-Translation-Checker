"""chrF and BLEU with paired intervals, resampling whole blocks."""

import numpy as np
from sacrebleu.metrics import BLEU, CHRF


def statistics(metric, hyps, refs) -> np.ndarray:
    """Per-sentence sufficient statistics, so a resample is a sum instead of a rescoring."""
    return np.array(metric._extract_corpus_statistics(hyps, [refs]), dtype=float)


def score(metric, totals) -> float:
    return metric._compute_score_from_stats(list(totals)).score


def compare(refs, systems: dict[str, list[str]], blocks, base: str, n: int = 2000, seed: int = 0) -> dict:
    """Each system's score with a 95% interval, and its paired difference from `base` on the same resamples."""
    names = sorted(set(blocks))
    index = {b: i for i, b in enumerate(names)}
    draws = np.random.default_rng(seed).integers(0, len(names), (n, len(names)))
    out = {name: {} for name in systems}
    for label, metric in (("chrf", CHRF()), ("bleu", BLEU())):
        samples = {}
        for name, hyps in systems.items():
            per_block = None
            for row, b in zip(statistics(metric, hyps, refs), blocks, strict=True):
                if per_block is None:
                    per_block = np.zeros((len(names), len(row)))
                per_block[index[b]] += row
            samples[name] = np.array([score(metric, per_block[d].sum(axis=0)) for d in draws])
            low, high = np.percentile(samples[name], [2.5, 97.5])
            out[name][label] = {"value": round(score(metric, per_block.sum(axis=0)), 2), "low": round(float(low), 2), "high": round(float(high), 2)}
        for name in systems:
            if base in systems and name != base:
                diff = samples[name] - samples[base]
                low, high = np.percentile(diff, [2.5, 97.5])
                value = out[name][label]["value"] - out[base][label]["value"]
                out[name][f"{label}_minus_{base}"] = {"value": round(value, 2), "low": round(float(low), 2), "high": round(float(high), 2)}
    return out
