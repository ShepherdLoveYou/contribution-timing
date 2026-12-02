"""Contribution schedules derived from a moving-average signal.

Every schedule is normalised to mean 1 before it leaves this module. That
normalisation is what makes two rules comparable: they deploy the same total
budget and differ only in *when*.
"""

from __future__ import annotations

import numpy as np

RULE_KINDS: tuple[str, ...] = ("mild", "r2", "lo2012", "aggressive", "continuous")

# Fixed intensities for the named families. "r2" is parameterised by ``d`` so
# that d = R - 1 reproduces the paper's R grid; the others are pinned by the
# design and ignore ``d``. "lo2012" is deliberately absent: its above-MA weight
# is 0, not 1, so it does not fit the 1 + k*b pattern.
_FIXED = {"mild": 0.5, "aggressive": 3.0}


def rolling_mean(P: np.ndarray, L: int) -> np.ndarray:
    """Trailing mean of length ``L``; ``nan`` for the first ``L - 1`` entries."""
    P = np.asarray(P, dtype=float)
    out = np.full(len(P), np.nan)
    if len(P) < L:
        return out
    c = np.concatenate([[0.0], np.cumsum(P)])
    out[L - 1:] = (c[L:] - c[:-L]) / L
    return out


def below_ma(P: np.ndarray, L: int) -> np.ndarray:
    """True where price is below its trailing mean. False in the warm-up."""
    P = np.asarray(P, dtype=float)
    out = np.zeros(len(P), dtype=bool)
    if len(P) < L:
        return out
    ma = rolling_mean(P, L)
    out[L - 1:] = P[L - 1:] < ma[L - 1:]
    return out


def schedule(P: np.ndarray, L: int, kind: str, d: float = 1.0) -> np.ndarray:
    """Contribution weights aligned to ``P[L-1:]``, normalised to mean 1.

    ``d`` is the extra units bought on a below-MA date for the ``r2`` family
    (so ``d = R - 1``). The other families are fixed by the design.
    """
    P = np.asarray(P, dtype=float)
    b = below_ma(P, L)[L - 1:].astype(float)

    if kind == "r2":
        w = 1.0 + d * b
    elif kind in _FIXED:
        w = 1.0 + _FIXED[kind] * b
    elif kind == "lo2012":
        # Lo (2012): buy double below the mean, buy nothing above it.
        w = 2.0 * b
    elif kind == "continuous":
        ma = rolling_mean(P, L)[L - 1:]
        w = np.clip((P[L - 1:] / ma) ** -1.5, 0.25, 4.0)
    else:
        raise ValueError(f"unknown rule kind: {kind!r}")

    return w / w.mean()


def cv_a_closed_form(p: float, d: float) -> float:
    """CV of ``a in {1, 1+d}`` with below-MA fraction ``p``."""
    return d * np.sqrt(p * (1.0 - p)) / (1.0 + d * p)


def degenerate(p: float) -> bool:
    """A below-MA fraction this extreme leaves no room for the signal to act."""
    return p < 0.05 or p > 0.95
