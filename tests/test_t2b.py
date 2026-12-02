import numpy as np

from ct.empirical import t2b_dividend
from ct.types import Config, Panel


def test_gspc_pair_survives_leading_nan_adjusted_close():
    n = 400
    rng = np.random.default_rng(0)
    price = np.exp(np.cumsum(rng.normal(0.0, 0.04, n))) * 100.0
    adj = price * 1.05
    adj[:200] = np.nan                       # months before the vendor series
    dates = tuple(f"19{80 + i // 12:02d}-{i % 12 + 1:02d}-01" for i in range(n))
    panel = Panel(symbol="GSPC", dates=dates, price=price, adj_price=adj,
                  market="US", kind="index")

    df = t2b_dividend({"GSPC": panel}, Config())

    assert set(df["symbol"]) == {"GSPC"}
    assert set(df["convention"]) == {"price", "adj"}
    assert np.isfinite(df["corr"]).all()
