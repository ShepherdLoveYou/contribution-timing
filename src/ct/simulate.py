"""Seeded simulation blocks S1-S5.

All blocks use monthly steps and ``L = 10``; the daily ``L = 200`` setting is
never used here. Each block returns one row per parameter combination with a
``seed`` column so a reader can reproduce any single row in isolation.
"""

from __future__ import annotations

from functools import lru_cache

import numpy as np
import pandas as pd

from .decompose import factors
from .funding import run
from .rules import RULE_KINDS, below_ma, schedule

DT = 1.0 / 12.0
YEARS = 35
PATHS = 800
L = 10


def gbm_paths(n: int, mu: float, sigma: float, years: int, seed: int) -> np.ndarray:
    """Geometric Brownian motion paths, starting at 1, shape (n, years*12)."""
    months = years * 12
    rng = np.random.default_rng(seed)
    steps = (mu - 0.5 * sigma**2) * DT + sigma * np.sqrt(DT) * rng.standard_normal((n, months - 1))
    logp = np.zeros((n, months))
    logp[:, 1:] = np.cumsum(steps, axis=1)
    return np.exp(logp)


def ou_paths(n: int, kappa: float, sigma: float, years: int, seed: int) -> np.ndarray:
    """Mean-reverting log price centred on its starting level."""
    months = years * 12
    rng = np.random.default_rng(seed)
    x = np.zeros((n, months))
    for t in range(1, months):
        x[:, t] = x[:, t - 1] * (1.0 - kappa * DT) + sigma * np.sqrt(DT) * rng.standard_normal(n)
    return np.exp(x)


def trend_paths(n: int, mu: float, years: int, seed: int) -> np.ndarray:
    """Deterministic trend: no randomness, so no below-MA variation."""
    months = years * 12
    t = np.arange(months) * DT
    return np.exp(np.full(n, mu) * t)[:, :] if n == 1 else np.tile(np.exp(mu * t), (n, 1))


def _path_factors(P: np.ndarray, kind: str, d: float = 1.0):
    PX = P[L - 1:]
    a = schedule(P, L, kind, d)
    return factors(a, PX)


@lru_cache(maxsize=None)
def s1() -> pd.DataFrame:
    """Factor mapping and the failed drift hypothesis."""
    rows = []
    k = 0
    for mu in (0.0, 0.03, 0.05, 0.07, 0.10):
        for sigma in (0.15, 0.20):
            seed = 1000 + k
            P = gbm_paths(PATHS, mu, sigma, YEARS, seed)
            corrs, cvas, cvus, imps = [], [], [], []
            for path in P:
                f = _path_factors(path, "r2")
                corrs.append(f.corr)
                cvas.append(f.cv_a)
                cvus.append(f.cv_u)
                imps.append(f.improvement)
            imps = np.asarray(imps)
            rows.append({
                "mu": mu, "sigma": sigma,
                "corr": float(np.mean(corrs)),
                "cv_a": float(np.mean(cvas)),
                "cv_u": float(np.mean(cvus)),
                "median_improvement": float(np.median(imps)),
                "win_rate": float(np.mean(imps > 0)),
                "seed": seed,
            })
            k += 1
    return pd.DataFrame(rows)


@lru_cache(maxsize=None)
def s2() -> pd.DataFrame:
    """C1: intensity changes magnitude, never the sign/win rate."""
    rows = []
    k = 0
    for sigma in (0.15, 0.20):
        P = gbm_paths(PATHS, 0.07, sigma, YEARS, 2000 + k)
        for kind in RULE_KINDS:
            imps, cvas = [], []
            for path in P:
                f = _path_factors(path, kind)
                imps.append(f.improvement)
                cvas.append(f.cv_a)
            imps = np.asarray(imps)
            rows.append({
                "kind": kind, "sigma": sigma,
                "cv_a": float(np.mean(cvas)),
                "median_improvement": float(np.median(imps)),
                "win_rate": float(np.mean(imps > 0)),
                "seed": 2000 + k,
            })
            k += 1
    return pd.DataFrame(rows)


@lru_cache(maxsize=None)
def s3() -> pd.DataFrame:
    """Net improvement over the withholding-fraction / trigger grid."""
    rows = []
    k = 0
    P = gbm_paths(200, 0.07, 0.20, YEARS, 3000)
    cash = np.full(YEARS * 12 - (L - 1), 0.02 / 12)
    for phi in (0.1, 0.2, 0.3, 0.5):
        for theta in (0.05, 0.10, 0.20):
            imps, deployed = [], []
            for path in P:
                below = below_ma(path, L)[L - 1:]
                r = run(path[L - 1:], below, 1.0, "withhold", cash, theta=theta, phi=phi)
                imps.append(r.improvement)
                deployed.append(r.deployed_fraction)
            rows.append({
                "phi": phi, "theta": theta,
                "net_improvement": float(np.median(imps)),
                "deployed_fraction": float(np.mean(deployed)),
                "seed": 3000 + k,
            })
            k += 1
    return pd.DataFrame(rows)


@lru_cache(maxsize=None)
def s4() -> pd.DataFrame:
    """Win-rate decay with horizon, one row per family and horizon."""
    rows = []
    k = 0
    for horizon in (10, 20, 35):
        P = gbm_paths(200, 0.07, 0.20, horizon, 4000 + k)
        for kind in RULE_KINDS:
            imps = [_path_factors(path, kind).improvement for path in P]
            rows.append({
                "kind": kind, "horizon": horizon,
                "median_improvement": float(np.median(imps)),
                "win_rate": float(np.mean(np.asarray(imps) > 0)),
                "seed": 4000 + k,
            })
            k += 1
    return pd.DataFrame(rows)


@lru_cache(maxsize=None)
def s5() -> pd.DataFrame:
    """Corr's sign under GBM, OU and a deterministic trend."""
    rows = []
    paths = {
        "gbm": gbm_paths(200, 0.07, 0.20, YEARS, 5000),
        "ou_005": ou_paths(200, 0.05, 0.20, YEARS, 5001),
        "ou_020": ou_paths(200, 0.20, 0.20, YEARS, 5002),
        "trend": trend_paths(200, 0.07, YEARS, 5003),
    }
    for name, P in paths.items():
        corrs = [_path_factors(path, "r2").corr for path in P]
        rows.append({"process": name, "corr_mean": float(np.mean(corrs)), "seed": 5000 + len(rows)})
    return pd.DataFrame(rows)


ALL = {"s1": s1, "s2": s2, "s3": s3, "s4": s4, "s5": s5}
