"""Block bootstrap: sentences of one block (stand-in for a document) are resampled together."""

from collections import defaultdict

import numpy as np


def ratio_ci(numerators, denominators, blocks, n: int = 2000, seed: int = 0):
    """sum(numerators)/sum(denominators) with a 95% interval from resampling whole blocks."""
    by = defaultdict(lambda: [0.0, 0.0])
    for a, b, k in zip(numerators, denominators, blocks, strict=True):
        by[k][0] += a
        by[k][1] += b
    table = np.array(list(by.values()), dtype=float)
    if not len(table) or table[:, 1].sum() == 0:
        return None
    draws = np.random.default_rng(seed).integers(0, len(table), (n, len(table)))
    totals = table[draws].sum(axis=1)
    values = totals[:, 0] / np.maximum(totals[:, 1], 1e-12)
    low, high = np.percentile(values, [2.5, 97.5])
    point = table[:, 0].sum() / table[:, 1].sum()
    return {"value": round(float(point), 4), "low": round(float(low), 4), "high": round(float(high), 4), "n": int(table[:, 1].sum())}
