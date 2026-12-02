"""Data loaders.

Tier 1 is public and redistributable: Shiller's monthly S&P 500 and FRED's
3-month T-bill. Tier 2 is EODHD and needs the user's own token; the vendor
licence forbids shipping the panel, so the fetcher writes to a git-ignored
directory instead.

Return convention: ``Panel.price`` is price-only for every series. The
dividend-adjusted close, where the vendor supplies one, goes in
``Panel.adj_price`` and is used only by the robustness sub-table.
"""

from __future__ import annotations

import glob
import json
import os
from dataclasses import replace

import numpy as np
import pandas as pd

from .types import Panel

SHILLER_PATH = "data/shiller_sp500_monthly.csv"
DTB3_PATH = "data/dtb3.csv"
EODHD_DIR = "data/eodhd"


def load_shiller(path: str = SHILLER_PATH) -> Panel:
    """Monthly S&P 500 price, 1871 to present.

    Rows with a blank price are dropped, never filled. Shiller's series has no
    missing months, but the loader must not invent one if a future vintage
    does.
    """
    df = pd.read_csv(path)
    df = df[["Date", "SP500"]].copy()
    df["SP500"] = pd.to_numeric(df["SP500"], errors="coerce")
    df = df.dropna(subset=["SP500"])
    df = df[df["SP500"] > 0]
    df = df.drop_duplicates(subset=["Date"]).sort_values("Date")

    return Panel(
        symbol="GSPC",
        dates=tuple(df["Date"].tolist()),
        price=df["SP500"].to_numpy(dtype=float),
        adj_price=None,
        market="US",
        kind="index",
    )


def load_eodhd_dir(path: str = EODHD_DIR, freq: str = "M") -> dict[str, Panel]:
    """Read the JSON files written by ``scripts/fetch_eodhd.py``.

    EODHD delivers daily bars; every primary table is monthly with ``L = 10``
    months, so the default is to take the month-end close. A gap is never
    filled — resampling merely selects the last observation in each month.
    Pass ``freq="D"`` for the daily robustness panels.
    """
    out: dict[str, Panel] = {}
    for fn in sorted(glob.glob(os.path.join(path, "*.json"))):
        with open(fn, encoding="utf-8") as fh:
            raw = json.load(fh)
        df = pd.DataFrame({
            "date": pd.to_datetime(raw["dates"]),
            "close": np.asarray(raw["close"], dtype=float),
        })
        adj = raw.get("adjusted_close")
        if adj:
            df["adj"] = np.asarray(adj, dtype=float)
        df = df.dropna(subset=["close"]).drop_duplicates("date").sort_values("date").set_index("date")

        if freq == "M":
            df = df.resample("ME").last().dropna(subset=["close"])
        elif freq != "D":
            raise ValueError(f"unknown frequency: {freq!r}")

        out[raw["symbol"]] = Panel(
            symbol=raw["symbol"],
            dates=tuple(d.strftime("%Y-%m-%d") for d in df.index),
            price=df["close"].to_numpy(dtype=float),
            adj_price=df["adj"].to_numpy(dtype=float) if "adj" in df else None,
            market=raw.get("market", raw["symbol"]),
            kind=raw.get("kind", "etf"),
        )
    return out


def _align_adj(shiller: Panel, vendor: Panel) -> np.ndarray | None:
    """Map the vendor's adjusted close onto Shiller's monthly dates.

    Shiller's history starts in 1871, long before the vendor series, so months
    with no vendor observation are ``NaN`` rather than filled. ``None`` is
    returned when the vendor panel carries no adjusted close at all.
    """
    if vendor.adj_price is None:
        return None
    lookup = {
        d[:7]: v
        for d, v in zip(vendor.dates, vendor.adj_price)
        if np.isfinite(v)
    }
    out = np.full(len(shiller.dates), np.nan)
    for i, d in enumerate(shiller.dates):
        v = lookup.get(d[:7])
        if v is not None:
            out[i] = v
    return out


def load_tier1() -> dict[str, Panel]:
    """Everything reproducible without a paid data subscription."""
    return {"GSPC": load_shiller()}


def load_tier2(path: str = EODHD_DIR, shiller_path: str = SHILLER_PATH,
               freq: str = "M") -> dict[str, Panel]:
    """EODHD panel with Shiller's longer S&P 500 history spliced in.

    The flagship US index must keep its 1871-- history, so the vendor's GSPC
    series is replaced by the Shiller panel whenever Shiller is at least as
    long. ``>=`` deliberately gives the longer-history series the tie.

    Replacing the series must not delete the vendor's adjusted close, because
    ``t2b_dividend`` still needs the SPY-vs-GSPC pair. The vendor adjusted
    close is aligned onto Shiller's dates with ``NaN`` before the vendor series
    starts, so the dividend sub-table can use their 1950+ overlap.
    """
    panels = load_eodhd_dir(path, freq=freq)
    shiller = load_shiller(shiller_path)
    current = panels.get("GSPC")
    if current is None or len(shiller.price) >= len(current.price):
        if current is not None:
            adj = _align_adj(shiller, current)
            if adj is not None:
                shiller = replace(shiller, adj_price=adj)
        panels["GSPC"] = shiller
    return panels


def cash_rate(dates: tuple[str, ...], path: str = DTB3_PATH) -> np.ndarray:
    """Annualised cash return, as-of aligned to ``dates``, in decimal.

    FRED publishes DTB3 as an annual percentage; this returns a decimal. Dates
    before the series starts get 0.0 — the funding table is restricted to the
    post-1954 window for exactly that reason, and the paper says so.
    """
    df = pd.read_csv(path)
    df.columns = ["date", "rate"]
    df["date"] = pd.to_datetime(df["date"])
    df["rate"] = pd.to_numeric(df["rate"], errors="coerce")
    df = df.dropna(subset=["rate"]).sort_values("date")

    s = df.set_index("date")["rate"] / 100.0
    target = pd.to_datetime(list(dates))
    aligned = s.reindex(target, method="ffill")
    return aligned.fillna(0.0).clip(lower=0.0).to_numpy(dtype=float)
