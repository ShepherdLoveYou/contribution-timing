"""Funding regimes and the P2 approximation.

The three regimes all commit the same periodic budget but differ in what
happens to a contribution that is not invested on the day it arrives:

``dca``
    invest every contribution immediately; this is the benchmark.
``reallocate``
    weights vary by date but no cash ever sits idle, so P1 applies verbatim.
``defer``
    above-MA contributions wait in cash and are deployed at the next below-MA
    date; any remainder is force-deployed on the final date.
``withhold``
    as ``defer``, but deployment additionally requires a drawdown trigger;
    capital whose trigger never fires stays in cash at the end.

Everything here works on arrays already sliced past the moving-average warm-up
and of equal length. ``cash[i]`` is the return earned on capital held in cash
over the period that ends at date ``i``.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from .decompose import factors, improvement
from .types import Config, Factors, Panel

REGIMES: tuple[str, ...] = ("dca", "reallocate", "defer", "withhold")


@dataclass(frozen=True)
class FundingResult:
    """Terminal outcome of one funding regime on a fixed total budget."""

    wealth: float
    invested: float
    avg_time_in_cash: float
    deployed_fraction: float
    improvement: float
    deployed_schedule: np.ndarray | None = None


def _deployed_schedule(P: np.ndarray, below: np.ndarray, cash: np.ndarray,
                       d: float, regime: str, theta: float,
                       phi: float = 1.0) -> tuple[float, float, float, float, float, np.ndarray]:
    """Accumulate wealth for deferral/withholding, tracking cash holding times."""
    n = len(P)
    units = 0.0
    cash_amt = 0.0
    cash_contrib = 0.0  # nominal contributions sitting in the cash pool
    cash_age_sum = 0.0  # sum over cash units of (amount * age in periods)
    tau_sum = 0.0       # sum of amount * age for cash that was deployed
    tau_amt = 0.0       # total amount of cash that was deployed
    deployed = 0.0      # nominal contributions that reached the market
    invested_amounts = np.zeros(n)  # actual (interest-inclusive) amount bought
    running_max = -np.inf

    for i in range(n):
        # Cash carried from the previous date earns the cash return, and every
        # unit of it is one period older.
        if i > 0:
            cash_amt *= (1.0 + cash[i - 1])
            cash_age_sum += cash_amt
        price = P[i]
        running_max = max(running_max, price)
        drawdown = 1.0 - price / running_max

        # Deferral releases the pool on any below-MA date. Withholding releases
        # it only when the drawdown trigger fires; a below-MA date merely buys
        # that period's own contribution.
        trigger = bool(below[i]) if regime == "defer" else drawdown >= theta
        if trigger and cash_amt > 0.0:
            units += cash_amt / price
            invested_amounts[i] += cash_amt
            tau_sum += cash_age_sum
            tau_amt += cash_amt
            deployed += cash_contrib
            cash_amt = 0.0
            cash_contrib = 0.0
            cash_age_sum = 0.0

        # This period's contribution.
        if below[i]:
            units += 1.0 / price
            invested_amounts[i] += 1.0
            deployed += 1.0
        else:
            # A fraction (1 - phi) of an above-MA contribution is invested at
            # once; only the remaining phi waits in cash. phi = 1 is the pure
            # withholding regime used by the main tables.
            units += (1.0 - phi) / price
            invested_amounts[i] += 1.0 - phi
            deployed += 1.0 - phi
            cash_amt += phi
            cash_contrib += phi

    if regime == "defer" and cash_amt > 0.0:
        units += cash_amt / P[-1]
        invested_amounts[-1] += cash_amt
        tau_sum += cash_age_sum
        tau_amt += cash_amt
        deployed += cash_contrib
        cash_amt = 0.0
        cash_contrib = 0.0

    avg_tau = tau_sum / tau_amt if tau_amt > 0.0 else 0.0
    wealth = units * P[-1] + cash_amt
    return wealth, deployed, avg_tau, deployed / n, deployed, invested_amounts


def run(P: np.ndarray, below: np.ndarray, d: float, regime: str,
        cash: np.ndarray, theta: float = 0.10,
        phi: float = 1.0) -> FundingResult:
    """Run one funding regime on equal-length arrays past the MA warm-up.

    ``phi`` is the share of an above-MA contribution that waits in cash; it is
    used by the S3 withholding-fraction grid and defaults to full withholding.
    """
    P = np.asarray(P, dtype=float)
    below = np.asarray(below, dtype=bool)
    cash = np.asarray(cash, dtype=float)
    if not (len(P) == len(below) == len(cash)):
        raise ValueError("P, below and cash must have equal length")
    if regime not in REGIMES:
        raise ValueError(f"unknown regime: {regime!r}")

    n = len(P)
    dca_units = float(np.sum(1.0 / P))
    dca_wealth = dca_units * P[-1]
    schedule_out: np.ndarray | None = None

    if regime == "dca":
        wealth = dca_wealth
        invested = float(n)
        avg_tau = 0.0
        deployed_fraction = 1.0
    elif regime == "reallocate":
        w = 1.0 + d * below.astype(float)
        a = w / w.mean()
        # Reuse the exact P1 computation so the two agree to machine precision.
        wealth = dca_wealth * (1.0 + improvement(a, P))
        invested = float(a.sum())
        avg_tau = 0.0
        deployed_fraction = 1.0
    else:
        wealth, invested, avg_tau, deployed_fraction, _, schedule_out = _deployed_schedule(
            P, below, cash, d, regime, theta, phi
        )

    return FundingResult(
        wealth=float(wealth),
        invested=float(invested),
        avg_time_in_cash=float(avg_tau),
        deployed_fraction=float(deployed_fraction),
        improvement=float(wealth / dca_wealth - 1.0),
        deployed_schedule=schedule_out,
    )


def p2_predicted(f: Factors, rm: float, rf: float, tau: float, deployed: float) -> float:
    """P2 approximation: reallocation gain minus the simple funding cost.

    ``rm`` and ``rf`` are annualised equity and cash returns, ``tau`` is the
    average time in cash in years, and ``deployed`` is the fraction of capital
    that never reaches the market.
    """
    return float(f.corr * f.cv_a * f.cv_u - (rm - rf) * tau * deployed)


def p2_error(panels: dict[str, Panel], cfg: Config,
             cash: dict[str, np.ndarray]) -> pd.DataFrame:
    """Compare the exact withholding improvement against its P2 approximation.

    The reallocation leg of P2 is evaluated on the *realised* investment
    schedule (so timing is not double-counted as a funding effect); the funding
    leg uses the simulated average time in cash and the share of contributions
    that waited. Any remaining gap is the approximation error the stop
    condition in the design note refers to.
    """
    from .cleaning import clean
    from .rules import below_ma

    kept, _ = clean(panels, cfg)
    out = []
    for sym, panel in kept.items():
        P = np.asarray(panel.price, dtype=float)
        L = cfg.L
        below = below_ma(P, L)
        PX, BX = P[L - 1:], below[L - 1:]
        raw_cash = cash.get(sym, np.zeros(len(P))) if isinstance(cash, dict) else cash
        series = np.asarray(raw_cash, dtype=float)[L - 1:]
        series = series[-len(PX):]

        res = run(PX, BX, cfg.R - 1.0, "withhold", series)
        f = factors(res.deployed_schedule, PX)
        rm = float(np.mean(np.diff(np.log(PX))) * 12.0)
        rf = float(np.mean(series) * 12.0)
        tau = res.avg_time_in_cash / 12.0
        delayed = 1.0 - float(BX.mean())  # all above-MA contributions wait in cash
        approx = p2_predicted(f, rm, rf, tau, delayed)
        exact = res.improvement
        denom = max(abs(exact), 0.01)
        out.append({
            "symbol": sym,
            "exact": exact,
            "approx": approx,
            "rel_error": abs(approx - exact) / denom,
        })
    return pd.DataFrame(out, columns=["symbol", "exact", "approx", "rel_error"])
