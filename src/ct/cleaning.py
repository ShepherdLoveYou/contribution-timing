"""Panel cleaning.

Every drop is reported with a reason. A series that disappears without a
recorded reason is indistinguishable from one that was never loaded, and the
paper has to be able to say what was excluded and why.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from .types import Config, Panel

MAX_RATIO = 1e4
HYPERINFLATION_CV = 2.0


def check_integrity(p: Panel) -> str | None:
    """Reject series whose prices cannot be trusted at all."""
    price = np.asarray(p.price, dtype=float)
    if len(price) == 0:
        return "empty"
    if not np.isfinite(price).all():
        return "nonfinite"
    lo, hi = float(price.min()), float(price.max())
    if lo <= 0:
        return "nonpositive"
    if hi / lo > MAX_RATIO:
        return "extreme_ratio"
    return None


def cv_inv_price(price: np.ndarray) -> float:
    """CV of 1/P. Large values mean the price level moved by orders of magnitude."""
    u = 1.0 / np.asarray(price, dtype=float)
    if u.mean() == 0.0:
        return float("inf")
    return float(u.std() / u.mean())


def clean(panels: dict[str, Panel], cfg: Config) -> tuple[dict[str, Panel], pd.DataFrame]:
    """Drop unusable series, keep the rest, and report every decision.

    Order of checks: integrity, length, duplicate market, hyperinflation flag.
    The last one keeps the series; it only records that its price level moved
    too much for the cross-section to treat it as ordinary.
    """
    rows: list[dict] = []
    survivors: dict[str, Panel] = {}

    for sym, p in panels.items():
        reason = check_integrity(p)
        if reason is None:
            if len(p.price) - (cfg.L - 1) < cfg.min_obs:
                reason = "too_short"
        if reason is None:
            survivors[sym] = p
            rows.append({"symbol": sym, "kept": True, "reason": None})
        else:
            rows.append({"symbol": sym, "kept": False, "reason": reason})

    # One series per market: keep the longest, break ties by symbol.
    by_market: dict[str, list[str]] = {}
    for sym, p in survivors.items():
        by_market.setdefault(p.market, []).append(sym)

    kept: dict[str, Panel] = {}
    for market, syms in by_market.items():
        syms_sorted = sorted(syms, key=lambda s: (-len(survivors[s].price), s))
        kept[syms_sorted[0]] = survivors[syms_sorted[0]]
        for dropped in syms_sorted[1:]:
            for row in rows:
                if row["symbol"] == dropped:
                    row["kept"] = False
                    row["reason"] = "duplicate_market"

    # Flag, do not drop: hyperinflation distorts the level but the series is real.
    for sym, p in kept.items():
        if cv_inv_price(p.price) > HYPERINFLATION_CV:
            for row in rows:
                if row["symbol"] == sym and row["reason"] is None:
                    row["reason"] = "hyperinflation_flag"

    report = pd.DataFrame(rows, columns=["symbol", "kept", "reason"])
    return kept, report
