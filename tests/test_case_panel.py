import numpy as np
from ct.empirical import case_panel
from ct.types import Config, Panel


def _panel(sym, n=120, drift=0.004):
    rng = np.random.default_rng(1)
    P = 100 * np.exp(np.cumsum(rng.normal(drift, 0.04, n)))
    dates = tuple(f"20{10 + i // 12:02d}-{i % 12 + 1:02d}-01" for i in range(n))
    return Panel(sym, dates, P, None, "US", "etf")


def test_case_panel_uses_requested_symbols_and_omits_missing():
    panels = {"QQQ.US": _panel("QQQ.US"), "KS11.INDX": _panel("KS11.INDX")}
    df = case_panel(panels, Config(), symbols=("QQQ.US", "KS11.INDX", "N225.INDX"))
    assert list(df["symbol"]) == ["QQQ.US", "KS11.INDX"]
    assert np.isfinite(df["improvement"]).all()


def test_case_panel_resolves_bare_and_suffixed_keys():
    bare = {"QQQ": _panel("QQQ"), "N225": _panel("N225")}
    df = case_panel(bare, Config())
    assert list(df["symbol"]) == ["QQQ", "N225"]

    suffixed = {"QQQ.US": _panel("QQQ.US"), "N225.INDX": _panel("N225.INDX")}
    df = case_panel(suffixed, Config(), symbols=("QQQ", "N225"))
    assert list(df["symbol"]) == ["QQQ.US", "N225.INDX"]


def test_case_panel_columns_and_estimators():
    panel = _panel("QQQ")
    df = case_panel({"QQQ": panel}, Config(), symbols=("QQQ",))
    row = df.iloc[0]
    assert {"symbol", "improvement", "corr", "p", "years", "n"} <= set(df.columns)
    assert row["n"] == len(panel.price) - 9
    assert row["years"] == row["n"] / 12.0
    assert 0.0 <= row["p"] <= 1.0
    assert np.isfinite(row["corr"])
