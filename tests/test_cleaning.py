import numpy as np

from ct.cleaning import check_integrity, clean
from ct.types import Config, Panel


def mk(sym, price, market=None):
    n = len(price)
    return Panel(
        symbol=sym,
        dates=tuple(f"20{10 + i // 12:02d}-{i % 12 + 1:02d}-01" for i in range(n)),
        price=np.asarray(price, float),
        adj_price=None,
        market=market or sym,
        kind="index",
    )


def test_drops_nonpositive():
    assert check_integrity(mk("X", [1, 2, 0, 3])) == "nonpositive"


def test_drops_extreme_ratio():
    assert check_integrity(mk("X", [1.0] + [5.0] * 100 + [2e5])) == "extreme_ratio"


def test_valid_passes_integrity():
    assert check_integrity(mk("X", np.exp(np.linspace(0, 1, 300)))) is None


def test_short_series_reported_not_crashed():
    panels = {"S": mk("S", np.linspace(1, 2, 30))}
    kept, report = clean(panels, Config())
    assert "S" not in kept
    assert report.loc[report.symbol == "S", "reason"].iloc[0] == "too_short"


def test_keeps_valid():
    panels = {"S": mk("S", np.exp(np.linspace(0, 1, 300)))}
    kept, report = clean(panels, Config())
    assert "S" in kept and report.loc[report.symbol == "S", "kept"].iloc[0]


def test_duplicate_market_keeps_longest():
    short = mk("A", np.exp(np.linspace(0, 1, 200)), market="US")
    long = mk("B", np.exp(np.linspace(0, 1, 400)), market="US")
    kept, report = clean({"A": short, "B": long}, Config())
    assert set(kept) == {"B"}
    assert report.loc[report.symbol == "A", "reason"].iloc[0] == "duplicate_market"


def test_hyperinflation_flagged_but_kept():
    # ratio 100 is within integrity limits, but 1/P is wildly dispersed:
    # 95% of the mass at 100, 5% at 1 -> CV(1/P) ~ 3.6
    price = np.full(400, 100.0)
    price[::20] = 1.0
    kept, report = clean({"H": mk("H", price)}, Config())
    assert "H" in kept
    assert report.loc[report.symbol == "H", "reason"].iloc[0] == "hyperinflation_flag"


def test_report_has_all_columns():
    _, report = clean({"S": mk("S", np.exp(np.linspace(0, 1, 300)))}, Config())
    assert {"symbol", "kept", "reason"} <= set(report.columns)
