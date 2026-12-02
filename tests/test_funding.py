import numpy as np
import pytest

from ct.funding import REGIMES, p2_predicted, run
from ct.decompose import factors
from ct.rules import below_ma, schedule
from ct.types import Factors

P = np.exp(np.cumsum(np.random.default_rng(3).normal(0, 0.04, 600))) * 100
B = below_ma(P, 10)
PX, BX = P[9:], B[9:]
CASH = np.full(len(PX), 0.02 / 12)


def test_reallocation_matches_p1():
    a = schedule(P, 10, "r2")
    f = factors(a, PX)
    r = run(PX, BX, 1.0, "reallocate", CASH)
    assert abs(r.improvement - f.improvement) < 1e-12


def test_dca_improvement_zero():
    r = run(PX, BX, 1.0, "dca", CASH)
    assert abs(r.improvement) < 1e-15


def test_deferral_all_deployed():
    r = run(PX, BX, 1.0, "defer", CASH)
    assert abs(r.deployed_fraction - 1.0) < 1e-12


def test_withholding_le_deferral_when_trigger_never_fires():
    r_def = run(PX, BX, 1.0, "defer", CASH)
    r_wh = run(PX, BX, 1.0, "withhold", CASH, theta=0.99)  # trigger never fires
    assert r_wh.deployed_fraction < 1.0
    assert r_wh.wealth < r_def.wealth


@pytest.mark.parametrize("regime", REGIMES)
def test_finite(regime):
    r = run(PX, BX, 1.0, regime, CASH)
    assert np.isfinite(r.wealth) and np.isfinite(r.improvement)


def test_regime_names():
    assert set(REGIMES) == {"dca", "reallocate", "defer", "withhold"}


def test_full_budget_invested_when_deployed():
    for regime in ("dca", "reallocate", "defer"):
        r = run(PX, BX, 1.0, regime, CASH)
        assert abs(r.invested - len(PX)) < 1e-12


def test_avg_time_in_cash_nonnegative():
    r = run(PX, BX, 1.0, "withhold", CASH, theta=0.99)
    assert np.isfinite(r.avg_time_in_cash) and r.avg_time_in_cash >= 0.0


def test_lower_trigger_deploys_more():
    loose = run(PX, BX, 1.0, "withhold", CASH, theta=0.0)
    tight = run(PX, BX, 1.0, "withhold", CASH, theta=0.99)
    assert loose.deployed_fraction >= tight.deployed_fraction


def test_p2_predicted_formula():
    f = Factors(0.5, 0.4, 2.0, 0.4, 0.4)
    got = p2_predicted(f, rm=0.08, rf=0.02, tau=1.5, deployed=0.3)
    assert abs(got - (0.4 - 0.06 * 1.5 * 0.3)) < 1e-12


def test_unknown_regime_raises():
    with pytest.raises(ValueError):
        run(PX, BX, 1.0, "unknown", CASH)


def test_p2_relative_error_bounded():
    from ct.funding import p2_error
    from ct.types import Config, Panel

    P = np.exp(np.cumsum(np.random.default_rng(9).normal(0, 0.04, 600))) * 100
    panel = Panel(symbol="S",
                  dates=tuple(f"19{80+i//12:02d}-{i%12+1:02d}-01" for i in range(600)),
                  price=P, adj_price=None, market="S", kind="index")
    df = p2_error({"S": panel}, Config(), np.full(600, 0.02 / 12))
    assert df["rel_error"].abs().max() < 0.20


def test_p2_error_columns():
    from ct.funding import p2_error
    from ct.types import Config, Panel

    panel = Panel(symbol="S", dates=tuple(f"2000-{i+1:02d}-01" for i in range(400)),
                  price=np.exp(np.cumsum(np.random.default_rng(11).normal(0, 0.03, 400))),
                  adj_price=None, market="S", kind="index")
    df = p2_error({"S": panel}, Config(), np.full(400, 0.02 / 12))
    assert {"symbol", "exact", "approx", "rel_error"} <= set(df.columns)
    assert np.isfinite(df["rel_error"]).all()
