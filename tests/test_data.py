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
