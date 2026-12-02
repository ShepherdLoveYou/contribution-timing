"""Placebo distribution for the timing signal.

Draw trigger dates uniformly at random at the same rate as the real rule and
record the improvement. If the moving-average signal carries information, the
real improvement should sit far in the tail of this distribution.
"""

from __future__ import annotations

import numpy as np

from .decompose import improvement


def distribution(P: np.ndarray, below: np.ndarray, d: float,
                 reps: int = 2000, seed: int = 0) -> np.ndarray:
    """Improvements from randomly chosen trigger dates at the real trigger rate."""
    P = np.asarray(P, dtype=float)
    below = np.asarray(below, dtype=bool)
    n = len(below)
    P = P[-n:]  # align the price window to the (warm-up-sliced) trigger mask
    k = int(round(below.mean() * n))
    rng = np.random.default_rng(seed)
    out = np.empty(reps, dtype=float)
    for r in range(reps):
        idx = rng.choice(n, size=k, replace=False)
        a = np.ones(n)
        a[idx] = 1.0 + d
        a /= a.mean()
        out[r] = improvement(a, P)
    return out


def percentile(real: float, dist: np.ndarray) -> float:
    """Fraction of the placebo distribution strictly below the real value."""
    dist = np.asarray(dist, dtype=float)
    if dist.size == 0:
        return float("nan")
    return float(np.mean(dist < real))
