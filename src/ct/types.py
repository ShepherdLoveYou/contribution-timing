from __future__ import annotations

from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class Factors:
    """The three-factor decomposition of a contribution-timing rule.

    ``improvement`` is the realised terminal-wealth ratio against
    equal-weighted DCA, minus one. ``predicted`` is the product of the three
    factors and equals ``improvement`` identically.
    """

    corr: float
    cv_a: float
    cv_u: float
    improvement: float
    predicted: float


@dataclass(frozen=True)
class Config:
    """Run-wide settings. ``L`` is in periods, not days."""

    L: int = 10
    R: float = 2.0
    freq: str = "M"
    min_obs: int = 60


@dataclass(frozen=True)
class Panel:
    """One price series.

    ``price`` is price-only and is what every primary table uses.
    ``adj_price`` carries the dividend-adjusted close when the vendor provides
    one, and is ``None`` for indices. ``market`` is the de-duplication key: at
    most one series per market enters the cross-section.
    """

    symbol: str
    dates: tuple[str, ...]
    price: np.ndarray
    adj_price: np.ndarray | None
    market: str
    kind: str
