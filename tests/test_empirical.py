import numpy as np
import pandas as pd

from ct.empirical import (t1_series, t2_factors, t2b_dividend, t3_families,
                          t4_funding, t5_windows, t6_placebo, t7_predictor,
                          variance_ratio)
from ct.types import Config, Panel


def mk(sym, n=400, seed=0):
    P = np.exp(np.cumsum(np.random.default_rng(seed).normal(0, 0.04, n))) * 100
    return Panel(symbol=sym, dates=tuple(f"19{80+i//12:02d}-{i%12+1:02d}-01" for i in range(n)),
                 price=P, adj_price=None, market=sym, kind="index")


PANELS = {s: mk(s, seed=i) for i, s in enumerate(["A", "B", "C"])}
CASH = {s: np.full(len(p.price), 0.02 / 12) for s, p in PANELS.items()}


def test_t1_columns():
    df = t1_series(PANELS, Config())
    assert {"symbol", "years", "p", "corr", "cv_a", "cv_u", "improvement", "cash_years"} <= set(df.columns)
    assert len(df) == 3


def test_t2_identity_residual_zero():
    df = t2_factors(PANELS, Config())
    assert df["residual"].abs().max() < 1e-12


def test_t5_windows_bounded():
    df = t5_windows(PANELS, Config(), win_years=5)
    assert (df["p"] >= 0).all() and (df["p"] <= 1).all()


def test_variance_ratio_random_walk_near_one():
    P = np.exp(np.cumsum(np.random.default_rng(0).normal(0, 0.04, 5000)))
    assert abs(variance_ratio(P) - 1.0) < 0.25


def test_cross_section_excludes_short():
    short = {"S": mk("S", n=30)}
    df = t1_series({**PANELS, **short}, Config())
    assert "S" not in set(df["symbol"])


def test_t7_returns_single_predictor():
    df = t7_predictor(PANELS, Config())
    assert "vr12" in df.columns and len(df) == 3


def test_t2_dividend_effect():
    p = mk("D", n=400, seed=11)
    p = Panel(symbol="D", dates=p.dates, price=p.price,
              adj_price=p.price * np.linspace(1.0, 1.6, len(p.price)),
              market="D", kind="etf")
    df = t2b_dividend({"D": p}, Config())
    assert set(df["convention"]) == {"price", "adj"}
    sub = df.pivot(index="symbol", columns="convention", values="corr").iloc[0]
    assert np.sign(sub["price"]) == np.sign(sub["adj"])


def test_t3_families_columns():
    df = t3_families(PANELS, Config())
    assert {"symbol", "kind", "improvement"} <= set(df.columns)
    assert len(df) == 15


def test_t4_funding_columns():
    df = t4_funding(PANELS, Config(), CASH)
    assert {"symbol", "regime", "improvement", "deployed_fraction", "avg_time_in_cash"} <= set(df.columns)
    assert set(df["regime"]) == {"dca", "reallocate", "defer", "withhold"}


def test_t6_placebo_columns():
    df = t6_placebo(PANELS, Config(), reps=50)
    assert {"symbol", "real", "placebo_mean", "placebo_sd", "pctile"} <= set(df.columns)
    assert df["pctile"].between(0, 1).all()


def test_t2b_empty_without_adjusted_prices():
    df = t2b_dividend(PANELS, Config())
    assert df.empty
    assert {"symbol", "convention", "corr", "improvement"} <= set(df.columns)


def test_t7_attrs_present():
    df = t7_predictor(PANELS, Config())
    assert {"coef", "tstat", "r2"} <= set(df.attrs)


def test_t1_sorted_by_improvement():
    df = t1_series(PANELS, Config())
    assert df["improvement"].is_monotonic_increasing
