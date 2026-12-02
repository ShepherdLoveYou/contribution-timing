"""The decomposition that the paper is built on.

For any positive contribution schedule ``a`` and prices ``P``, with
``u = 1/P``:

    M/M0 - 1 = Cov(a, u) / (mean(a) * mean(u))
             = Corr(a, u) * CV(a) * CV(u)

The first form is what the terminal-wealth ratio actually is; the second is
the same quantity written as a product of three measurable factors.
"""

from __future__ import annotations

import numpy as np

from .types import Factors


def improvement(a: np.ndarray, P: np.ndarray) -> float:
    """Terminal wealth of schedule ``a`` against equal-weighted DCA, minus one.

    Both legs buy the same asset over the same dates and are expressed as
    multiples of their own total contribution, so the comparison is
    budget-neutral by construction.
    """
    a = np.asarray(a, dtype=float)
    P = np.asarray(P, dtype=float)
    m_rule = P[-1] * np.sum(a / P) / np.sum(a)
    m_dca = P[-1] * np.mean(1.0 / P)
    return float(m_rule / m_dca - 1.0)


def factors(a: np.ndarray, P: np.ndarray) -> Factors:
    """Decompose ``improvement`` into signal quality, intensity, volatility."""
    a = np.asarray(a, dtype=float)
    P = np.asarray(P, dtype=float)
    u = 1.0 / P

    mean_a = a.mean()
    mean_u = u.mean()
    sd_a = a.std()
    sd_u = u.std()

    if sd_a == 0.0 or sd_u == 0.0:
        return Factors(0.0, 0.0, 0.0, 0.0, 0.0)

    cov = np.mean((a - mean_a) * (u - mean_u))
    corr = cov / (sd_a * sd_u)
    cv_a = sd_a / mean_a
    cv_u = sd_u / mean_u

    return Factors(
        corr=float(corr),
        cv_a=float(cv_a),
        cv_u=float(cv_u),
        improvement=improvement(a, P),
        predicted=float(corr * cv_a * cv_u),
    )
