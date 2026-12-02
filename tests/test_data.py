import numpy as np
import pandas as pd

from ct.data import cash_rate, load_shiller, load_tier1


def test_shiller_shape_and_monotone_dates():
    p = load_shiller()
    assert p.kind == "index" and p.market == "US" and p.symbol == "GSPC"
    assert len(p.price) > 1500
    assert all(p.dates[i] < p.dates[i + 1] for i in range(len(p.dates) - 1))


def test_shiller_price_positive():
    assert (load_shiller().price > 0).all()


def test_gap_policy_is_drop_not_fill(tmp_path):
    csv = tmp_path / "s.csv"
    csv.write_text("Date,SP500\n2020-01-01,100\n2020-02-01,101\n2020-05-01,105\n")
    p = load_shiller(str(csv))
    assert p.dates == ("2020-01-01", "2020-02-01", "2020-05-01")
    assert len(p.price) == 3


def test_rows_without_price_are_dropped(tmp_path):
    csv = tmp_path / "s.csv"
    csv.write_text("Date,SP500\n2020-01-01,100\n2020-02-01,\n2020-03-01,102\n")
    p = load_shiller(str(csv))
    assert len(p.price) == 2


def test_cash_rate_alignment():
    r = cash_rate(("1990-01-01", "1990-02-01", "1990-03-01"))
    assert r.shape == (3,)
    assert np.isfinite(r).all()
    assert (r >= 0).all()
    assert (r < 0.5).all()          # decimal, not percent


def test_cash_rate_before_history_is_zero():
    r = cash_rate(("1900-01-01",))
    assert r[0] == 0.0


def test_tier1_has_gspc():
    assert "GSPC" in load_tier1()


import json
from ct.data import load_tier2

def test_tier2_keeps_longer_shiller_history(tmp_path):
    eod = tmp_path / "eod"; eod.mkdir()
    (eod / "GSPC.json").write_text(json.dumps({
        "symbol": "GSPC", "market": "US", "kind": "index",
        "dates": ["1990-01-31", "1990-02-28"], "close": [300.0, 310.0]}))
    (eod / "SPY.json").write_text(json.dumps({
        "symbol": "SPY", "market": "US", "kind": "etf",
        "dates": ["1993-01-29", "1993-02-26"], "close": [40.0, 41.0]}))
    sh = tmp_path / "sh.csv"
    sh.write_text("Date,SP500\n1871-01-01,4.44\n1871-02-01,4.50\n", encoding="utf-8")
    out = load_tier2(path=str(eod), shiller_path=str(sh))
    assert out["GSPC"].dates[0].startswith("1871")
    assert "SPY" in out


def test_tier2_keeps_vendor_adjusted_close_on_shiller_dates(tmp_path):
    eod = tmp_path / "eod"; eod.mkdir()
    (eod / "GSPC.json").write_text(json.dumps({
        "symbol": "GSPC", "market": "US", "kind": "index",
        "dates": ["1990-01-31", "1990-02-28", "1990-03-31"],
        "close": [300.0, 310.0, 320.0],
        "adjusted_close": [280.0, 290.0, 300.0]}))
    sh = tmp_path / "sh.csv"
    sh.write_text(
        "Date,SP500\n1989-12-01,4.0\n1990-01-01,4.1\n1990-02-01,4.2\n1990-03-01,4.3\n",
        encoding="utf-8")
    out = load_tier2(path=str(eod), shiller_path=str(sh))
    g = out["GSPC"]
    assert g.adj_price is not None
    assert len(g.adj_price) == len(g.dates)
    assert np.isnan(g.adj_price[0])                 # 1989-12 precedes the vendor series
    assert np.isfinite(g.adj_price[1:]).all()
    assert g.adj_price[1] == 280.0
    assert g.adj_price[3] == 300.0
