"""Empirical tables T1-T7.

Every entry point cleans the panels itself; callers never pre-clean. Primary
tables use ``Panel.price`` (price-only) for every market. The dividend-adjusted
close, where the vendor supplies one, appears only in ``t2b_dividend`` so no
column ever mixes conventions.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from .cleaning import clean
from .decompose import factors, improvement
from .funding import REGIMES, run
from .placebo import distribution, percentile
from .rules import RULE_KINDS, below_ma, degenerate, schedule
from .types import Config, Panel

_BASE_COLS = [
    "symbol", "market", "kind", "years", "n", "p", "corr", "cv_a", "cv_u",
    "improvement", "multiple_rule", "multiple_dca", "cash_years", "flag",
]


def _base_rows(panels: dict[str, Panel], cfg: Config) -> list[dict]:
    kept, report = clean(panels, cfg)
    reasons = dict(zip(report["symbol"], report["reason"]))
    rows = []
    for sym, panel in kept.items():
        P = np.asarray(panel.price, dtype=float)
        below = below_ma(P, cfg.L)
        s = slice(cfg.L - 1, None)
        PX, BX = P[s], below[s]
        a = schedule(P, cfg.L, "r2", cfg.R - 1.0)
        f = factors(a, PX)
        p = float(BX.mean())

        bits = []
        reason = reasons.get(sym)
        if isinstance(reason, str) and reason:
            bits.append(reason)
        if degenerate(p):
            bits.append("degenerate_p")
        if panel.dates[-1] < "2026-06-01":
            bits.append("survivorship_biased")

        rows.append({
            "symbol": sym,
            "market": panel.market,
            "kind": panel.kind,
            "years": len(PX) / 12.0,
            "n": len(PX),
            "p": p,
            "corr": f.corr,
            "cv_a": f.cv_a,
            "cv_u": f.cv_u,
            "improvement": f.improvement,
            "multiple_rule": float(PX[-1] * np.sum(a / PX) / np.sum(a)),
            "multiple_dca": float(PX[-1] * np.mean(1.0 / PX)),
            "cash_years": float(np.max(np.cumsum(a - a.mean())) / (a.mean() * 12.0)),
            "flag": ";".join(bits) if bits else "ok",
            "_PX": PX, "_BX": BX, "_a": a,
        })
    return rows


def t1_series(panels: dict[str, Panel], cfg: Config) -> pd.DataFrame:
    rows = _base_rows(panels, cfg)
    df = pd.DataFrame(rows, columns=_BASE_COLS + ["_PX", "_BX", "_a"])
    return df[_BASE_COLS].sort_values("improvement").reset_index(drop=True)


def t2_factors(panels: dict[str, Panel], cfg: Config) -> pd.DataFrame:
    rows = _base_rows(panels, cfg)
    out = []
    for r in rows:
        out.append({
            "symbol": r["symbol"], "market": r["market"], "kind": r["kind"],
            "years": r["years"], "n": r["n"], "p": r["p"],
            "corr": r["corr"], "cv_a": r["cv_a"], "cv_u": r["cv_u"],
            "improvement": r["improvement"],
            "predicted": r["corr"] * r["cv_a"] * r["cv_u"],
            "residual": r["improvement"] - r["corr"] * r["cv_a"] * r["cv_u"],
            "multiple_rule": r["multiple_rule"], "multiple_dca": r["multiple_dca"],
            "cash_years": r["cash_years"], "flag": r["flag"],
            "convention": "price",
        })
    return pd.DataFrame(out, columns=[
        "symbol", "market", "kind", "years", "n", "p", "corr", "cv_a", "cv_u",
        "improvement", "predicted", "residual", "multiple_rule", "multiple_dca",
        "cash_years", "flag", "convention",
    ]).sort_values("improvement").reset_index(drop=True)


def t2b_dividend(panels: dict[str, Panel], cfg: Config) -> pd.DataFrame:
    """Price vs dividend-adjusted convention, only where both exist.

    A spliced series (Shiller history plus vendor adjusted close) carries
    ``NaN`` before the vendor series starts, so the two conventions are
    compared on their common valid window: slice to the first and last index
    where both are finite, drop any interior gaps, and skip the panel if too
    little overlap remains.
    """
    kept, report = clean(panels, cfg)
    # The cross-section keeps the index and drops its country ETF. The
    # robustness sub-table exists precisely to compare those two conventions,
    # so duplicate-market ETFs are restored here (only after passing every
    # other cleaning rule).
    candidates = dict(kept)
    reasons = dict(zip(report["symbol"], report["reason"]))
    for sym, panel in panels.items():
        if reasons.get(sym) == "duplicate_market" and panel.adj_price is not None:
            candidates[sym] = panel
    out = []
    for sym, panel in candidates.items():
        if panel.adj_price is None:
            continue
        price = np.asarray(panel.price, dtype=float)
        adj = np.asarray(panel.adj_price, dtype=float)
        mask = np.isfinite(price) & np.isfinite(adj)
        idx = np.flatnonzero(mask)
        if idx.size == 0:
            continue
        lo, hi = int(idx[0]), int(idx[-1]) + 1
        Pw, Aw = price[lo:hi], adj[lo:hi]
        ok = np.isfinite(Pw) & np.isfinite(Aw)
        Pw, Aw = Pw[ok], Aw[ok]
        if len(Pw) - (cfg.L - 1) < cfg.min_obs:
            continue
        for convention, series in (("price", Pw), ("adj", Aw)):
            PX = series[cfg.L - 1:]
            a = schedule(series, cfg.L, "r2", cfg.R - 1.0)
            f = factors(a, PX)
            out.append({
                "symbol": sym, "convention": convention,
                "corr": f.corr, "improvement": f.improvement,
            })
    return pd.DataFrame(out, columns=["symbol", "convention", "corr", "improvement"])


def t3_families(panels: dict[str, Panel], cfg: Config) -> pd.DataFrame:
    kept, _ = clean(panels, cfg)
    out = []
    for sym, panel in kept.items():
        P = np.asarray(panel.price, dtype=float)
        PX = P[cfg.L - 1:]
        for rule_kind in RULE_KINDS:
            a = schedule(P, cfg.L, rule_kind, cfg.R - 1.0)
            out.append({"symbol": sym, "kind": rule_kind, "improvement": improvement(a, PX)})
    return pd.DataFrame(out, columns=["symbol", "kind", "improvement"])


def t4_funding(panels: dict[str, Panel], cfg: Config,
               cash: dict[str, np.ndarray]) -> pd.DataFrame:
    rows = _base_rows(panels, cfg)
    out = []
    for r in rows:
        sym, PX, BX = r["symbol"], r["_PX"], r["_BX"]
        series = np.asarray(cash.get(sym, np.zeros(len(PX) + cfg.L - 1)), dtype=float)
        if len(series) >= len(PX) + cfg.L - 1:
            series = series[cfg.L - 1:]
        series = series[-len(PX):]
        for regime in REGIMES:
            res = run(PX, BX, cfg.R - 1.0, regime, series)
            out.append({
                "symbol": sym, "regime": regime,
                "improvement": res.improvement,
                "deployed_fraction": res.deployed_fraction,
                "avg_time_in_cash": res.avg_time_in_cash,
            })
    return pd.DataFrame(out, columns=[
        "symbol", "regime", "improvement", "deployed_fraction", "avg_time_in_cash",
    ])


def t5_windows(panels: dict[str, Panel], cfg: Config, win_years: int = 5) -> pd.DataFrame:
    kept, _ = clean(panels, cfg)
    width = win_years * 12
    out = []
    for sym, panel in kept.items():
        P = np.asarray(panel.price, dtype=float)
        below = below_ma(P, cfg.L)
        s = slice(cfg.L - 1, None)
        PX, BX = P[s], below[s]
        dates = panel.dates[cfg.L - 1:]
        a = schedule(P, cfg.L, "r2", cfg.R - 1.0)
        for start in range(0, len(PX), width):
            end = min(start + width, len(PX))
            if end - start < cfg.min_obs:
                continue
            seg_a = a[start:end]
            seg_P = PX[start:end]
            f = factors(seg_a, seg_P)
            out.append({
                "symbol": sym, "start": dates[start], "end": dates[end - 1],
                "p": float(BX[start:end].mean()),
                "corr": f.corr, "cv_a": f.cv_a, "cv_u": f.cv_u,
                "improvement": f.improvement,
            })
    return pd.DataFrame(out, columns=[
        "symbol", "start", "end", "p", "corr", "cv_a", "cv_u", "improvement",
    ])


def t6_placebo(panels: dict[str, Panel], cfg: Config, reps: int = 2000) -> pd.DataFrame:
    rows = _base_rows(panels, cfg)
    out = []
    for r in rows:
        dist = distribution(r["_PX"], r["_BX"], cfg.R - 1.0, reps=reps, seed=0)
        out.append({
            "symbol": r["symbol"], "real": r["improvement"],
            "placebo_mean": float(dist.mean()), "placebo_sd": float(dist.std()),
            "pctile": percentile(r["improvement"], dist),
        })
    return pd.DataFrame(out, columns=[
        "symbol", "real", "placebo_mean", "placebo_sd", "pctile",
    ])


def variance_ratio(P: np.ndarray, k: int = 12) -> float:
    """Lo-MacKinlay variance ratio on log returns: 1 for a random walk."""
    r = np.diff(np.log(np.asarray(P, dtype=float)))
    if len(r) < k + 1 or r.var(ddof=0) == 0.0:
        return float("nan")
    sums = pd.Series(r).rolling(k).sum().dropna()
    return float(sums.var(ddof=0) / (k * r.var(ddof=0)))


def t7_predictor(panels: dict[str, Panel], cfg: Config) -> pd.DataFrame:
    """Pre-specified G4: one univariate regression of corr on VR(12)."""
    rows = _base_rows(panels, cfg)
    out = []
    for r in rows:
        out.append({"symbol": r["symbol"], "vr12": variance_ratio(r["_PX"]), "corr": r["corr"]})
    df = pd.DataFrame(out, columns=["symbol", "vr12", "corr"])

    x = df["vr12"].to_numpy(dtype=float)
    y = df["corr"].to_numpy(dtype=float)
    n = len(df)
    coef = tstat = r2 = float("nan")
    if n >= 3 and np.isfinite(x).all() and np.isfinite(y).all():
        X = np.column_stack([np.ones(n), x])
        beta, *_ = np.linalg.lstsq(X, y, rcond=None)
        resid = y - X @ beta
        ssr = float(resid @ resid)
        sst = float(np.sum((y - y.mean()) ** 2))
        xtx_inv = np.linalg.inv(X.T @ X)
        se = np.sqrt(max(ssr / (n - 2), 0.0) * xtx_inv[1, 1])
        coef = float(beta[1])
        tstat = float(coef / se) if se > 0 else float("nan")
        r2 = float(1.0 - ssr / sst) if sst > 0 else float("nan")
    df.attrs.update({"coef": coef, "tstat": tstat, "r2": r2})
    return df


_CASE_SYMBOLS = ("QQQ", "KS11", "N225")
_CASE_COLS = ["symbol", "improvement", "corr", "p", "years", "n"]


def _case_lookup(panels: dict[str, Panel], symbol: str) -> tuple[str, Panel] | None:
    """Resolve a symbol by exact key, then by its exchange-suffix-free base."""
    if symbol in panels:
        return symbol, panels[symbol]
    base = symbol.split(".")[0]
    for key, panel in panels.items():
        if key.split(".")[0] == base:
            return key, panel
    return None


def case_panel(panels: dict[str, Panel], cfg: Config,
               symbols: tuple[str, ...] = _CASE_SYMBOLS) -> pd.DataFrame:
    """F4's three-market case study, outside the de-duplicated cross-section.

    This deliberately skips ``clean`` and market de-duplication: QQQ and SPY
    can both be US instruments here because F4 compares named markets, not a
    cross-sectional ranking. Missing symbols are omitted, and the reported
    ``symbol`` is the key actually found in ``panels``.
    """
    rows = []
    for symbol in symbols:
        found = _case_lookup(panels, symbol)
        if found is None:
            continue
        key, panel = found
        P = np.asarray(panel.price, dtype=float)
        below = below_ma(P, cfg.L)
        s = slice(cfg.L - 1, None)
        PX, BX = P[s], below[s]
        a = schedule(P, cfg.L, "r2", cfg.R - 1.0)
        f = factors(a, PX)
        rows.append({
            "symbol": key,
            "improvement": f.improvement,
            "corr": f.corr,
            "p": float(BX.mean()),
            "years": len(PX) / 12.0,
            "n": len(PX),
        })
    return pd.DataFrame(rows, columns=_CASE_COLS)
